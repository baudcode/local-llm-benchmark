"""Tests of the experiment configs and of the batch that a `run` command reads from them."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from llm_bench import cli, experiments, paths
from llm_bench.models import DefinitionError

MODEL = '[models.exp]\nbase_url = "http://127.0.0.1:8082/v1"\n'
PINNED = '[agents.codex]\nkind = "codex"\ncommand = "/opt/codex"\n'


class ExperimentTest(unittest.TestCase):
    """Reading of a config file."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="bench-test-"))
        self.addCleanup(shutil.rmtree, self.root)
        patch = mock.patch.object(paths, "MODELS_FILE", self.root / "models.toml")
        patch.start()
        self.addCleanup(patch.stop)

    def config(self, text: str, name: str = "exp") -> Path:
        path = self.root / f"{name}.toml"
        path.write_text(text)
        return path

    def test_defaults(self) -> None:
        experiment = experiments.load_experiment(self.config(MODEL))
        self.assertEqual((experiment.name, experiment.tasks, experiment.runs), ("exp", "all", 1))
        self.assertEqual((experiment.max_steps, experiment.max_minutes), (80, 20.0))
        self.assertEqual(experiment.model.base_url, "http://127.0.0.1:8082/v1")

    def test_run_table(self) -> None:
        text = '[run]\ndescription = "d"\ntasks = "t1,t2"\nruns = 3\nmax_steps = 40\nmax_minutes = 7.5\n' + MODEL
        experiment = experiments.load_experiment(self.config(text))
        self.assertEqual((experiment.description, experiment.tasks, experiment.runs), ("d", "t1,t2", 3))
        self.assertEqual((experiment.max_steps, experiment.max_minutes), (40, 7.5))

    def test_unknown_run_key(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "max_minuts"):
            experiments.load_experiment(self.config("[run]\nmax_minuts = 5\n" + MODEL))

    def test_runs_must_be_positive(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "runs must be a positive integer"):
            experiments.load_experiment(self.config("[run]\nruns = 0\n" + MODEL))

    def test_model_table_has_the_name_of_the_file(self) -> None:
        with self.assertRaisesRegex(DefinitionError, r"\[models.other\]"):
            experiments.load_experiment(self.config(MODEL, "other"))

    def test_one_model_only(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "one model table"):
            experiments.load_experiment(self.config(MODEL + '[models.second]\nbase_url = "http://h/v1"\n'))

    def test_file_must_exist(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "does not exist"):
            experiments.load_experiment(self.root / "none.toml")

    def test_agent_program_comes_from_models_toml(self) -> None:
        paths.MODELS_FILE.write_text(PINNED)
        experiment = experiments.load_experiment(self.config(MODEL))
        self.assertEqual(experiment.definitions.agent("codex").command, "/opt/codex")

    def test_agent_table_of_the_config_has_priority(self) -> None:
        paths.MODELS_FILE.write_text(PINNED)
        experiment = experiments.load_experiment(self.config(MODEL + '[agents.codex]\nkind = "codex"\ncommand = "/usr/bin/codex"\n'))
        self.assertEqual(experiment.definitions.agent("codex").command, "/usr/bin/codex")


class PlanTest(unittest.TestCase):
    """The batch of a `run` command, from a config or from the options."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="bench-test-"))
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / "models.toml").write_text(MODEL)
        (self.root / "exp.toml").write_text("[run]\nruns = 2\nmax_minutes = 5\n" + MODEL)
        patch = mock.patch.object(paths, "MODELS_FILE", self.root / "models.toml")
        patch.start()
        self.addCleanup(patch.stop)

    def plan(self, *argv: str) -> cli.BatchPlan:
        return cli.plan_batch(cli.build_parser().parse_args(["run", *argv]))

    def test_config_sets_the_batch(self) -> None:
        plan = self.plan("--config", str(self.root / "exp.toml"))
        self.assertEqual((plan.models, plan.tasks, plan.runs, plan.max_steps, plan.max_minutes), (["exp"], "all", 2, 80, 5.0))

    def test_config_refuses_other_batch_options(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "--runs"):
            self.plan("--config", str(self.root / "exp.toml"), "--runs", "3")
        with self.assertRaisesRegex(DefinitionError, "a task, --model"):
            self.plan("all", "--model", "exp", "--config", str(self.root / "exp.toml"))

    def test_options_without_config(self) -> None:
        plan = self.plan("t1", "--model", "exp", "--max-minutes", "3")
        self.assertEqual((plan.models, plan.tasks, plan.runs, plan.max_steps, plan.max_minutes), (["exp"], "t1", 1, 80, 3.0))

    def test_task_and_model_are_necessary_without_config(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "or --config"):
            self.plan("t1")
        with self.assertRaisesRegex(DefinitionError, "or --config"):
            self.plan("--model", "exp")


if __name__ == "__main__":
    unittest.main()
