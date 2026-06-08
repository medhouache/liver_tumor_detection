"""Pass A — full-slice SegFormer for predicted-liver localisation.

The original research code used the ground-truth segmentation to find the liver ROI.
A real upload has no GT, so we run SegFormer on every full slice first (no crop),
take its class-1 (liver) output, and use that as the predicted liver mask. This
mask then drives the cropped tumour stage (Pass B).
"""
from __future__ import annotations

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from scipy.ndimage import (
    binary_fill_holes,
    binary_opening,
    label as ndlabel,
)

from .models import SegFormerBundle
from .preprocess import build_25d_triplet, hu_window_to_unit


_3D_STRUCT = np.ones((3, 3, 3), dtype=np.uint8)


def _largest_3d_component(mask_volume: np.ndarray) -> np.ndarray:
    """Keep only the largest 3D connected component (one liver per patient)."""
    if not mask_volume.any():
        return mask_volume
    labels, n = ndlabel(mask_volume, structure=_3D_STRUCT)
    if n <= 1:
        return mask_volume
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    biggest = int(sizes.argmax())
    return (labels == biggest).astype(np.uint8)


def _fill_holes_per_slice(mask_volume: np.ndarray) -> np.ndarray:
    """Fill internal holes slice-by-slice so the liver mask is solid."""
    out = np.zeros_like(mask_volume)
    for z in range(mask_volume.shape[2]):
        sl = mask_volume[:, :, z]
        if sl.any():
            out[:, :, z] = binary_fill_holes(sl).astype(np.uint8)
    return out


@torch.no_grad()
def predict_liver_volume(vol_r: np.ndarray, sf: SegFormerBundle, device: torch.device
                         ) -> np.ndarray:
    """Run SegFormer on every full slice (no cropping) and build the predicted liver mask.

    Args:
        vol_r: volume already z-resampled to sf.target_z_mm, raw HU (float32, [H,W,D]).
        sf:    SegFormer bundle from models.load_all().
        device: torch device.

    Returns:
        uint8 [H, W, D] mask of predicted liver in the resampled grid.
    """
    h, w, n = vol_r.shape
    pred = np.zeros((h, w, n), dtype=np.uint8)
    patch = sf.patch_size

    for z in range(n):
        # 2.5D triplet with the same offset SegFormer was trained on (offset=2)
        triplet_hu = build_25d_triplet(vol_r, z, offset=2)
        triplet01 = np.stack([
            hu_window_to_unit(triplet_hu[:, :, c], sf.hu_min, sf.hu_max) for c in range(3)
        ], axis=-1)
        inp = sf.transform(image=triplet01, mask=np.zeros((h, w), np.uint8))["image"]
        inp = inp.unsqueeze(0).to(device)

        # 4-flip TTA in softmax-prob space
        avg = None
        for fd in (None, [3], [2], [2, 3]):
            x = torch.flip(inp, dims=fd) if fd else inp
            lg = sf.model(pixel_values=x).logits  # [1, 3, P/4, P/4]
            lg = F.interpolate(lg, (patch, patch), mode="bilinear", align_corners=False)
            p = torch.softmax(lg, dim=1)
            if fd:
                p = torch.flip(p, dims=fd)
            avg = p if avg is None else avg + p
        probs = (avg / 4.0).squeeze(0).cpu().numpy()  # [3, P, P]

        # Argmax → liver = (argmax == 1) (background = 0, tumour = 2)
        argmax_small = probs.argmax(axis=0).astype(np.uint8)
        liver_small = (argmax_small == 1).astype(np.uint8)
        # Resize the binary mask back to native slice size (nearest = no smoothing)
        liver_native = cv2.resize(liver_small, (w, h), interpolation=cv2.INTER_NEAREST)
        pred[:, :, z] = liver_native

    # 3D cleanup:
    # 1. Opening severs thin bridges where the per-slice liver class leaks into
    #    adjacent organs (right kidney, spleen) — those leaks show up as 1-2 voxel
    #    necks that connect the real liver to a spurious neighbour blob.
    # 2. Largest-3D-component then keeps only the dominant liver and drops every
    #    disconnected island.
    # 3. Fill internal holes per slice so the mask is solid.
    pred = binary_opening(pred, structure=_3D_STRUCT, iterations=1).astype(np.uint8)
    pred = _largest_3d_component(pred)
    pred = _fill_holes_per_slice(pred)
    return pred
