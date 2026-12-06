"""Grade ``query.sql`` of the duckdb-coco-query task.

Runs the query with the pinned DuckDB against the public annotations file and
against a hidden file with the same schema. Expected rows come from
``expected.py``, an independent Python implementation.
"""

import json
import os
import sys
import threading
from pathlib import Path

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))

import duckdb  # noqa: E402
from expected import expected_rows  # noqa: E402

QUERY_TIMEOUT_S = 60
DATASETS = {
    "workspace": TESTS.parent / "workspace" / "annotations.parquet",
    "hidden": TESTS / "annotations_hidden.parquet",
}


def run_query(sql: str, parquet: Path) -> tuple[list[str], list[tuple]]:
    """Run the query on one parquet file loaded as the relation ``annotations``."""
    con = duckdb.connect(":memory:")
    con.execute(f"CREATE TABLE annotations AS SELECT * FROM read_parquet('{parquet}')")
    con.execute("SET enable_external_access = false")
    con.execute("SET lock_configuration = true")
    timer = threading.Timer(QUERY_TIMEOUT_S, con.interrupt)
    timer.start()
    try:
        cursor = con.execute(sql)
        columns = [column[0] for column in cursor.description or []]
        rows = cursor.fetchall()
    finally:
        timer.cancel()
        con.close()
    return columns, rows


def normalise(rows: list[tuple]) -> list[tuple] | None:
    """Rows as (str, int) tuples, or None when the value types are wrong."""
    out = []
    for row in rows:
        if len(row) != 2 or not isinstance(row[0], str) or isinstance(row[1], bool) or not isinstance(row[1], int):
            return None
        out.append((row[0], row[1]))
    return out


def grade(workdir: Path) -> dict[str, bool]:
    """Return the named checks for one work folder."""
    checks = {"columns": False}
    for name in DATASETS:
        checks[f"{name}_rows"] = False
        checks[f"{name}_order"] = False
    query_file = workdir / "query.sql"
    if not query_file.is_file() or not query_file.read_text().strip():
        print("query.sql is missing or empty")
        return checks
    sql = query_file.read_text()
    columns_ok = True
    for name, parquet in DATASETS.items():
        try:
            columns, rows = run_query(sql, parquet)
        except Exception as exc:  # noqa: BLE001 - any failure of the agent's query is a failed check
            print(f"[{name}] query failed: {type(exc).__name__}: {str(exc)[:500]}")
            columns_ok = False
            continue
        want = expected_rows(str(parquet))
        got = normalise(rows)
        names_ok = [column.lower() for column in columns] == ["set_name", "image_id"]
        columns_ok = columns_ok and names_ok and got is not None
        print(f"[{name}] columns={columns} rows={len(rows)} expected={len(want)}")
        if got is None:
            print(f"[{name}] wrong row shape or value types; first row: {rows[:1]}")
            continue
        checks[f"{name}_rows"] = sorted(got) == want
        checks[f"{name}_order"] = got == want
        if not checks[f"{name}_rows"]:
            missing = sorted(set(want) - set(got))
            extra = sorted(set(got) - set(want))
            print(f"[{name}] missing={len(missing)} extra={len(extra)} duplicates={len(got) - len(set(got))}")
    checks["columns"] = columns_ok
    return checks


def main() -> int:
    """Grade the work folder given on the command line."""
    checks = grade(Path(sys.argv[1]))
    result_file = os.environ.get("RESULT_FILE")
    if result_file:
        Path(result_file).write_text(json.dumps({"checks": checks}))
    print(json.dumps(checks))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
