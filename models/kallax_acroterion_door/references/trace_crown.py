"""Measure the crown's bands and gaps in the reference photo; write them in mm.

    uv run python models/kallax_acroterion_door/references/trace_crown.py

Companion of ``trace_outline.py`` (same photo, scale and axis). The crown is a fan of
rounded bands that rise from the gold-tinted calyx, separated by grooves. Where the
photo shows the darker structure behind the bands, the user wants the crown cut
through. Everything is measured, nothing is drawn:

1. Detail image: luminance band-passed (gaussian DETAIL_FINE minus DETAIL_COARSE mm).
   Grooves are local minima; gaps are areas darker than GAP_THR.
2. Calyx: the cast's original fragments are tinted gold. Saturation above GOLD_SAT
   (smoothed, small specks removed) is the calyx. Bands start at its edge.
3. Scan: circles around each half's fan centre (FAN_CENTRE, mirrored for the right),
   radius SCAN_R0 to SCAN_R1 every SCAN_DR. The bands radiate from the calyx, so the
   circles cross them. Along each circle, inside the crown (traced outline shrunk by
   EDGE, above CROWN_Y, not calyx, not gap), groove minima (prominence GROOVE_PROM)
   split each run into bands: centre and width (mm along the circle).
4. Track: a band at one radius continues the band whose predicted centre (its last
   centre plus its last step) is nearest, within TRACK_TOL of its width. Chains at least
   MIN_LEN long are kept, smoothed (moving average over +-SMOOTH stations): centre
   points and widths from the calyx outwards.
5. Gaps: connected dark areas of at least GAP_AREA mm2, as polygons.

The curled-over tips of the bands along the outline are not crossed by the circles;
the model covers them with rim bands that follow the traced outline.

Output: ``crown_relief.json``: {"bands": [{"pts": [[x, y], ...], "w": [mm, ...]}],
"gaps": [[[x, y], ...]], "calyx": [[[x, y], ...]]} in the outline's coordinates
(300 mm motif, foot at y = -150, axis x = 0). ``crown_relief.png`` shows it over the
photo.
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import contourpy
import matplotlib as mpl
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.signal import find_peaks

mpl.use("Agg")
import matplotlib.pyplot as plt
import trace_outline as T

OUT = HERE / "crown_relief.json"
PREVIEW = HERE / "crown_relief.png"

DETAIL_FINE = 0.25     # mm, gaussian of the detail image (noise)
DETAIL_COARSE = 3.0    # mm, gaussian subtracted (shading)
GAP_THR = -25.0        # detail darker than this is a gap (cut through)
GAP_AREA = 2.0         # mm2, smaller dark specks are not gaps
GOLD_SAT = 0.4         # (max - min) / max of RGB above this is the tinted calyx
GOLD_SPECK = 1.0       # mm, opening radius that removes gold specks
EDGE = 1.0             # mm, the scan keeps this far inside the traced outline
CROWN_Y = 42.0         # mm, the crown is above this height
FAN_CENTRE = (-20.0, 45.0)   # mm, left half; the bands radiate from about here
SCAN_R0, SCAN_R1, SCAN_DR = 15.0, 110.0, 2.0   # mm, scan circle radii
SCAN_STEP = 0.1        # mm, sample spacing along a circle
GROOVE_PROM = 6.0      # minimum prominence of a groove minimum (detail grey levels)
GROOVE_SEP = 1.5       # mm, minimum distance between two grooves
MIN_BAND_W = 1.5       # mm, narrower runs are not bands
TRACK_TOL = 0.6        # a band continues if its centre moved less than this x its width
MIN_LEN = 8.0          # mm, shorter chains are dropped
SMOOTH = 2             # stations, half window of the smoothing average
SIMPLIFY = 0.25        # mm, Douglas-Peucker tolerance for the gap polygons


def _rc(x, y, px, ax):
    return T.FOOT_Y - (np.asarray(y) + T.MOTIF_H / 2) * px, ax + np.asarray(x) * px


def images():
    m, px = T.mask()
    ax = T.axis_x(m)
    rgb = np.asarray(Image.open(T.PHOTO).convert("RGB")).astype(float)[: m.shape[0]]
    m = m[: rgb.shape[0]]
    lum = rgb.mean(axis=2)
    detail = (ndi.gaussian_filter(lum, DETAIL_FINE * px)
              - ndi.gaussian_filter(lum, DETAIL_COARSE * px))
    sat = (rgb.max(axis=2) - rgb.min(axis=2)) / np.maximum(rgb.max(axis=2), 1)
    gold = ndi.gaussian_filter(sat, 0.5 * px) > GOLD_SAT
    gold = ndi.binary_opening(gold, T._disk(GOLD_SPECK * px)) & m
    dark = (detail < GAP_THR) & m
    lab, n = ndi.label(dark)
    sizes = ndi.sum(dark, lab, range(1, n + 1))
    gaps = np.isin(lab, 1 + np.nonzero(sizes >= GAP_AREA * px**2)[0]) & ~gold
    inner = ndi.binary_erosion(m, T._disk(EDGE * px))
    return m, px, ax, detail, gold, gaps, inner


def _circle_bands(side, r, px, ax, detail, ok_img):
    """Bands crossed by one scan circle: list of (centre_xy, width_mm)."""
    cx, cy = side * abs(FAN_CENTRE[0]), FAN_CENTRE[1]
    n = int(2 * np.pi * r / SCAN_STEP)
    th = np.linspace(-np.pi / 2, 3 * np.pi / 2, n, endpoint=False)
    x, y = cx + r * np.cos(th), cy + r * np.sin(th)
    rr, cc = _rc(x, y, px, ax)
    inside = (rr >= 0) & (rr < ok_img.shape[0] - 1) & (cc >= 0) & (cc < ok_img.shape[1] - 1)
    ok = np.zeros(n, bool)
    ok[inside] = ok_img[rr[inside].astype(int), cc[inside].astype(int)]
    ok &= (y > CROWN_Y) & (side * x > 0)
    prof = ndi.map_coordinates(detail, [np.clip(rr, 0, None), np.clip(cc, 0, None)], order=1)
    out = []
    idx = np.nonzero(ok)[0]
    if not len(idx):
        return out
    for run in np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1):
        if len(run) * SCAN_STEP < MIN_BAND_W:
            continue
        pk, _ = find_peaks(-prof[run], prominence=GROOVE_PROM,
                           distance=max(1, int(GROOVE_SEP / SCAN_STEP)))
        cuts = [0, *pk.tolist(), len(run) - 1]
        for a, b in itertools.pairwise(cuts):
            w = (b - a) * SCAN_STEP
            if w >= MIN_BAND_W:
                k = run[(a + b) // 2]
                out.append(((float(x[k]), float(y[k])), w))
    return out


def _smooth(v: np.ndarray, r: int) -> np.ndarray:
    out = v.astype(float).copy()
    for i in range(len(v)):
        j = min(r, i, len(v) - 1 - i)
        out[i] = v[i - j:i + j + 1].mean(axis=0)
    return out


def track(px, ax, detail, ok_img) -> list[dict]:
    chains: list[dict] = []
    for side in (-1, 1):
        open_: list[dict] = []
        for r in np.arange(SCAN_R0, SCAN_R1 + 1e-9, SCAN_DR):
            found = _circle_bands(side, r, px, ax, detail, ok_img)
            pairs = []
            for ci, (c, w) in enumerate(found):
                for ch in open_:
                    last = np.array(ch["pts"][-1])
                    step = last - np.array(ch["pts"][-2]) if len(ch["pts"]) > 1 else 0
                    d = float(np.hypot(*(last + step - np.array(c))))
                    if d <= TRACK_TOL * max(w, ch["w"][-1]):
                        pairs.append((d, ci, id(ch), ch))
            used_c, used_ch, nxt = set(), set(), []
            for _d, ci, key, ch in sorted(pairs, key=lambda t: t[0]):   # closest first
                if ci in used_c or key in used_ch:
                    continue
                ch["pts"].append(found[ci][0])
                ch["w"].append(found[ci][1])
                used_c.add(ci)
                used_ch.add(key)
                nxt.append(ch)
            for ci, (c, w) in enumerate(found):
                if ci not in used_c:
                    ch = {"pts": [c], "w": [w]}
                    chains.append(ch)
                    nxt.append(ch)
            open_ = nxt
    out = []
    for ch in chains:
        p = np.array(ch["pts"])
        if len(p) < 2 or np.sum(np.hypot(*np.diff(p, axis=0).T)) < MIN_LEN:
            continue
        out.append({"pts": np.round(_smooth(p, SMOOTH), 3).tolist(),
                    "w": np.round(_smooth(np.array(ch["w"]), SMOOTH), 3).tolist()})
    return out


def _polygons(mask, px, ax):
    out = []
    z = ndi.gaussian_filter(mask.astype(float), 1.0)
    for ln in contourpy.contour_generator(z=z).lines(0.5):
        if len(ln) < 8:
            continue
        xy = np.column_stack([(ln[:, 0] - ax) / px,
                              -T.MOTIF_H / 2 + (T.FOOT_Y - ln[:, 1]) / px])
        h = len(xy) // 2
        xy = np.vstack([T._simplify(xy[: h + 1], SIMPLIFY)[:-1], T._simplify(xy[h:], SIMPLIFY)])
        out.append(np.round(xy, 3).tolist())
    return out


def measure() -> dict:
    m, px, ax, detail, gold, gaps, inner = images()
    h = m.shape[0]
    ys = -T.MOTIF_H / 2 + (T.FOOT_Y - np.arange(h)) / px
    crown_rows = (ys > CROWN_Y)[:, None]
    ok_img = inner & ~gold & ~gaps & crown_rows
    return {"bands": track(px, ax, detail, ok_img),
            "gaps": _polygons(gaps & crown_rows, px, ax),
            "calyx": _polygons(gold & crown_rows, px, ax)}


def preview(data: dict) -> None:
    _m, px, ax, detail, *_ = images()
    h, w = detail.shape
    ext = [-ax / px, (w - ax) / px, -T.MOTIF_H / 2 + (T.FOOT_Y - h) / px,
           -T.MOTIF_H / 2 + T.FOOT_Y / px]
    fig, a = plt.subplots(figsize=(18, 13), dpi=90)
    a.imshow(np.clip(detail / 25, -1, 1), extent=ext, cmap="gray")
    for g in data["gaps"]:
        p = np.array(g + g[:1])
        a.fill(p[:, 0], p[:, 1], color="red", alpha=0.45)
    for g in data["calyx"]:
        p = np.array(g + g[:1])
        a.plot(p[:, 0], p[:, 1], "-", color="orange", lw=1)
    cmap = plt.get_cmap("tab20")
    for i, b in enumerate(data["bands"]):
        p, wd = np.array(b["pts"]), np.array(b["w"])
        a.plot(p[:, 0], p[:, 1], "-", color=cmap(i % 20), lw=1.5)
        a.scatter(p[:, 0], p[:, 1], s=wd * 3, color=cmap(i % 20))
    a.set_xlim(-80, 80)
    a.set_ylim(35, 155)
    fig.savefig(PREVIEW, bbox_inches="tight")


def main() -> None:
    data = measure()
    OUT.write_text(json.dumps(data))
    preview(data)
    print(f"{OUT.name}: {len(data['bands'])} bands, {len(data['gaps'])} gaps, "
          f"{len(data['calyx'])} calyx outlines")


if __name__ == "__main__":
    main()
