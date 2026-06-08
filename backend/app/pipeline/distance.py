"""Tumour-to-vessel distance via TotalSegmentator (slow stage)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import nibabel as nib
import numpy as np
from scipy.ndimage import distance_transform_edt, zoom as scipy_zoom
from scipy.spatial import cKDTree


RISK_THRESHOLD_MM = 20.0
VESSEL_CANDIDATES = (
    "liver_vessels.nii.gz",
    "portal_vein_and_splenic.nii.gz",
    "portal_vein.nii.gz",
    "inferior_vena_cava.nii.gz",
)


@dataclass
class VesselDistanceResult:
    min_dist_mm: float | None
    mean_dist_mm: float | None
    nearest_tumour_voxel: tuple[int, int, int] | None
    nearest_vessel_voxel: tuple[int, int, int] | None
    vessel_file_used: str | None
    vessel_mask_path: str | None
    risk_flag: bool        # True iff min_dist_mm < RISK_THRESHOLD_MM


def run_total_segmentator(vol_path: Path, out_dir: Path, use_gpu: bool, fast: bool) -> Path:
    """Run TotalSegmentator. Returns the output folder.

    Importing inside the function so test scripts can import this module without
    pulling TotalSegmentator's heavy import chain.
    """
    from totalsegmentator.python_api import totalsegmentator as run_ts
    out_dir.mkdir(parents=True, exist_ok=True)
    existing = [f for f in os.listdir(out_dir) if f.endswith(".nii.gz")]
    if existing:
        return out_dir
    run_ts(
        str(vol_path), str(out_dir),
        fast=fast,
        device="gpu" if use_gpu else "cpu",
        task="total",
    )
    return out_dir


def pick_vessel_mask(ts_out: Path) -> Path | None:
    for cand in VESSEL_CANDIDATES:
        p = ts_out / cand
        if p.is_file():
            return p
    return None


def compute_tumour_vessel_distance(tumour_mask: np.ndarray,
                                    vessel_mask_path: Path | None,
                                    spacing_mm: tuple[float, float, float]
                                    ) -> VesselDistanceResult:
    if vessel_mask_path is None:
        return VesselDistanceResult(None, None, None, None, None, None, False)

    vmask = np.asarray(nib.load(str(vessel_mask_path)).get_fdata()) > 0
    if vmask.shape != tumour_mask.shape:
        zf = np.array(tumour_mask.shape) / np.array(vmask.shape)
        vmask = scipy_zoom(vmask.astype(np.float32), zf, order=0).astype(bool)

    if tumour_mask.sum() == 0 or not vmask.any():
        return VesselDistanceResult(
            None, None, None, None,
            vessel_mask_path.name, str(vessel_mask_path), False,
        )

    spacing = np.asarray(spacing_mm, dtype=np.float64)
    dist = distance_transform_edt(~vmask, sampling=spacing)
    tumour_dists = dist[tumour_mask > 0]
    min_d = float(tumour_dists.min())
    mean_d = float(tumour_dists.mean())

    # Nearest tumour <-> vessel pair (for the dashed line in the renderer)
    tum_idx = np.argwhere(tumour_mask > 0)
    ves_idx = np.argwhere(vmask)
    tree = cKDTree(ves_idx * spacing)
    d_mm, nn = tree.query(tum_idx * spacing)
    k = int(d_mm.argmin())
    p_t = tum_idx[k]
    p_v = ves_idx[nn[k]]

    return VesselDistanceResult(
        min_dist_mm=min_d,
        mean_dist_mm=mean_d,
        nearest_tumour_voxel=(int(p_t[0]), int(p_t[1]), int(p_t[2])),
        nearest_vessel_voxel=(int(p_v[0]), int(p_v[1]), int(p_v[2])),
        vessel_file_used=vessel_mask_path.name,
        vessel_mask_path=str(vessel_mask_path),
        risk_flag=bool(min_d < RISK_THRESHOLD_MM),
    )


def save_vessel_mask(vessel_mask_path: Path, target_shape: tuple[int, int, int],
                      affine: np.ndarray, out_path: Path) -> Path:
    """Save the (possibly resampled) vessel mask aligned to the CT grid."""
    vmask = np.asarray(nib.load(str(vessel_mask_path)).get_fdata()) > 0
    if vmask.shape != target_shape:
        zf = np.array(target_shape) / np.array(vmask.shape)
        vmask = scipy_zoom(vmask.astype(np.float32), zf, order=0).astype(bool)
    img = nib.Nifti1Image(vmask.astype(np.uint8), affine)
    nib.save(img, str(out_path))
    return out_path
