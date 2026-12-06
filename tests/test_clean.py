"""Tests of the clean command and of the isolation of runs in the sandbox."""

import io
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from llm_bench import paths
from llm_bench.clean import clean, human_size
from llm_bench.sandbox import Workspace, run_bash, sandbox_command, sandbox_env
from tests.helpers import sandbox_works


class CleanTest(unittest.TestCase):
    """The clean command on a temporary work root."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="bench-clean-")).resolve()
        self.addCleanup(shutil.rmtree, self.root, True)
        for name, folder in (("WORK_ROOT", "cache"), ("RUNS", "runs")):
            patch = mock.patch.object(paths, name, self.root / folder)
            patch.start()
            self.addCleanup(patch.stop)
        self.cache = self.root / "cache"
        for model in ("model-a", "model-b"):
            work = self.cache / model / "task" / "20261205-120000" / "work"
            work.mkdir(parents=True)
            (work / "answer.txt").write_text("x" * 2048)
        self.out = io.StringIO()

    def test_without_yes_nothing_is_deleted(self) -> None:
        self.assertEqual(clean("", False, self.out), 0)
        self.assertTrue((self.cache / "model-a").exists())
        self.assertIn("Nothing was deleted. Add --yes to delete.", self.out.getvalue())
        self.assertIn("4.0 KB  total", self.out.getvalue())

    def test_yes_deletes_all_entries_but_keeps_the_root(self) -> None:
        self.assertEqual(clean("", True, self.out), 0)
        self.assertEqual(list(self.cache.iterdir()), [])
        self.assertIn("deleted", self.out.getvalue())

    def test_model_deletes_only_that_model(self) -> None:
        clean("model-a", True, self.out)
        self.assertFalse((self.cache / "model-a").exists())
        self.assertTrue((self.cache / "model-b").exists())

    def test_read_only_files_are_deleted(self) -> None:
        folder = self.cache / "model-a" / "task" / "20261205-120000" / "work"
        (folder / "answer.txt").chmod(stat.S_IRUSR)
        folder.chmod(stat.S_IRUSR | stat.S_IXUSR)
        clean("model-a", True, self.out)
        self.assertFalse((self.cache / "model-a").exists())

    def test_nothing_to_clean(self) -> None:
        clean("model-c", True, self.out)
        self.assertIn("nothing to clean", self.out.getvalue())

    def test_a_path_is_not_a_model_name(self) -> None:
        for name in ("..", "../runs", "a/b"):
            with self.assertRaises(SystemExit):
                clean(name, True, self.out)
        self.assertTrue((self.root / "runs").parent.exists())

    def test_human_size(self) -> None:
        self.assertEqual([human_size(n) for n in (512, 2048, 3 * 1024**3)], ["512 B", "2.0 KB", "3.0 GB"])


@unittest.skipUnless(sandbox_works(), "needs a working controller sandbox")
class RunIsolationTest(unittest.TestCase):
    """A sandboxed command cannot read or write the folders of other runs."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="bench-iso-", dir=Path.home() / ".cache")).resolve()
        self.addCleanup(shutil.rmtree, self.root, True)
        patch = mock.patch.object(paths, "WORK_ROOT", self.root)
        patch.start()
        self.addCleanup(patch.stop)
        self.mine = self.root / "model" / "task" / "1" / "work"
        self.other = self.root / "model" / "task" / "0" / "work"
        for folder in (self.mine, self.other):
            folder.mkdir(parents=True)
        (self.other / "answer.txt").write_text("secret answer")
        (self.mine.parent / "codex-home-x").mkdir()

    def bash(self, command: str) -> str:
        return run_bash(command, Workspace(self.mine), 30)

    def test_other_run_cannot_be_read(self) -> None:
        self.assertNotIn("secret answer", self.bash(f"cat {self.other / 'answer.txt'}"))
        self.assertNotIn("[exit code 0]", self.bash(f"ls {self.other.parent}"))
        listing = self.bash(f"ls -1 {self.mine.parent.parent}")
        if "[exit code 0]" in listing:
            self.assertEqual(listing.splitlines()[0], self.mine.parent.name)

    def test_other_run_cannot_be_written(self) -> None:
        self.assertNotIn("[exit code 0]", self.bash(f"echo x > {self.other / 'new.txt'}"))
        self.assertFalse((self.other / "new.txt").exists())

    def test_own_work_folder_and_run_folder_can_be_used(self) -> None:
        home = self.mine.parent / "codex-home-x"
        space = Workspace(self.mine)
        command = sandbox_command(space, ["/bin/bash", "-c", 'echo 1 > a.txt && echo 2 > "$1/s.txt"', "bash", str(home)], agent_home=home)
        subprocess.run(command, cwd=self.mine, env=sandbox_env(space), check=True, timeout=10)
        self.assertEqual((self.mine / "a.txt").read_text().strip(), "1")
        self.assertEqual((home / "s.txt").read_text().strip(), "2")


if __name__ == "__main__":
    unittest.main()
