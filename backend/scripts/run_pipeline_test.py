"""End-to-end pipeline sanity check.

    python -m scripts.run_pipeline_test volume-42 [--no-vessel]
    python -m scripts.run_pipeline_test volume-41 --no-vessel    # known no-tumour case

Run from F:\\Tumor DS\\backend. Loads the real models, runs every stage on a
real CT volume from F:\\Tumor DS\\data\\, prints metrics and stage timings.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

# Allow running as a script without `pip install -e .`
SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import config  # noqa: E402
from app.jobs import JobStore  # noqa: E402
from app.pipeline.models import load_all  # noqa: E402
from app.worker import run_segmentation, run_vessel_distance  # noqa: E402


DATA_DIR = config.PROJECT_ROOT / "data"


def fmt_stage_table(stages) -> str:
    rows = [(s.name, s.status, f"{s.seconds:.2f}s", s.error or "")
            for s in stages]
    name_w = max(6, max(len(r[0]) for r in rows))
    status_w = max(8, max(len(r[1]) for r in rows))
    out = [f"  {'STAGE'.ljust(name_w)}  {'STATUS'.ljust(status_w)}  {'TIME':>8}  ERROR"]
    out.append(f"  {'-'*name_w}  {'-'*status_w}  {'-'*8}  -----")
    for name, status, t, err in rows:
        out.append(f"  {name.ljust(name_w)}  {status.ljust(status_w)}  {t:>8}  {err}")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("name", help="Volume name (e.g. volume-42); resolved against data dir")
    parser.add_argument("--no-vessel", action="store_true",
                        help="Skip the slow TotalSegmentator stage")
    parser.add_argument("--cpu", action="store_true", help="Force CPU even if CUDA is available")
    parser.add_argument("--gt", help="Optional path to ground-truth segmentation NIfTI")
    args = parser.parse_args()

    if args.cpu:
        import os
        os.environ["HEPALYS_FORCE_CPU"] = "yes"

    vol_path = (DATA_DIR / args.name).with_suffix(".nii")
    if not vol_path.is_file():
        vol_path = (DATA_DIR / args.name).with_suffix(".nii.gz")
    if not vol_path.is_file():
        print(f"!! Could not find {args.name}.nii(.gz) under {DATA_DIR}", file=sys.stderr)
        return 2

    # Auto-detect a matching GT segmentation if --gt not given
    gt_path = Path(args.gt) if args.gt else None
    if gt_path is None:
        guess = DATA_DIR / args.name.replace("volume", "segmentation")
        for suffix in (".nii", ".nii.gz"):
            candidate = guess.with_suffix(suffix)
            if candidate.is_file():
                gt_path = candidate
                break

    print(f"[setup] Volume: {vol_path}")
    if gt_path:
        print(f"[setup] GT:     {gt_path}  (will report Dice vs GT)")
    else:
        print(f"[setup] GT:     none (skipping Dice)")

    # Fresh per-run job dir
    store = JobStore()
    meta = store.create(filename=vol_path.name)
    job_dir = store.dir_for(meta.job_id)
    shutil.copy(vol_path, job_dir / f"upload{''.join(vol_path.suffixes)}")
    print(f"[setup] Job ID: {meta.job_id}")

    # Load models
    t0 = time.time()
    print(f"[setup] Loading models...")
    registry = load_all()
    print(f"[setup] Loaded in {time.time()-t0:.1f}s on {registry.device}")

    # Run segmentation
    print(f"\n=== Segmentation ===")
    t0 = time.time()
    meta = run_segmentation(meta.job_id, registry, store, gt_seg_path=gt_path)
    seg_time = time.time() - t0

    print(fmt_stage_table([s for s in meta.stages
                           if s.name in ("load", "liver", "segformer", "unet", "fusion", "postproc")]))
    print(f"\n[segmentation] total wall time: {seg_time:.1f}s")
    print(f"[segmentation] status: {meta.status}")
    if meta.error:
        print(f"[segmentation] ERROR: {meta.error}")
        return 1

    print(f"\n=== Results (segmentation only) ===")
    print(f"  Shape:               {meta.shape}")
    print(f"  Spacing (mm):        {tuple(round(s,3) for s in meta.spacing_mm)}")
    print(f"  Voxel volume (mm³):  {meta.voxel_volume_mm3:.3f}")
    print(f"  Fusion method:       {meta.fusion_method}  (alpha={meta.fusion_alpha})")
    print(f"  Tumour voxels:       {meta.tumour_voxels}")
    print(f"  Tumour volume:       {meta.tumour_volume_ml:.2f} mL  ({meta.tumour_volume_mm3:.0f} mm³)"
          if meta.tumour_volume_ml is not None else "  Tumour volume: —")
    print(f"  Mean confidence:     {meta.mean_confidence*100:.1f} %" if meta.mean_confidence is not None else "  Mean confidence: —")
    print(f"  Slices w/ tumour:    {meta.n_tumour_slices}")
    print(f"  Hero slice (axial):  {meta.hero_slice}")
    print(f"  No tumour detected:  {meta.no_tumour_detected}")
    if meta.dice_vs_gt is not None:
        print(f"  Dice vs GT:          {meta.dice_vs_gt:.4f}")

    if args.no_vessel:
        print("\n[vessel] skipped (--no-vessel)")
        print(f"\n[done] Job dir: {job_dir}")
        return 0

    print(f"\n=== Tumour–vessel distance (TotalSegmentator) ===")
    print("    NOTE: first run downloads ~1 GB of weights and is slow (5-15 min on GPU).")
    t0 = time.time()
    use_gpu = str(registry.device) == "cuda" and not args.cpu
    meta = run_vessel_distance(meta.job_id, store, use_gpu=use_gpu, fast=not use_gpu)
    print(f"[vessel] wall time: {time.time()-t0:.1f}s")
    print(fmt_stage_table([s for s in meta.stages if s.name in ("totalseg", "distance")]))

    print(f"\n=== Final results ===")
    if meta.min_dist_mm is not None:
        print(f"  Min tumour–vessel dist: {meta.min_dist_mm:.2f} mm")
        print(f"  Mean tumour–vessel dist: {meta.mean_dist_mm:.2f} mm")
        print(f"  Risk flag (<20 mm):     {meta.risk_flag}")
        print(f"  Vessel file used:       {meta.vessel_file_used}")
    else:
        print("  Vessel distance: not available (no tumour or no vessel mask found)")

    print(f"\n[done] Job dir: {job_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
