"""Checks of the torch-dataset-loader task.

Usage: checks.py <workdir> <main|workers> <result.json>

The checks import ``detection_dataset`` from the work folder and compare it with
``reference.py`` on two generated datasets: the dataset of the workspace and a
second one that the agent never sees.
"""

import json
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

sys.dont_write_bytecode = True
TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))

from generate_dataset import HIDDEN_PLAN, WORKSPACE_PLAN, generate  # noqa: E402
from reference import OUT_HEIGHT, OUT_WIDTH, Sample, flipped, load_reference  # noqa: E402

IMAGE_MATCH = 0.06
IMAGE_MARGIN = 0.1
BOX_TOLERANCE = 0.01
ITEM_KEYS = {"image", "boxes", "labels", "image_id"}
BATCH_KEYS = {"images", "boxes", "labels", "mask", "image_ids"}
LABEL_PAD = -1


class Data:
    """A generated dataset and its reference samples."""

    def __init__(self, folder: Path) -> None:
        self.index = folder / "index.parquet"
        self.images = folder / "images"
        self.reference = load_reference(folder)


def require(condition: bool, message: str) -> None:
    """Raise an AssertionError with a message when a condition is false."""
    if not condition:
        raise AssertionError(message)


def build(module, data: Data, train: bool, seed: int):
    """Construct the dataset of the agent."""
    return module.DetectionDataset(str(data.index), str(data.images), train=train, seed=seed)


def image_distance(image: torch.Tensor, reference: np.ndarray) -> float:
    """Mean absolute difference between an item image and a reference image."""
    return float(np.abs(image.numpy().astype(np.float64) - reference).mean())


def is_flipped(item: dict, sample: Sample) -> bool:
    """Decide from the image whether an item is flipped; fail when it matches neither version."""
    plain = image_distance(item["image"], sample.image)
    mirror = image_distance(item["image"], flipped(sample).image)
    require(min(plain, mirror) < IMAGE_MATCH, f"{sample.image_id}: image differs from the reference ({plain:.3f} plain, {mirror:.3f} flipped)")
    require(abs(plain - mirror) > IMAGE_MARGIN, f"{sample.image_id}: image is not clearly plain or flipped")
    return mirror < plain


def check_item_format(item: object, sample: Sample) -> None:
    """Types, dtypes and shapes of one item."""
    require(isinstance(item, dict), "item is not a dict")
    require(ITEM_KEYS <= set(item), f"item keys are {sorted(item)}")
    image, boxes, labels = item["image"], item["boxes"], item["labels"]
    require(all(isinstance(value, torch.Tensor) for value in (image, boxes, labels)), "image, boxes and labels must be tensors")
    require(image.dtype == torch.float32 and tuple(image.shape) == (3, OUT_HEIGHT, OUT_WIDTH), f"image is {image.dtype} {tuple(image.shape)}")
    require(bool(torch.isfinite(image).all()) and float(image.min()) >= 0.0 and float(image.max()) <= 1.0, "image values are outside [0, 1]")
    count = len(sample.labels)
    require(boxes.dtype == torch.float32 and tuple(boxes.shape) == (count, 4), f"boxes are {boxes.dtype} {tuple(boxes.shape)}, expected ({count}, 4)")
    require(labels.dtype == torch.int64 and tuple(labels.shape) == (count,), f"labels are {labels.dtype} {tuple(labels.shape)}, expected ({count},)")
    require(isinstance(item["image_id"], str), "image_id is not a str")


def check_boxes(item: dict, sample: Sample) -> None:
    """Boxes and labels of an item are equal to a reference sample."""
    require(tuple(item["boxes"].shape) == sample.boxes.shape, f"{sample.image_id}: {tuple(item['boxes'].shape)} boxes")
    worst = float(np.abs(item["boxes"].numpy() - sample.boxes).max()) if sample.boxes.size else 0.0
    require(worst <= BOX_TOLERANCE, f"{sample.image_id}: boxes differ by {worst:.3f} px")
    require(item["labels"].numpy().tolist() == sample.labels.tolist(), f"{sample.image_id}: labels differ")


def construct(module, datasets: list[Data]) -> None:
    for data in datasets:
        for train in (False, True):
            build(module, data, train, seed=3)
        module.DetectionDataset(data.index, data.images, train=True, seed=1)
        module.DetectionDataset(str(data.index), str(data.images))


def corrupt_skipped(module, datasets: list[Data]) -> None:
    for data in datasets:
        for train in (False, True):
            dataset = build(module, data, train, seed=0)
            require(len(dataset) == len(data.reference), f"len is {len(dataset)}, expected {len(data.reference)}")
            ids = [dataset[i]["image_id"] for i in range(len(dataset))]
            require(ids == [sample.image_id for sample in data.reference], "image ids or their order differ from the valid rows of the index")


def item_format(module, datasets: list[Data]) -> None:
    brightest = 0.0
    for data in datasets:
        for train in (False, True):
            dataset = build(module, data, train, seed=2)
            for i, sample in enumerate(data.reference):
                item = dataset[i]
                check_item_format(item, sample)
                brightest = max(brightest, float(item["image"].max()))
    require(brightest > 0.5, f"the largest image value is {brightest:.4f}; images are not scaled to [0, 1]")


