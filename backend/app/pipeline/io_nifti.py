"""NIfTI I/O and CT-validity heuristics."""
from __future__ import annotations

from pathlib import Path
from dataclasses import dataclass

import nibabel as nib
import numpy as np


class NiftiLoadError(ValueError):
    pass


@dataclass
class CTVolume:
    array: np.ndarray            # [H, W, D] float32 in HU
    spacing_mm: tuple[float, float, float]  # (x, y, z) voxel spacing
    affine: np.ndarray           # 4x4
    header_meta: dict

    @property
    def shape(self) -> tuple[int, int, int]:
        return self.array.shape  # type: ignore

    @property
    def voxel_volume_mm3(self) -> float:
        return float(np.prod(self.spacing_mm))


def load_ct_nifti(path: str | Path) -> CTVolume:
    """Load a .nii or .nii.gz and run basic CT sanity checks.

    Raises NiftiLoadError with a user-friendly message on anything obviously
    not a CT volume.
    """
    path = Path(path)
    if not path.is_file():
        raise NiftiLoadError(f"File not found: {path}")

    try:
        nii = nib.load(str(path))
    except Exception as e:
        raise NiftiLoadError(f"Could not read NIfTI file: {e}") from e

    arr = np.asarray(nii.get_fdata(), dtype=np.float32)
    if arr.ndim != 3:
        raise NiftiLoadError(
            f"Expected a 3-D CT volume, got shape {arr.shape}. "
            "Multi-channel or time-series volumes are not supported."
        )
    if min(arr.shape) < 8:
        raise NiftiLoadError(f"Volume too small to be a CT scan: {arr.shape}")

    # Heuristic: CT volumes have HU values that span large negative (air ~-1000)
    # to clearly positive (soft tissue / bone). If the dynamic range is tiny or
    # the data looks 8-bit, it's probably not raw CT.
    lo, hi = float(arr.min()), float(arr.max())
    if hi - lo < 200:
        raise NiftiLoadError(
            f"Volume HU range is implausibly narrow ([{lo:.0f}, {hi:.0f}]). "
            "Please upload an unprocessed abdominal CT in Hounsfield units."
        )
    # Allow a generous range so we accept clipped or shifted CT data.
    if hi < 50 or lo > 50:
        raise NiftiLoadError(
            f"Volume HU range [{lo:.0f}, {hi:.0f}] does not look like CT. "
            "Expected values spanning negative (air) to positive (tissue) HU."
        )

    zooms = nii.header.get_zooms()
    if len(zooms) < 3 or any(z <= 0 for z in zooms[:3]):
        raise NiftiLoadError(f"Invalid voxel spacing in header: {zooms}")
    spacing = (float(zooms[0]), float(zooms[1]), float(zooms[2]))

    header_meta = {
        "dim": [int(d) for d in nii.header.get_data_shape()],
        "dtype": str(nii.header.get_data_dtype()),
        "spacing_mm": list(spacing),
        "hu_min": lo,
        "hu_max": hi,
        "filename": path.name,
    }
    return CTVolume(array=arr, spacing_mm=spacing, affine=nii.affine, header_meta=header_meta)


def load_segmentation(path: str | Path) -> np.ndarray:
    """Load a LiTS-style segmentation NIfTI (0=bg, 1=liver, 2=tumour)."""
    nii = nib.load(str(path))
    return np.asarray(nii.get_fdata(), dtype=np.int16)


def save_mask_nifti(mask: np.ndarray, affine: np.ndarray, out_path: str | Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = nib.Nifti1Image(mask.astype(np.uint8), affine)
    nib.save(img, str(out_path))
    return out_path
