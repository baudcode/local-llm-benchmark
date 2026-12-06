"""Detection dataset over a parquet index and image files, with a padding collate function."""

import random
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import torch
from PIL import Image
from torch.utils.data import Dataset

OUT_HEIGHT = 128
OUT_WIDTH = 160
FLIP_PROBABILITY = 0.5
LABEL_PAD = -1


@dataclass(frozen=True)
class Record:
    """One valid row of the index."""

    image_id: str
    path: str
    width: int
    height: int
    boxes: tuple[tuple[float, float, float, float], ...]
    labels: tuple[int, ...]


def can_decode(path: Path) -> bool:
    """Return True when Pillow decodes the whole image."""
    try:
        with Image.open(path) as image:
            image.load()
    except Exception:  # noqa: BLE001
        return False
    return True


class DetectionDataset(Dataset):
    """Images resized to 128 x 160 with boxes in pixels of the resized image."""

    def __init__(self, index_path: str | Path, image_root: str | Path, train: bool = False, seed: int = 0) -> None:
        self.train = train
        self.seed = seed
        root = Path(image_root)
        self.records: list[Record] = []
        for row in pq.read_table(index_path).to_pylist():
            path = root / row["file_name"]
            if not can_decode(path):
                continue
            boxes = tuple(tuple(float(value) for value in box) for box in row["boxes"])
            self.records.append(Record(row["image_id"], str(path), row["width"], row["height"], boxes, tuple(row["labels"])))

    def __len__(self) -> int:
        return len(self.records)

    def is_flipped(self, index: int) -> bool:
        """Flip decision of an item; it depends on the seed and the index only."""
        if not self.train:
            return False
        return random.Random(self.seed * 1_000_003 + index).random() < FLIP_PROBABILITY

    def __getitem__(self, index: int) -> dict[str, torch.Tensor | str]:
        record = self.records[index]
        with Image.open(record.path) as handle:
            resized = handle.convert("RGB").resize((OUT_WIDTH, OUT_HEIGHT), Image.BILINEAR)
        image = torch.from_numpy(np.asarray(resized, dtype=np.float32) / 255.0).permute(2, 0, 1).contiguous()
        boxes = torch.tensor(record.boxes, dtype=torch.float32).reshape(-1, 4)
        scale = torch.tensor([OUT_WIDTH / record.width, OUT_HEIGHT / record.height] * 2, dtype=torch.float32)
        boxes = boxes * scale
        if self.is_flipped(index):
            image = image.flip(-1)
            boxes = torch.stack([OUT_WIDTH - boxes[:, 2], boxes[:, 1], OUT_WIDTH - boxes[:, 0], boxes[:, 3]], dim=1)
        labels = torch.tensor(record.labels, dtype=torch.int64)
        return {"image": image, "boxes": boxes, "labels": labels, "image_id": record.image_id}


def collate_detection(batch: list[dict]) -> dict:
    """Stack the images and pad boxes and labels to the largest box count of the batch."""
    most = max((item["boxes"].shape[0] for item in batch), default=0)
    boxes = torch.zeros(len(batch), most, 4, dtype=torch.float32)
    labels = torch.full((len(batch), most), LABEL_PAD, dtype=torch.int64)
    mask = torch.zeros(len(batch), most, dtype=torch.bool)
    for row, item in enumerate(batch):
        count = item["boxes"].shape[0]
        boxes[row, :count] = item["boxes"]
        labels[row, :count] = item["labels"]
        mask[row, :count] = True
    return {
        "images": torch.stack([item["image"] for item in batch]),
        "boxes": boxes,
        "labels": labels,
        "mask": mask,
        "image_ids": [item["image_id"] for item in batch],
    }