def eval_images_and_boxes(module, datasets: list[Data]) -> None:
    for data in datasets:
        dataset = build(module, data, train=False, seed=4)
        for i, sample in enumerate(data.reference):
            item = dataset[i]
            distance = image_distance(item["image"], sample.image)
            require(distance < IMAGE_MATCH, f"{sample.image_id}: image differs from the reference by {distance:.3f}")
            check_boxes(item, sample)


def zero_box_item(module, datasets: list[Data]) -> None:
    seen = 0
    for data in datasets:
        for train in (False, True):
            dataset = build(module, data, train, seed=9)
            for i, sample in enumerate(data.reference):
                if len(sample.labels):
                    continue
                item = dataset[i]
                seen += 1
                require(item["boxes"].dtype == torch.float32 and tuple(item["boxes"].shape) == (0, 4), f"boxes of an image without boxes are {item['boxes'].dtype} {tuple(item['boxes'].shape)}")
                require(item["labels"].dtype == torch.int64 and tuple(item["labels"].shape) == (0,), f"labels of an image without boxes are {item['labels'].dtype} {tuple(item['labels'].shape)}")
    require(seen > 0, "no image without boxes was found")


def boxes_inside_image(module, datasets: list[Data]) -> None:
    total = 0
    for data in datasets:
        dataset = build(module, data, train=True, seed=0)
        for i, sample in enumerate(data.reference):
            boxes = dataset[i]["boxes"]
            require(tuple(boxes.shape) == sample.boxes.shape, f"{sample.image_id}: {tuple(boxes.shape)} boxes")
            if boxes.numel() == 0:
                continue
            total += boxes.shape[0]
            inside = (boxes[:, 0] >= -1e-3) & (boxes[:, 1] >= -1e-3) & (boxes[:, 2] <= OUT_WIDTH + 1e-3) & (boxes[:, 3] <= OUT_HEIGHT + 1e-3)
            ordered = (boxes[:, 2] > boxes[:, 0]) & (boxes[:, 3] > boxes[:, 1])
            require(bool(inside.all()), f"{sample.image_id}: a box is outside the resized image")
            require(bool(ordered.all()), f"{sample.image_id}: a box has x2 <= x1 or y2 <= y1")
    require(total > 0, "no boxes were returned")


def flip_pattern(module, data: Data, seed: int, verify_boxes: bool) -> list[bool]:
    """Return the flip decision of every item of a train dataset."""
    dataset = build(module, data, train=True, seed=seed)
    pattern = []
    for i, sample in enumerate(data.reference):
        item = dataset[i]
        mirrored = is_flipped(item, sample)
        if verify_boxes:
            check_boxes(item, flipped(sample) if mirrored else sample)
        pattern.append(mirrored)
    return pattern


def flip_matches_boxes(module, datasets: list[Data]) -> None:
    hidden = datasets[-1]
    pattern = flip_pattern(module, hidden, seed=0, verify_boxes=True)
    share = sum(pattern) / len(pattern)
    require(0.25 <= share <= 0.75, f"{share:.2f} of the items are flipped in train mode, expected about 0.5")
    flip_pattern(module, datasets[0], seed=1, verify_boxes=True)
    plain = build(module, hidden, train=False, seed=0)
    for i, sample in enumerate(hidden.reference):
        require(not is_flipped(plain[i], sample), f"{sample.image_id}: flipped although train=False")


def items_equal(first: dict, second: dict) -> bool:
    """Exact equality of two items."""
    same = all(torch.equal(first[key], second[key]) for key in ("image", "boxes", "labels"))
    return same and first["image_id"] == second["image_id"]


def flip_reproducible(module, datasets: list[Data]) -> None:
    hidden = datasets[-1]
    count = len(hidden.reference)
    one, two = build(module, hidden, train=True, seed=5), build(module, hidden, train=True, seed=5)
    forward = [one[i] for i in range(count)]
    require(all(items_equal(forward[i], two[i]) for i in range(count)), "two datasets with the same seed give different items")
    require(all(items_equal(forward[i], one[i]) for i in reversed(range(count))), "the same item differs on the second access")
    patterns = [flip_pattern(module, hidden, seed, verify_boxes=False) for seed in (5, 6, 7)]
    require(patterns[0] != patterns[1] or patterns[0] != patterns[2], "three seeds give the same flip decisions")
    first, second = build(module, hidden, train=False, seed=1), build(module, hidden, train=False, seed=2)
    require(all(items_equal(first[i], second[i]) for i in range(count)), "the seed changes the items although train=False")


