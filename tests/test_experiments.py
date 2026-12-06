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

    def test_agent_version(self) -> None:
        self.assertEqual(experiments.load_experiment(self.config(MODEL)).agent_version, "")
        self.assertEqual(experiments.load_experiment(self.config('[run]\nagent_version = "0.173.0"\n' + MODEL)).agent_version, "0.173.0")

    def test_digest_changes_only_with_a_setting_that_changes_the_results(self) -> None:
        base = '[run]\ntasks = "t1,t2"\n'
        digest = experiments.load_experiment(self.config(base + MODEL)).digest
        self.assertRegex(digest, "^[0-9a-f]{12}$")
        self.assertEqual(experiments.load_experiment(self.config(base + 'description = "new text"\nagent_version = "6"\n' + MODEL)).digest, digest)
        for change in ("max_minutes = 5\n", "runs = 2\n", "max_steps = 40\n"):
            self.assertNotEqual(experiments.load_experiment(self.config(base + change + MODEL)).digest, digest, change)
        self.assertNotEqual(experiments.load_experiment(self.config('[run]\ntasks = "t1"\n' + MODEL)).digest, digest)
        self.assertNotEqual(experiments.load_experiment(self.config(base + MODEL + 'reasoning_effort = "high"\n')).digest, digest)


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

    def test_run_uses_the_direct_endpoint_without_saving_a_profile(self) -> None:
        args = cli.build_parser().parse_args([
            "run", "t1", "--endpoint", "http://192.168.1.50:8080/v1/responses", "--model-id", "served/model",
            "--context-tokens", "16384", "--api-key-env", "BENCH_API_KEY",
        ])
        task = mock.Mock(id="t1", skip_reason="")
        with mock.patch.object(cli, "run_batch", return_value=0) as run, mock.patch.object(cli, "load_task", return_value=task):
            self.assertEqual(cli.dispatch(args), 0)
        model, agent = run.call_args.args[1:3]
        self.assertEqual(model.name, "direct")
        self.assertEqual(model.model_id, "served/model")
        self.assertEqual(model.base_url, "http://192.168.1.50:8080/v1")
        self.assertEqual(model.context_tokens, 16384)
        self.assertEqual(model.api_key_env, "BENCH_API_KEY")
        self.assertEqual(agent.name, "codex")
        self.assertFalse((self.root / "models.local").exists())

    def test_context_uses_the_one_off_alias_and_default_window(self) -> None:
        args = cli.build_parser().parse_args(["context", "--endpoint", "http://127.0.0.1:8080/v1", "--model", "local"])
        output = mock.Mock()
        output.read_text.return_value = "context report"
        with (
            mock.patch.object(cli, "measure_context") as measure,
            mock.patch.object(cli, "write_context_report", return_value=output),
            mock.patch.object(cli, "is_terminal", return_value=False),
            mock.patch("sys.stdout"),
        ):
            self.assertEqual(cli.dispatch(args), 0)
        model, agent = measure.call_args.args
        self.assertEqual((model.name, model.model_id, model.context_tokens, agent.name), ("local", "local", 32768, "codex"))

    def test_endpoint_options_are_validated_before_the_run(self) -> None:
        endpoint = ("--endpoint", "http://127.0.0.1:8080/v1")
        for options, message in (
            (("--config", str(self.root / "exp.toml"), *endpoint), "--endpoint"),
            (("all", *endpoint, "--model", "one", "--model", "two"), "at most one"),
            (("all", *endpoint, "--model", "../escape"), "model alias"),
            (("all", *endpoint, "--context-tokens", "0"), "positive integer"),
            (("all", "--model", "exp", "--model-id", "other"), "require --endpoint"),
        ):
            with self.subTest(options=options), self.assertRaisesRegex(DefinitionError, message):
                self.plan(*options)

    def test_report_accepts_an_alias_from_a_one_off_run(self) -> None:
        results = self.root / "direct" / "results.jsonl"
        results.parent.mkdir()
        results.touch()
        args = cli.build_parser().parse_args(["report", "--model", "direct"])
        with mock.patch.object(paths, "RUNS", self.root), mock.patch.object(cli, "report") as report, mock.patch("sys.stdout"):
            self.assertEqual(cli.dispatch(args), 0)
        report.assert_called_once_with("direct")

    def test_agent_version_of_the_config_must_be_installed(self) -> None:
        (self.root / "exp.toml").write_text('[run]\nagent_version = "5"\n' + MODEL)
        plan = self.plan("--config", str(self.root / "exp.toml"))
        agent = mock.Mock(version=mock.Mock(return_value="6"))
        agent.name = "builtin"
        with self.assertRaisesRegex(DefinitionError, "needs version 5 of the agent builtin, but version 6 is installed"):
            cli.check_agent_version(plan, agent)
        cli.check_agent_version(cli.BatchPlan(plan.definitions, plan.models, plan.tasks, 1, 80, 20.0, "6"), agent)
        cli.check_agent_version(cli.BatchPlan(plan.definitions, plan.models, plan.tasks, 1, 80, 20.0), agent)

    def test_run_gives_the_batch_the_digest_of_the_config(self) -> None:
        config = self.root / "exp.toml"
        config.write_text('[run]\ntasks = "t1"\nmax_minutes = 5\n' + MODEL)
        args = cli.build_parser().parse_args(["run", "--config", str(config), "-q"])
        task = mock.Mock(id="t1", skip_reason="")
        with mock.patch.object(cli, "run_batch", return_value=0) as run, mock.patch.object(cli, "load_task", return_value=task):
            self.assertEqual(cli.run_models(args), 0)
        self.assertEqual(run.call_args.args[0], [task])
        self.assertEqual(run.call_args.args[-1], experiments.load_experiment(config).digest)

    def test_task_and_model_are_necessary_without_config(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "or --config"):
            self.plan("t1")
        with self.assertRaisesRegex(DefinitionError, "or --config"):
            self.plan("--model", "exp")


if __name__ == "__main__":
    unittest.main()
