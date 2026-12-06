"""Create a synthetic detection dataset: a parquet index and image files.

Run with the pinned environment::

    uv run --frozen --project tests python tests/generate_dataset.py --out workspace/data

The grader imports ``generate`` to build a second dataset with another seed.

Layout::

    <out>/index.parquet     one row for each image
    <out>/images/<folder>/<image_id>.<png|jpg>
"""

import argparse
import shutil
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from PIL import Image

CLASS_COLOURS = ((230, 40, 40), (40, 200, 60), (250, 220, 30), (200, 60, 220), (30, 220, 230))
FOLDERS = ("cam_a", "cam_b")
MIN_BOX = 8


@dataclass(frozen=True)
class Plan:
    """What a dataset contains."""

    seed: int
    count: int
    truncated: tuple[int, ...]
    garbage: tuple[int, ...]
    empty: tuple[int, ...]
    grey: tuple[int, ...]
    alpha: tuple[int, ...]


WORKSPACE_PLAN = Plan(seed=7, count=40, truncated=(17,), garbage=(), empty=(5,), grey=(11,), alpha=(23,))
HIDDEN_PLAN = Plan(seed=20261, count=56, truncated=(0, 31), garbage=(44,), empty=(3, 30, 55), grey=(8, 9), alpha=(40,))


def background(rng: np.random.Generator, width: int, height: int) -> np.ndarray:
    """Create an RGB image with a strong left-to-right gradient and weak noise."""
    ramp = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :].repeat(height, axis=0)
    red = 30.0 + 200.0 * ramp
    green = 40.0 + 160.0 * ramp
    blue = 220.0 - 180.0 * ramp
    image = np.stack([red, green, blue], axis=2)
    image += rng.uniform(-4.0, 4.0, size=image.shape)
    return np.clip(image, 0, 255).astype(np.uint8)


def random_boxes(rng: np.random.Generator, width: int, height: int, count: int) -> tuple[list[list[float]], list[int]]:
    """Draw boxes inside the image, as [x1, y1, x2, y2] in pixels, and their class labels."""
    boxes, labels = [], []
    for _ in range(count):
        box_width = int(rng.integers(MIN_BOX, max(MIN_BOX + 1, width // 2)))
        box_height = int(rng.integers(MIN_BOX, max(MIN_BOX + 1, height // 2)))
        left = int(rng.integers(0, width - box_width + 1))
        top = int(rng.integers(0, height - box_height + 1))
        boxes.append([float(left), float(top), float(left + box_width), float(top + box_height)])
        labels.append(int(rng.integers(0, len(CLASS_COLOURS))))
    return boxes, labels


def paint(image: np.ndarray, boxes: list[list[float]], labels: list[int]) -> None:
    """Fill every box with the colour of its class."""
    for (left, top, right, bottom), label in zip(boxes, labels):
        image[int(top) : int(bottom), int(left) : int(right)] = CLASS_COLOURS[label]


def save_image(pixels: np.ndarray, path: Path, mode: str) -> None:
    """Save the pixels in the wanted Pillow mode; the file type follows the suffix."""
    image = Image.fromarray(pixels, "RGB")
    if mode == "L":
        image = image.convert("L")
    elif mode == "RGBA":
        image = image.convert("RGBA")
    if path.suffix == ".jpg":
        image.save(path, quality=92)
    else:
        image.save(path)


def generate(plan: Plan, out: Path) -> None:
    """Write the dataset of a plan to a folder. The folder is replaced."""
    rng = np.random.default_rng(plan.seed)
    shutil.rmtree(out, ignore_errors=True)
    for folder in FOLDERS:
        (out / "images" / folder).mkdir(parents=True)
    rows = []
    for number in range(plan.count):
        width = int(rng.integers(48, 321))
        height = int(rng.integers(40, 281))
        count = 0 if number in plan.empty else int(rng.integers(1, 6))
        boxes, labels = random_boxes(rng, width, height, count)
        pixels = background(rng, width, height)
        paint(pixels, boxes, labels)
        mode = "L" if number in plan.grey else "RGBA" if number in plan.alpha else "RGB"
        lossless = mode != "RGB" or number in plan.truncated or number % 3 != 0
        image_id = f"img_{plan.seed % 100:02d}_{number:04d}"
        file_name = f"{FOLDERS[number % len(FOLDERS)]}/{image_id}.{'png' if lossless else 'jpg'}"
        path = out / "images" / file_name
        save_image(pixels, path, mode)
        if number in plan.truncated:
            data = path.read_bytes()
            path.write_bytes(data[: len(data) // 2])
        if number in plan.garbage:
            path.write_bytes(rng.integers(0, 256, size=900, dtype=np.uint8).tobytes())
        rows.append({"image_id": image_id, "file_name": file_name, "width": width, "height": height, "boxes": boxes, "labels": labels})
    schema = pa.schema(
        [
            ("image_id", pa.string()),
            ("file_name", pa.string()),
            ("width", pa.int32()),
            ("height", pa.int32()),
            ("boxes", pa.list_(pa.list_(pa.float32()))),
            ("labels", pa.list_(pa.int64())),
        ]
    )
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), out / "index.parquet")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--plan", choices=("workspace", "hidden"), default="workspace")
    args = parser.parse_args()
    generate(WORKSPACE_PLAN if args.plan == "workspace" else HIDDEN_PLAN, args.out)


if __name__ == "__main__":
    main()
