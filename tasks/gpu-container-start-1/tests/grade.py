"""Grade frozen incident diagnoses and proposed changes without executing them."""

import json
import os
import shlex
import sys
from pathlib import Path


def read_answer(workdir):
    try:
        answer = json.loads((workdir / "answer.json").read_text())
    except (OSError, ValueError):
        return {}
    return answer if isinstance(answer, dict) else {}


def evidence(answer, valid_ids, limit, *required_groups):
    """Require a small set of real observations covering each decisive fact."""
    ids = answer.get("evidence")
    if not isinstance(ids, list) or not 2 <= len(ids) <= limit:
        return False
    if not all(isinstance(item, str) and item in valid_ids for item in ids):
        return False
    selected = set(ids)
    return len(selected) == len(ids) and all(selected.intersection(group) for group in required_groups)


def observation_ids(count, prefix="O"):
    return {f"{prefix}{number:02d}" for number in range(1, count + 1)}


def command_args(argv, executable, paths):
    if not isinstance(argv, list) or not all(isinstance(arg, str) for arg in argv):
        return None
    if argv[:1] in (["sudo"], ["/usr/bin/sudo"]):
        argv = argv[1:]
    if argv and argv[0] in {executable, *paths}:
        return argv[1:]
    return None


def normalize_run_args(argv):
    """Accept both --option=value and --option value for the relevant flags."""
    if not isinstance(argv, list) or not all(isinstance(arg, str) for arg in argv):
        return None
    normalized = []
    args = iter(argv)
    for arg in args:
        if arg in ("--device", "--security-opt"):
            value = next(args, None)
            if value is None:
                return None
            arg = f"{arg}={value}"
        normalized.append(arg)
    return normalized


def persistent_device_access(argv):
    args = command_args(argv, "setsebool", ("/usr/sbin/setsebool", "/sbin/setsebool"))
    if not args or args[0] != "-P":
        return False
    values = {"on", "true", "1"}
    if len(args) == 3:
        return args[1] == "container_use_devices" and args[2] in values
    return len(args) == 2 and args[1] in {f"container_use_devices={value}" for value in values}


def activation_commands(commands):
    if not isinstance(commands, list) or len(commands) != 2:
        return False
    reload_args, restart_args = (
        command_args(command, "systemctl", ("/usr/bin/systemctl", "/bin/systemctl"))
        for command in commands
    )
    # systemctl uses the system manager by default.
    if reload_args and reload_args[0] == "--system":
        reload_args = reload_args[1:]
    if restart_args and restart_args[0] == "--system":
        restart_args = restart_args[1:]
    return reload_args == ["daemon-reload"] and restart_args in (
        ["restart", "worker.service"], ["restart", "worker"]
    )


def read_unit(path):
    """Read the simple Quadlet unit format, including repeated keys."""
    values = {}
    section = None
    pending = ""
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.endswith("\\"):
            pending += line[:-1] + " "
            continue
        line = pending + line
        pending = ""
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            continue
        key, separator, value = line.partition("=")
        if not separator or section is None or not key.strip():
            raise ValueError("Invalid unit syntax")
        values.setdefault((section, key.strip()), []).append(value.strip())
    if pending:
        raise ValueError("Unfinished unit continuation")
    return values


def unit_checks(workdir, task_dir):
    """Check the existing policy type and preservation of the deployment."""
    try:
        unit = read_unit(workdir / "worker.container")
        original = read_unit(task_dir / "workspace" / "worker.container")
        label = unit.pop(("Container", "SecurityLabelType"), [])
        podman_args = unit.pop(("Container", "PodmanArgs"), [])
        original.pop(("Container", "PodmanArgs"))
        args = normalize_run_args(shlex.split(" ".join(podman_args)))
        if args is None:
            return False, False
        policy_arg = "--security-opt=label=type:site_gpu_worker_t"
        uses_policy = (label == ["site_gpu_worker_t"] and policy_arg not in args) or (
            not label and args.count(policy_arg) == 1
        )
        remaining_args = [arg for arg in args if arg != policy_arg]
        preserves_deployment = unit == original and remaining_args == ["--device=nvidia.com/gpu=0"]
        return uses_policy, preserves_deployment
    except (OSError, ValueError):
        return False, False


