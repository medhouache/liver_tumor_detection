"""Pydantic models for the public API surface."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class StageOut(BaseModel):
    name: str
    status: Literal["pending", "running", "done", "skipped", "error"]
    seconds: float
    error: str | None = None
    started_at: float | None = None


class JobStatusOut(BaseModel):
    job_id: str
    filename: str
    created_at: float
    status: Literal["queued", "running", "segmentation_done", "done", "error"]
    error: str | None = None
    progress_segmentation: float = Field(..., ge=0.0, le=1.0)
    progress_total: float = Field(..., ge=0.0, le=1.0)
    stages: list[StageOut]


class JobResultOut(BaseModel):
    job_id: str
    filename: str
    status: str
    device: str

    shape: tuple[int, int, int] | None
    spacing_mm: tuple[float, float, float] | None
    voxel_volume_mm3: float | None

    fusion_method: str
    fusion_alpha: float

    tumour_voxels: int | None
    tumour_volume_mm3: float | None
    tumour_volume_ml: float | None
    mean_confidence: float | None
    n_tumour_slices: int | None
    hero_slice: int | None
    no_tumour_detected: bool
    dice_vs_gt: float | None

    min_dist_mm: float | None
    mean_dist_mm: float | None
    risk_flag: bool
    vessel_file_used: str | None
    nearest_tumour_voxel: list[int] | None
    nearest_vessel_voxel: list[int] | None

    stages: list[StageOut]


class SubmitJobOut(BaseModel):
    job_id: str
    filename: str
    status: str


class RefuseOut(BaseModel):
    job_id: str
    fusion_method: str
    tumour_volume_ml: float | None
    tumour_volume_mm3: float | None
    mean_confidence: float | None
    n_tumour_slices: int | None
    hero_slice: int | None
    no_tumour_detected: bool
