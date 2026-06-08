"""Hepalys FastAPI app — entry point.

Models are loaded once at lifespan startup and stored on app.state.
ML jobs are scheduled on a single-worker thread pool (one GPU, no thrash).
TotalSegmentator runs on its own thread pool so vessel-distance work doesn't
block segmentation throughput.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.api import jobs as jobs_router
from app.api import meta as meta_router
from app.api import segment as segment_router
from app.jobs import JobStore
from app.pipeline.models import load_all


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(name)s  %(message)s",
)
log = logging.getLogger("hepalys")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Hepalys backend starting up")
    log.info("MODEL_DIR=%s  JOB_STORE=%s", config.MODEL_DIR, config.JOB_STORE)

    log.info("Loading SegFormer + UNet++...")
    registry = load_all()
    log.info("Models loaded on %s (fusion_head=%s)",
             registry.device, registry.has_fusion_head)

    store = JobStore()
    orphans = store.recover_orphans()
    if orphans:
        log.warning("Recovered %d orphaned job(s) — stages marked error", orphans)

    # Single-worker GPU executor (serialises ML), and a 2-thread executor for the
    # slow TotalSegmentator stage so a vessel run never blocks segmentation jobs.
    ml_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="hepalys-ml")
    vessel_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="hepalys-vessel")

    app.state.registry = registry
    app.state.store = store
    app.state.ml_executor = ml_executor
    app.state.vessel_executor = vessel_executor

    try:
        yield
    finally:
        ml_executor.shutdown(wait=False, cancel_futures=False)
        vessel_executor.shutdown(wait=False, cancel_futures=False)
        log.info("Hepalys backend shutting down")


app = FastAPI(
    title="Hepalys",
    description="Liver tumour segmentation, fusion and vessel-distance pipeline.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(meta_router.router)
app.include_router(segment_router.router)
app.include_router(jobs_router.router)
