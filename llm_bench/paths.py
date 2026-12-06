"""Folders and files of the benchmark."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"
RUNS = ROOT / "runs"
MODELS_FILE = ROOT / "models.toml"
WORK_ROOT = Path.home() / ".cache" / "local-llm-bench"
