import json
import tempfile
import unittest
from pathlib import Path

from llm_bench.agents.graff import PROVIDER, read_stats


class GraffTraceTests(unittest.TestCase):
    def test_completed_requests_survive_time_limit(self):
        events = [
            {"ev": "api", "is_error": True},
            {"ev": "api", "is_error": False},
            {"ev": "usage", "provider": PROVIDER, "input_tokens": 40, "output_tokens": 5},
            {"ev": "tool"},
            {"ev": "api", "is_error": False},
            {"ev": "usage", "provider": PROVIDER, "input_tokens": 80, "output_tokens": 10},
            {"ev": "first_token"},
        ]
        with tempfile.TemporaryDirectory() as temp:
            workdir = Path(temp)
            traces = workdir / ".graff" / "traces"
            traces.mkdir(parents=True)
            (traces / "run.jsonl").write_text("".join(json.dumps(event) + "\n" for event in events) + '{"ev":')
            stats, first_input = read_stats(workdir)

        self.assertEqual(stats.steps, 2)
        self.assertEqual(stats.api_errors, 1)
        self.assertEqual(stats.tool_calls, 1)
        self.assertEqual(first_input, 40)
        self.assertEqual(stats.prompt_tokens, 120)
        self.assertEqual(stats.completion_tokens, 15)
        self.assertEqual(stats.max_prompt_tokens, 80)
