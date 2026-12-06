"""Grade an ONNX export task: run ``export.py``, then check ``model.onnx``.

The same file serves both export tasks. ``spec.json`` in this folder holds what
differs: the number of classes and the batch size that the instruction does not name.
"""

import json
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch

sys.dont_write_bytecode = True
TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))

from reference_model import build_model  # noqa: E402

EXPORT_TIMEOUT_S = 300
INPUT_NAME = "input"
OUTPUT_NAME = "logits"
MIN_OPSET = 17
MAX_ABS_DIFF = 1e-4
IMAGE_SHAPE = (3, 224, 224)
NAMED_BATCHES = (1, 4)
CHECK_NAMES = (
    "export_runs",
    "onnx_checker",
    "io_names_and_types",
    "dynamic_batch_axis",
    "opset",
    "match_batch_1",
    "match_batch_4",
    "match_batch_other",
)


@dataclass(frozen=True)
class Spec:
    """Task-specific values."""

    num_classes: int
    other_batch: int


def run_export(workdir: Path) -> bool:
    """Delete an old model, run ``export.py`` and report whether ``model.onnx`` exists."""
    for old in workdir.glob("model.onnx*"):
        if old.is_file():
            old.unlink()
    if not (workdir / "export.py").is_file():
        print("export.py is missing")
        return False
    try:
        run = subprocess.run([sys.executable, "export.py"], cwd=workdir, capture_output=True, text=True, timeout=EXPORT_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        print(f"export.py: timeout after {EXPORT_TIMEOUT_S} s")
        return False
    print(f"export.py: exit {run.returncode}")
    if run.returncode != 0:
        print((run.stdout + run.stderr)[-2000:])
    return run.returncode == 0 and (workdir / "model.onnx").is_file()


def real_inputs(model: onnx.ModelProto) -> list[onnx.ValueInfoProto]:
    """Return the graph inputs that are not initializers."""
    initializers = {tensor.name for tensor in model.graph.initializer}
    return [value for value in model.graph.input if value.name not in initializers]


def has_contract_type(value: onnx.ValueInfoProto, name: str, rank: int) -> bool:
    """Check name, float32 element type and rank of a graph input or output."""
    tensor_type = value.type.tensor_type
    return value.name == name and tensor_type.elem_type == onnx.TensorProto.FLOAT and len(tensor_type.shape.dim) == rank


def check_io(model: onnx.ModelProto) -> bool:
    """One float32 input ``input`` of rank 4 and one float32 output ``logits`` of rank 2."""
    inputs, outputs = real_inputs(model), list(model.graph.output)
    if len(inputs) != 1 or len(outputs) != 1:
        return False
    return has_contract_type(inputs[0], INPUT_NAME, 4) and has_contract_type(outputs[0], OUTPUT_NAME, 2)


def batch_dim_is_dynamic(value: onnx.ValueInfoProto) -> bool:
    """Return True when the first dimension has no fixed size."""
    dims = value.type.tensor_type.shape.dim
    return len(dims) > 0 and not dims[0].HasField("dim_value")


def check_dynamic_batch(model: onnx.ModelProto) -> bool:
    """The first dimension of the input and of the output is not a fixed number."""
    inputs, outputs = real_inputs(model), list(model.graph.output)
    if len(inputs) != 1 or len(outputs) != 1:
        return False
    return batch_dim_is_dynamic(inputs[0]) and batch_dim_is_dynamic(outputs[0])


def check_opset(model: onnx.ModelProto) -> bool:
    """The opset of the default ONNX domain is at least MIN_OPSET."""
    versions = [entry.version for entry in model.opset_import if entry.domain in ("", "ai.onnx")]
    return len(versions) == 1 and versions[0] >= MIN_OPSET


def check_match(session: ort.InferenceSession, reference: torch.nn.Module, batch: int, num_classes: int) -> bool:
    """Compare ONNX Runtime with PyTorch on one seeded batch."""
    generator = torch.Generator().manual_seed(1000 + batch)
    images = torch.randn(batch, *IMAGE_SHAPE, generator=generator)
    with torch.no_grad():
        expected = reference(images).numpy()
    outputs = session.run(None, {session.get_inputs()[0].name: images.numpy()})
    actual = np.asarray(outputs[0])
    if actual.shape != (batch, num_classes) or actual.dtype != np.float32:
        print(f"batch {batch}: output has shape {actual.shape} and dtype {actual.dtype}")
        return False
    diff = float(np.abs(actual - expected).max())
    print(f"batch {batch}: max abs diff {diff:.3e}")
    return bool(np.isfinite(actual).all()) and diff <= MAX_ABS_DIFF


def guarded(name: str, check: Callable[[], bool]) -> bool:
    """Run one check; an exception is a failed check."""
    try:
        return bool(check())
    except Exception as error:  # noqa: BLE001
        print(f"{name}: {type(error).__name__}: {str(error)[:500]}")
        return False


def checker_passes(path: Path) -> bool:
    """Run the ONNX checker on the file, so that external data is found."""
    onnx.checker.check_model(str(path))
    return True


def grade(workdir: Path, spec: Spec) -> dict[str, bool]:
    """Compute all checks of the task."""
    checks = dict.fromkeys(CHECK_NAMES, False)
    checks["export_runs"] = run_export(workdir)
    path = workdir / "model.onnx"
    if not path.is_file():
        return checks
    checks["onnx_checker"] = guarded("onnx_checker", lambda: checker_passes(path))
    try:
        model = onnx.load(str(path), load_external_data=False)
    except Exception as error:  # noqa: BLE001
        print(f"cannot load model.onnx: {error}")
        return checks
    checks["io_names_and_types"] = guarded("io_names_and_types", lambda: check_io(model))
    checks["dynamic_batch_axis"] = guarded("dynamic_batch_axis", lambda: check_dynamic_batch(model))
    checks["opset"] = guarded("opset", lambda: check_opset(model))

    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    try:
        session = ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])
    except Exception as error:  # noqa: BLE001
        print(f"ONNX Runtime cannot load model.onnx: {str(error)[:500]}")
        return checks
    reference = build_model()
    for batch in NAMED_BATCHES:
        name = f"match_batch_{batch}"
        checks[name] = guarded(name, lambda batch=batch: check_match(session, reference, batch, spec.num_classes))
    checks["match_batch_other"] = guarded("match_batch_other", lambda: check_match(session, reference, spec.other_batch, spec.num_classes))
    return checks


def main() -> int:
    torch.set_num_threads(1)
    workdir = Path(sys.argv[1]).resolve()
    spec = Spec(**json.loads((TESTS / "spec.json").read_text()))
    checks = grade(workdir, spec)
    for name, passed in checks.items():
        print(f"{name}: {'pass' if passed else 'fail'}")
    result_file = os.environ.get("RESULT_FILE")
    if result_file:
        Path(result_file).write_text(json.dumps({"checks": checks}))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
