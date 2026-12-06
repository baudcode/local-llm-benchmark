"""Hidden parity test: the Rust ``warp_with_coordinates`` against ``reference.warp``.

Usage: test_parity.py <library> <result-file>

``reference.py`` must be importable (the grader copies the task's own copy).
"""

import ctypes
import json
import sys
from dataclasses import dataclass, field

import numpy as np

import reference

GUARD = 64
GUARD_BYTE = 0xA5
STANDARD_SIZES = [(32, 64), (16, 32)]
ODD_SIZES = [(20, 64), (17, 30), (48, 24), (2, 4), (1, 2)]
FIXED_PRY = [[5, 4, 0], [10, -7, 20], [40, 30, 170]]
POLE_PRY = [[90, 0, 0], [-90, 0, 0], [0, 90, 0], [0, -90, 0], [89, 0, 0], [1, 0, 0], [0, 1.5, 0], [-2, 1, 0], [180, 0, 0]]
SEAM_PRY = [[0, 0, 180], [0, 0, 90], [0, 0, -90], [0, 0, 179], [0, 0, 0.7]]


@dataclass
class Check:
    """Outcome of one named group of cases."""

    cases: int = 0
    failed: int = 0
    examples: list[str] = field(default_factory=list)

    def record(self, ok: bool, label: str) -> None:
        """Count one case and keep the first failing labels for the log."""
        self.cases += 1
        if ok:
            return
        self.failed += 1
        if len(self.examples) < 5:
            self.examples.append(label)

    @property
    def passed(self) -> bool:
        """A group passes when it ran at least one case and none failed."""
        return self.cases > 0 and self.failed == 0


def load(path: str) -> ctypes.CDLL:
    """Load the library and declare the C signature."""
    lib = ctypes.CDLL(path)
    lib.warp_with_coordinates.argtypes = [
        ctypes.POINTER(ctypes.c_uint8),
        ctypes.c_size_t,
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_uint8),
    ]
    lib.warp_with_coordinates.restype = ctypes.c_int32
    return lib


def rust_warp(lib: ctypes.CDLL, image: np.ndarray, px: np.ndarray, py: np.ndarray) -> tuple[np.ndarray, bool]:
    """Call the Rust function.

    Returns:
        The output image, and whether the call kept its contract: status 0,
        inputs unchanged and no write outside the output buffer.
    """
    height, width = image.shape[:2]
    image_c = np.ascontiguousarray(image, dtype=np.uint8)
    px_c = np.ascontiguousarray(px, dtype=np.float64)
    py_c = np.ascontiguousarray(py, dtype=np.float64)
    copies = (image_c.copy(), px_c.copy(), py_c.copy())
    size = height * width * 3
    buffer = np.full(size + 2 * GUARD, GUARD_BYTE, dtype=np.uint8)
    out = buffer[GUARD:GUARD + size]
    status = lib.warp_with_coordinates(
        image_c.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        height,
        width,
        px_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        py_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        out.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
    )
    guards_intact = bool((buffer[:GUARD] == GUARD_BYTE).all() and (buffer[GUARD + size:] == GUARD_BYTE).all())
    inputs_intact = all(np.array_equal(a, b) for a, b in zip((image_c, px_c, py_c), copies))
    return out.reshape(height, width, 3).copy(), status == 0 and guards_intact and inputs_intact


def rotations() -> list[tuple[str, str, np.ndarray]]:
    """Named rotation matrices as (group, label, matrix)."""
    rng = np.random.default_rng(20261204)
    result = [("identity", "eye", np.eye(3))]
    result += [("fixed", f"pry{pry}", reference.pry_to_r_mat(pry)) for pry in FIXED_PRY]
    result += [("poles", f"pry{pry}", reference.pry_to_r_mat(pry)) for pry in POLE_PRY]
    result += [("seam", f"pry{pry}", reference.pry_to_r_mat(pry)) for pry in SEAM_PRY]
    result.append(("seam", "diag(-1,-1,1)", np.diag([-1.0, -1.0, 1.0])))
    for index in range(24):
        pry = rng.uniform(-180, 180, 3)
        result.append(("seeded", f"random{index}", reference.pry_to_r_mat(pry)))
    for index in range(8):
        pry = np.append(rng.uniform(-3, 3, 2), rng.uniform(-180, 180))
        result.append(("poles", f"tilt{index}", reference.pry_to_r_mat(pry)))
    return result


def checkerboard(height: int, width: int, cell: int) -> np.ndarray:
    """Black and white checkerboard with square cells."""
    rows, cols = np.indices((height, width))
    board = ((rows // cell + cols // cell) % 2 * 255).astype(np.uint8)
    return np.repeat(board[..., None], 3, axis=2)


def images(height: int, width: int) -> list[tuple[str, str, np.ndarray]]:
    """Test panoramas as (kind, label, image)."""
    rng = np.random.default_rng(1000 * height + width)
    result = [("random", f"random{seed}", rng.integers(0, 256, (height, width, 3), dtype=np.uint8)) for seed in range(2)]
    for value in (255, 127, 1, int(rng.integers(2, 254)), int(rng.integers(2, 254))):
        result.append(("constant", f"constant{value}", np.full((height, width, 3), value, dtype=np.uint8)))
    colour = np.array([10, 200, 77], dtype=np.uint8)
    result.append(("constant", "constant_rgb", np.broadcast_to(colour, (height, width, 3)).copy()))
    result += [("checkerboard", f"checkerboard{cell}", checkerboard(height, width, cell)) for cell in (1, 4)]
    return result


def main() -> int:
    """Run all cases and write the per-check results."""
    lib = load(sys.argv[1])
    result_file = sys.argv[2]
    names = ["contract", "parity_random", "parity_constant", "parity_checkerboard", "parity_identity", "parity_poles", "parity_seam", "parity_odd_sizes"]
    checks = {name: Check() for name in names}
    for height, width in STANDARD_SIZES + ODD_SIZES:
        odd = (height, width) in ODD_SIZES
        for group, rotation_label, matrix in rotations():
            px, py = reference.rotation_coordinates(height, width, matrix)
            for kind, image_label, image in images(height, width):
                expected = reference.warp(image, px, py)
                actual, contract_ok = rust_warp(lib, image, px, py)
                equal = np.array_equal(actual, expected)
                differ = int((actual != expected).any(axis=-1).sum())
                label = f"{height}x{width} {rotation_label} {image_label}: {differ} of {height * width} pixels differ"
                checks["contract"].record(contract_ok, label)
                checks["parity_odd_sizes" if odd else f"parity_{kind}"].record(equal, label)
                if not odd and group in ("identity", "poles", "seam"):
                    checks[f"parity_{group}"].record(equal, label)
    for name, check in checks.items():
        print(f"{name}: {check.cases - check.failed}/{check.cases} cases pass")
        for example in check.examples:
            print(f"  failed: {example}")
    with open(result_file, "w") as handle:
        json.dump({"checks": {"build": True, **{name: check.passed for name, check in checks.items()}}}, handle)
    return 0 if all(check.passed for check in checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
