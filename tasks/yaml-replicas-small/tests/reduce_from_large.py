"""Make the work folder of this task from the large task `yaml-replicas`.

The large task must be in the folder next to this task. Run from any folder:

    python3 tasks/yaml-replicas-small/tests/reduce_from_large.py

The script keeps whole services and removes whole services (`reduce_lib.py`).
Each kept line is copied from the large file. The only changed lines are the
comments below: each one named a removed service in the large file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reduce_lib import kept_apps, reduce_catalog, reduce_env, reduce_matrix  # noqa: E402

TASK = Path(__file__).resolve().parent.parent
LARGE = TASK.parent / "yaml-replicas" / "workspace"
OUT = TASK / "workspace"

# Applications of the kept matrix entries.
KEEP = ["scorecard_v0", "mixdown_v0", "loudness_v1", "loudness_v2", "portal_v0", "loudness_legacy_v0", "transcribe_v0",
        "transcribe_v1", "chapterize_v0", "mastering_desk_v0", "ingest_v0", "waveform_v0", "resample_v0", "subtitle_v0",
        "mixdown-bridge", "scorecard-bridge", "echo_consumer_v0"]
HEAD_EDITS = {
    "# Staging excludes the deliberately broken tripwire and the retired subtitle API.": "# Staging excludes the retired subtitle API.",
    "# 13 services satisfy neither yet and are recorded below with the reason.": "# One service satisfies neither yet and is recorded below with the reason.",
}
PORTAL = [
    "  # Portal: static landing page linking dashboards and API docs;",
    "  # runs no models, fixed 1 replica.",
]
CPU_LIMIT = [
    "",
    "# Keep CPU assembly and resampling work off GPU workers. These groups",
    "# already use the dedicated on-demand group, which scales independently.",
    "# Compact scheduling misaccounts per-deployment implicit node limits.",
    "# CPU and memory budgets provide admission; allow CPU replicas to share nodes.",
]
# Top-level variables that belong to removed services.
DROP_VARS = {
    "stag": {"CORPUS_RESOLVER", "CORPUS_ROOT", "PLAYGROUND_LIBRARY_ENVS", "PLAYGROUND_LIBRARY_ENV_DEFAULT", "PLAYGROUND_MEDIA_HOSTS",
             "SHOW_NOTES_MODEL", "DENOISE_PRELOAD_MODELS"},
    "sand": {"CORPUS_RESOLVER", "CORPUS_ROOT", "MIXDOWN_ALT_WORKER_URL", "SHOW_NOTES_MODEL", "PLAYGROUND_LIBRARY_ENVS",
             "PLAYGROUND_LIBRARY_ENV_DEFAULT", "PLAYGROUND_MEDIA_HOSTS"},
}
MATRIX_COMMENTS = {"portal_v0": PORTAL}
TOP_COMMENTS = {"stag": {"env_vars": [""], "cpu_max_replicas_per_node": CPU_LIMIT}, "sand": {}}
ENTRY_COMMENTS = {
    "stag": {
        "LoudnessModel": [
            "  # Mixdown warm floor: the GPU model the worker depends on keeps one replica",
            "  # -- LoudnessModel (through ingest/v0). Its CPU halves (Ingest, Resampler)",
            "  # already start from one. A dependency that moves to another deployment",
            "  # moves its floor with it.",
        ],
    },
    "sand": {},
}


def rules_without_failure_sections(text: str) -> str:
    """RULES.md without section 8 (when generation fails) and section 9 (key paths)."""
    start, end = text.index("## 8. When generation fails"), text.index("## 10. Worked example")
    return text[:start] + text[end:].replace("## 10. Worked example", "## 8. Worked example", 1)


def main() -> None:
    """Write the work folder."""
    matrix_text = (LARGE / "config" / "services.yaml").read_text()
    catalog_text = (LARGE / "catalog.yaml").read_text()
    matrix, modules = reduce_matrix(matrix_text, KEEP, HEAD_EDITS, MATRIX_COMMENTS)
    catalog, _ = reduce_catalog(catalog_text, modules)
    apps = kept_apps(matrix_text, catalog_text, KEEP)
    (OUT / "config" / "envs").mkdir(parents=True, exist_ok=True)
    (OUT / "config" / "services.yaml").write_text(matrix)
    (OUT / "catalog.yaml").write_text(catalog)
    (OUT / "RULES.md").write_text(rules_without_failure_sections((LARGE / "RULES.md").read_text()))
    (OUT / "questions.json").write_text((LARGE / "questions.json").read_text())
    for env in ("stag", "sand"):
        text, dropped = reduce_env((LARGE / "config" / "envs" / f"{env}.yaml").read_text(), apps, DROP_VARS[env], TOP_COMMENTS[env], ENTRY_COMMENTS[env])
        (OUT / "config" / "envs" / f"{env}.yaml").write_text(text)
        print(env, {key: len(names) for key, names in dropped.items()}, "entries removed")


if __name__ == "__main__":
    main()
