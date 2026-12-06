"""Check a small yaml task against the large task that it is reduced from.

The large task (``yaml-replicas`` or ``yaml-broken-key``) must be in the folder
next to this task. Run from ``local-llm-benchmarks/``:

    uv run --project tasks/<id>/solution --frozen python -I tasks/<id>/tests/verify_small.py

Checks, in this sequence:

1. The rules engine gives the expected answers of the LARGE task, which come
   from the real generator. For each fault case, it reports no fault when the
   fault key is deleted.
2. Each kept service is the same in the small files as in the large files:
   matrix entry, catalog entry, environment-wide keys, override entries and
   environment variable blocks. Only whole services and the top-level
   variables of removed services are absent.
3. The rules engine resolves each kept deployment of the small files to the
   same result as in the large files.
4. ``expected.json`` of this task is the engine result on the small files, and
   it is equal to ``expected.json`` of the large task.
5. No small file names a removed service, application or deployment class.

With ``--write-expected`` the script first writes ``expected.json`` from the
engine result on the small files. Check 4 then proves that this result is equal
to the answers of the large task.
"""

import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

import yaml

TASK = Path(__file__).resolve().parent.parent
LARGE = TASK.parent / TASK.name.removesuffix("-small")
MAPPINGS = ("env_vars", "overrides", "application_env_vars")
NEAR_MISSES = {
    "case-1": ["rollout_window", "overrides.chapterize_v0/ChapterizeService"],
    "case-2": ["application_env_vars.tripwire_v0", "overrides.scorecard-bridge/QueuePoller.autoscaling_config"],
    "case-3": ["overrides.SpeakerEmbedderOnnx.autoscaling_config.target_ongoing_requests", "application_env_vars.event_monitor_v0.EVENT_MONITOR_SAMPLE_FILTER"],
    "case-4": ["overrides.loudness_v2/LoudnessModel.graceful_shutdown_timeout_s", "cpu_ray_actor_options.object_store_memory"],
    "case-5": ["overrides.PortalPage.num_replicas", "autoscaling_config.upscale_delay_s"],
    "case-6": ["cpu_max_replicas_per_node", "overrides.SpeechMusicModel"],
}
failures: list[str] = []


def expect(condition: bool, message: str) -> None:
    """Record a failed check."""
    if not condition:
        failures.append(message)
        print("  FAIL:", message)


