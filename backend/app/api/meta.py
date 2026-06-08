"""Health, logo, info endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Request, Response
from fastapi.responses import FileResponse, JSONResponse

from app import config


router = APIRouter(prefix="/api", tags=["meta"])


@router.get("/health")
async def health(request: Request):
    registry = request.app.state.registry
    return {
        "status": "ok",
        "device": str(registry.device),
        "has_fusion_head": registry.has_fusion_head,
        "model_dir": str(config.MODEL_DIR),
        "logo_available": config.resolve_logo_path() is not None,
        "version": "1.0.0",
    }


@router.get("/logo")
async def logo():
    path = config.resolve_logo_path()
    if path is None:
        return JSONResponse({"detail": "Logo not configured"}, status_code=404)
    # Cache for the session — the logo is static during a run.
    return FileResponse(
        str(path),
        media_type=_guess_media(path.suffix),
        headers={"Cache-Control": "public, max-age=3600"},
    )


def _guess_media(suffix: str) -> str:
    suffix = suffix.lower()
    return {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".svg": "image/svg+xml",
        ".webp": "image/webp",
    }.get(suffix, "application/octet-stream")
