"""Job status, result, slice rendering, refusion, mask download, report."""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response, StreamingResponse

import nibabel as nib

from app.jobs import JobStore, SEGMENTATION_STAGES, ALL_STAGES
from app.pipeline import fusion as fusion_mod
from app.pipeline import report as report_mod
from app.pipeline.io_nifti import save_mask_nifti
from app.pipeline.render import render_slice_png
from app.schemas import JobResultOut, JobStatusOut, RefuseOut, StageOut
from app.worker import refuse as refuse_op


log = logging.getLogger("hepalys.api.jobs")
router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def _store(request: Request) -> JobStore:
    return request.app.state.store


def _meta_or_404(request: Request, job_id: str):
    meta = _store(request).load(job_id)
    if meta is None:
        raise HTTPException(404, f"Job not found: {job_id}")
    return meta


def _stage_out(stages) -> list[StageOut]:
    return [StageOut(name=s.name, status=s.status, seconds=s.seconds, error=s.error,
                     started_at=s.started_at)
             for s in stages]


# ── status / result ─────────────────────────────────────────────────────────

@router.get("/{job_id}/status", response_model=JobStatusOut)
async def status(request: Request, job_id: str):
    meta = _meta_or_404(request, job_id)
    store = _store(request)
    return JobStatusOut(
        job_id=meta.job_id,
        filename=meta.filename,
        created_at=meta.created_at,
        status=meta.status,
        error=meta.error,
        progress_segmentation=store.overall_progress(meta, include_vessel=False),
        progress_total=store.overall_progress(meta, include_vessel=True),
        stages=_stage_out(meta.stages),
    )


@router.get("/{job_id}/result", response_model=JobResultOut)
async def result(request: Request, job_id: str):
    meta = _meta_or_404(request, job_id)
    return JobResultOut(
        job_id=meta.job_id,
        filename=meta.filename,
        status=meta.status,
        device=meta.device,
        shape=meta.shape,
        spacing_mm=meta.spacing_mm,
        voxel_volume_mm3=meta.voxel_volume_mm3,
        fusion_method=meta.fusion_method,
        fusion_alpha=meta.fusion_alpha,
        tumour_voxels=meta.tumour_voxels,
        tumour_volume_mm3=meta.tumour_volume_mm3,
        tumour_volume_ml=meta.tumour_volume_ml,
        mean_confidence=meta.mean_confidence,
        n_tumour_slices=meta.n_tumour_slices,
        hero_slice=meta.hero_slice,
        no_tumour_detected=meta.no_tumour_detected,
        dice_vs_gt=meta.dice_vs_gt,
        min_dist_mm=meta.min_dist_mm,
        mean_dist_mm=meta.mean_dist_mm,
        risk_flag=meta.risk_flag,
        vessel_file_used=meta.vessel_file_used,
        nearest_tumour_voxel=meta.nearest_tumour_voxel,
        nearest_vessel_voxel=meta.nearest_vessel_voxel,
        stages=_stage_out(meta.stages),
    )


@router.get("")
async def list_jobs(request: Request):
    metas = _store(request).list()
    return [
        {
            "job_id": m.job_id, "filename": m.filename, "status": m.status,
            "created_at": m.created_at, "tumour_volume_ml": m.tumour_volume_ml,
            "no_tumour_detected": m.no_tumour_detected,
        }
        for m in metas
    ]


# ── refuse (re-fusion from cached probs) ────────────────────────────────────

@router.post("/{job_id}/refuse", response_model=RefuseOut)
async def post_refuse(request: Request, job_id: str,
                       method: str = Query(default="weighted"),
                       alpha: float = Query(default=0.6, ge=0.0, le=1.0)):
    if method not in fusion_mod.ALL_METHODS:
        raise HTTPException(400, f"Unknown fusion method: {method}")
    meta = _meta_or_404(request, job_id)
    store = _store(request)
    registry = request.app.state.registry

    # cached probs must exist
    job_dir = store.dir_for(job_id)
    if not (job_dir / "prob_sf.npy").is_file() or not (job_dir / "prob_un.npy").is_file():
        raise HTTPException(409, "Probability maps not yet available — segmentation in progress.")

    # Evict any mmap-backed cache for this job FIRST so refusion can overwrite the
    # tumour mask file on Windows (a held mmap blocks the open-for-write).
    _invalidate_cache(job_id)
    meta = refuse_op(job_id, store, registry, method=method, alpha=alpha)
    return RefuseOut(
        job_id=job_id,
        fusion_method=meta.fusion_method,
        tumour_volume_ml=meta.tumour_volume_ml,
        tumour_volume_mm3=meta.tumour_volume_mm3,
        mean_confidence=meta.mean_confidence,
        n_tumour_slices=meta.n_tumour_slices,
        hero_slice=meta.hero_slice,
        no_tumour_detected=meta.no_tumour_detected,
    )


# ── slice rendering ─────────────────────────────────────────────────────────

# Lightweight per-process cache of the heavy arrays so consecutive slice GETs are fast.
_ARRAY_CACHE: dict[str, dict] = {}


def _job_arrays(store: JobStore, job_id: str) -> dict:
    if job_id in _ARRAY_CACHE:
        return _ARRAY_CACHE[job_id]
    job_dir = store.dir_for(job_id)
    data: dict[str, np.ndarray] = {}
    for key, fname in (("vol", "vol.npy"), ("liver", "liver_mask.npy"),
                        ("tumour", "tumour_mask.npy"), ("vessel", "vessel_mask.npy")):
        p = job_dir / fname
        if p.is_file():
            data[key] = np.load(str(p), mmap_mode="r")
    # Bound the cache to ~4 jobs so a long-running server doesn't grow forever.
    if len(_ARRAY_CACHE) >= 4:
        _ARRAY_CACHE.pop(next(iter(_ARRAY_CACHE)))
    _ARRAY_CACHE[job_id] = data
    return data


