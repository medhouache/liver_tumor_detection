"""On-disk job registry.

Each job lives at  job_store/<id>/  with a meta.json that captures everything
the API needs to respond without re-running heavy work. Files in the directory:

  upload.nii[.gz]      original upload
  meta.json            machine-readable state (status / stages / metrics)
  vol.npy              original CT (float32, [H, W, D])
  affine.npy           NIfTI affine
  liver_mask.npy       predicted liver mask (uint8)
  prob_sf.npy          SegFormer tumour probability (float32, native resolution)
  prob_un.npy          UNet++ tumour probability (float32, native resolution)
  tumour_mask_<m>.npy  per-fusion-method tumour mask (uint8)
  vessel_mask.npy      vessel mask aligned to CT grid (uint8, present once TS done)
  totalseg/            raw TotalSegmentator output
  slices/              cached PNG renders
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from app import config


# Pipeline stages (in order). Each stage's status:
#   pending → running → done   OR   pending → skipped   OR   error
SEGMENTATION_STAGES = ("load", "liver", "segformer", "unet", "fusion", "postproc")
VESSEL_STAGES = ("totalseg", "distance")
ALL_STAGES = SEGMENTATION_STAGES + VESSEL_STAGES


@dataclass
class Stage:
    name: str
    status: str = "pending"   # pending | running | done | skipped | error
    seconds: float = 0.0
    started_at: float | None = None
    error: str | None = None

    def begin(self) -> None:
        self.status = "running"
        self.started_at = time.time()

    def finish(self, status: str = "done", error: str | None = None) -> None:
        self.status = status
        self.error = error
        if self.started_at is not None:
            self.seconds = time.time() - self.started_at


@dataclass
class JobMeta:
    """Everything we know about a job. Serialised to meta.json."""
    job_id: str
    filename: str
    created_at: float
    status: str = "queued"          # queued | running | segmentation_done | done | error
    error: str | None = None
    stages: list[Stage] = field(default_factory=lambda: [Stage(s) for s in ALL_STAGES])

    # Volume info
    shape: tuple[int, int, int] | None = None
    spacing_mm: tuple[float, float, float] | None = None
    voxel_volume_mm3: float | None = None

    # Results (segmentation)
    fusion_method: str = "weighted"
    fusion_alpha: float = 0.6
    tumour_voxels: int | None = None
    tumour_volume_mm3: float | None = None
    tumour_volume_ml: float | None = None
    mean_confidence: float | None = None
    n_tumour_slices: int | None = None
    hero_slice: int | None = None
    no_tumour_detected: bool = False
    dice_vs_gt: float | None = None  # Set only if a GT segmentation is supplied

    # Results (vessel distance)
    min_dist_mm: float | None = None
    mean_dist_mm: float | None = None
    risk_flag: bool = False
    nearest_tumour_voxel: list[int] | None = None
    nearest_vessel_voxel: list[int] | None = None
    vessel_file_used: str | None = None

    # System
    device: str = "cpu"

    def stage(self, name: str) -> Stage:
        for s in self.stages:
            if s.name == name:
                return s
        raise KeyError(name)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["stages"] = [asdict(s) for s in self.stages]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "JobMeta":
        stages = [Stage(**s) for s in d.pop("stages", [])]
        if not stages:
            stages = [Stage(s) for s in ALL_STAGES]
        # Backwards-compatible coercion for tuple fields stored as lists in JSON
        for key in ("shape", "spacing_mm"):
            if d.get(key) is not None and not isinstance(d[key], tuple):
                d[key] = tuple(d[key])
        meta = cls(stages=stages, **d)
        return meta


class JobStore:
    """Thread-safe in-memory cache + on-disk persistence under JOB_STORE/."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else config.JOB_STORE
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    # ── paths ────────────────────────────────────────────────────────────────
    def dir_for(self, job_id: str) -> Path:
        d = self.root / job_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def meta_path(self, job_id: str) -> Path:
        return self.dir_for(job_id) / "meta.json"

    # ── CRUD ─────────────────────────────────────────────────────────────────
    def new_id(self) -> str:
        return uuid.uuid4().hex[:16]

    def create(self, filename: str) -> JobMeta:
        job_id = self.new_id()
        meta = JobMeta(job_id=job_id, filename=filename, created_at=time.time())
        self.save(meta)
        return meta

    def save(self, meta: JobMeta) -> None:
        with self._lock:
            p = self.meta_path(meta.job_id)
            # Use a PID-tagged tmp file so concurrent saves never collide,
            # and retry the replace because Windows can briefly EACCES it
            # if a polling reader (status endpoint) is opening the file
            # at the same instant.
            import os, time
            tmp = p.with_name(p.name + f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(meta.to_dict(), indent=2, default=str), encoding="utf-8")
            for attempt in range(8):
                try:
                    os.replace(str(tmp), str(p))
                    return
                except PermissionError:
                    time.sleep(0.05 * (attempt + 1))
            # Last resort: write directly (small file, partial-write risk is acceptable)
            try:
                p.write_text(json.dumps(meta.to_dict(), indent=2, default=str), encoding="utf-8")
            finally:
                tmp.unlink(missing_ok=True)

    def recover_orphans(self) -> int:
        """Mark stages stuck in 'running' as errored. Called once at startup.

        When the backend dies mid-job, the in-flight stage stays in 'running' and
        the frontend polls forever. This sweep recovers them so the UI shows a
        clean error and the user can retry.
        """
        count = 0
        for d in self.root.iterdir():
            if not d.is_dir():
                continue
            mp = d / "meta.json"
            if not mp.is_file():
                continue
            meta = self.load(d.name)
            if meta is None:
                continue
            changed = False
            for s in meta.stages:
                if s.status == "running":
                    s.status = "error"
                    s.error = "Interrupted by server restart"
                    changed = True
            if changed:
                if meta.status not in ("done", "segmentation_done"):
                    meta.status = "error"
                    if not meta.error:
                        meta.error = "Job interrupted by server restart — please re-upload."
                self.save(meta)
                count += 1
        return count

    def load(self, job_id: str) -> JobMeta | None:
        p = self.meta_path(job_id)
        if not p.is_file():
            return None
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            return JobMeta.from_dict(raw)
        except Exception:
            return None

    def update(self, job_id: str, **fields: Any) -> JobMeta | None:
        with self._lock:
            meta = self.load(job_id)
            if meta is None:
                return None
            for k, v in fields.items():
                setattr(meta, k, v)
            self.save(meta)
            return meta

    def list(self) -> list[JobMeta]:
        out = []
        for d in self.root.iterdir():
            if d.is_dir() and (d / "meta.json").exists():
                m = self.load(d.name)
                if m:
                    out.append(m)
        return sorted(out, key=lambda m: m.created_at, reverse=True)

    def overall_progress(self, meta: JobMeta, include_vessel: bool = True) -> float:
        """0..1 over segmentation stages, optionally including vessel stages."""
        stages = ALL_STAGES if include_vessel else SEGMENTATION_STAGES
        done = sum(1 for s in meta.stages if s.name in stages and s.status in ("done", "skipped"))
        return done / float(len(stages)) if stages else 0.0
