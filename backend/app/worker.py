"""Pipeline orchestrator. Two stages:

1. run_segmentation(job_id, registry, store) — heavy ML inference, leaves
   prob_sf.npy / prob_un.npy / tumour_mask_<method>.npy / liver_mask.npy on disk.

2. run_vessel_distance(job_id, store, ...) — runs TotalSegmentator and computes
   the EDT-based distance. Cancellable / optional. Updates meta.json when done.

Both are pure functions on (job_id, store, ...); the FastAPI layer just spins
them on a thread executor.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import nibabel as nib
import numpy as np
import torch

from app.jobs import JobMeta, JobStore
from app.pipeline import fusion as fusion_mod
from app.pipeline import metrics as metrics_mod
from app.pipeline import postprocess as postprocess_mod
from app.pipeline.distance import (
    compute_tumour_vessel_distance,
    pick_vessel_mask,
    run_total_segmentator,
    save_vessel_mask,
)
from app.pipeline.io_nifti import CTVolume, NiftiLoadError, load_ct_nifti, load_segmentation
from app.pipeline.liver_pass import predict_liver_volume
from app.pipeline.models import ModelRegistry
from app.pipeline.preprocess import resample_mask_z_back, resample_z, resample_z_back
from app.pipeline.tumour_pass import segformer_tumour_volume, unet_tumour_volume


log = logging.getLogger("hepalys.worker")


# ── small helpers ─────────────────────────────────────────────────────────────

def _job_path(store: JobStore, job_id: str, name: str) -> Path:
    return store.dir_for(job_id) / name


def _save_npy(path: Path, arr: np.ndarray) -> None:
    """Atomic .npy write via tmp file + replace.

    On Windows an existing .npy that's been opened via np.load(mmap_mode='r')
    keeps a file handle alive and a plain np.save() then fails with EINVAL.
    Writing through an explicit file handle (so numpy doesn't auto-append .npy)
    and atomically replacing the destination avoids the issue.
    """
    import os, time
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    with open(tmp, "wb") as f:
        np.save(f, arr, allow_pickle=False)
    for attempt in range(8):
        try:
            os.replace(str(tmp), str(path))  # atomic on Windows + POSIX
            return
        except PermissionError:
            # Destination may still be mmap-locked by a concurrent reader; back off.
            time.sleep(0.15)
    # Last-resort: remove the destination then move the tmp into place.
    try:
        path.unlink(missing_ok=True)
        tmp.rename(path)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        finally:
            raise


def _begin_stage(meta: JobMeta, store: JobStore, name: str) -> None:
    meta.stage(name).begin()
    store.save(meta)


def _end_stage(meta: JobMeta, store: JobStore, name: str, status: str = "done",
                error: str | None = None) -> None:
    meta.stage(name).finish(status=status, error=error)
    store.save(meta)


def _set_error(meta: JobMeta, store: JobStore, message: str) -> None:
    meta.status = "error"
    meta.error = message
    store.save(meta)


# ── main segmentation pipeline ────────────────────────────────────────────────

def run_segmentation(job_id: str, registry: ModelRegistry, store: JobStore,
                     fusion_method: str = fusion_mod.WEIGHTED,
                     fusion_alpha: float = fusion_mod.DEFAULT_ALPHA,
                     gt_seg_path: Path | None = None) -> JobMeta:
    """Runs preprocess → liver → segformer → unet → fusion → postproc.

    If `gt_seg_path` is given (LiTS-style segmentation NIfTI), records Dice vs GT
    for engineer-facing verification — never shown as the operational result.
    """
    meta = store.load(job_id)
    if meta is None:
        raise RuntimeError(f"Unknown job: {job_id}")
    meta.status = "running"
    meta.fusion_method = fusion_method
    meta.fusion_alpha = float(fusion_alpha)
    meta.device = str(registry.device)
    store.save(meta)

    upload_path = next(store.dir_for(job_id).glob("upload.nii*"), None)
    if upload_path is None:
        _set_error(meta, store, "No uploaded NIfTI found for this job.")
        return meta

    try:
        # ── Stage: load ──────────────────────────────────────────────────────
        _begin_stage(meta, store, "load")
        try:
            ct: CTVolume = load_ct_nifti(upload_path)
        except NiftiLoadError as e:
            _end_stage(meta, store, "load", status="error", error=str(e))
            _set_error(meta, store, str(e))
            return meta

        meta.shape = ct.shape
        meta.spacing_mm = ct.spacing_mm
        meta.voxel_volume_mm3 = ct.voxel_volume_mm3
        _save_npy(_job_path(store, job_id, "vol.npy"), ct.array)
        _save_npy(_job_path(store, job_id, "affine.npy"), ct.affine)
        _end_stage(meta, store, "load")

        # ── Z-resample for SegFormer (target_z_mm from checkpoint) ────────────
        sf = registry.segformer
        un = registry.unet
        target_z = sf.target_z_mm

        vol_r, _ = resample_z(ct.array, ct.spacing_mm, target_z_mm=target_z)

        # ── Stage: liver (full-slice SegFormer → predicted liver mask) ───────
        _begin_stage(meta, store, "liver")
        liver_r = predict_liver_volume(vol_r, sf, registry.device)
        _end_stage(meta, store, "liver")

        if liver_r.sum() == 0:
            msg = (
                "Liver could not be localised in this volume. "
                "Check that the upload is an abdominal CT covering the liver."
            )
            _set_error(meta, store, msg)
            return meta

        liver_native = resample_mask_z_back(liver_r, ct.shape[2])
        _save_npy(_job_path(store, job_id, "liver_mask.npy"), liver_native)

        # ── Stage: SegFormer tumour (cropped) ───────────────────────────────
        _begin_stage(meta, store, "segformer")
        prob_sf_r = segformer_tumour_volume(vol_r, liver_r, sf, registry.device)
        prob_sf_native = resample_z_back(prob_sf_r, ct.shape[2])
        _save_npy(_job_path(store, job_id, "prob_sf.npy"), prob_sf_native)
        _end_stage(meta, store, "segformer")

        # ── Stage: UNet++ tumour (in native depth) ──────────────────────────
        _begin_stage(meta, store, "unet")
        prob_un_native = unet_tumour_volume(ct.array, liver_native, un, registry.device)
        _save_npy(_job_path(store, job_id, "prob_un.npy"), prob_un_native)
        _end_stage(meta, store, "unet")

        # ── Stage: fusion ────────────────────────────────────────────────────
        _begin_stage(meta, store, "fusion")
        prob_fused = fusion_mod.fuse(
            prob_sf_native, prob_un_native,
            method=fusion_method, alpha=fusion_alpha,
            head=registry.fusion_head, device=registry.device,
        )
        _end_stage(meta, store, "fusion")

        # ── Stage: post-process ─────────────────────────────────────────────
        _begin_stage(meta, store, "postproc")
        tumour_mask = postprocess_mod.refine_tumour_mask(prob_fused, ct.array,
                                                          liver_mask=liver_native)
        _save_npy(_job_path(store, job_id, f"tumour_mask_{fusion_method}.npy"), tumour_mask)
        _save_npy(_job_path(store, job_id, "tumour_mask.npy"), tumour_mask)  # convenience copy
        _end_stage(meta, store, "postproc")

        # ── Metrics ──────────────────────────────────────────────────────────
        tvol = metrics_mod.tumour_volume(tumour_mask, ct.voxel_volume_mm3)
        meta.tumour_voxels = tvol["voxels"]
        meta.tumour_volume_mm3 = tvol["mm3"]
        meta.tumour_volume_ml = tvol["mL"]
        meta.mean_confidence = metrics_mod.mean_tumour_confidence(prob_fused, tumour_mask)
        meta.n_tumour_slices = metrics_mod.tumour_slice_count(tumour_mask)
        meta.hero_slice = metrics_mod.find_hero_slice(tumour_mask)
        meta.no_tumour_detected = (tvol["voxels"] == 0)

        # Optional: Dice vs GT for verification runs
        if gt_seg_path is not None and Path(gt_seg_path).is_file():
            try:
                gt = load_segmentation(gt_seg_path)
                gt_tumour = (gt == 2).astype(np.uint8)
                if gt_tumour.shape == tumour_mask.shape:
                    meta.dice_vs_gt = metrics_mod.dice(tumour_mask, gt_tumour)
                else:
                    log.warning("GT shape mismatch: %s vs %s", gt_tumour.shape, tumour_mask.shape)
            except Exception as e:
                log.warning("Dice-vs-GT skipped: %s", e)

        meta.status = "segmentation_done"
        store.save(meta)
        return meta

    except Exception as e:
        log.exception("Segmentation failed for job %s", job_id)
        # mark whichever stage was running as errored
        for s in meta.stages:
            if s.status == "running":
                s.finish(status="error", error=str(e))
        _set_error(meta, store, f"Pipeline error: {e}")
        return meta


# ── vessel-distance pipeline ─────────────────────────────────────────────────

def run_vessel_distance(job_id: str, store: JobStore, *, use_gpu: bool = True,
                         fast: bool = False) -> JobMeta:
    """TotalSegmentator + EDT distance. Updates meta and writes vessel_mask.npy.

    Must run after run_segmentation has produced tumour_mask.npy + affine.npy.
    """
    meta = store.load(job_id)
    if meta is None:
        raise RuntimeError(f"Unknown job: {job_id}")
    if meta.status not in ("segmentation_done", "done"):
        # Allow re-runs but require segmentation to be complete
        if not (store.dir_for(job_id) / "tumour_mask.npy").is_file():
            raise RuntimeError("Cannot run vessel distance before segmentation completes.")

    job_dir = store.dir_for(job_id)
    upload_path = next(job_dir.glob("upload.nii*"))
    tumour_mask = np.load(str(job_dir / "tumour_mask.npy"))
    affine = np.load(str(job_dir / "affine.npy"))
    spacing = tuple(meta.spacing_mm) if meta.spacing_mm else None

    try:
        # ── Stage: totalsegmentator ─────────────────────────────────────────
        _begin_stage(meta, store, "totalseg")
        if tumour_mask.sum() == 0:
            # No tumour → vessel distance is meaningless. Mark skipped, done.
            _end_stage(meta, store, "totalseg", status="skipped")
            _end_stage(meta, store, "distance", status="skipped")
            meta.status = "done"
            store.save(meta)
            return meta

        ts_dir = job_dir / "totalseg"
        run_total_segmentator(upload_path, ts_dir, use_gpu=use_gpu, fast=fast)
        _end_stage(meta, store, "totalseg")

        # ── Stage: EDT distance ─────────────────────────────────────────────
        _begin_stage(meta, store, "distance")
        vessel_path = pick_vessel_mask(ts_dir)
        result = compute_tumour_vessel_distance(tumour_mask, vessel_path, spacing or (1.0, 1.0, 1.0))
        if vessel_path is not None:
            save_vessel_mask(vessel_path, tumour_mask.shape, affine, job_dir / "vessel_mask.nii.gz")
            # Also cache a small .npy aligned to the CT grid for the renderer.
            vmask_aligned = nib.load(str(job_dir / "vessel_mask.nii.gz")).get_fdata().astype(np.uint8)
            _save_npy(_job_path(store, job_id, "vessel_mask.npy"), vmask_aligned)

        meta.min_dist_mm = result.min_dist_mm
        meta.mean_dist_mm = result.mean_dist_mm
        meta.risk_flag = result.risk_flag
        meta.nearest_tumour_voxel = list(result.nearest_tumour_voxel) if result.nearest_tumour_voxel else None
        meta.nearest_vessel_voxel = list(result.nearest_vessel_voxel) if result.nearest_vessel_voxel else None
        meta.vessel_file_used = result.vessel_file_used
        _end_stage(meta, store, "distance")

        meta.status = "done"
        store.save(meta)
        return meta

    except Exception as e:
        log.exception("Vessel distance failed for job %s", job_id)
        for s in meta.stages:
            if s.status == "running":
                s.finish(status="error", error=str(e))
        meta.error = f"Vessel-distance error: {e}"
        # Don't kill the whole job — segmentation is still valid
        meta.status = "done"
        store.save(meta)
        return meta


# ── re-fusion (cheap; uses cached probs) ─────────────────────────────────────

def refuse(job_id: str, store: JobStore, registry: ModelRegistry, *,
           method: str, alpha: float = fusion_mod.DEFAULT_ALPHA) -> JobMeta:
    """Re-run only fusion + post-process from cached prob maps. Updates metrics."""
    meta = store.load(job_id)
    if meta is None:
        raise RuntimeError(f"Unknown job: {job_id}")

    job_dir = store.dir_for(job_id)
    vol = np.load(str(job_dir / "vol.npy"))
    prob_sf = np.load(str(job_dir / "prob_sf.npy"))
    prob_un = np.load(str(job_dir / "prob_un.npy"))

    prob_fused = fusion_mod.fuse(prob_sf, prob_un, method=method, alpha=alpha,
                                  head=registry.fusion_head, device=registry.device)
    liver_mask_path = job_dir / "liver_mask.npy"
    liver_mask = np.load(str(liver_mask_path)) if liver_mask_path.is_file() else None
    tumour_mask = postprocess_mod.refine_tumour_mask(prob_fused, vol, liver_mask=liver_mask)

    _save_npy(_job_path(store, job_id, f"tumour_mask_{method}.npy"), tumour_mask)
    _save_npy(_job_path(store, job_id, "tumour_mask.npy"), tumour_mask)

    voxel_vol = meta.voxel_volume_mm3 or float(np.prod(meta.spacing_mm or (1, 1, 1)))
    tvol = metrics_mod.tumour_volume(tumour_mask, voxel_vol)
    meta.fusion_method = method
    meta.fusion_alpha = float(alpha)
    meta.tumour_voxels = tvol["voxels"]
    meta.tumour_volume_mm3 = tvol["mm3"]
    meta.tumour_volume_ml = tvol["mL"]
    meta.mean_confidence = metrics_mod.mean_tumour_confidence(prob_fused, tumour_mask)
    meta.n_tumour_slices = metrics_mod.tumour_slice_count(tumour_mask)
    meta.hero_slice = metrics_mod.find_hero_slice(tumour_mask)
    meta.no_tumour_detected = (tvol["voxels"] == 0)

    # Invalidate cached slice PNGs for previously rendered fusion method
    slices_root = job_dir / "slices"
    if slices_root.exists():
        for child in slices_root.iterdir():
            if child.is_dir():
                for f in child.glob("*.png"):
                    try:
                        f.unlink()
                    except OSError:
                        pass

    store.save(meta)
    return meta
