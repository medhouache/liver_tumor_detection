"""Diagnose a finished pipeline run vs the supplied GT segmentation."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import config  # noqa: E402
from app.jobs import JobStore  # noqa: E402
from app.pipeline.io_nifti import load_segmentation  # noqa: E402
from app.pipeline.metrics import dice  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("job_id")
    parser.add_argument("gt", help="Path to GT segmentation NIfTI (LiTS class labels)")
    args = parser.parse_args()

    store = JobStore()
    job_dir = store.dir_for(args.job_id)
    if not job_dir.is_dir():
        print(f"!! Job {args.job_id} not found in {store.root}", file=sys.stderr)
        return 2

    meta = store.load(args.job_id)
    print(f"=== Job {args.job_id} ===  ({meta.filename if meta else ''})")

    gt = load_segmentation(args.gt)
    print(f"GT shape:     {gt.shape}")
    print(f"GT classes:   {sorted(set(np.unique(gt).tolist()))}")
    gt_liver = (gt >= 1).astype(np.uint8)
    gt_tumour = (gt == 2).astype(np.uint8)
    print(f"GT liver voxels:  {int(gt_liver.sum())}")
    print(f"GT tumour voxels: {int(gt_tumour.sum())}")
    if gt_tumour.sum() == 0:
        print("  -> GT has NO tumour. Any positive prediction is a false positive.")

    # Load pipeline artefacts
    vol = np.load(str(job_dir / "vol.npy"))
    liver_pred = np.load(str(job_dir / "liver_mask.npy"))
    prob_sf = np.load(str(job_dir / "prob_sf.npy"))
    prob_un = np.load(str(job_dir / "prob_un.npy"))
    tumour_mask = np.load(str(job_dir / "tumour_mask.npy"))

    print(f"\n=== Predicted liver ===")
    print(f"liver_pred shape: {liver_pred.shape}  voxels: {int(liver_pred.sum())}")
    print(f"Dice (pred liver vs GT liver): {dice(liver_pred, gt_liver):.4f}")
    over = int(((liver_pred == 1) & (gt_liver == 0)).sum())
    print(f"Predicted-liver voxels OUTSIDE GT liver: {over} "
          f"({over / max(1, int(liver_pred.sum())) * 100:.2f} % of pred liver)")
    under = int(((liver_pred == 0) & (gt_liver == 1)).sum())
    print(f"GT-liver voxels MISSED by pred:          {under} "
          f"({under / max(1, int(gt_liver.sum())) * 100:.2f} % of GT liver)")

    print(f"\n=== Tumour probability maps ===")
    for name, arr in (("prob_sf", prob_sf), ("prob_un", prob_un)):
        within = arr[gt_liver > 0] if gt_liver.sum() else arr
        outside = arr[gt_liver == 0]
        print(f"  {name}: max={arr.max():.3f}  mean={arr.mean():.4f}  "
              f"mean_inside_liver={within.mean():.4f}  mean_outside_liver={outside.mean():.4f}")
        for t in (0.2, 0.3, 0.5):
            print(f"      voxels at >{t}: total={int((arr>t).sum())}  inside_liver={int(((arr>t)&(gt_liver>0)).sum())}")

    print(f"\n=== Final tumour mask ===")
    print(f"voxels: {int(tumour_mask.sum())}  in {int((tumour_mask.sum(axis=(0,1))>0).sum())} slices")
    if gt_tumour.sum() > 0:
        print(f"Dice vs GT tumour: {dice(tumour_mask, gt_tumour):.4f}")
    fp_voxels = int(((tumour_mask == 1) & (gt_tumour == 0)).sum())
    print(f"False-positive voxels (pred tumour ∩ GT-no-tumour): {fp_voxels}")
    fp_in_liver = int(((tumour_mask == 1) & (gt_tumour == 0) & (gt_liver == 1)).sum())
    fp_out_liver = int(((tumour_mask == 1) & (gt_liver == 0)).sum())
    print(f"  of which inside GT-liver:  {fp_in_liver}")
    print(f"  of which outside GT-liver: {fp_out_liver}")

    # Which slices have the most FP and what's the prob distribution there?
    fp_per_slice = ((tumour_mask == 1) & (gt_tumour == 0)).sum(axis=(0, 1))
    worst = int(np.argmax(fp_per_slice))
    print(f"  worst FP slice z={worst} with {int(fp_per_slice[worst])} voxels")

    # Check HU range of false positive voxels — should still be soft tissue
    fp_mask = (tumour_mask == 1) & (gt_tumour == 0)
    if fp_mask.any():
        fp_hu = vol[fp_mask]
        print(f"  FP voxel HU stats: min={fp_hu.min():.0f} max={fp_hu.max():.0f} mean={fp_hu.mean():.0f}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
