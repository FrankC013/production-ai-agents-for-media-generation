"""Offline checks for the homework controller. No calls to Nebius."""

import hashlib
import json
from datetime import datetime
from types import SimpleNamespace

import pytest

import hw3_orders
from batch_jobs import read_rows
from homework3 import build_summary, check_limits, peak_parallel, remaining_groups
from limits_models import Limits


@pytest.fixture
def config():
    return SimpleNamespace(
        limits=Limits(budget_usd=2, timeout_minutes=40, min_acceptance=0.4, spot_rate=1.8),
        worker_deadline=float("inf"),
        orders=read_rows(hw3_orders.SOURCE),
    )


def test_order_preparation(tmp_path, monkeypatch, config):
    monkeypatch.setattr(hw3_orders, "OUTPUT", tmp_path)
    prepared = hw3_orders.prepare()
    assert len({r["prompt"] for r in prepared}) == 200
    assert read_rows(tmp_path / "orders.csv") == prepared
    for original, row in zip(config.orders, prepared, strict=True):
        assert original.items() <= row.items()
        assert row["name"] in row["greeting"]
        assert hw3_orders.gift(row) in hw3_orders.brief(row)


def test_partial_recovery_excludes_saved_ids_even_with_a_gap(config):
    saved = {"k01", "k03", "k11"}
    groups = remaining_groups(config.orders, saved)
    resume = {r["id"] for r in groups["resume"]}
    assert "k02" in resume
    assert not resume & saved
    assert resume | saved == {r["id"] for r in config.orders[:100]}
    assert groups["second"] == config.orders[100:]
    with pytest.raises(ValueError):
        remaining_groups(config.orders, {"k101"})


def attempt(start, stop):
    def timestamp(minute):
        return f"2026-12-21T17:{minute:02d}:00+00:00"

    return {
        "id": f"job-{start}",
        "created": timestamp(start - 1),
        "started": timestamp(start),
        "finished": timestamp(stop),
        "elapsed_s": 60 * (stop - start + 1),
    }


def test_peak_excludes_provisioning_and_touching_intervals():
    assert peak_parallel({"first": attempt(1, 4), "resume": attempt(4, 6)}) == 1


def test_summary_includes_waits_all_gpu_attempts_tokens_and_real_redraws(config):
    jobs = {"first": attempt(1, 3), "resume": attempt(5, 8), "second": attempt(6, 9)}
    reviews = {
        "k01": {"verdict": "PASS", "tokens_in": 1000, "tokens_out": 90},
        "k02": {"verdict": "RETRY", "tokens_in": 1000, "tokens_out": 10},
    }
    summary = build_summary(
        SimpleNamespace(run_id="offline"),
        config,
        jobs,
        reviews,
        {"k01", "k02", "k03"},
        {"k01"},
        {"k01", "k02"},
        "deadline",
        datetime.fromisoformat("2026-12-21T17:12:00+00:00"),
    )
    assert summary["actual_wall_min"] == 12
    assert summary["peak_parallel_jobs"] == 2
    assert summary["total_cost_usd"] == pytest.approx((3 + 4 + 4) * 1.8 / 60 + 0.00023)
    assert summary["regenerated_count"] == 1
    assert summary["completed_records"] == 3
    assert summary["reviewed_illustrations"] == 2
    assert summary["accepted_illustrations"] == 1


def test_limits(config):
    reviews = {
        i: {"verdict": "PASS" if i < 2 else "RETRY", "tokens_in": 1000, "tokens_out": 20}
        for i in range(5)
    }
    assert check_limits(config, {}, reviews) is None
    reviews[0]["verdict"] = "RETRY"
    assert check_limits(config, {}, reviews) == "acceptance_rate_below_minimum"
    assert check_limits(config, {"first": {"elapsed_s": 4000}}, {}, 1) == "budget_limit"
    config.worker_deadline = 0
    assert check_limits(config, {}, {}) == "deadline"


def test_revision_keeps_the_saved_prompts_and_order_ids(tmp_path, monkeypatch):
    monkeypatch.setattr(hw3_orders, "OUTPUT", tmp_path)
    rows = hw3_orders.prepare()
    saved = {"k01", "k07"}
    revised = hw3_orders.refocus(rows, saved)
    for old, new in zip(rows, revised, strict=True):
        assert old == {**new, "prompt": old["prompt"]}
        assert (old["prompt"] == new["prompt"]) == (old["id"] in saved)


def test_published_results():
    """Recompute the four answers from the evidence without renting a GPU."""

    def load(name):
        return json.loads((hw3_orders.OUTPUT / name).read_text())

    report = load("summary.json")
    jobs = report["attempts"]
    reviews = load("reviews.json")
    before = load("recovery.json")["before"]
    assert before == load("recovery.json")["after"]
    assert set(before) == set(report["completed_before_interruption"])
    for kid, fingerprint in before.items():
        assert fingerprint["sha256"] == reviews[kid]["image_sha256"]
    resumed = set(load("resume-latency.json"))
    second = set(load("second-latency.json"))
    assert resumed == set(report["generated_on_resume"])
    assert report["regenerated_count"] == len(resumed.intersection(before))
    ids = {row["id"] for row in read_rows(hw3_orders.SOURCE)}
    assert set(before) | resumed | second == ids
    assert len(ids) == report["completed_records"]
    assert len(reviews) == report["reviewed_illustrations"]
    assert sum(r["verdict"] == "PASS" for r in reviews.values()) == report["accepted_illustrations"]
    hashes = load("fingerprints.json")
    assert set(hashes) == ids
    for kid, review in reviews.items():
        assert hashes[kid] == review["image_sha256"]
    for sample in (hw3_orders.OUTPUT / "samples").glob("*.png"):
        assert hashlib.sha256(sample.read_bytes()).hexdigest() == hashes[sample.stem]

    iso = datetime.fromisoformat
    duration = iso(report["ended_at"]) - iso(jobs["first"]["created"])
    assert round(duration.total_seconds() / 60, 4) == report["actual_wall_min"]
    assert peak_parallel(jobs) == report["peak_parallel_jobs"]

    seconds = sum((iso(j["finished"]) - iso(j["created"])).total_seconds() for j in jobs.values())
    gpu = seconds * report["spot_usd_per_hour"] / 3600
    calls = [*load("initial-check.json")["reviews"].values(), *reviews.values()]
    rates = report["judge_usd_per_million"]
    cost = (
        sum(
            r["tokens_in"] * rates["input_per_m"] + r["tokens_out"] * rates["output_per_m"]
            for r in calls
        )
        / 1e6
    )
    assert round(gpu + cost, 6) == report["total_cost_usd"]
