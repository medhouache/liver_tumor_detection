"""Tumour mask post-processing — lifted from fusion.ipynb _refine_thresh.

Threshold 0.20, HU sanity gate (-50 < HU < 200), fill holes, opening,
keep blobs with size>=500 AND solidity>0.10.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import (
    binary_erosion, binary_fill_holes, binary_opening, generate_binary_structure,
    label as ndlabel,
)


THRESH = 0.20
HU_LOW = -50
HU_HIGH = 200
MIN_BLOB_VOXELS = 500
MIN_SOLIDITY = 0.10


def refine_tumour_mask(prob_vol: np.ndarray, raw_vol: np.ndarray,
                        liver_mask: np.ndarray | None = None) -> np.ndarray:
    """Binarise the fused probability map and clean up geometric noise.

    Args:
        prob_vol:   float32 [H, W, D] fused tumour probability in [0, 1].
        raw_vol:    float32 [H, W, D] CT volume in HU at the same shape.
        liver_mask: optional uint8 [H, W, D] predicted-liver mask. When given, the
                    final tumour mask is constrained to be inside the liver — this
                    enforces the same anatomical constraint the original (GT-driven)
                    research code enforced implicitly via cropping.

    Returns:
        uint8 [H, W, D] cleaned tumour mask.
    """
    if prob_vol.shape != raw_vol.shape:
        raise ValueError(f"Shape mismatch: prob {prob_vol.shape} vs vol {raw_vol.shape}")

    vol = (prob_vol > THRESH).astype(np.uint8)
    # HU sanity gate — tumours live in the soft-tissue range
    vol = vol * ((raw_vol > HU_LOW) & (raw_vol < HU_HIGH)).astype(np.uint8)
    # Liver constraint — tumours must be inside the (predicted) liver.
    # We slightly erode the liver mask first so that predictions on the over-called
    # boundary (where the predicted liver leaks into adjacent organs like spleen /
    # right kidney) are rejected. The boundary erosion is small (1 voxel) and well
    # within the typical thickness of a real hepatic lesion.
    if liver_mask is not None:
        if liver_mask.shape != prob_vol.shape:
            raise ValueError(f"Shape mismatch: liver {liver_mask.shape} vs prob {prob_vol.shape}")
        eroded = binary_erosion(liver_mask > 0, structure=generate_binary_structure(3, 1),
                                 iterations=2).astype(np.uint8)
        vol = vol * eroded
    if not vol.any():
        return vol

    vol = binary_fill_holes(vol).astype(np.uint8)
    vol = binary_opening(vol, generate_binary_structure(3, 1)).astype(np.uint8)
    if not vol.any():
        return vol

    labels, n = ndlabel(vol)
    if n == 0:
        return vol
    out = np.zeros_like(vol)
    for i in range(1, n + 1):
        blob = (labels == i)
        sz = int(blob.sum())
        if sz < MIN_BLOB_VOXELS:
            continue
        coords = np.argwhere(blob)
        bbox_vol = int(np.prod(coords.max(0) - coords.min(0) + 1))
        if bbox_vol == 0 or (sz / bbox_vol) <= MIN_SOLIDITY:
            continue
        out[blob] = 1
    return out
