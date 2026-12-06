"""Build the annotations-only parquet files from the downloaded COCO val parquet files.

usage: build_coco.py <names.json> <out workspace parquet> <out hidden parquet> <val-0.parquet> <val-1.parquet>
"""
import json
import random
import sys

import pyarrow as pa
import pyarrow.parquet as pq

HIDDEN_SEED = 20261204
HIDDEN_ROWS = 3000

names = json.load(open(sys.argv[1]))
assert len(names) == 80
rows = []
for p in sys.argv[4:]:
    rows += pq.read_table(p, columns=["image_id", "width", "height", "objects"]).to_pylist()
rows.sort(key=lambda r: r["image_id"])
for r in rows:
    o = r["objects"]
    o["category"] = [names[c] for c in o["category"]]
    o["bbox"] = [list(map(float, b)) for b in o["bbox"]]

schema = pa.schema([
    ("image_id", pa.int64()),
    ("width", pa.int64()),
    ("height", pa.int64()),
    ("objects", pa.struct([
        ("bbox_id", pa.list_(pa.int64())),
        ("category", pa.list_(pa.string())),
        ("bbox", pa.list_(pa.list_(pa.float64()))),
        ("area", pa.list_(pa.float64())),
    ])),
])


def write(path, data):
    pq.write_table(pa.Table.from_pylist(data, schema=schema), path, compression="zstd")


write(sys.argv[2], rows)

rng = random.Random(HIDDEN_SEED)
sample = rng.sample(rows, HIDDEN_ROWS)
new_ids = rng.sample(range(1_000_000, 9_999_999), HIDDEN_ROWS)
hidden = [{**r, "image_id": new_id} for r, new_id in zip(sample, new_ids)]
write(sys.argv[3], hidden)
print("workspace rows", len(rows), "hidden rows", len(hidden))
