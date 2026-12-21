"""Homework 3. Run the two shards and recover the deliberately cancelled Job."""

import argparse
import asyncio
import json
import os
import time
from datetime import UTC, datetime

from dotenv import dotenv_values
from pydantic_ai import Agent, NativeOutput

import batch_jobs
from batch_costs import review_picture, write_json
from batch_jobs import TERMINAL, SpotBatch, cli, read_object
from hw3_orders import OUTPUT, brief, prepare, refocus
from limits_models import Limits
from module2 import (
    INSTRUCTIONS,
    MODULE2_CODE,
    VISION_MODEL,
    LLMPrice,
    Review,
    check_judge_account,
    judge_model,
)
from run_limits import REVIEW_RESERVE, check_inputs, reserve_run
from spot_resume import (
    cancel_and_wait,
    drawn_order_ids,
    fingerprints,
    finished_time,
    first_snapshot,
    job_info,
    picture_keys,
    save_json,
)

BUDGET = 2.00
DEADLINE_MIN = 40
JOB_MIN = 16
MIN_PASS = 0.40
PAUSE_AT = 5
PRICE = LLMPrice(input_per_m=0.10, output_per_m=0.30)


def spot_rate(region):
    prices = json.loads(
        cli("billing", "v1alpha1", "spot-price", "list", "--all", "--format", "json")
    )
    for sku in prices["items"]:
        if sku["region"] == region and sku["compute_instance"]["platform"] == batch_jobs.PLATFORM:
            return float(sku["price"]["value"])
    raise ValueError(f"No H100 Spot quote for {region}")


async def setup(run_id):
    rows = prepare()
    bucket = os.getenv("BUCKET") or dotenv_values(MODULE2_CODE / ".env")["BUCKET"]
    batch = SpotBatch(bucket, run_id=run_id)
    await check_judge_account()
    path = batch.folder / "limits.json"
    rate = (
        json.loads(path.read_text())["limits"]["spot_rate"]
        if path.exists()
        else spot_rate(batch.region)
    )
    limits = Limits(
        budget_usd=BUDGET, timeout_minutes=DEADLINE_MIN, min_acceptance=MIN_PASS, spot_rate=rate
    )
    check_inputs(rows, PAUSE_AT, limits, PRICE)
    # Reserve three full Job lifetimes plus a review for every order.
    if 3 * JOB_MIN / 60 * rate + len(rows) * REVIEW_RESERVE > BUDGET:
        raise ValueError("Current quote exceeds the budget. No new Job submitted.")
    batch_jobs.JOB_TIMEOUT = f"{JOB_MIN}m"
    config = reserve_run(batch, rows, limits, PAUSE_AT, PRICE)
    return batch, config


def interrupt(batch, config):
    """Stop only this run's first Job. Snapshot after the terminal state."""
    rows = config.orders[:100]
    if time.time() >= config.worker_deadline:
        raise TimeoutError("Run deadline already elapsed")
    job_id = batch.submit("first", rows)
    last = None
    try:
        while time.time() < config.worker_deadline:
            state = job_info(job_id)["status"]["state"]
            count = sum(1 for _ in picture_keys(batch, "first"))
            if (state, count) != last:
                print("first", state, count, flush=True)
                last = state, count
            if state in TERMINAL or count >= PAUSE_AT:
                break
            time.sleep(2 if state == "RUNNING" else 6)
    finally:
        state = cancel_and_wait(job_id, "first")
        print("first", state, flush=True)
    before = first_snapshot(batch)
    print("Verified before recovery:", sorted(before), flush=True)
    return job_id, before


def timing(batch, name, job_id):
    job = job_info(job_id)
    status = job["status"]
    if status["state"] not in TERMINAL:
        raise ValueError(f"{name} has not stopped")
    created = datetime.fromisoformat(job["metadata"]["created_at"])
    fallback = "before-resume.json" if name == "first" else None
    end = finished_time(batch, name, job, fallback_key=fallback)
    return {
        "id": job_id,
        "state": status["state"],
        "created": created.isoformat(),
        "started": status.get("started_at"),
        "finished": end.isoformat(),
        "elapsed_s": (end - created).total_seconds(),
    }


def peak_parallel(attempts):
    # Use running intervals, excluding the time spent provisioning.
    changes = []
    for job in attempts.values():
        if job["started"]:
            changes.append((datetime.fromisoformat(job["started"]), 1))
            changes.append((datetime.fromisoformat(job["finished"]), -1))
    active = peak = 0
    for _, delta in sorted(changes):
        active += delta
        peak = max(peak, active)
    return peak


def pass_count(reviews):
    return sum(review["verdict"] == "PASS" for review in reviews.values())


