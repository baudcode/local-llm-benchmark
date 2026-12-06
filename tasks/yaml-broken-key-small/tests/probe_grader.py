"""Probe the grader of yaml-broken-key-small with wrong answers and with other correct answers.

Each probe states the checks that must fail before the grader runs. Run from
``local-llm-benchmarks/``:

    uv run --project tasks/yaml-broken-key-small/tests --frozen python -I tasks/yaml-broken-key-small/tests/probe_grader.py
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS = Path(__file__).resolve().parent
EXPECTED: dict[str, str] = json.loads((TESTS / "expected.json").read_text())

# Name -> (changed answers, why a model gives them). The changed cases are the checks that must fail.
WRONG: dict[str, tuple[dict[str, str], str]] = {
    "first_near_miss_of_each_case": (
        {
            "case-1": "rollout_window",
            "case-2": "application_env_vars.tripwire_v0",
            "case-3": "overrides.SpeakerEmbedderOnnx.autoscaling_config.target_ongoing_requests",
            "case-4": "overrides.loudness_v2/LoudnessModel.graceful_shutdown_timeout_s",
            "case-5": "overrides.PortalPage.num_replicas",
            "case-6": "cpu_max_replicas_per_node",
        },
        "the valid edit that looks most like an error",
    ),
    "second_near_miss_of_each_case": (
        {
            "case-1": "overrides.chapterize_v0/ChapterizeService",
            "case-2": "overrides.scorecard-bridge/QueuePoller",
            "case-3": "application_env_vars.event_monitor_v0.EVENT_MONITOR_SAMPLE_FILTER",
            "case-4": "cpu_ray_actor_options.object_store_memory",
            "case-5": "autoscaling_config.upscale_delay_s",
            "case-6": "overrides.SpeechMusicModel",
        },
        "the other valid edit",
    ),
    "two_near_misses_only": (
        {"case-4": "overrides.loudness_v2/LoudnessModel.graceful_shutdown_timeout_s", "case-5": "overrides.PortalPage.num_replicas"},
        "four cases correct, two near-misses",
    ),
    "parent_of_the_key": (
        {"case-3": "application_env_vars.receipt_indexer_v0", "case-4": "overrides.resample_v0/Resampler.autoscaling_config", "case-5": "overrides.Resampler"},
        "the block that holds the fault, not the key",
    ),
    "corrected_spelling": ({"case-4": "overrides.resample_v0/Resampler.autoscaling_config.look_back_period_s"}, "the permitted key name, not the key in the file"),
    "other_notation": ({"case-1": 'overrides["scorecard-bridge/QueueWorker"]', "case-6": "overrides/DenseMatcher"}, "brackets or a slash in place of the dot"),
    "lower_case": ({"case-6": "overrides.densematcher"}, "the letter case is changed"),
    "sand_cases_swapped": ({"case-2": EXPECTED["case-6"], "case-6": EXPECTED["case-2"]}, "right keys, wrong cases"),
    "not_a_string": ({"case-5": ["overrides", "Resampler", "max_ongoing_requests"]}, "a list of keys, not a path"),
}


def grade(text: str | None) -> dict[str, bool]:
    """Run the grader on a work folder that holds `text` as answers.json (no file when None)."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        work.mkdir()
        if text is not None:
            (work / "answers.json").write_text(text)
        result = Path(tmp) / "result.json"
        subprocess.run([sys.executable, "-I", str(TESTS / "grade.py"), str(work)], env={**os.environ, "RESULT_FILE": str(result)}, capture_output=True, check=False)
        return json.loads(result.read_text())["checks"]


def main() -> int:
    """Run all probes and print one line for each."""
    ok = True
    probes: list[tuple[str, str | None, set[str], str]] = [("start_state_no_file", None, set(EXPECTED), "the agent wrote no answers.json")]
    for name, (changes, why) in WRONG.items():
        probes.append((name, json.dumps({**EXPECTED, **changes}), set(changes), why))
    decorated = {case: f"  `{path}`\n" for case, path in reversed(list(EXPECTED.items()))} | {"comment": "extra key"}
    probes.append(("correct_backticks_spaces_reordered", json.dumps(decorated, separators=(",", ":")), set(), "backticks and spaces around each path, other key order, an extra key"))
    probes.append(("correct_quoted_paths", json.dumps({case: f'"{path}"' for case, path in EXPECTED.items()}, indent=4), set(), "quotes inside the string"))
    for name, text, must_fail, why in probes:
        checks = grade(text)
        failed = {case for case, passed in checks.items() if not passed}
        good = failed == must_fail
        ok &= good
        print(f"{'OK      ' if good else 'MISMATCH'} {name}: expected to fail {sorted(must_fail) or 'nothing'}, failed {sorted(failed) or 'nothing'} ({why})")
    print("PROBE:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
