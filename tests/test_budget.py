"""Time and token budget of each task."""

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from llm_bench import paths
from llm_bench.budget import DEFAULT_TOKENS_PER_MINUTE, MIN_TASK_MINUTES, Budget
from llm_bench.tasks import Task, load_task

TASK = Task(id="t", path=Path("."), topic="x", title="T", human_minutes=15, grade_timeout_s=60, outputs=(), context_files=())


class BudgetTest(unittest.TestCase):
    """The default budget scales with the human time of the task."""

    def test_default_budget_is_the_human_time(self) -> None:
        limits = Budget().limits(TASK, 32768)
        self.assertEqual((limits.max_minutes, limits.max_steps, limits.context_tokens), (15.0, None, 32768))
        self.assertEqual(limits.max_tokens, 15 * DEFAULT_TOKENS_PER_MINUTE)

    def test_time_factor_scales_the_budget(self) -> None:
        self.assertEqual(Budget(time_factor=2.0).limits(TASK, 1).max_minutes, 30.0)

    def test_short_budget_gets_the_minimum(self) -> None:
        self.assertEqual(Budget(time_factor=0.5).limits(TASK, 1).max_minutes, MIN_TASK_MINUTES)

    def test_agent_minutes_of_the_task_replaces_the_human_time(self) -> None:
        task = replace(TASK, agent_minutes=40)
        self.assertEqual(Budget(time_factor=0.5).limits(task, 1).max_minutes, 20.0)

    def test_fixed_minutes_apply_to_each_task_without_a_token_limit(self) -> None:
        limits = Budget(max_minutes=20, max_steps=80).limits(replace(TASK, human_minutes=90), 1)
        self.assertEqual((limits.max_minutes, limits.max_steps, limits.max_tokens), (20.0, 80, None))

    def test_fixed_minutes_keep_the_old_reply_limit_unless_it_is_set(self) -> None:
        self.assertEqual(Budget(max_minutes=20).limits(TASK, 1).max_steps, 80)
        self.assertIsNone(Budget(max_minutes=20, max_steps=0).limits(TASK, 1).max_steps)
        self.assertIsNone(Budget(max_steps=0).limits(TASK, 1).max_steps)
        self.assertEqual(Budget(max_minutes=20).digest_fields([TASK]), Budget(max_minutes=20, max_steps=80).digest_fields([TASK]))

    def test_token_rate_can_be_changed_or_turned_off(self) -> None:
        self.assertEqual(Budget(tokens_per_minute=1000).limits(TASK, 1).max_tokens, 15000)
        self.assertIsNone(Budget(tokens_per_minute=0).limits(TASK, 1).max_tokens)
        self.assertEqual(Budget(max_minutes=20, tokens_per_minute=1000).limits(TASK, 1).max_tokens, 20000)

    def test_digest_fields_of_a_fixed_budget_are_the_old_fields(self) -> None:
        self.assertEqual(Budget(max_minutes=20, max_steps=80).digest_fields([TASK]), {"max_steps": 80, "max_minutes": 20.0})

    def test_digest_fields_of_a_task_budget(self) -> None:
        fields = Budget().digest_fields([TASK])
        expected = {"max_steps": None, "max_minutes": None, "time_factor": 1.0, "task_minutes": {"t": 15.0}, "tokens_per_minute": DEFAULT_TOKENS_PER_MINUTE}
        self.assertEqual(fields, expected)
        self.assertNotEqual(fields, Budget(time_factor=2.0).digest_fields([TASK]))
        self.assertNotEqual(fields, Budget().digest_fields([replace(TASK, human_minutes=30)]))

    def test_describe(self) -> None:
        self.assertEqual(Budget().describe(), f"human time × 1 (at least 10 min), {DEFAULT_TOKENS_PER_MINUTE:,} tokens per minute, no reply limit")
        self.assertEqual(Budget(max_minutes=20, max_steps=80).describe(), "20 min, 80 replies")
        self.assertEqual(Budget(max_minutes=20).describe(), "20 min, 80 replies")
        self.assertEqual(Budget(max_minutes=20, max_steps=0).describe(), "20 min, no reply limit")

    def test_invalid_values_are_refused(self) -> None:
        for bad in (Budget(time_factor=0), Budget(max_minutes=-1), Budget(max_steps=-1), Budget(tokens_per_minute=-5)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                bad.check()


class AgentMinutesTest(unittest.TestCase):
    """The optional agent_minutes of task.toml."""

    def test_value_is_checked(self) -> None:
        from llm_bench.tasks import _agent_minutes

        self.assertEqual((_agent_minutes("t", {}), _agent_minutes("t", {"agent_minutes": 7.5})), (0.0, 7.5))
        for bad in (0, -3, "20", True):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                _agent_minutes("t", {"agent_minutes": bad})

    def test_task_metadata_rejects_nonfinite_times(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(paths, "TASKS", Path(tmp)):
            task_dir = Path(tmp) / "t"
            task_dir.mkdir()
            for value in ("nan", "inf", "-inf", "1e999"):
                for key, times in (("human_minutes", f"human_minutes = {value}"), ("agent_minutes", f"human_minutes = 10\nagent_minutes = {value}")):
                    with self.subTest(key=key, value=value):
                        (task_dir / "task.toml").write_text(f'title = "T"\ntopic = "x"\n{times}\n')
                        with self.assertRaisesRegex(ValueError, key):
                            load_task("t")


if __name__ == "__main__":
    unittest.main()
