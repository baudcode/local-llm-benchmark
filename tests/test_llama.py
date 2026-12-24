"""Regression tests for the managed model configuration and queue."""

import io
import shlex
import subprocess
import tempfile
import unittest
from contextlib import contextmanager, redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest import mock

from llm_bench import cli, llama, paths
from llm_bench.models import DefinitionError, ModelDef, load_definitions, parse_definitions

CONFIG = """
[remotes.pc]
ssh = "gpu-login"

[llama_setups.cuda]
args = ["https://example.com/llama.cpp.git", "pinned-ref", "-DGGML_CUDA=ON"]

[models.first.llama]
remote = "pc"
setup = "cuda"
model_path = "~/models/first.gguf"
args = ["--chat-template", "name with spaces"]

[models.second.llama]
remote = "pc"
setup = "cuda"
model_path = "/models/second.gguf"
"""

CATALOG = """
[llama_defaults]
remote = "pc"
context_tokens = 32768

[remotes.pc]
ssh = "gpu-login"
cmake_args = ["-DGGML_CUDA=ON"]

[llama_builds.upstream]
revision = "pinned-ref"
args = ["-DLLAMA_OPENSSL=ON"]

[models.first]
build = "upstream"
model_path = "{models_dir}/model.gguf"
args = ["--ple", "{models_dir}/table.gguf_file"]

[models.second]
build = "upstream"
hf_repo = "owner/repository:Q4_K_M"
context_tokens = 65536
"""


