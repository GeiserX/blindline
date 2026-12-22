"""Read 2D ink maps and no-data masks.

A map is a 2D array of ink probability, bright = ink. Supported inputs:

- ``.tif`` / ``.tiff`` (any dtype; uint8 is scaled by 255, uint16 by 65535)
- ``.png`` (8 or 16 bit grey)
- ``.npy`` (2D array)
- ``.npz`` with ``map`` and optional ``valid`` (bool) and ``region`` ([y0, y1, x0, x1] in canvas pixels)
- Zarr or OME-Zarr: ``path.zarr`` (2D array) or ``path.zarr#0`` (a named array, for example level 0 of OME-Zarr)

Every map has an ``origin``: the canvas position of its pixel (0, 0). Windows are given in canvas pixels, so maps that
were cropped from one canvas (as ``.npz`` with ``region``) keep the same coordinates.

A tifxyz surface folder (``x.tif``, ``y.tif``, ``z.tif``, ``meta.json``) can supply the no-data mask: nodes with
``x == -1`` (VC3D's invalid marker) or a non-finite value are no data. The mask is scaled to the map's size.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

import numpy as np


@dataclass
class InkMap:
    values: np.ndarray      # float32, 0..1
    valid: np.ndarray       # bool, same shape
    origin: tuple           # (y, x) of pixel (0, 0) on the canvas


def _scale(a: np.ndarray) -> np.ndarray:
    if a.dtype == np.uint8:
        return a.astype(np.float32) / 255.0
    if a.dtype == np.uint16:
        return a.astype(np.float32) / 65535.0
    a = a.astype(np.float32)
    return a


def _read_array(path: str):
    """Returns (array, valid or None, origin)."""
    zkey = None
    if "#" in path:
        path, zkey = path.split("#", 1)
    low = path.lower().rstrip("/")
    if low.endswith(".npz"):
        z = np.load(path)
        if "map" not in z.files:
            raise ValueError(f"{path}: an .npz map needs a 'map' array")
        valid = z["valid"].astype(bool) if "valid" in z.files else None
        origin = (0, 0)
        if "region" in z.files:
            r = [int(v) for v in z["region"]]
            origin = (r[0], r[2])
        return z["map"], valid, origin
    if low.endswith(".npy"):
        return np.load(path), None, (0, 0)
    if low.endswith((".tif", ".tiff")):
        import tifffile
        return tifffile.imread(path), None, (0, 0)
    if low.endswith(".png"):
        from PIL import Image
        return np.asarray(Image.open(path)), None, (0, 0)
    if low.endswith(".zarr") or os.path.isdir(path):
        import zarr
        g = zarr.open(path, mode="r")
        arr = g[zkey] if zkey is not None else g
        if not hasattr(arr, "shape"):
            raise ValueError(f"{path}: name the array inside the group, for example {path}#0")
        a = np.asarray(arr[...])
        while a.ndim > 2 and a.shape[0] == 1:
            a = a[0]
        return a, None, (0, 0)
    raise ValueError(f"{path}: unknown map format")


def tifxyz_valid(folder: str, shape) -> np.ndarray:
    """No-data mask from a tifxyz surface, resized (nearest) to ``shape``."""
    import tifffile
    x = tifffile.imread(os.path.join(folder, "x.tif")).astype(np.float64)
    ok = np.isfinite(x) & (x != -1)
    for c in ("y.tif", "z.tif"):
        p = os.path.join(folder, c)
        if os.path.exists(p):
            v = tifffile.imread(p).astype(np.float64)
            ok &= np.isfinite(v) & (v != -1)
    h, w = shape
    yi = np.minimum((np.arange(h) * ok.shape[0] / h).astype(np.int64), ok.shape[0] - 1)
    xi = np.minimum((np.arange(w) * ok.shape[1] / w).astype(np.int64), ok.shape[1] - 1)
    return ok[yi][:, xi]


def load_map(path: str, tifxyz: str | None = None, origin=None) -> InkMap:
    a, valid, org = _read_array(path)
    a = np.asarray(a)
    if a.ndim != 2:
        raise ValueError(f"{path}: expected a 2D map, got shape {a.shape}")
    v = _scale(a)
    fin = np.isfinite(v)
    v = np.where(fin, v, 0.0).astype(np.float32)
    if v.size and (v.min() < -1e-3 or v.max() > 1.0 + 1e-3):
        raise ValueError(f"{path}: values must lie in 0..1 (got {v.min():.3g}..{v.max():.3g}); scale the map first")
    v = np.clip(v, 0.0, 1.0)
    ok = fin if valid is None else (valid & fin)
    if valid is not None and valid.shape != v.shape:
        raise ValueError(f"{path}: 'valid' shape {valid.shape} differs from map shape {v.shape}")
    if tifxyz:
        ok = ok & tifxyz_valid(tifxyz, v.shape)
    if origin is not None:
        org = (int(origin[0]), int(origin[1]))
    return InkMap(values=v, valid=ok, origin=org)
