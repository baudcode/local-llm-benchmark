"""Tests of the grader environment, its temporary folder and its time limit, and of the temporary folder of a run."""

import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from llm_bench.sandbox import Workspace, make_run_tmp, sandbox_env
from llm_bench.tasks import Task, grade


class GradeEnvTest(unittest.TestCase):
    """A grader with a script that the test writes."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="bench-grade-")).resolve()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.task_dir = self.root / "task"
        (self.task_dir / "tests").mkdir(parents=True)
        self.work = self.root / "work"
        self.work.mkdir()

    def grade_with(self, script: str, timeout_s: int = 30) -> tuple[bool, int]:
        (self.task_dir / "tests" / "grade.sh").write_text(script)
        task = Task(id="t", path=self.task_dir, topic="demo", title="t", human_minutes=1, grade_timeout_s=timeout_s, outputs=(), context_files=())
        result = grade(task, self.work)
        return result.passed, result.exit_code

    def test_secrets_of_the_user_do_not_reach_the_grader(self) -> None:
        with mock.patch.dict(os.environ, {"BENCH_TEST_SECRET": "s3cret"}):
            self.grade_with('env > "$1/env.txt"\n')
        text = (self.work / "env.txt").read_text()
        self.assertNotIn("s3cret", text)
        for name in ("RESULT_FILE=", "TASK_DIR=", "TMPDIR=", "HOME=", "PATH="):
            self.assertIn(name, text)

    def test_checks_are_read_and_the_temporary_folder_is_deleted(self) -> None:
        script = 'echo "$TMPDIR" > "$1/tmp.txt"; touch "$TMPDIR/x"; echo \'{"checks": {"a": true, "b": false}}\' > "$RESULT_FILE"\n'
        passed, code = self.grade_with(script)
        self.assertEqual((passed, code), (False, 0))
        self.assertFalse(Path((self.work / "tmp.txt").read_text().strip()).exists())

    def test_only_passing_grades_retain_numeric_scores(self) -> None:
        task = Task("t", self.task_dir, "demo", "t", 1, 30, (), ())
        script = self.task_dir / "tests" / "grade.sh"
        script.write_text('echo \'{"checks":{"valid":true},"score":42}\' > "$RESULT_FILE"\n')
        self.assertEqual(grade(task, self.work).score, 42)
        with script.open("a") as out:
            out.write("exit 1\n")
        self.assertIsNone(grade(task, self.work).score)

    def test_time_limit_stops_the_processes_of_the_grader(self) -> None:
        script = '(sleep 2; touch "$1/late.txt") &\nsleep 30\n'
        start = time.time()
        _, code = self.grade_with(script, timeout_s=1)
        self.assertEqual(code, 124)
        self.assertLess(time.time() - start, 10)
        time.sleep(2.5)
        self.assertFalse((self.work / "late.txt").exists())


class RunTmpTest(unittest.TestCase):
    """The temporary folder of a run."""

    def test_tmpdir_is_short_and_set_only_for_a_run(self) -> None:
        tmp = make_run_tmp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.assertEqual(sandbox_env(Workspace(Path("/w"), tmp_dir=tmp))["TMPDIR"], str(tmp))
        self.assertNotIn("TMPDIR", sandbox_env(Workspace(Path("/w"))))
        self.assertLess(len(str(tmp / "torch_shm_socket_0123456789")), 104)


if __name__ == "__main__":
    unittest.main()
