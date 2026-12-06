"""Reference values for the detection dataset, computed with numpy and Pillow only."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from PIL import Image

OUT_HEIGHT = 128
OUT_WIDTH = 160


@dataclass(frozen=True)
class Sample:
    """One valid image of a dataset, without augmentation."""

    image_id: str
    image: np.ndarray
    boxes: np.ndarray
    labels: np.ndarray


def decode(path: Path) -> np.ndarray | None:
    """Decode and resize an image; return None when Pillow cannot decode it."""
    try:
        with Image.open(path) as handle:
            handle.load()
            image = handle.convert("RGB")
    except Exception:  # noqa: BLE001
        return None
    resized = image.resize((OUT_WIDTH, OUT_HEIGHT), Image.BILINEAR)
    return np.asarray(resized, dtype=np.float32).transpose(2, 0, 1) / 255.0


def load_reference(data_dir: Path) -> list[Sample]:
    """Return the valid rows of the index, in index order."""
    samples = []
    for row in pq.read_table(data_dir / "index.parquet").to_pylist():
        image = decode(data_dir / "images" / row["file_name"])
        if image is None:
            continue
        boxes = np.asarray(row["boxes"], dtype=np.float64).reshape(-1, 4)
        scale = np.array([OUT_WIDTH / row["width"], OUT_HEIGHT / row["height"]] * 2)
        samples.append(Sample(row["image_id"], image, (boxes * scale).astype(np.float32), np.asarray(row["labels"], dtype=np.int64)))
    return samples


def flipped(sample: Sample) -> Sample:
    """Return the horizontally flipped version of a sample."""
    boxes = sample.boxes.copy()
    boxes[:, 0] = OUT_WIDTH - sample.boxes[:, 2]
    boxes[:, 2] = OUT_WIDTH - sample.boxes[:, 0]
    return Sample(sample.image_id, sample.image[:, :, ::-1].copy(), boxes, sample.labels)
