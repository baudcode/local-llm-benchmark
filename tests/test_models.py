"""Tests of the model and agent definitions."""

import os
import unittest
from pathlib import Path
from unittest import mock

from llm_bench import models

MINIMAL = """
[models.local]
base_url = "http://127.0.0.1:8082/v1"
"""

FULL = """
[models.hosted]
base_url = "https://gateway.example/v1"
model_id = "vendor/model-1"
api_key_env = "BENCH_TEST_KEY"
context_tokens = 200000
agent = "codex"

[agents.codex]
kind = "codex"
command = "~/bin/codex"
"""


class ParseTest(unittest.TestCase):
    """Parsing of ``models.toml`` text."""

    def test_defaults(self) -> None:
        defs = models.parse_definitions(MINIMAL)
        model = defs.model("local")
        self.assertEqual(model.model_id, "local")
        self.assertEqual(model.agent, "builtin")
        self.assertEqual(model.context_tokens, 0)
        self.assertEqual(defs.agent("builtin").kind, "builtin")
        self.assertEqual(defs.agent("codex").kind, "codex")

    def test_all_keys(self) -> None:
        defs = models.parse_definitions(FULL)
        model = defs.model("hosted")
        self.assertEqual(model.model_id, "vendor/model-1")
        self.assertEqual(model.context_tokens, 200000)
        self.assertEqual(model.agent, "codex")
        self.assertEqual(defs.agent("codex").command, str(Path.home() / "bin/codex"))

    def test_reasoning_effort(self) -> None:
        self.assertEqual(models.parse_definitions(MINIMAL).model("local").reasoning_effort, "")
        self.assertEqual(models.parse_definitions(MINIMAL + 'reasoning_effort = "low"\n').model("local").reasoning_effort, "low")

    def test_unknown_model_key(self) -> None:
        with self.assertRaisesRegex(models.DefinitionError, "base_urll"):
            models.parse_definitions('[models.x]\nbase_urll = "http://h/v1"\n')

    def test_missing_base_url(self) -> None:
        with self.assertRaisesRegex(models.DefinitionError, "base_url"):
            models.parse_definitions('[models.x]\nmodel_id = "x"\n')

    def test_unknown_agent_reference(self) -> None:
        with self.assertRaisesRegex(models.DefinitionError, "claude"):
            models.parse_definitions(MINIMAL + 'agent = "claude"\n')

    def test_unknown_agent_kind(self) -> None:
        with self.assertRaisesRegex(models.DefinitionError, "kind"):
            models.parse_definitions(MINIMAL + '[agents.other]\nkind = "other"\n')

    def test_unknown_names_list_the_known_names(self) -> None:
        defs = models.parse_definitions(MINIMAL)
        with self.assertRaisesRegex(models.DefinitionError, "local"):
            defs.model("absent")
        with self.assertRaisesRegex(models.DefinitionError, "builtin"):
            defs.agent("absent")


class EndpointTest(unittest.TestCase):
    """Request headers and the context size."""

    def test_headers_without_key(self) -> None:
        model = models.parse_definitions(MINIMAL).model("local")
        self.assertEqual(model.headers(), {"Content-Type": "application/json"})

    def test_headers_with_key(self) -> None:
        model = models.parse_definitions(FULL).model("hosted")
        with mock.patch.dict(os.environ, {"BENCH_TEST_KEY": "secret"}):
            self.assertEqual(model.headers()["Authorization"], "Bearer secret")

    def test_headers_with_unset_key(self) -> None:
        model = models.parse_definitions(FULL).model("hosted")
        with mock.patch.dict(os.environ, clear=True), self.assertRaisesRegex(models.DefinitionError, "BENCH_TEST_KEY"):
            model.headers()

    def test_context_from_the_file(self) -> None:
        model = models.parse_definitions(FULL).model("hosted")
        self.assertEqual(models.server_context(model), 200000)

    def test_context_error_when_the_server_gives_none(self) -> None:
        model = models.ModelDef(name="x", base_url="http://127.0.0.1:9/v1", model_id="x")
        with self.assertRaisesRegex(models.DefinitionError, "context_tokens"):
            models.server_context(model)


if __name__ == "__main__":
    unittest.main()
