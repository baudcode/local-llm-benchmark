"""Grade the structured diagnosis and report optional signal-analysis results."""

import json
import os
import re
import sys
from pathlib import Path


def close(value, target, tolerance):
    return type(value) in (int, float) and abs(value - target) <= tolerance


def main(workdir):
    try:
        answer = json.loads((workdir / "answer.json").read_text())
    except (OSError, ValueError):
        answer = {}
    if not isinstance(answer, dict):
        answer = {}

    tones = answer.get("tone_khz")
    checks = {
        "top_noise_cut_off": answer.get("clipped_noise") == "top"
        and close(answer.get("lower_axis_limit_db"), -160, 1),
        "no_peak_marker": answer.get("peak_symbol") == "absent",
        "band_guide_unexplained": close(answer.get("band_guide_khz"), 20, 0.25)
        and answer.get("band_guide_labeled") is False,
        "tone_guides_overlap_peaks": answer.get("tone_guide") == "overlaps_peak"
        and isinstance(tones, list)
        and len(tones) == 2
        and close(tones[0], 5.501, 0.25)
        and close(tones[1], 16.502, 0.25),
        "no_legend": answer.get("legend_present") is False,
    }
    bonus = answer.get("bonus")
    if not isinstance(bonus, dict):
        bonus = {}
    expected_db = {
        "top_sqnr_db": 147.15,
        "top_sinad_db": 146.67,
        "bottom_sqnr_db": 147.09,
        "bottom_sinad_db": 147.09,
    }
    diagnosis = bonus.get("bottom_floor")
    bonus_checks = {
        "rectangular_window_leakage": isinstance(diagnosis, str)
        and re.search(r"\bleakage\b", diagnosis.lower().replace("_", " ")) is not None
        and not re.search(r"\b(?:no|not|without|unlikely)\b", diagnosis.lower()),
        "windowed_sqnr_sinad": all(
            close(bonus.get(field), expected, 1) for field, expected in expected_db.items()
        ),
    }
    print(json.dumps({"bonus": bonus_checks}))
    Path(os.environ["RESULT_FILE"]).write_text(json.dumps({"checks": checks}))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
