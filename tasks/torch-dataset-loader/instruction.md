# Write a PyTorch dataset for a detection dataset

A detection dataset is stored as a parquet index and image files. Write a PyTorch `Dataset` and a collate function for it.

## The data

`data/` in the work folder holds an example dataset:

- `data/index.parquet`: the index, with one row for each image.
- `data/images/`: the image root. The image files are in subfolders.

The index has these columns:

| Column | Type | Meaning |
|---|---|---|
| `image_id` | string | Unique identifier of the image. |
| `file_name` | string | Path of the image file, relative to the image root. |
| `width` | int32 | Width of the image in pixels. |
| `height` | int32 | Height of the image in pixels. |
| `boxes` | list of lists of float32 | One `[x1, y1, x2, y2]` entry for each box, in pixels of the original image. `(x1, y1)` is the top left corner and `(x2, y2)` is the bottom right corner. All boxes are inside the image. |
| `labels` | list of int64 | The class label of each box, in the same order as `boxes`. |

The images have different sizes. The files are PNG or JPEG. Some images are greyscale or have an alpha channel. An image can have zero boxes; then `boxes` and `labels` are empty lists. Some image files are corrupt: Pillow cannot decode them completely. The index does not mark these files.

The grader uses other datasets with the same layout. They have other images, other sizes and another number of rows, and they can have more than one corrupt file and more than one image without boxes.

## What you must write

Write the file `detection_dataset.py` in the top level of the work folder. It must define the class `DetectionDataset` and the function `collate_detection`.

### `DetectionDataset(index_path, image_root, train=False, seed=0)`

`DetectionDataset` is a map-style `torch.utils.data.Dataset`.

- `index_path`: path of the parquet index, as `str` or `pathlib.Path`.
- `image_root`: path of the image root, as `str` or `pathlib.Path`.
- `train`: if `True`, the dataset applies the augmentation that is described below.
- `seed`: integer seed of the augmentation.

**Corrupt images.** The constructor must find the rows whose image file Pillow cannot decode completely, and it must skip them. `len(dataset)` is the number of the rows that remain. The items are in the order of the index.

**Items.** `dataset[i]` returns a `dict` with these keys:

| Key | Value |
|---|---|
| `"image"` | `torch.float32` tensor with shape (3, 128, 160): channels, height 128, width 160. The image is converted to RGB and resized to exactly this size with bilinear interpolation. The aspect ratio is not kept. The values are in the range 0 to 1 (pixel value divided by 255). |
| `"boxes"` | `torch.float32` tensor with shape (K, 4). Each row is `[x1, y1, x2, y2]` in pixels of the resized image: x is multiplied by 160 / width, and y is multiplied by 128 / height. The order of the boxes is the order in the index. For an image without boxes, the shape is (0, 4). |
| `"labels"` | `torch.int64` tensor with shape (K,). For an image without boxes, the shape is (0,). |
| `"image_id"` | The `image_id` of the row, as `str`. |

**Augmentation.** If `train` is `False`, there is no augmentation, and `seed` has no effect. If `train` is `True`, the dataset flips each item horizontally with a probability of 0.5:

- A flip mirrors the image left to right, and it changes each box to `[160 - x2, y1, 160 - x1, y2]`.
- The decision for item `i` must depend only on `seed` and `i`. The same `seed` and the same `i` always give the same item: in each epoch, in each order of access, in each process and in each new dataset object.
- Different seeds must give different sets of flipped items.

**Workers.** The dataset must work in a `torch.utils.data.DataLoader` with `num_workers=0` and with `num_workers=2`, and both must give the same batches. The worker processes can start with the `spawn` method, thus the dataset object must be picklable.

### `collate_detection(batch)`

`batch` is a list of B items of the dataset. The function returns a `dict` with these keys. M is the largest number of boxes of an item in the batch. If no item has a box, M is 0.

| Key | Value |
|---|---|
| `"images"` | `torch.float32` tensor with shape (B, 3, 128, 160). |
| `"boxes"` | `torch.float32` tensor with shape (B, M, 4). The boxes of item `b` are in the first rows of `boxes[b]`. The other rows are 0. |
| `"labels"` | `torch.int64` tensor with shape (B, M). The positions without a box are -1. |
| `"mask"` | `torch.bool` tensor with shape (B, M). It is `True` at the positions that hold a box, and `False` at the other positions. |
| `"image_ids"` | `list` of the B `image_id` strings. |

## How your work is graded

The grader imports `detection_dataset` from the work folder. It calls `DetectionDataset` with the two paths as positional arguments and with `train` and `seed` as keyword arguments. It uses the example dataset and a second dataset that you do not have. The task passes when all checks pass.

| Check | Condition |
|---|---|
| `construct` | The module can be imported, and the dataset can be constructed with `str` paths and with `pathlib.Path` paths. |
| `corrupt_skipped` | `len(dataset)` and the order of the `image_id` values agree with the rows whose image is not corrupt. |
| `item_format` | Each item has the keys, types, shapes and value range of the table above. |
| `eval_images_and_boxes` | With `train=False`: each image is equal to the reference resize, the boxes are equal to the reference within 0.01 pixel, and the labels are equal. |
| `zero_box_item` | An image without boxes gives `boxes` with shape (0, 4) and `labels` with shape (0,), with the correct types. |
| `boxes_inside_image` | With `train=True`: each box is inside the resized image, and `x2 > x1` and `y2 > y1`. |
| `flip_matches_boxes` | With `train=True`: each item is either the plain version or the flipped version, and its boxes agree with its image within 0.01 pixel. Between 25% and 75% of the items are flipped. With `train=False`, no item is flipped. |
| `flip_reproducible` | Two datasets with the same seed give equal items. A second access gives an equal item. Different seeds give different flip decisions. |
| `collate` | `collate_detection` returns the shapes, types, padding values and mask of the table above, also for a batch in which no item has a box. |
| `workers_match` | A `DataLoader` with `batch_size=4`, `shuffle=False` and `collate_fn=collate_detection` gives the same batches with `num_workers=0` and with `num_workers=2`, and in two epochs. |

An image is equal to a reference image when the mean absolute difference of all values is below 0.06. This limit permits small differences between resize implementations.

## Environment of the grader

The grader runs your code on the CPU in this environment. Other packages are not available.

| Package | Version |
|---|---|
| Python | 3.12 |
| torch | 2.7.0 |
| torchvision | 0.22.0 |
| numpy | 1.26.4 |
| pyarrow | 15.0.0 |
| pandas | 2.2.3 |
| pillow | 11.2.1 |
| onnx | 1.17.0 |
| onnxruntime | 1.19.2 |
| onnxscript | 0.2.5 |
| protobuf | 5.29.4 |
