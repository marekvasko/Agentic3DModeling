"""Trace the akroterion's silhouette out of the reference photo into a DXF (mm).

    uv run python models/kallax_acroterion_door/references/trace_outline.py

The user asked for the outline to be taken directly from the photo instead of being
redrawn by hand. AGENTS.md section 5a says raster references are not imported as
geometry, so this script turns the photo into a vector reference drawing. Its output,
``acroterion_outline.dxf``, is then the reference the model imports. The steps:

1. Mask: the plaster is warm cream; the screen and sky behind it are blue-grey. The
   warmth map R - B (lightly blurred) is thresholded, and the largest connected piece
   is kept.
2. Scale: the motif runs from the apex (row APEX_Y) to the top of the plinth (row
   FOOT_Y). That height is mapped to MOTIF_H mm, with the foot at y = -MOTIF_H / 2 and
   the axis (centre of the crown's width) at x = 0. Rows below FOOT_Y (the plinth) are
   dropped.
3. Clean at door scale:
   - a closing of MIN_W mm fills openings narrower than MIN_W (not printable);
   - an opening of MIN_W mm removes material thinner than MIN_W (specks, cables);
   - holes smaller than MIN_HOLE mm2 are filled.
4. Vectorise: the iso-line at 0.5 of the cleaned mask (sub-pixel, via contourpy),
   simplified by Douglas-Peucker to SIMPLIFY mm.

Known weak spot: the acanthus leaves at the bottom stand against a whitish city
skyline, so their mask has holes and ragged edges. They are to be reworked later.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

import contourpy
import numpy as np
from build123d import ExportDXF, Polygon, Sketch, Unit
from PIL import Image
from scipy import ndimage as ndi

PHOTO = HERE / "acroterion_photo.jpg"
OUT = HERE / "acroterion_outline.dxf"

WARM_THRESHOLD = 5.0   # R - B above this is plaster
BLUR_PX = 1.0          # gaussian sigma on the warmth map
APEX_Y = 56            # px, top of the apex in the photo
FOOT_Y = 3300          # px, top edge of the plinth (foot of the acanthus)
MOTIF_H = 300.0        # mm, motif height the outline is written for
MIN_W = 0.5            # mm, denoise only: narrowest opening / material kept
MIN_HOLE = 1.5         # mm2, smaller openings are filled (speckle)
SIMPLIFY = 0.1         # mm, Douglas-Peucker tolerance


def _disk(r_px: float) -> np.ndarray:
    r = int(np.ceil(r_px))
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r_px * r_px


def mask() -> tuple[np.ndarray, float]:
    a = np.asarray(Image.open(PHOTO).convert("RGB")).astype(float)
    warm = ndi.gaussian_filter(a[..., 0] - a[..., 2], BLUR_PX)
    m = warm > WARM_THRESHOLD
    lab, n = ndi.label(m)
    m = lab == 1 + int(np.argmax(ndi.sum(m, lab, range(1, n + 1))))
    px_mm = (FOOT_Y - APEX_Y) / MOTIF_H
    # the foot stands on the rail: continue the bottom row a few px below the cut
    m = m[:FOOT_Y]
    m = np.vstack([m, np.repeat(m[-1:], 4, axis=0), np.zeros((8, m.shape[1]), bool)])
    se = _disk(MIN_W / 2 * px_mm)
    pad = se.shape[0]
    m = np.pad(m, pad)
    m = ndi.binary_closing(m, se)
    m = ndi.binary_opening(m, se)
    holes, n = ndi.label(~m)
    sizes = ndi.sum(~m, holes, range(1, n + 1))
    outside = holes[0, 0]
    for i, size in enumerate(sizes, start=1):
        if i != outside and size < MIN_HOLE * px_mm**2:
            m[holes == i] = True
    return m[pad:-pad, pad:-pad], px_mm


def _simplify(pts: np.ndarray, tol: float) -> np.ndarray:
    """Douglas-Peucker on an open polyline."""
    if len(pts) < 3:
        return pts
    a, b = pts[0], pts[-1]
    ab = b - a
    n = np.hypot(*ab)
    rel = pts - a
    d = (np.abs(ab[0] * rel[:, 1] - ab[1] * rel[:, 0]) / n if n > 1e-12
         else np.hypot(*(pts - a).T))
    i = int(np.argmax(d))
    if d[i] <= tol:
        return np.array([a, b])
    return np.vstack([_simplify(pts[:i + 1], tol)[:-1], _simplify(pts[i:], tol)])


def axis_x(m: np.ndarray) -> float:
    """Photo column of the axis: centre of the width of the upper half (crown, scrolls)."""
    cols = np.nonzero(m[: FOOT_Y // 2].any(axis=0))[0]
    return (cols.min() + cols.max()) / 2


def outline() -> Sketch:
    m, px_mm = mask()
    ax = axis_x(m)
    z = ndi.gaussian_filter(m.astype(float), 0.7)
    lines = contourpy.contour_generator(z=z).lines(0.5)
    outer, holes = [], []
    for ln in lines:
        xy = np.column_stack([(ln[:, 0] - ax) / px_mm,
                              -MOTIF_H / 2 + (FOOT_Y - ln[:, 1]) / px_mm])
        if len(xy) < 8:
            continue
        # simplify the closed loop as two halves (DP needs distinct end points)
        h = len(xy) // 2
        xy = np.vstack([_simplify(xy[: h + 1], SIMPLIFY)[:-1], _simplify(xy[h:], SIMPLIFY)])
        if np.allclose(xy[0], xy[-1]):
            xy = xy[:-1]
        area = 0.5 * np.sum(xy[:, 0] * np.roll(xy[:, 1], -1) - np.roll(xy[:, 0], -1) * xy[:, 1])
        poly = Polygon(*map(tuple, xy), align=None)
        (outer if area < 0 else holes).append(poly)   # image rows run downwards
    if sum(p.area for p in holes) > sum(p.area for p in outer):
        outer, holes = holes, outer
    return Sketch() + outer - holes


def main() -> None:
    sk = outline()
    dxf = ExportDXF(unit=Unit.MM)
    dxf.add_layer("outline")
    dxf.add_shape(sk.edges(), layer="outline")
    dxf.write(str(OUT))
    bb = sk.bounding_box()
    print(f"{OUT.name}: {len(sk.faces())} face(s), "
          f"{sum(len(f.inner_wires()) for f in sk.faces())} openings, "
          f"{bb.size.X:.1f} x {bb.size.Y:.1f} mm, "
          f"x {bb.min.X:.1f}..{bb.max.X:.1f}, y {bb.min.Y:.1f}..{bb.max.Y:.1f}")


if __name__ == "__main__":
    main()
