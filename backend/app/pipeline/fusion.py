"""Tumour probability-map fusion."""
from __future__ import annotations

import cv2
import numpy as np
import torch

WEIGHTED = "weighted"
SMOOTH_OR = "smoothor"
AVERAGE = "average"
LEARNED = "learned"

ALL_METHODS = (WEIGHTED, SMOOTH_OR, AVERAGE, LEARNED)
DEFAULT_METHOD = WEIGHTED
DEFAULT_ALPHA = 0.6  # thesis headline result: P = 0.6 * P_sf + 0.4 * P_un


def fuse(prob_sf: np.ndarray, prob_un: np.ndarray, method: str = DEFAULT_METHOD,
         alpha: float = DEFAULT_ALPHA, head: torch.nn.Module | None = None,
         device: torch.device | None = None) -> np.ndarray:
    """Combine SegFormer and UNet++ tumour probabilities.

    Methods:
      weighted (default): P = alpha * P_sf + (1 - alpha) * P_un
      smoothor:           P = P_sf + P_un - P_sf * P_un
      average:            P = (P_sf + P_un) / 2
      learned:            FusionHead conv applied per slice (if available)
    """
    if prob_sf.shape != prob_un.shape:
        raise ValueError(f"Shape mismatch: SF {prob_sf.shape} vs UN {prob_un.shape}")

    if method == WEIGHTED:
        out = alpha * prob_sf + (1.0 - alpha) * prob_un
    elif method == SMOOTH_OR:
        out = prob_sf + prob_un - prob_sf * prob_un
    elif method == AVERAGE:
        out = 0.5 * (prob_sf + prob_un)
    elif method == LEARNED:
        if head is None:
            raise RuntimeError(
                "Learned fusion requested but fusion_head_best.pth is not loaded. "
                f"Drop the checkpoint into the models directory and restart."
            )
        out = _apply_learned_head(prob_sf, prob_un, head, device)
    else:
        raise ValueError(f"Unknown fusion method: {method!r}. Use one of {ALL_METHODS}.")

    return np.clip(out, 0.0, 1.0).astype(np.float32)


@torch.no_grad()
def _apply_learned_head(prob_sf: np.ndarray, prob_un: np.ndarray, head: torch.nn.Module,
                         device: torch.device | None) -> np.ndarray:
    """Slice-by-slice 2.5D learned fusion (channels = SF[z-1,z,z+1] + UN[z-1,z,z+1])."""
    if device is None:
        device = next(head.parameters()).device
    h, w, n = prob_sf.shape
    out = np.zeros_like(prob_sf)
    patch = 256  # fusion.ipynb FUSION_PATCH
    for z in range(n):
        zp = max(z - 1, 0)
        zn = min(z + 1, n - 1)
        sf_stack = np.stack([cv2.resize(prob_sf[:, :, zi], (patch, patch),
                                         interpolation=cv2.INTER_LINEAR)
                              for zi in (zp, z, zn)], axis=0)
        un_stack = np.stack([cv2.resize(prob_un[:, :, zi], (patch, patch),
                                         interpolation=cv2.INTER_LINEAR)
                              for zi in (zp, z, zn)], axis=0)
        x = np.concatenate([sf_stack, un_stack], axis=0)  # [6, P, P]
        t = torch.from_numpy(x).unsqueeze(0).float().to(device)
        pred_small = head(t).squeeze().cpu().numpy()
        out[:, :, z] = cv2.resize(pred_small, (w, h), interpolation=cv2.INTER_LINEAR)
    return np.clip(out, 0.0, 1.0).astype(np.float32)
