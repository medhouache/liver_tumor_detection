"""Server-side PNG rendering: CT slice + overlays composited with PIL.

Output is always RGB PNG at native slice resolution. Overlays are rendered as
semi-transparent layers in the Hepalys palette:
    liver   = subtle teal      #1F6F8B  (alpha 0.18)
    tumour  = magenta-red      #E11D48  (alpha 0.45)
    vessel  = cyan             #06B6D4  (alpha 0.55)
    line    = warm orange      #E8632A
"""
from __future__ import annotations

from io import BytesIO
from typing import Iterable

import numpy as np
from PIL import Image, ImageDraw


# CT liver window: WL=50, WW=400 (matches unet.py:106 and segmentor.py)
WINDOW_LEVEL_DEFAULT = 50
WINDOW_WIDTH_DEFAULT = 400

COLOR_LIVER = (31, 111, 139)       # #1F6F8B
COLOR_TUMOUR = (225, 29, 72)       # #E11D48
COLOR_VESSEL = (6, 182, 212)       # #06B6D4
COLOR_LINE = (232, 99, 42)         # #E8632A

ALPHA_LIVER = 0.18
ALPHA_TUMOUR = 0.45
ALPHA_VESSEL = 0.55


def window_ct_to_gray(slice_arr: np.ndarray, wl: int = WINDOW_LEVEL_DEFAULT,
                      ww: int = WINDOW_WIDTH_DEFAULT) -> np.ndarray:
    """Apply WL/WW windowing and return uint8 [H, W] grayscale."""
    lo = wl - ww / 2.0
    hi = wl + ww / 2.0
    arr = np.clip(slice_arr, lo, hi)
    arr = (arr - lo) / (hi - lo) * 255.0
    return arr.astype(np.uint8)


def _alpha_blend(base_rgb: np.ndarray, color: tuple[int, int, int],
                  mask: np.ndarray, alpha: float) -> np.ndarray:
    """Blend a solid color into base_rgb where mask>0 using straight alpha."""
    if not mask.any():
        return base_rgb
    out = base_rgb.copy()
    color_arr = np.array(color, dtype=np.float32)
    m = mask.astype(bool)
    out[m] = (out[m].astype(np.float32) * (1.0 - alpha) + color_arr * alpha).astype(np.uint8)
    return out


def render_slice_png(
    ct_slice: np.ndarray,
    *,
    liver_mask: np.ndarray | None = None,
    tumour_mask: np.ndarray | None = None,
    vessel_mask: np.ndarray | None = None,
    distance_line: tuple[tuple[int, int], tuple[int, int]] | None = None,
    wl: int = WINDOW_LEVEL_DEFAULT,
    ww: int = WINDOW_WIDTH_DEFAULT,
) -> bytes:
    """Compose a single PNG. `distance_line` is ((y1, x1), (y2, x2))."""
    gray = window_ct_to_gray(ct_slice, wl=wl, ww=ww)
    rgb = np.stack([gray, gray, gray], axis=-1)

    if liver_mask is not None and liver_mask.any():
        rgb = _alpha_blend(rgb, COLOR_LIVER, liver_mask > 0, ALPHA_LIVER)
    if tumour_mask is not None and tumour_mask.any():
        rgb = _alpha_blend(rgb, COLOR_TUMOUR, tumour_mask > 0, ALPHA_TUMOUR)
    if vessel_mask is not None and vessel_mask.any():
        rgb = _alpha_blend(rgb, COLOR_VESSEL, vessel_mask > 0, ALPHA_VESSEL)

    img = Image.fromarray(rgb, mode="RGB")
    if distance_line is not None:
        draw = ImageDraw.Draw(img)
        (y1, x1), (y2, x2) = distance_line
        _draw_dashed_line(draw, (x1, y1), (x2, y2), fill=COLOR_LINE, width=2, dash=6)
        r = 4
        draw.ellipse((x1 - r, y1 - r, x1 + r, y1 + r), outline=(0, 255, 0), width=2)
        draw.ellipse((x2 - r, y2 - r, x2 + r, y2 + r), outline=COLOR_VESSEL, width=2)

    buf = BytesIO()
    img.save(buf, format="PNG", optimize=False)
    return buf.getvalue()


def _draw_dashed_line(draw: ImageDraw.ImageDraw, p1, p2, *, fill, width: int = 2, dash: int = 6):
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    dist = float(np.hypot(dx, dy))
    if dist < 1e-6:
        return
    n = max(1, int(dist // dash))
    for i in range(0, n, 2):
        t0 = i / n
        t1 = min((i + 1) / n, 1.0)
        a = (x1 + dx * t0, y1 + dy * t0)
        b = (x1 + dx * t1, y1 + dy * t1)
        draw.line([a, b], fill=fill, width=width)
