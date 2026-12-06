"""Make the work folder of this task from the large task `yaml-broken-key`.

The large task must be in the folder next to this task. Run from any folder:

    python3 tasks/yaml-broken-key-small/tests/reduce_from_large.py

The script keeps whole services and removes whole services (`reduce_lib.py`).
Each kept line is copied from the large file. The only changed lines are the
comments below: each one named a removed service in the large file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reduce_lib import kept_apps, reduce_catalog, reduce_env, reduce_matrix  # noqa: E402

TASK = Path(__file__).resolve().parent.parent
LARGE = TASK.parent / "yaml-broken-key" / "workspace"
OUT = TASK / "workspace"

# Applications of the kept matrix entries.
KEEP = ["scorecard_v0", "mixdown_v0", "loudness_v2", "tripwire_v0", "speech_music_v0", "portal_v0", "fingerprint_v0",
        "transcribe_v0", "transcribe_v1", "diarize_v0", "silence_detect_v0", "chapterize_v0", "resample_v0", "resample_v1",
        "resample_v2", "scorecard-bridge", "echo_consumer_v0", "receipt_indexer_v0", "event_monitor_v0"]
HEAD_EDITS = {
    "# Staging excludes the deliberately broken tripwire and the retired subtitle API.": "# Staging excludes the deliberately broken tripwire.",
    "# 13 services satisfy neither yet and are recorded below with the reason.": "# Two services satisfy neither yet and are recorded below with the reason.",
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
MATRIX_COMMENTS = {
    "portal_v0": PORTAL,
    "loudness_v2": [
        "  # Was a separate legacy loudness service -- the same model serves speech and",
        "  # music, so the separate service was dropped.",
    ],
    "fingerprint_v0": [
        "  # Alignment by dense fingerprint matching plus a robust estimator. Both",
        "  # model packages ship via this service's own extra requirements and are",
        "  # imported inside the replica, so it stays importable by the generator.",
        "  #",
        "  # sand-perf and stag only, and not a placeholder: config/envs/sand.yaml sets",
        '  # accelerator "cpu" env-wide, and one pair is 16 forward passes -- on CPU',
        "  # that is minutes per pair, so a `sand` entry would only ever time out.",
    ],
    "diarize_v0": ["  # Speaker turn detector plus the shared turn contract. Standalone."],
}
TOP_COMMENTS = {"stag": {"env_vars": [""], "cpu_max_replicas_per_node": CPU_LIMIT}, "sand": {}}
ENTRY_COMMENTS = {
    "stag": {
        "SpeakerEmbedderOnnx": [
            "  # Mixdown warm floor: the GPU models the worker depends on keep one replica",
            "  # each -- SpeakerEmbedderOnnx and LoudnessModel. Their CPU halves (Resampler,",
            "  # SpeakerTurns) already start from one. FingerprintAligner and DenseMatcher",
            "  # stay at zero: that dependency is optional and the matcher reserves a whole",
            "  # GPU. A dependency that moves to another deployment moves its floor with it.",
        ],
    },
    "sand": {},
}


def main() -> None:
    """Write the work folder."""
    matrix_text = (LARGE / "config" / "services.yaml").read_text()
    catalog_text = (LARGE / "catalog.yaml").read_text()
    matrix, modules = reduce_matrix(matrix_text, KEEP, HEAD_EDITS, MATRIX_COMMENTS)
    catalog, _ = reduce_catalog(catalog_text, modules)
    apps = kept_apps(matrix_text, catalog_text, KEEP)
    (OUT / "config").mkdir(parents=True, exist_ok=True)
    (OUT / "config" / "services.yaml").write_text(matrix)
    (OUT / "catalog.yaml").write_text(catalog)
    (OUT / "RULES.md").write_text((LARGE / "RULES.md").read_text())
    for case_dir in sorted((LARGE / "cases").iterdir()):
        (env_file,) = sorted(case_dir.glob("*.yaml"))
        env = env_file.stem
        text, dropped = reduce_env(env_file.read_text(), apps, DROP_VARS[env], TOP_COMMENTS[env], ENTRY_COMMENTS[env])
        (OUT / "cases" / case_dir.name).mkdir(parents=True, exist_ok=True)
        (OUT / "cases" / case_dir.name / env_file.name).write_text(text)
        print(case_dir.name, {key: len(names) for key, names in dropped.items()}, "entries removed")


if __name__ == "__main__":
    main()
