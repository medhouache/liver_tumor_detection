"""Model loading. Done once at FastAPI startup.

All preprocessing parameters (HU window, normalisation, target z-spacing, patch size)
are read FROM the checkpoint files, never hardcoded.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import albumentations as A
import numpy as np
import segmentation_models_pytorch as smp
import torch
from albumentations.pytorch import ToTensorV2
from transformers import SegformerForSemanticSegmentation

from app import config


REQUIRED_META_KEYS = ("norm_mean", "norm_std", "hu_min", "hu_max", "patch_size", "target_z_mm")


@dataclass
class SegFormerBundle:
    model: torch.nn.Module
    norm_mean: float
    norm_std: float
    hu_min: float
    hu_max: float
    patch_size: int
    target_z_mm: float
    transform: Callable  # albumentations Compose


@dataclass
class UNetBundle:
    model: torch.nn.Module
    norm_mean: float
    norm_std: float
    hu_min: float
    hu_max: float
    patch_size: int
    target_z_mm: float


@dataclass
class ModelRegistry:
    segformer: SegFormerBundle
    unet: UNetBundle
    device: torch.device
    has_fusion_head: bool
    fusion_head: torch.nn.Module | None = None


def _load_full_checkpoint(path: Path, device: torch.device) -> dict:
    """torch.load with the metadata-friendly path (no weights_only)."""
    if not path.is_file():
        raise FileNotFoundError(
            f"Checkpoint missing: {path}\n"
            f"Place the trained weights in {path.parent} before starting the server."
        )
    try:
        return torch.load(str(path), map_location=device, weights_only=False)
    except Exception as e:
        raise RuntimeError(f"Failed to load checkpoint {path}: {e}") from e


def _ensure_meta(ckpt: dict, source: Path) -> None:
    missing = [k for k in REQUIRED_META_KEYS if k not in ckpt]
    if missing:
        raise RuntimeError(
            f"Checkpoint {source.name} is missing metadata keys: {missing}.\n"
            f"This file looks like a bare state_dict — the live pipeline cannot run "
            f"without the normalisation stats it was trained with. Use the FULL "
            f"checkpoint (the one with norm_mean/norm_std/hu_min/hu_max/patch_size/"
            f"target_z_mm embedded). Refusing to hardcode ImageNet stats."
        )


def load_segformer(device: torch.device) -> SegFormerBundle:
    ckpt = _load_full_checkpoint(config.SEGFORMER_CKPT, device)
    _ensure_meta(ckpt, config.SEGFORMER_CKPT)
    state = ckpt["model_state"] if "model_state" in ckpt else ckpt

    model = SegformerForSemanticSegmentation.from_pretrained(
        "nvidia/mit-b2",
        num_labels=3,
        id2label={0: "background", 1: "liver", 2: "tumor"},
        label2id={"background": 0, "liver": 1, "tumor": 2},
        ignore_mismatched_sizes=True,
        use_safetensors=True,
    )
    model.load_state_dict(state)
    model = model.to(device).eval()

    norm_mean = float(ckpt["norm_mean"])
    norm_std = float(ckpt["norm_std"])
    patch = int(ckpt["patch_size"])
    transform = A.Compose([
        A.Resize(patch, patch),
        A.Normalize(mean=(norm_mean,) * 3, std=(norm_std,) * 3, max_pixel_value=1.0),
        ToTensorV2(),
    ])

    return SegFormerBundle(
        model=model,
        norm_mean=norm_mean,
        norm_std=norm_std,
        hu_min=float(ckpt["hu_min"]),
        hu_max=float(ckpt["hu_max"]),
        patch_size=patch,
        target_z_mm=float(ckpt["target_z_mm"]),
        transform=transform,
    )


def load_unet(device: torch.device) -> UNetBundle:
    ckpt = _load_full_checkpoint(config.UNET_CKPT, device)
    _ensure_meta(ckpt, config.UNET_CKPT)

    model = smp.UnetPlusPlus(
        encoder_name="efficientnet-b4",
        encoder_weights=None,
        in_channels=3,
        classes=3,
        activation=None,
        decoder_attention_type="scse",
    )
    model.load_state_dict(ckpt["model_state"], strict=True)
    model = model.to(device).eval()

    return UNetBundle(
        model=model,
        norm_mean=float(ckpt["norm_mean"]),
        norm_std=float(ckpt["norm_std"]),
        hu_min=float(ckpt["hu_min"]),
        hu_max=float(ckpt["hu_max"]),
        patch_size=int(ckpt["patch_size"]),
        target_z_mm=float(ckpt["target_z_mm"]),
    )


class _FusionHead(torch.nn.Module):
    """Identical architecture to fusion.ipynb FusionHead (cell 13)."""
    def __init__(self) -> None:
        super().__init__()
        self.net = torch.nn.Sequential(
            torch.nn.Conv2d(6, 16, kernel_size=3, padding=1),
            torch.nn.ReLU(inplace=True),
            torch.nn.Conv2d(16, 1, kernel_size=1),
            torch.nn.Sigmoid(),
        )

    def forward(self, x):
        return self.net(x)


def maybe_load_fusion_head(device: torch.device):
    path = config.FUSION_HEAD_CKPT
    if not path.is_file():
        return False, None
    head = _FusionHead().to(device).eval()
    state = torch.load(str(path), map_location=device, weights_only=False)
    if isinstance(state, dict) and "model_state" in state:
        state = state["model_state"]
    head.load_state_dict(state)
    return True, head


def load_all() -> ModelRegistry:
    device = config.select_device()
    sf = load_segformer(device)
    un = load_unet(device)
    has_head, head = maybe_load_fusion_head(device)
    return ModelRegistry(segformer=sf, unet=un, device=device, has_fusion_head=has_head, fusion_head=head)
