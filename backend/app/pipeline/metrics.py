"""Numeric metrics derived from the predicted tumour mask."""
from __future__ import annotations

import numpy as np


def tumour_volume(mask: np.ndarray, voxel_volume_mm3: float) -> dict:
    voxels = int(mask.sum())
    vol_mm3 = float(voxels) * voxel_volume_mm3
    return {"voxels": voxels, "mm3": vol_mm3, "mL": vol_mm3 / 1000.0}


def mean_tumour_confidence(prob_vol: np.ndarray, mask: np.ndarray) -> float | None:
    """Mean probability over the kept tumour voxels. None if mask is empty."""
    if mask.sum() == 0:
        return None
    return float(prob_vol[mask > 0].mean())


def tumour_slice_count(mask: np.ndarray) -> int:
    """How many axial slices contain at least one tumour voxel."""
    return int((mask.sum(axis=(0, 1)) > 0).sum())


def find_hero_slice(mask: np.ndarray) -> int | None:
    """Axial slice with the largest tumour cross-section. None if no tumour."""
    if mask.sum() == 0:
        return None
    per_slice = mask.sum(axis=(0, 1))
    return int(np.argmax(per_slice))


def dice(pred: np.ndarray, gt: np.ndarray, smooth: float = 1e-6) -> float:
    p = pred.ravel().astype(np.float64)
    t = gt.ravel().astype(np.float64)
    return float((2.0 * (p * t).sum() + smooth) / (p.sum() + t.sum() + smooth))
