"""Exercise the Linux controller's sandbox with real Bubblewrap namespaces."""

import shlex
import sys
import tempfile
import time
import unittest
import venv
from pathlib import Path
from unittest import mock

from llm_bench import paths, sandbox
from tests.helpers import Endpoint, sandbox_works


@unittest.skipUnless(sys.platform.startswith("linux") and sandbox_works(), "needs a working Linux Bubblewrap sandbox")
class LinuxSandboxTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.work = self.root / "run" / "work"
        self.work.mkdir(parents=True)

    def test_only_the_run_and_readonly_python_environment_are_visible(self) -> None:
        checkout = self.root / "checkout"
        env = checkout / "tests" / ".venv"
        venv.EnvBuilder(with_pip=False).create(env)
        hidden = checkout / "hidden.txt"
        hidden.write_text("answer")
        credential = self.root / "home" / ".ssh" / "key"
        credential.parent.mkdir(parents=True)
        credential.write_text("private")
        (self.work / "shortcut").symlink_to(hidden)
        command = (
            f"test ! -r {shlex.quote(str(hidden))} && test ! -r shortcut && test ! -r {shlex.quote(str(credential))}"
            f' && ! touch {shlex.quote(str(env / "write-probe"))} && python -c \'import json; open("ok", "w").write(json.dumps(True))\''
        )
        with mock.patch.object(paths, "ROOT", checkout), mock.patch.object(sandbox, "HOME", self.root / "home"):
            result = sandbox.run_bash(command, sandbox.Workspace(self.work, env), 10)
        self.assertIn("[exit code 0]", result)
        self.assertEqual((self.work / "ok").read_text(), "true")
        self.assertFalse((env / "write-probe").exists())

    def test_loopback_endpoint_is_reachable(self) -> None:
        endpoint = Endpoint([])
        self.addCleanup(endpoint.close)
        client = 'import sys, urllib.request; print(urllib.request.urlopen(sys.argv[1], b\'{"content": "abcd"}\').read().decode())'
        command = shlex.join(["python3", "-c", client, endpoint.model.base_url + "/tokenize"])
        result = sandbox.run_bash(command, sandbox.Workspace(self.work), 10)
        self.assertIn('{"tokens": [0]}', result)
        self.assertIn("[exit code 0]", result)

    def test_timed_out_command_cannot_leave_background_work(self) -> None:
        result = sandbox.run_bash("(sleep 2; touch late) & sleep 30", sandbox.Workspace(self.work), 1)
        self.assertIn("time limit of 1 s reached", result)
        time.sleep(1.5)
        self.assertFalse((self.work / "late").exists())

    def test_flutter_cache_changes_stay_in_the_run(self) -> None:
        sdk = self.root / "flutter"
        host_cache = sdk / "bin/cache"
        host_cache.mkdir(parents=True)
        (host_cache / "engine.stamp").write_text("shared")
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(sandbox, "FLUTTER_ROOT", sdk),
            mock.patch.object(sandbox, "LINUX_TOOLS", (*sandbox.LINUX_TOOLS, sdk)),
        ):
            cache = sandbox.stage_flutter_cache(Path(tmp))
            result = sandbox.run_bash(f"echo changed > {host_cache / 'engine.stamp'}", sandbox.Workspace(self.work, flutter_cache=cache), 10)
            self.assertIn("[exit code 0]", result)
            self.assertEqual((cache / "engine.stamp").read_text().strip(), "changed")
            self.assertEqual((host_cache / "engine.stamp").read_text(), "shared")