class LlamaTest(unittest.TestCase):
    def test_catalog_loads_before_hardware_is_configured(self) -> None:
        catalog = CATALOG.replace(
            'remote = "pc"\ncontext_tokens = 32768\n\n[remotes.pc]\nssh = "gpu-login"\ncmake_args = ["-DGGML_CUDA=ON"]',
            "context_tokens = 32768",
        )
        catalog += '\n[models.external]\nbase_url = "https://example.com/v1"\n'
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(llama, "_build") as build:
            path = Path(tmp) / "models.toml"
            path.write_text(catalog)
            with mock.patch.object(paths, "MODELS_FILE", path):
                defs = load_definitions()
                self.assertEqual(defs.model("external").base_url, "https://example.com/v1")
                model = defs.model("first")
                with self.assertRaisesRegex(DefinitionError, "hardware.local.toml"), llama.llama_endpoint(model, model.llama):
                    self.fail("a catalog model without hardware should not launch")
                path.with_name("hardware.local.toml").write_text('[llama_defaults]\nremote = "mine"\n[remotes.mine]\nssh = "my-server"\n')
                self.assertEqual(load_definitions().model("first").llama.remote.ssh, "my-server")
        build.assert_not_called()

    def test_local_hardware_changes_both_models_without_changing_the_build_pin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "models.toml"
            path.write_text(CATALOG)
            path.with_name("hardware.local.toml").write_text('[llama_defaults]\ncontext_tokens = 24576\n[remotes.pc]\nssh = "other-pc"\nmodels_dir = "/mnt/weights"\ncmake_args = []\n')
            with mock.patch.object(paths, "MODELS_FILE", path):
                defs = load_definitions()
                original = load_definitions(use_local_hardware=False)
        first = defs.model("first").llama
        second = defs.model("second").llama
        self.assertEqual(first.remote.ssh, "other-pc")
        self.assertEqual(second.remote, first.remote)
        self.assertEqual(first.setup, second.setup)
        self.assertEqual(first.setup.args[1:], ("pinned-ref", "-DLLAMA_OPENSSL=ON"))
        self.assertEqual(first.model_path, "/mnt/weights/model.gguf")
        self.assertEqual(first.server_args(), ("--ple", "/mnt/weights/table.gguf_file", "--ctx-size", "24576"))
        self.assertEqual(second.server_args(), ("--ctx-size", "65536"))
        self.assertEqual(original.model("first").llama.context_tokens, 32768)

    def test_command_context_override_replaces_legacy_flags_for_each_model(self) -> None:
        defs = parse_definitions(CONFIG.replace('"--chat-template", "name with spaces"', '"-c", "32768", "--ctx-size=65536", "--jinja"'))
        first, _ = cli.select(defs, "first", "", 24576)
        second, _ = cli.select(defs, "second", "", 24576)
        self.assertEqual(first.llama.server_args(), ("--jinja", "--ctx-size", "24576"))
        self.assertEqual(second.llama.server_args(), ("--ctx-size", "24576"))
        self.assertEqual(first.llama.setup, defs.model("first").llama.setup)

    def test_mismatched_server_context_stops_the_server_before_running_tasks(self) -> None:
        model = parse_definitions(CATALOG).model("first")
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(paths, "RUNS", Path(tmp)),
            mock.patch.object(llama, "_build", return_value="key"),
            mock.patch.object(llama, "_wait_ready"),
            mock.patch.object(llama, "_stop") as stop,
            mock.patch.object(llama.subprocess, "Popen"),
            mock.patch.object(llama, "server_context", return_value=16384) as context,
            redirect_stdout(io.StringIO()),
            self.assertRaisesRegex(DefinitionError, "server reports 16,384 per slot"),
            llama.llama_endpoint(model, model.llama),
        ):
            self.fail("benchmark should only start after verifying context")
        self.assertEqual(context.call_args.args[0].context_tokens, 0)
        stop.assert_called_once()

    def test_managed_endpoint_uses_the_configured_network_path(self) -> None:
        for direct_host, expected_url in (
            ("", "http://127.0.0.1:49152/v1"),
            ("192.168.1.50", "http://192.168.1.50:8080/v1"),
            ("fd00::50", "http://[fd00::50]:8080/v1"),
        ):
            with (
                self.subTest(direct_host=direct_host),
                tempfile.TemporaryDirectory() as tmp,
                mock.patch.object(paths, "RUNS", Path(tmp)),
                mock.patch.object(llama, "_build", return_value="key"),
                mock.patch.object(llama, "_available_port", return_value=49152) as available_port,
                mock.patch.object(llama, "_wait_ready") as ready,
                mock.patch.object(llama, "server_context", return_value=32768),
                mock.patch.object(llama, "_stop") as stop,
                mock.patch.object(llama.subprocess, "Popen") as start,
                redirect_stdout(io.StringIO()),
            ):
                hardware = {"remotes": {"pc": {"direct_host": direct_host}}}
                model = parse_definitions(CATALOG, hardware=hardware).model("first")
                start.return_value.poll.return_value = None
                with llama.llama_endpoint(model, model.llama) as endpoint:
                    self.assertEqual(endpoint.base_url, expected_url)
                    self.assertEqual(ready.call_args.args[1].base_url, expected_url)
                command = start.call_args.args[0]
                invocation = shlex.split(command[-1])
                self.assertEqual(invocation[6:8], [direct_host or "127.0.0.1", "8080"])
                if direct_host:
                    available_port.assert_not_called()
                    self.assertNotIn("-L", command)
                    self.assertIn("ClearAllForwardings=yes", command)
                else:
                    available_port.assert_called_once()
                    self.assertIn("127.0.0.1:49152:127.0.0.1:8080", command)
                stop.assert_called_once_with(start.return_value)

    def test_direct_host_requires_a_specific_ip_address(self) -> None:
        for value in (False, "0.0.0.0", "::", "224.0.0.1", "http://192.168.1.50", "192.168.1.50:8080"):
            hardware = {"remotes": {"pc": {"direct_host": value}}}
            with self.subTest(value=value), self.assertRaisesRegex(DefinitionError, "direct_host"):
                parse_definitions(CATALOG, hardware=hardware)

    def test_two_models_share_a_build_definition(self) -> None:
        defs = parse_definitions(CONFIG, Path("/config"))
        first = defs.model("first").llama
        second = defs.model("second").llama
        self.assertIs(first.setup, second.setup)
        self.assertEqual(first.setup.script, Path("/config/llama_setup.sh"))
        self.assertEqual(first.args, ("--chat-template", "name with spaces"))
        self.assertEqual(first.remote.port, 8080)

    def test_invalid_remote_configuration(self) -> None:
        for before, after in (
            ('setup = "cuda"', 'setup = "missing"'),
            ('ssh = "gpu-login"', 'ssh = "-F"'),
            ('"~/models/first.gguf"', '"first.gguf"'),
            ('"--chat-template"', '"--port=1234"'),
        ):
            with self.subTest(after=after), self.assertRaises(DefinitionError):
                parse_definitions(CONFIG.replace(before, after, 1))

    def test_hugging_face_source_replaces_local_model_path(self) -> None:
        settings = 'hf_repo = "ggml-org/Inkling-2-Mini-GGUF:IQ4_NL"'
        config = CONFIG.replace('model_path = "/models/second.gguf"', settings)
        launch = parse_definitions(config).model("second").llama
        self.assertEqual(launch.hf_repo, "ggml-org/Inkling-2-Mini-GGUF:IQ4_NL")
        self.assertEqual(launch.model_path, "")
        for invalid in (config.replace(settings, ""), config + 'model_path = "/models/second.gguf"\n'):
            with self.assertRaisesRegex(DefinitionError, "exactly one"):
                parse_definitions(invalid)
        with self.assertRaisesRegex(DefinitionError, "optional :quant"):
            parse_definitions(config.replace("ggml-org/Inkling-2-Mini-GGUF:IQ4_NL", "https://example.com/gguf"))

    def test_build_key_is_independent_of_model_and_launch_args(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(llama.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0)
            directory = Path(tmp)
            recipe = directory / "llama_setup.sh"
            recipe.write_text("first recipe\n")
            log = directory / "setup.log"
            definitions = parse_definitions(CONFIG, directory)
            first = definitions.model("first").llama
            second = definitions.model("second").llama
            key = llama._build(first, log)
            self.assertEqual(run.call_args.kwargs["input"], b"first recipe\n")
            self.assertEqual(key, llama._build(second, log))
            self.assertNotEqual(key, llama._build(replace(first, setup=replace(first.setup, args=("other-ref",))), log))
            recipe.write_text("updated recipe\n")
            self.assertNotEqual(key, llama._build(first, log))

    def test_queue_continues_after_setup_failure_and_releases_each_endpoint(self) -> None:
        config = CONFIG + '\n[models.third]\nbase_url = "https://example.com/v1"\n'
        args = cli.build_parser().parse_args(["run", "task", "--model", "first", "--model", "second", "--model", "third"])
        events = []

        @contextmanager
        def endpoint(model: ModelDef):
            events.append(f"start {model.name}")
            try:
                if model.name == "first":
                    raise DefinitionError("failed to start")
                yield model
            finally:
                events.append(f"stop {model.name}")

        output = io.StringIO()
        with (
            mock.patch.object(cli, "load_definitions", return_value=parse_definitions(config)),
            mock.patch.object(cli, "load_task", return_value=mock.Mock(id="task", skip_reason="", human_minutes=15, agent_minutes=0)) as load,
            mock.patch.object(cli, "endpoint", endpoint),
            mock.patch.object(cli, "run_batch", side_effect=[2, 0]) as run,
            redirect_stdout(output),
        ):
            self.assertEqual(cli.run_models(args), 2)
        load.assert_called_once_with("task")
        self.assertEqual([call.args[1].name for call in run.call_args_list], ["second", "third"])
        self.assertEqual(events, ["start first", "stop first", "start second", "stop second", "start third", "stop third"])
        self.assertIn("incomplete model batches: first, second", output.getvalue())
