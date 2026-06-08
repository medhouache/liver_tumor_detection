"""Pass B — tumour probability maps from SegFormer + UNet++, driven by the
predicted liver mask (no GT)."""
from __future__ import annotations

import cv2
import numpy as np
import torch
import torch.nn.functional as F

from .models import SegFormerBundle, UNetBundle
from .preprocess import build_25d_triplet, expand_box, get_liver_box, hu_window_to_unit


@torch.no_grad()
def segformer_tumour_volume(vol_r: np.ndarray, liver_mask_r: np.ndarray,
                             sf: SegFormerBundle, device: torch.device) -> np.ndarray:
    """Run SegFormer cropped to the predicted-liver bbox on each slice.

    Identical to fusion.ipynb segformer_predict_volume() except the liver bbox
    is taken from the predicted mask, not the GT.
    """
    h, w, n = vol_r.shape
    prob = np.zeros((h, w, n), dtype=np.float32)
    patch = sf.patch_size

    for i in range(n):
        liver_slice = liver_mask_r[:, :, i]
        if not np.any(liver_slice >= 1):
            continue
        triplet_hu = build_25d_triplet(vol_r, i, offset=2)
        image = np.stack([
            hu_window_to_unit(triplet_hu[:, :, c], sf.hu_min, sf.hu_max) for c in range(3)
        ], axis=-1)

        x1, y1, x2, y2, found = get_liver_box(liver_slice, h, w, margin=0.10)
        if not found:
            continue
        crop = image[y1:y2, x1:x2, :]
        if crop.shape[0] < 32 or crop.shape[1] < 32:
            continue
        inp = sf.transform(image=crop, mask=np.zeros(crop.shape[:2], np.uint8))["image"]
        inp = inp.unsqueeze(0).to(device)

        avg = None
        for fd in (None, [3], [2], [2, 3]):
            x = torch.flip(inp, dims=fd) if fd else inp
            lg = sf.model(pixel_values=x).logits
            lg = F.interpolate(lg, (patch, patch), mode="bilinear", align_corners=False)
            p = torch.softmax(lg, dim=1)
            if fd:
                p = torch.flip(p, dims=fd)
            avg = p if avg is None else avg + p
        tumour_prob = (avg / 4.0).squeeze(0).cpu().numpy()[2]  # class 2 = tumour
        ch, cw = y2 - y1, x2 - x1
        prob[y1:y2, x1:x2, i] = cv2.resize(tumour_prob, (cw, ch), interpolation=cv2.INTER_LINEAR)

    return prob


@torch.no_grad()
def unet_tumour_volume(vol_r: np.ndarray, liver_mask_r: np.ndarray,
                        un: UNetBundle, device: torch.device) -> np.ndarray:
    """Run UNet++ cropped to expand_box(margin=0.15) of the predicted liver mask.

    Identical to fusion.ipynb unet_predict_volume() except for the predicted-liver
    mask source.
    """
    h, w, n = vol_r.shape
    prob = np.zeros((h, w, n), dtype=np.float32)
    patch = un.patch_size

    for z in range(n):
        liver_slice = (liver_mask_r[:, :, z] >= 1).astype(np.uint8)
        if liver_slice.sum() == 0:
            continue

        # 2.5D triplet at offset=1 (UNet was trained with offset=1)
        triplet_hu = build_25d_triplet(vol_r, z, offset=1)
        crop_3ch = np.stack([
            hu_window_to_unit(triplet_hu[:, :, c], un.hu_min, un.hu_max) for c in range(3)
        ], axis=-1)

        cnts, _ = cv2.findContours(liver_slice, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            continue
        x, y, bw, bh = cv2.boundingRect(np.concatenate(cnts))
        x1, y1, x2, y2 = expand_box(x, y, x + bw, y + bh, h, w, margin=0.15)
        crop = crop_3ch[y1:y2, x1:x2, :]
        if crop.size == 0 or crop.shape[0] < 8 or crop.shape[1] < 8:
            continue

        prob_crop = _unet_tta(un, crop, device, patch)
        prob[y1:y2, x1:x2, z] = prob_crop

    return prob


def _unet_tta(un: UNetBundle, crop_3ch_f32: np.ndarray, device: torch.device, patch: int) -> np.ndarray:
    """4-flip TTA on a [H, W, 3] float32 crop (already HU-windowed to [0, 1])."""
    h, w = crop_3ch_f32.shape[:2]
    patch_resized = cv2.resize(crop_3ch_f32, (patch, patch), interpolation=cv2.INTER_LINEAR)
    patch_norm = (patch_resized - un.norm_mean) / (un.norm_std + 1e-6)

    probs = []
    for flip in (None, 0, 1, -1):
        p = cv2.flip(patch_norm, flip) if flip is not None else patch_norm.copy()
        t = torch.from_numpy(p.transpose(2, 0, 1)).unsqueeze(0).to(device)
        logits = un.model(t)
        pred = torch.softmax(logits, dim=1)[0, 2].cpu().numpy()
        if flip is not None:
            pred = cv2.flip(pred, flip)
        probs.append(pred)
    avg = np.mean(probs, axis=0)
    return cv2.resize(avg, (w, h), interpolation=cv2.INTER_LINEAR)
