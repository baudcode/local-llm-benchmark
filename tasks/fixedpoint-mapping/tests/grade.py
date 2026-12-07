"""Grade a candidate on independent stimuli using the trusted evaluator."""

import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workspace"))
from evaluate import PUBLIC_TONES, evaluate


HIDDEN_TONES = [
    (65_536, 2440, 0.6),
    (65_536, 8180, 0.6),
    (65_536, 12450, 0.6),
    (65_536, 18190, 0.6),
    (65_536, 19000, 0.59),
    (131_072, 5500, 0.6),
]


def main(workdir):
    checks = {"valid_integer_mapping": False, "public_tones": False, "hidden_tones": False, "dc_tracking": False}
    report = {"checks": checks}
    try:
        path = workdir / "mapping.json"
        if path.is_symlink() or not path.is_file():
            raise ValueError("expected a regular mapping.json file")
        with path.open("rb") as handle:
            data = handle.read(65_537)
        if len(data) > 65_536:
            raise ValueError("mapping.json exceeds 64 KiB")
        mapping = json.loads(data)
        measurements = evaluate(mapping, PUBLIC_TONES + HIDDEN_TONES)
        cases = measurements["tones"]
        public = cases[:len(PUBLIC_TONES)]
        hidden = cases[len(PUBLIC_TONES):]
        checks.update(
            valid_integer_mapping=True,
            public_tones=all(case["passed"] for case in public),
            hidden_tones=all(case["passed"] for case in hidden),
            dc_tracking=measurements["tracking"],
        )
        arithmetic = measurements["arithmetic"]
        if all(checks.values()):
            report["score"] = arithmetic["cost"]
        print(json.dumps({
            "arithmetic": arithmetic,
            "worst_sqnr_db": min(case["sqnr_db"] for case in cases),
            "worst_sinad_db": min(case["sinad_db"] for case in cases),
            "failed_tones": [case for case in cases if not case["passed"]],
        }))
    except (OSError, ValueError, RecursionError) as error:
        print(f"Invalid mapping: {error}")
    Path(os.environ["RESULT_FILE"]).write_text(json.dumps(report))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
