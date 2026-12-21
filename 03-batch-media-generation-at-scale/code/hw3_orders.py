"""Winter Windows. One illustrated gift from each of the 200 wishlists."""

import csv
import sys
from pathlib import Path

from batch_jobs import Order, read_rows

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "examples/mediafactory/data/kids.csv"
OUTPUT = Path(__file__).resolve().parents[1] / "homework"
sys.path.insert(0, str(ROOT / "01-consistent-media-generation-on-serverless-gpus/code"))
from batch_inference import load_kids  # noqa: E402

# Give Sana a concrete object to draw for broad or abstract wishes.
OBJECTS = {
    "coding kit": "a small programmable wheeled robot",
    "crafts": "paper origami cranes",
    "design software": "a drawing tablet with a stylus",
    "filament": "a spool of rainbow 3D printer filament",
    "fishing guide": "an open book with pictures of fish",
    "lego set": "a castle built of interlocking toy bricks",
    "nature guide": "an open book with pictures of birds",
    "patterns": "patterned patchwork fabric",
    "planetarium": "a star projector casting stars on the ceiling",
    "science experiments": "test tubes filled with colorful liquids",
    "sports equipment": "a basketball",
    "tech gadgets": "a smartwatch",
    "tracks": "curved toy railway tracks",
    "video games": "a video game controller",
}
COLORS = ("teal", "coral", "gold", "indigo", "mint", "plum", "vermilion", "sky blue")
VIEWS = ("snowy pine trees", "a frozen lake", "a hillside village", "icy peaks", "a lighthouse")
WOODS = ("oak", "walnut", "birch", "maple", "mahogany")


def gift(row: Order) -> str:
    first = row["wishlist"].split(",")[0].strip().lower()
    return OBJECTS.get(first, first)


def prepare() -> list[Order]:
    rows = read_rows(SOURCE)
    if len(rows) != 200 or len({r["id"] for r in rows}) != 200:
        raise ValueError("Expected 200 distinct orders")
    for index, row in enumerate(rows):
        item = gift(row)
        color = COLORS[index % len(COLORS)]
        view = VIEWS[(index // len(COLORS)) % len(VIEWS)]
        wood = WOODS[index // (len(COLORS) * len(VIEWS))]
        row.update(
            wish=f"My winter wish is {item}.",
            greeting=f"Happy winter, {row['name']}! Look by the window for a surprise.",
            prompt=(
                f"Close-up of {item}, the main subject on a {wood} platform by a window. "
                f"{color.capitalize()} curtains frame {view} under the northern lights. "
                "Cozy gouache storybook still life, warm lantern light, no lettering or logos."
            ),
        )
    return validate_csv(rows, OUTPUT / "orders.csv")


def refocus(orders: list[Order], saved: set[str]) -> list[Order]:
    """Preserve completed work and reduce distractions for the remaining gifts."""
    revised = []
    for index, row in enumerate(orders):
        if row["id"] in saved:
            revised.append(row)
            continue
        item = gift(row)
        color = COLORS[index % len(COLORS)]
        view = VIEWS[(index // len(COLORS)) % len(VIEWS)]
        prompt = (
            f"{item.capitalize()}. Detailed 3D illustration of {item} filling the frame, "
            f"fully visible, centered, plain unbranded surfaces. Soft {color} light, "
            f"faint blurred {view} through a winter window in the distance."
        )
        revised.append({**row, "prompt": prompt})
    return validate_csv(revised, OUTPUT / "final-orders.csv")


def validate_csv(rows: list[Order], path: Path) -> list[Order]:
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    validated = load_kids(len(rows), path)
    if [kid.id for kid in validated] != [r["id"] for r in rows]:
        raise ValueError("Order IDs changed during CSV preparation")
    return rows


def brief(row: Order) -> str:
    return (
        "Check only the gift and forbidden markings. Background and style are optional.\n"
        f"Must show: {gift(row)} clearly visible as the main gift.\n"
        "Must not show: readable lettering, watermarks or brand logos."
    )


if __name__ == "__main__":
    print(f"Validated {len(prepare())} orders")
