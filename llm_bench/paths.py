"""Folders and files of the benchmark."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"
RUNS = ROOT / "runs"
MODELS_FILE = ROOT / "models.toml"
CONFIGS = ROOT / "config"
RESULT_PAGES = ROOT / "docs" / "results"
LEADERBOARD = ROOT / "docs" / "leaderboard.md"
WORK_ROOT = Path.home() / ".cache" / "local-llm-bench"
