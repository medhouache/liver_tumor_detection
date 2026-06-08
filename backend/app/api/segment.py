"""Upload + start a segmentation job."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Request, UploadFile

from app.schemas import SubmitJobOut
from app.worker import run_segmentation, run_vessel_distance


log = logging.getLogger("hepalys.api.segment")

router = APIRouter(prefix="/api", tags=["segment"])


ALLOWED_EXTS = (".nii", ".nii.gz")


@router.post("/segment", response_model=SubmitJobOut)
async def segment(request: Request, background_tasks: BackgroundTasks,
                   file: UploadFile = File(...)):
    """Accept a .nii / .nii.gz upload and start the pipeline as a background job."""
    name = (file.filename or "upload").lower()
    if not name.endswith(ALLOWED_EXTS):
        raise HTTPException(status_code=400,
                             detail=f"Unsupported file type. Upload a .nii or .nii.gz volume.")

    store = request.app.state.store
    registry = request.app.state.registry

    meta = store.create(filename=file.filename or "upload.nii")
    job_dir = store.dir_for(meta.job_id)

    # Pick a target name that preserves the .gz suffix
    target = job_dir / ("upload.nii.gz" if name.endswith(".nii.gz") else "upload.nii")
    try:
        with open(target, "wb") as f:
            shutil.copyfileobj(file.file, f, length=8 * 1024 * 1024)
    finally:
        file.file.close()
    # Best-effort size check (uvicorn already enforces a body limit via gunicorn/uvicorn).
    size = target.stat().st_size
    if size < 1024 * 1024:
        # < 1 MB — almost certainly not a CT volume
        raise HTTPException(status_code=400,
                             detail=f"Uploaded file is too small to be a CT volume ({size} bytes).")

    log.info("Job %s: queued (%s, %.1f MB)", meta.job_id, target.name, size / 1e6)

    # Schedule segmentation then vessel-distance, on separate executors.
    ml_executor = request.app.state.ml_executor
    vessel_executor = request.app.state.vessel_executor

    def _run_pipeline():
        try:
            updated = run_segmentation(meta.job_id, registry, store)
            if updated.status == "error":
                log.warning("Job %s: segmentation failed (%s)", meta.job_id, updated.error)
                return
            # Hand off to the vessel executor (does not block ML executor)
            use_gpu = str(registry.device) == "cuda"
            vessel_executor.submit(_run_vessel_safely, meta.job_id, use_gpu)
        except Exception:
            log.exception("Job %s: pipeline crashed", meta.job_id)

    def _run_vessel_safely(job_id: str, use_gpu: bool):
        try:
            # CPU paths: use fast mode by default
            run_vessel_distance(job_id, store, use_gpu=use_gpu, fast=not use_gpu)
        except Exception:
            log.exception("Job %s: vessel stage crashed", job_id)

    ml_executor.submit(_run_pipeline)

    return SubmitJobOut(job_id=meta.job_id, filename=meta.filename, status=meta.status)
