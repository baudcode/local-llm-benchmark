# Data provenance

## Source

- Dataset: Hugging Face `detection-datasets/coco`, split `val` (COCO 2017 validation, 4,952 images with at least one object).
- File list: `https://huggingface.co/api/datasets/detection-datasets/coco/parquet` gives two files for `default/val`.
- Downloaded on 2026-12-04 from `https://huggingface.co/datasets/detection-datasets/coco/resolve/refs%2Fconvert%2Fparquet/default/val/0000.parquet` and `.../0001.parquet`.
- Dataset revision: `main` = `cf0b22332314a937e9dc8a1957b21725430bb41d`, `refs/convert/parquet` = `26ddc382fe75dfc2a0655b5977e296ea10efebce`.

| Source file | Bytes | Rows | SHA-256 |
|---|---|---|---|
| `0000.parquet` | 403,698,375 | 2,476 | `dc7a465827eab75e825eb38c9993e6b04fcf918fc2f034504d5760aedfa71d7c` |
| `0001.parquet` | 403,728,505 | 2,476 | `fa7fcf60b688c5555b92778ca9654da9400c72d1612b09f3a094a18266e8d859` |

The source files were deleted after the build. The annotations of COCO have the licence CC BY 4.0. No image is in this task.

## Build

`build_annotations.py` (run with the pinned `pyarrow==18.1.0` of this folder) made both files:

```sh
uv run --project . python -I build_annotations.py coco_class_names.json \
    ../workspace/annotations.parquet annotations_hidden.parquet 0000.parquet 0001.parquet
```

Changes to the source:

1. The `image` column (bytes and path) is dropped. `image_id`, `width`, `height` and `objects` are kept.
2. `objects.category` is decoded from the class-label integer (0 to 79) to the class name. The names
   are the `ClassLabel` names of the dataset, read from
   `https://datasets-server.huggingface.co/info?dataset=detection-datasets/coco`
   (`dataset_info.default.features.objects.category[0].names`) and stored in `coco_class_names.json`.
   The parquet files of the source have no feature metadata, thus this lookup is necessary.
3. `objects.bbox` changes from a list of fixed-size lists to a list of lists of `DOUBLE`. The numbers are not changed.
4. Rows are sorted by `image_id`. Compression is `zstd`.

| Result | Rows | Objects | Bytes | SHA-256 |
|---|---|---|---|---|
| `workspace/annotations.parquet` | 4,952 | 36,781 | 1,151,818 | `565c748df6a71bc3c11e51cb0d3f13b6c3bb6329e8082e261235d5a8119e97d4` |
| `tests/annotations_hidden.parquet` | 3,000 | 22,303 | 737,386 | `1b7e13581085eb5972328b94f511784f31c8a18aabb36c9a08826024471587e9` |

A second build from the same source files gave the same two SHA-256 values.

## Hidden file

`annotations_hidden.parquet` is a sample of 3,000 rows of the workspace file (`random.Random(20261204).sample`).
Each row gets a new `image_id` from the range 1,000,000 to 9,999,998 (same generator), and the rows
are in sample order, not in id order. The schema is the same. No hidden id occurs in the workspace file.

## Format of `bbox`

`bbox` is `[x_min, y_min, x_max, y_max]` in pixels. Evidence from all 36,781 boxes:

- No box has `x_max > width` or `y_max > height` of its image.
- If the values were `[x, y, w, h]`, then `x + w` would be larger than the image width for 18,661 boxes
  and `y + h` larger than the image height for 20,474 boxes.
- Example: image 285 (586 x 640) has the box `[1.43, 68.81, 586.0, 632.75]`.
- Every box has positive width and height.

## Expected results

`expected.py` computes the expected rows in plain Python from the parquet rows. It does not use SQL.

| Set | Workspace images | Hidden images |
|---|---|---|
| `living_room` | 26 | 18 |
| `road` | 114 | 72 |
| `table_setting` | 11 | 9 |
| `waterfront` | 16 | 10 |
| `workstation` | 29 | 19 |
| Total rows | 196 | 128 |

Three boxes have a width within 1e-6 of 20, and 109 boxes are square within 1e-6. For the five sets,
the result is the same when the widths and heights are computed with exact decimal arithmetic on the
2-decimal values, on both files. Thus the result does not depend on floating-point noise.

## Wrong queries that the grader rejects (checked on 2026-12-04)

| Variant | Workspace rows | Hidden rows | Result |
|---|---|---|---|
| Correct | 196 | 128 | pass |
| No width filter | 226 | 149 | fail |
| No shape filter | 332 | 217 | fail |
| ANY class in place of EVERY class | 2,576 | 1,565 | fail |
| `width >= height` in place of `width > height` | 197 | 129 | fail |
| `bbox` read as `[x, y, w, h]` | 218 | 146 | fail |
| No `ORDER BY` | 196 | 128 | fail (order) |
| Each row two times | 392 | 256 | fail |
| Other column names | 196 | 128 | fail (columns) |
| Workspace result as constants | 196 | 196 | fail (hidden file) |
| Query reads `annotations.parquet` by path | error | error | fail |
| Two other correct queries (list functions; `NOT EXISTS`) | 196 | 128 | pass |
