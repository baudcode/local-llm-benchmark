import unittest
import dataclasses
import json
from unittest.mock import patch

from llm_bench.models import ModelDef, DefinitionError, parse_definitions
from llm_bench.experiments import load_experiment, batch_digest
from llm_bench import paths
from llm_bench.budget import Budget
from llm_bench.agents import builtin


class TestLoadExperiment(unittest.TestCase):
    def test_verilog_cordic_config(self):
        exp = load_experiment(paths.CONFIGS / "verilog-cordic.toml")
        self.assertEqual(exp.model.max_reply_tokens, 32768)
        self.assertEqual(exp.budget, Budget(max_minutes=25, max_steps=240))
        self.assertEqual(exp.tasks, "verilog-cordic")


class TestModelDefDefaults(unittest.TestCase):
    def test_default_max_reply_tokens(self):
        m = ModelDef("test", "http://localhost/v1", "test")
        self.assertEqual(m.max_reply_tokens, 8192)


class TestParseDefinitionsValidation(unittest.TestCase):
    def _toml(self, val):
        return f'[models.test]\nbase_url = "http://localhost/v1"\nmax_reply_tokens = {val}\n'

    def test_zero_raises(self):
        with self.assertRaises(DefinitionError):
            parse_definitions(self._toml("0"))

    def test_negative_raises(self):
        with self.assertRaises(DefinitionError):
            parse_definitions(self._toml("-1"))

    def test_bool_raises(self):
        with self.assertRaises(DefinitionError):
            parse_definitions(self._toml("true"))


class TestBatchDigest(unittest.TestCase):
    def test_digest_differs_with_max_reply_tokens(self):
        model = ModelDef("test", "http://localhost/v1", "test")
        d1 = batch_digest(model, "builtin", ["verilog-cordic"], 1, Budget(max_minutes=25, max_steps=240))
        m2 = dataclasses.replace(model, max_reply_tokens=32768)
        d2 = batch_digest(m2, "builtin", ["verilog-cordic"], 1, Budget(max_minutes=25, max_steps=240))
        self.assertNotEqual(d1, d2)


class TestBuiltinChatMaxTokens(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_chat_uses_max_tokens(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError
        model = ModelDef("test", "http://localhost/v1", "test", max_reply_tokens=32768)
        with self.assertRaises(TimeoutError):
            builtin.chat(model, [])
        req = mock_urlopen.call_args.args[0]
        body = json.loads(req.data)
        self.assertEqual(body["max_tokens"], 32768)

    @patch("urllib.request.urlopen")
    def test_responses_api_uses_max_output_tokens(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError
        model = ModelDef("test", "http://localhost/v1", "test",
                         max_reply_tokens=32768, api="responses")
        with self.assertRaises(TimeoutError):
            builtin.chat(model, [])
        req = mock_urlopen.call_args.args[0]
        body = json.loads(req.data)
        self.assertEqual(body["max_output_tokens"], 32768)


if __name__ == "__main__":
    unittest.main()