def _invalidate_cache(job_id: str) -> None:
    _ARRAY_CACHE.pop(job_id, None)


@router.get("/{job_id}/slice/{z}")
async def slice_png(request: Request, job_id: str, z: int,
                     overlays: str = Query(default="liver,tumour,vessel,line"),
                     wl: int = Query(default=50),
                     ww: int = Query(default=400)):
    """Render a single axial slice as PNG with the requested overlays.

    overlays: comma-separated subset of {liver, tumour, vessel, line}.
    """
    meta = _meta_or_404(request, job_id)
    arrays = _job_arrays(_store(request), job_id)
    if "vol" not in arrays:
        raise HTTPException(409, "Volume not yet loaded.")

    vol = arrays["vol"]
    if z < 0 or z >= vol.shape[2]:
        raise HTTPException(400, f"z out of range [0, {vol.shape[2] - 1}]")

    requested = {o.strip() for o in overlays.split(",") if o.strip()}
    liver = arrays.get("liver")[:, :, z] if "liver" in requested and "liver" in arrays else None
    tumour = arrays.get("tumour")[:, :, z] if "tumour" in requested and "tumour" in arrays else None
    vessel = arrays.get("vessel")[:, :, z] if "vessel" in requested and "vessel" in arrays else None

    line = None
    if "line" in requested and meta.nearest_tumour_voxel and meta.nearest_vessel_voxel:
        t = meta.nearest_tumour_voxel; v = meta.nearest_vessel_voxel
        if t[2] == z or v[2] == z:
            line = ((int(t[0]), int(t[1])), (int(v[0]), int(v[1])))

    png = render_slice_png(
        vol[:, :, z], liver_mask=liver, tumour_mask=tumour, vessel_mask=vessel,
        distance_line=line, wl=wl, ww=ww,
    )
    return Response(content=png, media_type="image/png",
                    headers={"Cache-Control": "private, max-age=120"})


# Invalidate the per-process array cache on every refusion (tumour_mask changed)
@router.post("/{job_id}/invalidate-cache")
async def invalidate(job_id: str):
    _invalidate_cache(job_id)
    return {"ok": True}


# ── mask download ───────────────────────────────────────────────────────────

@router.get("/{job_id}/mask")
async def download_mask(request: Request, job_id: str,
                         which: str = Query(default="tumour")):
    """Download mask as .nii.gz. which in {tumour, liver, vessel}."""
    meta = _meta_or_404(request, job_id)
    store = _store(request)
    job_dir = store.dir_for(job_id)

    arr_path = job_dir / f"{which}_mask.npy" if which != "tumour" else job_dir / "tumour_mask.npy"
    if not arr_path.is_file():
        raise HTTPException(404, f"{which} mask not available yet.")
    arr = np.load(str(arr_path))
    affine = np.load(str(job_dir / "affine.npy"))
    out_path = job_dir / f"{which}_mask.nii.gz"
    save_mask_nifti(arr, affine, out_path)
    return FileResponse(str(out_path), media_type="application/gzip",
                        filename=f"{which}_{job_id[:8]}.nii.gz")


# ── report ──────────────────────────────────────────────────────────────────

@router.get("/{job_id}/report")
async def report_pdf(request: Request, job_id: str):
    meta = _meta_or_404(request, job_id)
    store = _store(request)
    if meta.status not in ("segmentation_done", "done"):
        raise HTTPException(409, "Report not available yet — pipeline still running.")

    arrays = _job_arrays(store, job_id)
    hero_png = None
    if meta.hero_slice is not None and "vol" in arrays:
        z = meta.hero_slice
        vol = arrays["vol"]
        liver = arrays.get("liver")[:, :, z] if "liver" in arrays else None
        tumour = arrays.get("tumour")[:, :, z] if "tumour" in arrays else None
        vessel = arrays.get("vessel")[:, :, z] if "vessel" in arrays else None
        line = None
        if meta.nearest_tumour_voxel and meta.nearest_vessel_voxel:
            t = meta.nearest_tumour_voxel; v = meta.nearest_vessel_voxel
            if t[2] == z or v[2] == z:
                line = ((int(t[0]), int(t[1])), (int(v[0]), int(v[1])))
        hero_png = render_slice_png(vol[:, :, z], liver_mask=liver, tumour_mask=tumour,
                                     vessel_mask=vessel, distance_line=line)

    stage_timings = {s.name: s.seconds for s in meta.stages if s.status in ("done", "skipped")}
    from app import config as _cfg
    pdf = report_mod.build_report_pdf(
        job_id=meta.job_id,
        filename=meta.filename,
        fusion_method=meta.fusion_method,
        tumour_volume_ml=meta.tumour_volume_ml,
        tumour_volume_mm3=meta.tumour_volume_mm3,
        min_dist_mm=meta.min_dist_mm,
        mean_dist_mm=meta.mean_dist_mm,
        risk_flag=meta.risk_flag,
        mean_confidence=meta.mean_confidence,
        n_tumour_slices=meta.n_tumour_slices or 0,
        stage_timings=stage_timings,
        hero_png_bytes=hero_png,
        logo_path=_cfg.resolve_logo_path(),
    )
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition":
                             f'attachment; filename="hepalys_{job_id[:8]}.pdf"'})
