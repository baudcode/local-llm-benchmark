"""Reference implementation of RULES.md, written from the rules text alone.

It reads only the files an agent gets: config/services.yaml, catalog.yaml and
one environment file. `resolve` returns what the generator would emit for every
deployment; `find_fault` returns the key path that makes generation fail.
"""

from fractions import Fraction
from math import ceil
from pathlib import Path

import yaml

AUTOSCALING_KEYS = {
    "target_ongoing_requests": "int", "min_replicas": "int", "max_replicas": "int", "replicas": "int_or_str",
    "metrics_interval_s": "int", "look_back_period_s": "int", "upscale_delay_s": "num>=0",
    "downscale_delay_s": "num>=0", "policy": "map",
}
ACCELERATORS = {"V100", "A10G", "L4", "L40S", "A100", "H100", "RTX_5070_TI", "RTX_4090", "RTX_3090",
                "A100-40G", "A100-80G", "C5_XLARGE", "cpu", "gpu"}


def app_name(entry: dict) -> str:
    """Application name of one matrix entry."""
    if entry.get("instance_name"):
        return entry["instance_name"]
    parts = entry["name"].split(".")
    return f"{parts[-3]}_{parts[-2]}"


def listed_apps(root: Path, env: str) -> list[dict]:
    """Matrix entries listed in `env`, with their application name and deployments."""
    matrix = yaml.safe_load((root / "config" / "services.yaml").read_text())["services"]
    catalog = {s["name"]: s["deployments"] for s in yaml.safe_load((root / "catalog.yaml").read_text())["services"]}
    apps = []
    for entry in matrix:
        if env in entry.get("envs", {}):
            apps.append({"app": app_name(entry), "value": entry["envs"][env], "entry": entry,
                         "deployments": catalog[entry["name"]]})
    return apps


def _merge(bare: dict | None, scoped: dict | None) -> dict:
    merged = dict(bare or {})
    for key, value in (scoped or {}).items():
        if key in ("autoscaling_config", "ray_actor_options") and isinstance(merged.get(key), dict) and isinstance(value, dict):
            merged[key] = {**merged[key], **value}
        else:
            merged[key] = value
    return merged


def _scale(value: int, multiplier: Fraction) -> int:
    return max(1, ceil(Fraction(value) * multiplier))


def resolve(root: Path, env_file: Path) -> dict:
    """Resolve every deployment of every application listed in the environment."""
    env = yaml.safe_load(env_file.read_text())
    multiplier = Fraction(str(env.get("traffic_multiplier", 1.0)))
    overrides = env.get("overrides") or {}
    env_auto = env.get("autoscaling_config") or {}
    result = {"applications": {}, "deployments": {}}
    for app in listed_apps(root, env_file.stem):
        env_vars = {**(env.get("env_vars") or {}),
                    **((app["entry"].get("runtime_env") or {}).get("env_vars") or {}),
                    **((env.get("application_env_vars") or {}).get(app["app"]) or {})}
        result["applications"][app["app"]] = {"env_vars": env_vars}
        for dep in app["deployments"]:
            entry = _merge(overrides.get(dep["name"]), overrides.get(f'{app["app"]}/{dep["name"]}'))
            requested = entry["num_replicas"] if entry.get("num_replicas") is not None else app["value"]
            declared = dep.get("autoscaling_config")
            parked = requested == 0
            if requested != "auto" and not parked:
                final = {"num_replicas": int(requested), "autoscaling": None}
            elif declared is None and not parked:
                final = {"num_replicas": dep["num_replicas"], "autoscaling": None}
            else:
                base = declared or {"target_ongoing_requests": 1, "min_replicas": 0, "max_replicas": 1}
                auto = {
                    "target_ongoing_requests": _scale(base["target_ongoing_requests"], multiplier),
                    "min_replicas": 0 if base["min_replicas"] == 0 else _scale(base["min_replicas"], multiplier),
                    "max_replicas": _scale(base["max_replicas"], multiplier),
                }
                for layer in (env_auto, entry.get("autoscaling_config") or {}):
                    for key in auto:
                        if layer.get(key) is not None:
                            auto[key] = int(layer[key])
                if parked:
                    auto["min_replicas"] = 0
                final = {"num_replicas": "auto", "autoscaling": auto}
            result["deployments"][f'{app["app"]}/{dep["name"]}'] = final
    return result


