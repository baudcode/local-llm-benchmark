"""Independent reference for the duckdb-coco-query task.

Computes the expected rows with plain Python over the parquet rows. It shares
no code and no SQL with the oracle query in ``solution/``.
"""

import pyarrow.parquet as pq

CLASS_SETS: dict[str, tuple[str, ...]] = {
    "living_room": ("couch", "tv"),
    "road": ("car", "truck"),
    "table_setting": ("dining table", "cup", "fork", "knife"),
    "waterfront": ("boat", "person"),
    "workstation": ("laptop", "keyboard", "mouse"),
}
MIN_WIDTH = 20.0


def qualifying_classes(objects: dict) -> set[str]:
    """Classes that have at least one qualifying object in one image."""
    classes = set()
    for category, (x_min, y_min, x_max, y_max) in zip(objects["category"], objects["bbox"], strict=True):
        width = x_max - x_min
        height = y_max - y_min
        if width >= MIN_WIDTH and width > height:
            classes.add(category)
    return classes


def expected_rows(parquet_path: str) -> list[tuple[str, int]]:
    """Expected result: one (set_name, image_id) row per match, sorted by both."""
    table = pq.read_table(parquet_path, columns=["image_id", "objects"])
    rows = set()
    for record in table.to_pylist():
        present = qualifying_classes(record["objects"])
        for set_name, classes in CLASS_SETS.items():
            if present.issuperset(classes):
                rows.add((set_name, record["image_id"]))
    return sorted(rows)
