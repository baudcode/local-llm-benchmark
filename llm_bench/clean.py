"""Delete the work folders of earlier runs. Transcripts and results in ``runs/`` stay."""

import os
import shutil
import stat
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from llm_bench import paths


@dataclass
class CleanTarget:
    """One folder or file in the work root, with its size on disk."""

    path: Path
    size_bytes: int


def folder_size(path: Path) -> int:
    """Return the size of a file, or of all files in a folder, without following symbolic links."""
    if not path.is_dir() or path.is_symlink():
        return path.lstat().st_size
    total = 0
    for parent, _, files in os.walk(path):
        total += sum(Path(parent, name).lstat().st_size for name in files)
    return total


def human_size(size_bytes: int) -> str:
    """Format a byte count with a binary unit."""
    size = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def clean_targets(model: str) -> list[CleanTarget]:
    """Find the entries of the work root that ``clean`` deletes.

    Args:
        model: Folder name of one model, or an empty string for all entries.

    Returns:
        The entries with their sizes. An empty list when nothing exists.
    """
    root = paths.WORK_ROOT
    if model:
        candidate = root / model
        if candidate.parent != root or model in (".", ".."):
            raise SystemExit(f"error: {model!r} is not a model folder name")
        entries = [candidate] if candidate.exists() else []
    else:
        entries = sorted(root.iterdir()) if root.is_dir() else []
    return [CleanTarget(entry, folder_size(entry)) for entry in entries]


def _make_writable(func: Callable[[str], object], path: str, *_: object) -> None:
    """Give write permission to a read-only entry and its folder, then delete it again."""
    os.chmod(os.path.dirname(path), stat.S_IRWXU)
    if not os.path.islink(path):
        os.chmod(path, stat.S_IRWXU)
    func(path)


def remove(path: Path) -> None:
    """Delete a file or a folder tree, also with read-only files in it."""
    if path.is_dir() and not path.is_symlink():
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=_make_writable)
        else:
            shutil.rmtree(path, onerror=_make_writable)
    else:
        path.unlink()


def clean(model: str, delete: bool, out: TextIO) -> int:
    """Show or delete the work folders of earlier runs.

    Args:
        model: Folder name of one model, or an empty string for all work folders.
        delete: True deletes the entries. False only shows them.
        out: Stream for the list and the total.

    Returns:
        The exit code: 0, also when nothing exists.
    """
    targets = clean_targets(model)
    if not targets:
        print(f"nothing to clean in {paths.WORK_ROOT / model if model else paths.WORK_ROOT}", file=out)
        return 0
    for target in targets:
        print(f"{human_size(target.size_bytes):>10}  {target.path}", file=out)
    total = human_size(sum(t.size_bytes for t in targets))
    if not delete:
        print(f"{total:>10}  total. Nothing was deleted. Add --yes to delete.", file=out)
        return 0
    for target in targets:
        remove(target.path)
    print(f"{total:>10}  deleted. Transcripts and results in {paths.RUNS} stay.", file=out)
    return 0