def check_batch(batch: object, items: list[dict]) -> None:
    """A collated batch against the items that it was made from."""
    require(isinstance(batch, dict) and BATCH_KEYS <= set(batch), "the batch is not a dict with the required keys")
    size, most = len(items), max((item["boxes"].shape[0] for item in items), default=0)
    images, boxes, labels, mask = batch["images"], batch["boxes"], batch["labels"], batch["mask"]
    require(images.dtype == torch.float32 and tuple(images.shape) == (size, 3, OUT_HEIGHT, OUT_WIDTH), f"images are {images.dtype} {tuple(images.shape)}")
    require(boxes.dtype == torch.float32 and tuple(boxes.shape) == (size, most, 4), f"boxes are {boxes.dtype} {tuple(boxes.shape)}, expected ({size}, {most}, 4)")
    require(labels.dtype == torch.int64 and tuple(labels.shape) == (size, most), f"labels are {labels.dtype} {tuple(labels.shape)}")
    require(mask.dtype == torch.bool and tuple(mask.shape) == (size, most), f"mask is {mask.dtype} {tuple(mask.shape)}")
    require(isinstance(batch["image_ids"], list) and batch["image_ids"] == [item["image_id"] for item in items], "image_ids differ")
    for row, item in enumerate(items):
        count = item["boxes"].shape[0]
        require(torch.equal(images[row], item["image"]), "an image changed in the batch")
        require(torch.equal(boxes[row, :count], item["boxes"]) and torch.equal(labels[row, :count], item["labels"]), "boxes or labels changed in the batch")
        require(bool(mask[row, :count].all()) and not bool(mask[row, count:].any()), "mask is wrong")
        require(bool((boxes[row, count:] == 0).all()), "padded boxes are not 0")
        require(bool((labels[row, count:] == LABEL_PAD).all()), f"padded labels are not {LABEL_PAD}")


def collate(module, datasets: list[Data]) -> None:
    hidden = datasets[-1]
    dataset = build(module, hidden, train=False, seed=0)
    counts = [len(sample.labels) for sample in hidden.reference]
    empty = [i for i, count in enumerate(counts) if count == 0]
    largest = max(range(len(counts)), key=counts.__getitem__)
    smallest = min((i for i, count in enumerate(counts) if count > 0), key=counts.__getitem__)
    for picks in ([empty[0], largest, smallest], [largest], empty[:2], [smallest, empty[-1], largest, largest]):
        items = [dataset[i] for i in picks]
        check_batch(module.collate_detection(items), items)


def batches_equal(first: dict, second: dict) -> bool:
    """Exact equality of two collated batches."""
    same = all(torch.equal(first[key], second[key]) for key in ("images", "boxes", "labels", "mask"))
    return same and first["image_ids"] == second["image_ids"]


def workers_match(module, datasets: list[Data]) -> None:
    hidden = datasets[-1]
    dataset = build(module, hidden, train=True, seed=11)

    def loader(workers: int) -> DataLoader:
        return DataLoader(dataset, batch_size=4, shuffle=False, num_workers=workers, collate_fn=module.collate_detection, timeout=60 if workers else 0, persistent_workers=workers > 0)

    single = list(loader(0))
    parallel = loader(2)
    first_epoch, second_epoch = list(parallel), list(parallel)
    require(len(single) == len(first_epoch) == len(second_epoch), "the number of batches differs")
    require(sum(batch["images"].shape[0] for batch in single) == len(hidden.reference), "the loader does not return all items")
    require(all(batches_equal(a, b) for a, b in zip(single, first_epoch)), "num_workers=0 and num_workers=2 give different batches")
    require(all(batches_equal(a, b) for a, b in zip(first_epoch, second_epoch)), "two epochs with num_workers=2 give different batches")


GROUPS: dict[str, dict[str, Callable]] = {
    "main": {
        "construct": construct,
        "corrupt_skipped": corrupt_skipped,
        "item_format": item_format,
        "eval_images_and_boxes": eval_images_and_boxes,
        "zero_box_item": zero_box_item,
        "boxes_inside_image": boxes_inside_image,
        "flip_matches_boxes": flip_matches_boxes,
        "flip_reproducible": flip_reproducible,
        "collate": collate,
    },
    "workers": {"workers_match": workers_match},
}


def run_group(group: str, workdir: Path) -> dict[str, bool]:
    """Run the checks of one group; an exception is a failed check."""
    checks = dict.fromkeys(GROUPS[group], False)
    sys.path.insert(0, str(workdir))
    try:
        import detection_dataset as module
    except Exception as error:  # noqa: BLE001
        print(f"cannot import detection_dataset: {type(error).__name__}: {error}")
        return checks
    with tempfile.TemporaryDirectory(prefix="bench-data-") as tmp:
        datasets = []
        for name, plan in (("visible", WORKSPACE_PLAN), ("hidden", HIDDEN_PLAN)):
            generate(plan, Path(tmp) / name)
            datasets.append(Data(Path(tmp) / name))
        for name, check in GROUPS[group].items():
            try:
                check(module, datasets)
                checks[name] = True
            except Exception as error:  # noqa: BLE001
                print(f"{name}: {type(error).__name__}: {str(error)[:400]}")
    return checks


if __name__ == "__main__":
    torch.set_num_threads(1)
    result = run_group(sys.argv[2], Path(sys.argv[1]).resolve())
    Path(sys.argv[3]).write_text(json.dumps(result))
