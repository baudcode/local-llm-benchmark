"""Reference panorama rotation (NumPy + SciPy).

The sampling coordinates are computed with NumPy and stay in Python.
``warp`` is the function to port to Rust.
"""

import math

import numpy as np
from scipy.ndimage import map_coordinates


def uv2xyzN(uv, planeID=1):
    xyz = np.zeros((uv.shape[0], 3))
    ID1 = (int(planeID) - 1 + 0) % 3
    ID2 = (int(planeID) - 1 + 1) % 3
    ID3 = (int(planeID) - 1 + 2) % 3

    xyz[:, ID1] = np.cos(uv[:, 1]) * np.sin(uv[:, 0])
    xyz[:, ID2] = np.cos(uv[:, 1]) * np.cos(uv[:, 0])
    xyz[:, ID3] = np.sin(uv[:, 1])
    return xyz


def xyz2uvN(xyz, planeID=1):
    ID1 = (int(planeID) - 1 + 0) % 3
    ID2 = (int(planeID) - 1 + 1) % 3
    ID3 = (int(planeID) - 1 + 2) % 3
    normXY = np.sqrt(xyz[:, [ID1]] ** 2 + xyz[:, [ID2]] ** 2)
    normXY[normXY < 0.000001] = 0.000001
    normXYZ = np.sqrt(xyz[:, [ID1]] ** 2 + xyz[:, [ID2]]
                      ** 2 + xyz[:, [ID3]] ** 2)
    v = np.arcsin(xyz[:, [ID3]] / normXYZ)
    u = np.arcsin(xyz[:, [ID1]] / normXY)

    valid = (xyz[:, [ID2]] < 0) & (u >= 0)
    u[valid] = np.pi - u[valid]
    valid = (xyz[:, [ID2]] < 0) & (u <= 0)

    u[valid] = -np.pi - u[valid]
    uv = np.hstack([u, v])
    uv[np.isnan(uv[:, 0]), 0] = 0
    return uv


def get_new_uv(w: int, h: int):
    TX, TY = np.meshgrid(range(1, w + 1), range(1, h + 1))
    TX = TX.reshape(-1, 1, order='F')
    ANGx = (TX - w / 2 - 0.5) / w * np.pi * 2

    TY = TY.reshape(-1, 1, order='F')
    ANGy = -(TY - h / 2 - 0.5) / h * np.pi

    uvNew = np.hstack([ANGx, ANGy])
    return uv2xyzN(uvNew, 1)


def pry_to_r_mat(pry, degrees: bool = True):
    """Rotation matrix from pitch, roll, yaw."""
    if not isinstance(pry, np.ndarray):
        pry = np.asarray(pry, dtype=np.float32)

    if degrees:
        pry = pry / 180 * math.pi

    R_x = np.array([[1, 0, 0],
                    [0, math.cos(pry[0]), -math.sin(pry[0])],
                    [0, math.sin(pry[0]), math.cos(pry[0])]
                    ])

    R_y = np.array([[math.cos(pry[1]), 0, math.sin(pry[1])],
                    [0, 1, 0],
                    [-math.sin(pry[1]), 0, math.cos(pry[1])]
                    ])

    R_z = np.array([[math.cos(pry[2]), -math.sin(pry[2]), 0],
                    [math.sin(pry[2]), math.cos(pry[2]), 0],
                    [0, 0, 1]
                    ])

    R = np.dot(R_z, np.dot(R_y, R_x))
    return R


def rotation_coordinates(height: int, width: int, R):
    """Sampling coordinates for a panorama rotation. This stays in Python.

    Args:
        height: Panorama height in pixels.
        width: Panorama width in pixels (even).
        R: Rotation matrix of shape (3, 3).

    Returns:
        Px and Py, two float64 arrays of shape (height, width). For the output
        pixel (row, col), Px[row, col] and Py[row, col] give the position to
        sample in the boundary image that ``warp`` builds, with 1-based
        indices. Always 1.5 <= Px <= width + 1.5 and 1.5 <= Py <= height + 1.5.
    """
    xyzNew = get_new_uv(width, height)
    xyzOld = np.linalg.solve(R, xyzNew.T).T
    uvOld = xyz2uvN(xyzOld, 1)

    Px = (uvOld[:, 0] + np.pi) / (2 * np.pi) * width + 0.5
    Py = (-uvOld[:, 1] + np.pi / 2) / np.pi * height + 0.5

    Px = Px.reshape(height, width, order='F') + 1
    Py = Py.reshape(height, width, order='F') + 1
    return Px, Py


def _make_boundary_image(img, sphereH, sphereW, C):
    imgNew = np.zeros((sphereH + 2, sphereW + 2, C), np.float64)
    imgNew[1:-1, 1:-1, :] = img
    imgNew[1:-1, 0, :] = img[:, -1, :]
    imgNew[1:-1, -1, :] = img[:, 0, :]
    imgNew[0, 1:sphereW // 2 + 1, :] = img[0,
                                           sphereW - 1:sphereW // 2 - 1:-1, :]
    imgNew[0, sphereW // 2 + 1:-1, :] = img[0, sphereW // 2 - 1::-1, :]
    imgNew[-1, 1:sphereW // 2 + 1, :] = img[-1,
                                            sphereW - 1:sphereW // 2 - 1:-1, :]
    imgNew[-1, sphereW // 2 + 1:-1, :] = img[0, sphereW // 2 - 1::-1, :]
    imgNew[0, 0, :] = img[0, 0, :]
    imgNew[-1, -1, :] = img[-1, -1, :]
    imgNew[0, -1, :] = img[0, -1, :]
    imgNew[-1, 0, :] = img[-1, 0, :]
    return imgNew


def warpImageFast(im, XXdense, YYdense):
    minX = max(1., np.floor(XXdense.min()) - 1)
    minY = max(1., np.floor(YYdense.min()) - 1)

    maxX = min(im.shape[1], np.ceil(XXdense.max()) + 1)
    maxY = min(im.shape[0], np.ceil(YYdense.max()) + 1)

    im = im[int(round(minY - 1)):int(round(maxY)),
            int(round(minX - 1)):int(round(maxX))]

    assert XXdense.shape == YYdense.shape
    out_shape = XXdense.shape
    coordinates = [
        (YYdense - minY).reshape(-1),
        (XXdense - minX).reshape(-1),
    ]
    im_warp = np.stack([
        map_coordinates(im[..., c], coordinates, order=1).reshape(out_shape)
        for c in range(im.shape[-1])],
        axis=-1)

    return im_warp


def warp(image, Px, Py):
    """Sample a panorama at precomputed coordinates. Port this function to Rust.

    Args:
        image: uint8 array of shape (height, width, 3). The width is even.
        Px: float64 array of shape (height, width) from ``rotation_coordinates``.
        Py: float64 array of shape (height, width) from ``rotation_coordinates``.

    Returns:
        The warped panorama, a uint8 array of shape (height, width, 3).
    """
    img = image[..., :3] / 255.0
    sphereH, sphereW, C = img.shape
    rotImg = _make_boundary_image(img, sphereH, sphereW, C)
    rotImg = warpImageFast(rotImg, Px, Py)
    return (rotImg * 255).astype(np.uint8)


def rotate_with_matrix(image, matrix):
    """Rotate a panorama: NumPy coordinates, then ``warp``."""
    Px, Py = rotation_coordinates(image.shape[0], image.shape[1], matrix)
    return warp(image, Px, Py)


def rotate_with_pry(image, pry):
    """Rotate a panorama by pitch, roll, yaw in degrees."""
    return rotate_with_matrix(image, pry_to_r_mat(pry))
