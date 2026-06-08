"""Preprocessing helpers — lifted verbatim from segformer.ipynb / fusion.ipynb.

The ONLY values that matter for inference (HU window, target z-spacing, normalisation
stats) are read FROM the SegFormer checkpoint at startup; this module exposes pure
functions parametrised on those values, so the live pipeline cannot drift from how
the model was trained.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import zoom as scipy_zoom


def hu_window_to_unit(slice_arr: np.ndarray, hu_min: float, hu_max: float) -> np.ndarray:
    """Clip to [hu_min, hu_max] then min-max scale to [0, 1] float32."""
    return ((np.clip(slice_arr, hu_min, hu_max) - hu_min) / (hu_max - hu_min)).astype(np.float32)


def resample_z(vol_arr: np.ndarray, voxel_spacing: tuple, target_z_mm: float = 1.0):
    """Resample the Z axis to target_z_mm. Returns (resampled_vol, zoom_factor).

    zoom_factor is the multiplicative factor applied to depth so callers can
    inverse-resample masks later. If no resampling is needed, returns the input
    unchanged with zoom_factor=1.0.
    """
    dz = float(voxel_spacing[2])
    if abs(dz - target_z_mm) < 0.05:
        return vol_arr, 1.0
    zoom_z = dz / target_z_mm
    vol_r = scipy_zoom(vol_arr, [1.0, 1.0, zoom_z], order=1)
    return vol_r.astype(np.float32), zoom_z


def resample_z_back(vol_r: np.ndarray, original_depth: int) -> np.ndarray:
    """Inverse of resample_z for a probability or mask volume.

    For probability maps (float), uses linear interpolation and clips to [0, 1].
    For binary masks (uint8 / bool), use nearest-neighbour via resample_mask_z_back.
    """
    n = vol_r.shape[2]
    if n == original_depth:
        return vol_r
    factor = original_depth / n
    out = scipy_zoom(vol_r, [1.0, 1.0, factor], order=1)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def resample_mask_z_back(mask_r: np.ndarray, original_depth: int) -> np.ndarray:
    """Inverse Z-resample for binary masks (nearest neighbour)."""
    n = mask_r.shape[2]
    if n == original_depth:
        return mask_r.astype(np.uint8)
    factor = original_depth / n
    out = scipy_zoom(mask_r.astype(np.float32), [1.0, 1.0, factor], order=0)
    return (out > 0.5).astype(np.uint8)


def build_25d_triplet(vol: np.ndarray, z: int, offset: int = 1) -> np.ndarray:
    """Stack [prev, curr, next] slices into an [H, W, 3] array.

    SegFormer training uses offset=2; UNet++ training uses offset=1.
    Boundary slices are clamped (not reflected) — matches the notebooks.
    """
    n = vol.shape[2]
    p2 = max(z - offset, 0)
    n2 = min(z + offset, n - 1)
    return np.stack([vol[:, :, p2], vol[:, :, z], vol[:, :, n2]], axis=-1)


def get_liver_box(seg_slice: np.ndarray, h: int, w: int, margin: float = 0.10
                   ) -> tuple[int, int, int, int, bool]:
    """SegFormer-style liver bbox (np.where + margin).

    Returns (x1, y1, x2, y2, found). `found` is False when the slice has no
    liver mask — caller should skip / fall back.
    """
    mask = seg_slice >= 1
    if not np.any(mask):
        return 0, 0, w, h, False
    rows, cols = np.any(mask, axis=1), np.any(mask, axis=0)
    y1, y2 = int(np.where(rows)[0][0]), int(np.where(rows)[0][-1])
    x1, x2 = int(np.where(cols)[0][0]), int(np.where(cols)[0][-1])
    bh, bw = max(y2 - y1, 1), max(x2 - x1, 1)
    my, mx = int(bh * margin), int(bw * margin)
    x1, y1 = max(0, x1 - mx), max(0, y1 - my)
    x2, y2 = min(w, x2 + mx), min(h, y2 + my)
    x2, y2 = max(x2, x1 + 1), max(y2, y1 + 1)
    return x1, y1, x2, y2, True


def expand_box(x1: int, y1: int, x2: int, y2: int, H: int, W: int, margin: float = 0.15
                ) -> tuple[int, int, int, int]:
    """UNet-style bbox expansion (matches unet.py / fusion.py:243)."""
    bw, bh = x2 - x1, y2 - y1
    mx, my = int(bw * margin), int(bh * margin)
    return (max(0, x1 - mx), max(0, y1 - my), min(W, x2 + mx), min(H, y2 + my))