def check_limits(config, attempts, reviews, pending=0, *, assess_quality=True):
    if time.time() >= config.worker_deadline:
        return "deadline"
    gpu = sum(j["elapsed_s"] for j in attempts.values()) * config.limits.spot_rate / 3600
    judge = sum(PRICE.cost(r["tokens_in"], r["tokens_out"]) for r in reviews.values())
    if gpu + judge + pending * REVIEW_RESERVE > config.limits.budget_usd:
        return "budget_limit"
    if (
        assess_quality
        and reviews
        and pass_count(reviews) / len(reviews) < config.limits.min_acceptance
    ):
        return "acceptance_rate_below_minimum"
    return None


async def review_orders(batch, config, judge, attempts, reviews, work):
    """Assess one five-picture checkpoint at a time, retaining the judge receipts."""
    # For revised prompts, include their first five reviews before reassessing quality.
    first_group = True
    while work:
        group, work = work[:PAUSE_AT], work[PAUSE_AT:]
        reason = check_limits(config, attempts, reviews, len(group), assess_quality=not first_group)
        first_group = False
        if reason:
            return reason
        calls = [
            review_picture(batch, name, attempts[name]["id"], row, judge, brief=brief(row))
            for name, row in group
        ]
        for (name, row), result in zip(group, await asyncio.gather(*calls), strict=True):
            if result["verdict"] in {"MISSING", "INVALID"}:
                raise ValueError(f"Unable to review {name}/{row['id']}")
            reviews[row["id"]] = {
                "group": name,
                **{k: result[k] for k in ("verdict", "tokens_in", "tokens_out", "image_sha256")},
            }
        print(f"PASS {pass_count(reviews)}/{len(reviews)}", flush=True)
    return check_limits(config, attempts, reviews)


def remaining_groups(orders, before):
    original = orders[:100]
    if not set(before) < {r["id"] for r in original} or not before:
        raise ValueError("The first Job must have saved part of its shard")
    return {
        "resume": [r for r in original if r["id"] not in before],
        "second": orders[100:],
    }


def run_remaining(batch, config, groups):
    """Submit the two disjoint shards only after the first Job has stopped."""
    jobs = {}
    states = {}
    try:
        for name, rows in groups.items():
            if time.time() >= config.worker_deadline:
                break
            jobs[name] = batch.submit(name, rows)
        while time.time() < config.worker_deadline:
            for name, job_id in jobs.items():
                if states.get(name) in TERMINAL:
                    continue
                state = job_info(job_id)["status"]["state"]
                if states.get(name) != state:
                    print(name, state, flush=True)
                states[name] = state
            if all(state in TERMINAL for state in states.values()):
                break
            time.sleep(5)
    finally:
        for name, job_id in jobs.items():
            if states.get(name) not in TERMINAL:
                cancel_and_wait(job_id, name)
    return {name: timing(batch, name, jid) for name, jid in jobs.items()}


def build_summary(
    batch, config, attempts, reviews, completed, before, drawn, reason, end, *, initial=None
):
    """Count each order once, but charge for all attempts, including the first checklist."""
    initial = initial or {}
    first = datetime.fromisoformat(attempts["first"]["created"])
    rate = config.limits.spot_rate
    gpu = sum(job["elapsed_s"] for job in attempts.values()) * rate / 3600
    tokens_in = initial.get("tokens_in", 0) + sum(r["tokens_in"] for r in reviews.values())
    tokens_out = initial.get("tokens_out", 0) + sum(r["tokens_out"] for r in reviews.values())
    judge = PRICE.cost(tokens_in, tokens_out)
    if not reason:
        reason = "completed" if len(completed) == len(config.orders) else "missing_pictures"
    return {
        "run_id": batch.run_id,
        "records": len(config.orders),
        "completed_records": len(completed),
        "outcome": reason,
        "job_ids": [a["id"] for a in attempts.values()],
        "peak_parallel_jobs": peak_parallel(attempts),
        "actual_wall_min": round((end - first).total_seconds() / 60, 4),
        "total_cost_usd": round(gpu + judge, 6),
        "accepted_illustrations": pass_count(reviews),
        "reviewed_illustrations": len(reviews),
        "completed_before_interruption": sorted(before),
        "generated_on_resume": sorted(drawn) if drawn is not None else None,
        "regenerated_count": len(drawn.intersection(before)) if drawn is not None else None,
        "attempts": attempts,
        "ended_at": end.isoformat(),
        "limits": config.limits.model_dump(),
        "job_timeout_minutes": JOB_MIN,
        "spot_usd_per_hour": rate,
        "gpu_usd": round(gpu, 8),
        "judge_model": VISION_MODEL,
        "judge_usd_per_million": PRICE.model_dump(),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "judge_usd": round(judge, 8),
    }


