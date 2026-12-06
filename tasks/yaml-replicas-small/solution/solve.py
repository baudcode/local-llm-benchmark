"""Reference solution of the yaml-replicas-small task.

Derives every answer from the files of the work folder with ``rules_engine``,
an implementation of ``RULES.md``. It does not read the expected answers.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rules_engine import resolve  # noqa: E402


def answer(question: dict, resolved: dict) -> int | bool | str | None:
    """Answer one question from the resolved configuration of its environment."""
    field = question["field"]
    application = question["application"]
    if field == "listed":
        return application in resolved["applications"]
    if field == "env_var":
        return resolved["applications"][application]["env_vars"].get(question["variable"])
    deployment = resolved["deployments"][f'{application}/{question["deployment"]}']
    if field == "num_replicas":
        return deployment["num_replicas"]
    if field == "autoscaling_enabled":
        return deployment["autoscaling"] is not None
    if deployment["autoscaling"] is None:
        return None
    return deployment["autoscaling"][field]


def main() -> None:
    """Write answers.json into the work folder given on the command line."""
    workdir = Path(sys.argv[1])
    questions = json.loads((workdir / "questions.json").read_text())
    resolved = {}
    answers = {}
    for question in questions:
        env = question["environment"]
        if env not in resolved:
            resolved[env] = resolve(workdir, workdir / "config" / "envs" / f"{env}.yaml")
        answers[question["id"]] = answer(question, resolved[env])
    (workdir / "answers.json").write_text(json.dumps(answers, indent=2) + "\n")


if __name__ == "__main__":
    main()