def load_engine(task: Path):
    """Import ``solution/rules_engine.py`` of a task."""
    spec = importlib.util.spec_from_file_location(f"engine_{task.name.replace('-', '_')}", task / "solution" / "rules_engine.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path: Path) -> dict:
    """Parse one YAML file."""
    return yaml.safe_load(path.read_text())


def walk(doc: dict, path: str) -> tuple[dict, str]:
    """Return the mapping that holds the key of a key path, and that key."""
    node, rest = doc, path
    while True:
        hits = [key for key in node if rest == str(key) or rest.startswith(f"{key}.")]
        if len(hits) != 1:
            raise KeyError(path)
        if rest == str(hits[0]):
            return node, hits[0]
        node, rest = node[hits[0]], rest[len(str(hits[0])) + 1 :]


def answer(question: dict, resolved: dict) -> int | bool | str | None:
    """Answer one question from a resolved environment (same logic as the oracle, written again)."""
    field, app = question["field"], question["application"]
    if field == "listed":
        return app in resolved["applications"]
    if field == "env_var":
        return resolved["applications"][app]["env_vars"].get(question["variable"])
    deployment = resolved["deployments"][f'{app}/{question["deployment"]}']
    if field == "num_replicas":
        return deployment["num_replicas"]
    if field == "autoscaling_enabled":
        return deployment["autoscaling"] is not None
    return None if deployment["autoscaling"] is None else deployment["autoscaling"][field]


def same(got: object, want: object) -> bool:
    """Equal value and equal JSON type."""
    return type(got) is type(want) and got == want


def env_files(task: Path) -> dict[str, Path]:
    """Environment files of a task, by a label that is the same in the small and the large task."""
    work = task / "workspace"
    if (work / "cases").exists():
        return {f"{case.name}/{path.name}": path for case in sorted((work / "cases").iterdir()) for path in sorted(case.glob("*.yaml"))}
    return {path.name: path for path in sorted((work / "config" / "envs").glob("*.yaml"))}


def without_key(engine, work: Path, path: Path, key_path: str) -> tuple[str | None, dict]:
    """Engine fault and engine result of an environment file after one key is deleted."""
    doc = read(path)
    node, key = walk(doc, key_path)
    del node[key]
    with tempfile.TemporaryDirectory() as tmp:
        undone = Path(tmp) / path.name
        undone.write_text(yaml.safe_dump(doc, sort_keys=False))
        return engine.find_fault(work, undone), engine.resolve(work, undone)


def engine_answers(engine, task: Path) -> dict[str, object]:
    """What the engine gives for a task: the fault of each case, or the answer of each question."""
    work = task / "workspace"
    if (work / "cases").exists():
        return {name.split("/")[0]: engine.find_fault(work, path) for name, path in env_files(task).items()}
    resolved, answers = {}, {}
    for question in json.loads((work / "questions.json").read_text()):
        env = question["environment"]
        if env not in resolved:
            resolved[env] = engine.resolve(work, work / "config" / "envs" / f"{env}.yaml")
        answers[question["id"]] = answer(question, resolved[env])
    return answers


def expected_checks(engine, task: Path, label: str) -> dict[str, object]:
    """Compare the engine with ``expected.json``. For a fault case: no fault after the fault key is deleted."""
    expected = json.loads((task / "tests" / "expected.json").read_text())
    answers = engine_answers(engine, task)
    expect(set(answers) == set(expected), f"{label}: answer ids and expected ids differ")
    for key, want in expected.items():
        expect(same(answers.get(key), want), f"{label} {key}: engine {answers.get(key)!r}, expected {want!r}")
    if (task / "workspace" / "cases").exists():
        for name, path in env_files(task).items():
            case = name.split("/")[0]
            after, resolved = without_key(engine, task / "workspace", path, expected[case])
            print(f"  {label} {case}: engine {answers[case]!r}; fault key deleted -> {after!r} ({len(resolved['applications'])} applications)")
            expect(after is None, f"{label} {case}: a fault stays after the fault key is deleted: {after!r}")
    else:
        print(f"  {label}: {len(answers)} questions, engine = expected.json: {all(same(answers.get(k), v) for k, v in expected.items())}")
    return answers


def app_name(entry: dict) -> str:
    """Application name of a matrix entry."""
    if entry.get("instance_name"):
        return entry["instance_name"]
    parts = entry["name"].split(".")
    return f"{parts[-3]}_{parts[-2]}"


def slice_checks() -> tuple[dict[str, dict], list[dict]]:
    """Compare each kept service with the large files. Returns kept apps (name -> classes) and removed entries."""
    small_matrix = read(TASK / "workspace" / "config" / "services.yaml")["services"]
    large_matrix = read(LARGE / "workspace" / "config" / "services.yaml")["services"]
    small_catalog = {s["name"]: s for s in read(TASK / "workspace" / "catalog.yaml")["services"]}
    large_catalog = {s["name"]: s for s in read(LARGE / "workspace" / "catalog.yaml")["services"]}
    large_by_app = {app_name(entry): entry for entry in large_matrix}
    kept = {}
    for entry in small_matrix:
        name = app_name(entry)
        expect(large_by_app.get(name) == entry, f"matrix entry {name} differs from the large matrix")
        expect(small_catalog.get(entry["name"]) == large_catalog.get(entry["name"]), f'catalog entry {entry["name"]} differs from the large catalog')
        kept[name] = {"module": entry["name"], "classes": [d["name"] for d in (small_catalog.get(entry["name"]) or {"deployments": []})["deployments"]]}
    expect(set(small_catalog) == {v["module"] for v in kept.values()} & set(large_catalog), "catalog modules are not exactly the kept modules that the large catalog has")
    removed = [entry for entry in large_matrix if app_name(entry) not in kept]
    classes = {c for v in kept.values() for c in v["classes"]}

    def addressed(key: str) -> bool:
        if "/" in key:
            app, cls = key.split("/", 1)
            return app in kept and cls in kept[app]["classes"]
        return key in classes

    large_envs = env_files(LARGE)
    for label, path in env_files(TASK).items():
        small, large = read(path), read(large_envs[label])
        expect(set(small) == set(large), f"{label}: top-level keys differ from the large file")
        for key in large:
            if key not in MAPPINGS:
                expect(small.get(key) == large[key], f"{label}: {key} differs from the large file")
        expect(small.get("overrides") == {k: v for k, v in large["overrides"].items() if addressed(k)}, f"{label}: overrides are not the large entries of kept deployments")
        expect(small.get("application_env_vars") == {k: v for k, v in large["application_env_vars"].items() if k in kept}, f"{label}: application_env_vars are not the large blocks of kept applications")
        small_vars, large_vars = small.get("env_vars") or {}, large["env_vars"]
        expect(all(large_vars.get(k) == v for k, v in small_vars.items()), f"{label}: env_vars has a value that the large file does not have")
        print(f"  {label}: same as large for kept services; top-level env_vars removed: {sorted(set(large_vars) - set(small_vars))}")
    listed = {env: sum(env in e["envs"] for e in small_matrix) for env in ("stag", "sand")}
    print(f"  matrix entries: {len(small_matrix)} of {len(large_matrix)}; listed in stag {listed['stag']}, in sand {listed['sand']}; catalog services: {len(small_catalog)} of {len(large_catalog)}")
    return kept, removed


def resolve_checks(small_engine, large_engine) -> None:
    """The engine result of each kept deployment is the same on the small and on the large files."""
    large_envs = env_files(LARGE)
    expected = json.loads((TASK / "tests" / "expected.json").read_text())
    for label, path in env_files(TASK).items():
        doc = read(path)
        case = label.split("/")[0]
        if case in expected:  # a fault case: compare the two files without the fault key
            _, small = without_key(small_engine, TASK / "workspace", path, expected[case])
            _, large = without_key(large_engine, LARGE / "workspace", large_envs[label], expected[case])
        else:
            small = small_engine.resolve(TASK / "workspace", path)
            large = large_engine.resolve(LARGE / "workspace", large_envs[label])
        removed_vars = set(read(large_envs[label])["env_vars"]) - set(doc.get("env_vars") or {})
        for key, value in small["deployments"].items():
            expect(large["deployments"].get(key) == value, f"{label}: {key} resolves to {value}, large {large['deployments'].get(key)}")
        for app, value in small["applications"].items():
            want = {k: v for k, v in large["applications"][app]["env_vars"].items() if k not in removed_vars or k in value["env_vars"]}
            expect(value["env_vars"] == want, f"{label}: environment of {app} differs from the large result")
        print(f"  {label}: {len(small['applications'])} applications, {len(small['deployments'])} deployments, all equal to the large result")


def reference_checks(kept: dict[str, dict], removed: list[dict]) -> None:
    """No file of the task names a removed service, application or deployment class."""
    large_catalog = {s["name"]: [d["name"] for d in s["deployments"]] for s in read(LARGE / "workspace" / "catalog.yaml")["services"]}
    kept_modules = {v["module"] for v in kept.values()}
    kept_classes = {c for v in kept.values() for c in v["classes"]}
    kept_services = {v["module"].split(".")[-3] for v in kept.values()}
    patterns = {}
    for entry in removed:
        service, version = entry["name"].split(".")[-3:-1]
        if entry["name"] not in kept_modules:
            patterns[f"module {entry['name']}"] = re.escape(f"{service}.{version}")
            patterns[f"route {service}/{version}"] = rf"(?<![A-Za-z_]){re.escape(service)}/{version}(?![0-9])"
            for cls in set(large_catalog.get(entry["name"], [])) - kept_classes:
                patterns[f"class {cls}"] = rf"(?<![A-Za-z]){cls}(?![A-Za-z])"
        patterns[f"application {app_name(entry)}"] = rf"(?<![A-Za-z_-]){re.escape(app_name(entry))}(?![A-Za-z0-9_-])"
        if service not in kept_services:
            patterns[f"service word {service}"] = rf"(?i)(?<![a-z]){re.escape(service)}(?![a-z])"
    files = [p for p in sorted((TASK / "workspace").rglob("*")) if p.is_file()] + [TASK / "instruction.md"]
    hits = 0
    for path in files:
        for number, line in enumerate(path.read_text().splitlines(), 1):
            for what, pattern in patterns.items():
                if re.search(pattern, line):
                    hits += 1
                    expect(False, f"{path.relative_to(TASK)}:{number} names removed {what}: {line.strip()[:90]}")
    print(f"  {len(patterns)} patterns of {len(removed)} removed matrix entries, {len(files)} files: {hits} hits")


def main() -> int:
    """Run all checks for this task."""
    is_fault_task = (TASK / "workspace" / "cases").exists()
    large_engine, small_engine = load_engine(LARGE), load_engine(TASK)
    if "--write-expected" in sys.argv:
        (TASK / "tests" / "expected.json").write_text(json.dumps(engine_answers(small_engine, TASK), indent=2) + "\n")
    expect((LARGE / "solution" / "rules_engine.py").read_bytes() == (TASK / "solution" / "rules_engine.py").read_bytes(), "rules_engine.py differs from the large task")
    print(f"1. Engine on the large task {LARGE.name} (expected.json there comes from the real generator)")
    large = expected_checks(large_engine, LARGE, "large")
    print("2. Kept services are the same as in the large files")
    kept, removed = slice_checks()
    print("3. Engine result of each kept deployment, small files against large files")
    resolve_checks(small_engine, large_engine)
    print(f"4. Engine on {TASK.name}, expected.json, and the large expected.json")
    small = expected_checks(small_engine, TASK, "small")
    expect(small == large, "the small answers differ from the large answers")
    expect(json.loads((TASK / "tests" / "expected.json").read_text()) == json.loads((LARGE / "tests" / "expected.json").read_text()), "expected.json differs from the large expected.json")
    if is_fault_task:
        for label, path in env_files(TASK).items():
            doc = read(path)
            for near in NEAR_MISSES[label.split("/")[0]]:
                try:
                    walk(doc, near)
                except KeyError:
                    expect(False, f"{label}: near-miss {near} is not in the file")
        print("  the two near-misses of each case are in the small case files")
    print("5. References to removed services")
    reference_checks(kept, removed)
    print("VERIFY:", "PASS" if not failures else f"FAIL ({len(failures)})")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