def _is_int(value) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return value.is_integer()
    return isinstance(value, str) and value.strip().lstrip("+-").isdigit()


def _is_num(value) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return True
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return isinstance(value, str)


def _check_autoscaling(block, path: str) -> str | None:
    if block is None:
        return None
    if not isinstance(block, dict):
        return path
    for key, value in block.items():
        kind = AUTOSCALING_KEYS.get(key)
        if kind is None:
            return f"{path}.{key}"
        if value is None:
            continue
        bad = (
            (kind == "int" and not _is_int(value))
            or (kind == "num>=0" and (not _is_num(value) or float(value) < 0))
            or (kind == "map" and not isinstance(value, dict))
            or (kind == "int_or_str" and not (_is_int(value) or isinstance(value, str)))
        )
        if bad:
            return f"{path}.{key}"
    return None


def _check_env_map(block, path: str) -> str | None:
    if block is None:
        return None
    if not isinstance(block, dict):
        return path
    for key, value in block.items():
        if not isinstance(value, str):
            return f"{path}.{key}"
    return None


def find_fault(root: Path, env_file: Path) -> str | None:
    """Key path of the one key that makes generation fail, or None."""
    env = yaml.safe_load(env_file.read_text())
    apps = listed_apps(root, env_file.stem)

    if "traffic_multiplier" in env and not _is_num(env["traffic_multiplier"]):
        return "traffic_multiplier"
    if env.get("health_check_timeout_s") is not None and not _is_int(env["health_check_timeout_s"]):
        return "health_check_timeout_s"
    if env.get("accelerator") is not None and env["accelerator"] not in ACCELERATORS:
        return "accelerator"
    limit = env.get("cpu_max_replicas_per_node")
    if limit is not None and not (_is_int(limit) and 1 <= int(limit) <= 100):
        return "cpu_max_replicas_per_node"
    if env.get("num_replicas") is not None and not (_is_int(env["num_replicas"]) or env["num_replicas"] == "auto"):
        return "num_replicas"
    fault = _check_autoscaling(env.get("autoscaling_config"), "autoscaling_config")
    if fault:
        return fault
    fault = _check_env_map(env.get("env_vars"), "env_vars")
    if fault:
        return fault

    names = {a["app"] for a in apps}
    for name, block in (env.get("application_env_vars") or {}).items():
        fault = _check_env_map(block, f"application_env_vars.{name}")
        if fault:
            return fault
    for name in env.get("application_env_vars") or {}:
        if name not in names:
            return f"application_env_vars.{name}"

    addressable = set()
    for app in apps:
        for dep in app["deployments"]:
            addressable.update((dep["name"], f'{app["app"]}/{dep["name"]}'))
    for key, entry in (env.get("overrides") or {}).items():
        entry = entry or {}
        path = f"overrides.{key}"
        replicas = entry.get("num_replicas")
        if replicas is not None and not (_is_int(replicas) or replicas == "auto"):
            return f"{path}.num_replicas"
        ongoing = entry.get("max_ongoing_requests")
        if ongoing is not None and not (_is_int(ongoing) and int(ongoing) >= 1):
            return f"{path}.max_ongoing_requests"
        if entry.get("ray_actor_options") is not None and not isinstance(entry["ray_actor_options"], dict):
            return f"{path}.ray_actor_options"
        fault = _check_autoscaling(entry.get("autoscaling_config"), f"{path}.autoscaling_config")
        if fault:
            return fault
    for key in env.get("overrides") or {}:
        if key not in addressable:
            return f"overrides.{key}"
    return None
