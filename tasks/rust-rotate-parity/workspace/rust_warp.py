"""Call the Rust library from Python (ctypes + NumPy).

Build the library first: ``cargo build --release``.
"""

import ctypes
import sys
from pathlib import Path

import numpy as np

_SUFFIX = {"darwin": "dylib", "win32": "dll"}.get(sys.platform, "so")
_PREFIX = "" if sys.platform == "win32" else "lib"
DEFAULT_LIBRARY = Path(__file__).parent / "target" / "release" / f"{_PREFIX}rotate_parity.{_SUFFIX}"


def load(path=DEFAULT_LIBRARY):
    """Load the library and declare the signature of ``warp_with_coordinates``."""
    lib = ctypes.CDLL(str(path))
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


def warp(lib, image, Px, Py):
    """Run the Rust ``warp_with_coordinates`` with the arguments of ``reference.warp``."""
    image = np.ascontiguousarray(image[..., :3], dtype=np.uint8)
    height, width = image.shape[:2]
    px = np.ascontiguousarray(Px, dtype=np.float64)
    py = np.ascontiguousarray(Py, dtype=np.float64)
    out = np.empty((height, width, 3), dtype=np.uint8)
    status = lib.warp_with_coordinates(
        image.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        height,
        width,
        px.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        py.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        out.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
    )
    if status != 0:
        raise RuntimeError(f"warp_with_coordinates returned {status}")
    return out