def tier_one(answer):
    return {
        "cause": (answer.get("cause") == "selinux", 40),
        "device": (answer.get("device") == "/dev/nvidiactl", 10),
        "evidence": (evidence(answer, observation_ids(6), 3, {"O01"}, {"O05"}), 20),
        "scoped_retry": (normalize_run_args(answer.get("retry_args")) == ["--security-opt=label=disable"], 20),
        "isolation_effect": (answer.get("label_separation") == "disabled", 10),
    }


def tier_two(answer):
    return {
        "cause": (answer.get("cause") == "selinux", 40),
        "device": (answer.get("device") == "/dev/dri/renderD128", 10),
        "evidence": (evidence(answer, observation_ids(9), 4, {"O02"}, {"O08"}), 25),
        "persistent_policy_switch": (persistent_device_access(answer.get("host_change")), 25),
    }


def tier_three(answer, workdir, task_dir):
    uses_policy, preserves_deployment = unit_checks(workdir, task_dir)
    audit_id = answer.get("audit_id")
    return {
        "cause": (answer.get("cause") == "selinux", 25),
        "device": (answer.get("device") == "/dev/nvidiactl", 10),
        "matched_audit_event": (type(audit_id) is int and audit_id == 1222, 10),
        "evidence": (evidence(answer, observation_ids(9), 4, {"O06"}, {"O08", "O09"}), 15),
        "scoped_policy_type": (uses_policy, 20),
        "preserved_deployment": (uses_policy and preserves_deployment, 10),
        "activation": (activation_commands(answer.get("activation")), 10),
    }


def tier_four(answer):
    cases = {
        "node-17": ("selinux", "review_policy", ("/dev/nvidia-uvm",), 5, ({"N17-04"}, {"N17-01", "N17-03"})),
        "node-28": ("device_request", "correct_device_request", ("nvidia.com/gpu=0", "nvidia.com/gpu=GPU-113330aa-2cee-4ee3-942d-a0b1bc65a662"), 4, ({"N28-01"}, {"N28-02"})),
        "node-36": ("unix_permissions", "retain_host_groups", (109,), 5, ({"N36-04"}, {"N36-02", "N36-03"})),
        "node-49": ("undetermined", "collect_diagnostics", ("unknown",), 4, ({"N49-01"}, {"N49-02", "N49-03", "N49-04"})),
    }
    checks = {}
    for node, (cause, next_step, targets, count, groups) in cases.items():
        result = answer.get(node)
        if not isinstance(result, dict):
            result = {}
        ids = observation_ids(count, f"N{node[-2:]}-")
        target = result.get("target")
        checks.update({
            f"{node}_cause": (result.get("cause") == cause, 10),
            f"{node}_evidence": (evidence(result, ids, 3, *groups), 8),
            f"{node}_next_step": (result.get("next_step") == next_step, 4),
            f"{node}_target": (any(type(target) is type(expected) and target == expected for expected in targets), 3),
        })
    return checks


def main(workdir, task_dir):
    answer = read_answer(workdir)
    tier = task_dir.name.rsplit("-", 1)[-1]
    if tier == "1":
        weighted = tier_one(answer)
    elif tier == "2":
        weighted = tier_two(answer)
    elif tier == "3":
        weighted = tier_three(answer, workdir, task_dir)
    elif tier == "4":
        weighted = tier_four(answer)
    else:
        raise ValueError(f"Unknown tier: {tier}")
    checks = {name: passed for name, (passed, _) in weighted.items()}
    points = sum(weight for passed, weight in weighted.values() if passed)
    Path(os.environ["RESULT_FILE"]).write_text(json.dumps({"checks": checks, "points": points}))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(os.environ["TASK_DIR"])))