def verify_recovery(batch, attempts, groups, before):
    """Verify the original files and retain illustration timings for both new Jobs."""
    after = fingerprints(batch, "first")
    if after != before:
        raise RuntimeError("The original snapshot changed during recovery")
    proof = {
        stage: {
            kid: {"sha256": p["sha256"], "last_modified": p["last_modified"]}
            for kid, p in snapshot.items()
        }
        for stage, snapshot in (("before", before), ("after", after))
    }
    write_json(OUTPUT / "recovery.json", proof)
    work = []
    for name, rows in groups.items():
        if name not in attempts:
            continue
        raw = read_object(batch.s3, batch.bucket, f"{batch.prefix}/{name}/metrics_batch.json")
        if raw is not None:
            metrics = json.loads(raw)
            write_json(batch.folder / name / "metrics_batch.json", metrics)
            write_json(
                OUTPUT / f"{name}-latency.json", metrics["steps"]["illustration"]["latency_s"]
            )
        available = {key.split("/")[-2] for key in picture_keys(batch, name)}
        work.extend((name, r) for r in rows if r["id"] in available)
    return work


async def run(run_id, *, revise=False):
    batch, config = await setup(run_id)
    saved = read_object(batch.s3, batch.bucket, f"{batch.prefix}/summary.json")
    previous = json.loads(saved) if saved else None
    if previous and not revise:
        return previous
    if revise:
        if (
            not previous
            or previous["outcome"] != "acceptance_rate_below_minimum"
            or len(previous["job_ids"]) != 1
        ):
            raise ValueError("Only revise after an initial quality stop")
        if not (batch.folder / "quality-stop.json").exists():
            save_json(batch, "quality-stop.json", previous)
            write_json(OUTPUT / "quality-stop.json", previous)
    initial_path = batch.folder / "initial-check.json"
    initial = json.loads(initial_path.read_text()) if initial_path.exists() else {}
    review_config = config.model_copy(deep=True)
    review_config.limits.budget_usd -= initial.get("judge_usd", 0)

    # As in lesson 4.3, NativeOutput avoids two consecutive system messages,
    # which Gemma rejects. Keep the lesson 3.3 model, rubric and Review schema.
    judge = Agent(
        judge_model(),
        output_type=NativeOutput(Review),
        instructions=INSTRUCTIONS,
        model_settings={"temperature": 0},
    )
    first, before = interrupt(batch, config)
    attempts = {"first": timing(batch, "first", first)}
    reviews = {}
    completed = {kid: file["sha256"] for kid, file in before.items()}
    drawn = None
    original = config.orders[:100]
    checkpoint = [("first", r) for r in original if r["id"] in before]
    reason = await review_orders(batch, review_config, judge, attempts, reviews, checkpoint)
    orders = config.orders
    if revise and reason == "acceptance_rate_below_minimum":
        orders = refocus(orders, set(before))
        save_json(batch, "revised-orders.json", {"orders": orders})
        reason = None
    if not reason:
        groups = remaining_groups(orders, before)
        attempts.update(run_remaining(batch, config, groups))
        if attempts.get("resume", {}).get("state") == "COMPLETED":
            drawn = drawn_order_ids(batch, "resume")
        work = verify_recovery(batch, attempts, groups, before)
        reason = await review_orders(batch, review_config, judge, attempts, reviews, work)
        # review_picture decodes the complete PNG before assigning a verdict.
        completed.update({kid: review["image_sha256"] for kid, review in reviews.items()})
        if reason:
            for name in groups:
                for kid, file in fingerprints(batch, name).items():
                    completed[kid] = file["sha256"]
        if not reason and drawn is None:
            reason = "missing_resume_timings"
        if not reason and drawn != {r["id"] for r in groups["resume"]}:
            reason = "unexpected_resume_ids"

    report = build_summary(
        batch,
        config,
        attempts,
        reviews,
        completed,
        before,
        drawn,
        reason,
        datetime.now(UTC),
        initial=initial,
    )
    if revise:
        report["initial_stop"] = previous["outcome"]
    write_json(OUTPUT / "fingerprints.json", dict(sorted(completed.items())))
    write_json(OUTPUT / "reviews.json", reviews)
    save_json(batch, "summary.json", report)
    write_json(OUTPUT / "summary.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True, help="Reuse a run ID to reopen its receipts")
    parser.add_argument(
        "--revise",
        action="store_true",
        help="Resume a quality stop with revised prompts for unfinished orders",
    )
    args = parser.parse_args()
    print(json.dumps(asyncio.run(run(args.run_id, revise=args.revise)), indent=2))
