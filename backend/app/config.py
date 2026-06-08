"""Process-wide configuration: paths, device, runtime knobs.

All values can be overridden via environment variables (see .env.example).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import torch


def _env_path(key: str, default: str) -> Path:
    return Path(os.environ.get(key, default)).resolve()


def _env_flag(key: str, default: bool = False) -> bool:
    v = os.environ.get(key, "yes" if default else "no").strip().lower()
    return v in ("1", "yes", "true", "on")


def _env_int(key: str, default: int) -> int:
    try:
        return int(os.environ.get(key, str(default)))
    except ValueError:
        return default


# Repo layout — assumes backend/ sits at F:\Tumor DS\backend
BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent

MODEL_DIR: Path = _env_path("HEPALYS_MODEL_DIR", str(PROJECT_ROOT / "models"))
JOB_STORE: Path = _env_path("HEPALYS_JOB_STORE", str(BACKEND_DIR / "job_store"))
LOGO_PATH: Path = _env_path("HEPALYS_LOGO_PATH", str(PROJECT_ROOT / "logo.png"))

SEGFORMER_CKPT: Path = MODEL_DIR / "segformer.pth"
UNET_CKPT: Path = MODEL_DIR / "unet.pth"
FUSION_HEAD_CKPT: Path = MODEL_DIR / "fusion_head_best.pth"  # optional

FORCE_CPU: bool = _env_flag("HEPALYS_FORCE_CPU", False)
JOB_TTL_HOURS: int = _env_int("HEPALYS_JOB_TTL_HOURS", 24)
ALLOWED_ORIGINS = [
    o.strip() for o in os.environ.get(
        "HEPALYS_ALLOWED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if o.strip()
]


def select_device() -> torch.device:
    if FORCE_CPU:
        return torch.device("cpu")
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def resolve_logo_path() -> Path | None:
    """Return the first existing candidate, or None."""
    candidates = [LOGO_PATH, MODEL_DIR / "logo.png", PROJECT_ROOT / "logo.png"]
    for c in candidates:
        if c.is_file():
            return c
    return None


JOB_STORE.mkdir(parents=True, exist_ok=True)
