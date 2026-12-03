"""Measure the bands below the crown (stems, spirals, stalks, the loop's top arc) in the
traced outline: their centre lines and widths.

    uv run python models/kallax_acroterion_door/references/band_layout.py

The model gives every band a U-shaped cross-section (vertical sides, rounded top) on
the flat back (user). A U is swept along the band's centre line, as wide as the band,
so the centre lines and widths are measured here, from the same outline the model
imports (``acroterion_outline.dxf``):

- the outline is rasterised (RES) and thinned to its centre lines (Zhang-Suen); the
  distance to the edge along them is half the band width;
- each band is named and given a few waypoints by hand (BANDS, left half; the right
  half uses their mirror images). The waypoints only choose the route: the centre
  line is the shortest path along the thinned pixels between them, measured per half
  (the trace is not symmetric). A band in ACROSS (the loop's top arc) runs over the
  axis: it is given whole and measured once (tag C);
- at junctions the inscribed circle grows, so the width jumps there: a morphological
  opening of the width profile (window WIDTH_WINDOW x the median width) removes such
  bumps; where a band runs into another element at its end (the calyx, a sheath), the
  opening cannot reach, so the width is capped at WIDTH_CAP x its median;
- a spiral's eye curls tighter than its band can be swept: a spiral band ends where,
  in its second half, the centre line's radius of curvature drops below EYE_MARGIN x
  its half-width. Elsewhere a band is smoothed where it bends tighter than BEND_MARGIN
  x its half-width (pixel kinks at junctions), as a U swept round such a bend folds
  over itself.

Writes ``band_layout.json``, ``../docs/band_layout.png`` and ``../docs/band_layout.md``.
"""
from __future__ import annotations

import heapq
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

import matplotlib as mpl
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

mpl.use("Agg")
import matplotlib.pyplot as plt

from tools.sketch import import_reference

OUTLINE = HERE / "acroterion_outline.dxf"
PHOTO = HERE / "acroterion_photo.jpg"
OUT = HERE / "band_layout.json"
FIG = HERE.parent / "docs" / "band_layout.png"
TABLE = HERE.parent / "docs" / "band_layout.md"

RES = 0.2                       # mm per pixel of the raster
WINDOW = (-95.0, 95.0, -150.0, 75.0)   # mm, x0, x1, y0, y1 rasterised
WIDTH_WINDOW = 1.5              # x median width: junction bumps shorter than this go
STEP = 2.0                      # mm between the kept centre-line points
SMOOTH = 1                      # kept points, half window of the centre-line smoothing
WIDTH_CAP = 1.3                 # x median width: where a band runs into another element
BEND_MARGIN = 1.6               # elsewhere a band is smoothed to bend no tighter than this
EYE_MARGIN = 1.3                # a band ends where its curvature radius < this x half-width

#: Left-half waypoints (outline mm, 300 mm motif, axis x = 0), in band order; a band
#: in ACROSS is given whole.
BANDS: dict[str, list[tuple[float, float]]] = {
    "stem": [(-43, -99), (-44, -38)],                      # lower stem, up to the sheath
    "stalk": [(-42, -37), (-44, -18), (-44, -6)],          # sheath to the upper spiral
    "arch": [(-53, -24), (-44, -18.5), (-30, -24)],        # outer volute to the diagonal
    "upper_spiral": [(-40, 37), (-62, 15), (-45, -5), (-31, 8), (-42, 22), (-48, 14),
                     (-38, 12)],                           # from under the calyx, inwards
    "outer_spiral": [(-56, -22), (-80, -28), (-70, -43), (-63, -35), (-70, -29),
                     (-68, -35)],                          # from the sheath, outwards
    "inner_arm": [(-27, -39), (-20, -50), (-14, -59), (-7, -58)],   # stem to the bar
    "inner_spiral": [(-19.5, -50), (-16, -47), (-11.5, -46.5), (-9, -50), (-12, -53),
                     (-14, -52)],                          # branches off the arm, inwards
    "diagonal": [(-30, -24), (-15, -5), (0.5, 11), (7, 23)],   # sheath, X, into the leaf
    "loop_top": [(-22, 68), (-10, 70.5), (10, 70.5), (22, 68)],   # the loop's top arc
}

#: Bands that run over the axis: one band, not two mirrored halves.
ACROSS = {"loop_top"}

#: Bands that branch off another band (measured before them): they start on the
#: parent's flank, BRANCH_START x its half-width from its centre line, not on its
#: centre line. There the parent's rounded top is lower than the branch's crest, so
#: the two cross cleanly; level crests touching tangentially break OCCT's fuse.
BRANCH = {"inner_spiral": "inner_arm"}
BRANCH_START = 0.6


def raster() -> tuple[np.ndarray, np.ndarray]:
    """The outline as a mask (row 0 = WINDOW y0) and its distance-to-edge (mm)."""
    x0, x1, y0, y1 = WINDOW
    w, h = int((x1 - x0) / RES), int((y1 - y0) / RES)
    img = Image.new("1", (w, h), 0)
    draw = ImageDraw.Draw(img)

    def px(wire):
        return [((v.X - x0) / RES, (v.Y - y0) / RES) for v in wire.vertices()]

    for f in import_reference(OUTLINE).faces():
        draw.polygon(px(f.outer_wire()), fill=1)
        for wire in f.inner_wires():
            draw.polygon(px(wire), fill=0)
    mask = np.array(img, bool)
    return mask, ndi.distance_transform_edt(mask) * RES


def thin(mask: np.ndarray) -> np.ndarray:
    """Zhang-Suen thinning to one-pixel centre lines."""
    img = mask.astype(np.uint8)
    while True:
        changed = 0
        for step in (0, 1):
            p = np.pad(img, 1)
            nb = [p[:-2, 1:-1], p[:-2, 2:], p[1:-1, 2:], p[2:, 2:],
                  p[2:, 1:-1], p[2:, :-2], p[1:-1, :-2], p[:-2, :-2]]   # P2..P9
            b = sum(n.astype(int) for n in nb)
            a = sum(((nb[i] == 0) & (nb[(i + 1) % 8] == 1)).astype(int) for i in range(8))
            p2, p4, p6, p8 = nb[0], nb[2], nb[4], nb[6]
            c = ((p2 * p4 * p6 == 0) & (p4 * p6 * p8 == 0) if step == 0
                 else (p2 * p4 * p8 == 0) & (p2 * p6 * p8 == 0))
            rm = (img == 1) & (b >= 2) & (b <= 6) & (a == 1) & c
            img[rm] = 0
            changed += int(rm.sum())
        if not changed:
            return img.astype(bool)


def _mm(p) -> tuple[float, float]:
    return (WINDOW[0] + (p[1] + 0.5) * RES, WINDOW[2] + (p[0] + 0.5) * RES)


def route(sk: np.ndarray, waypoints) -> list[tuple[int, int]]:
    """Shortest path along the centre-line pixels through the waypoints."""
    pix = np.argwhere(sk)
    on = {tuple(p) for p in pix}

    def snap(pt):
        r, c = (pt[1] - WINDOW[2]) / RES - 0.5, (pt[0] - WINDOW[0]) / RES - 0.5
        return tuple(pix[np.argmin((pix[:, 0] - r) ** 2 + (pix[:, 1] - c) ** 2)])

    def path(a, b):
        best, prev, q = {a: 0.0}, {}, [(0.0, a)]
        while q:
            g, u = heapq.heappop(q)
            if u == b:
                break
            if g > best[u]:
                continue
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    v = (u[0] + i, u[1] + j)
                    if (i or j) and v in on:
                        ng = g + (1.4142 if i and j else 1.0)
                        if ng < best.get(v, np.inf):
                            best[v], prev[v] = ng, u
                            heapq.heappush(q, (ng, v))
        out = [b]
        while out[-1] != a:
            out.append(prev[out[-1]])
        return out[::-1]

    ws = [snap(w) for w in waypoints]
    out: list = []
    for a, b in itertools.pairwise(ws):
        seg = path(a, b)
        while len(out) >= 2 and len(seg) >= 2 and out[-2] == seg[1]:   # a spur at the joint
            out.pop()
            seg = seg[1:]
        out += seg if not out else seg[1:]
    if len(set(out)) < len(out):        # the route doubles back: a waypoint is off it
        raise ValueError(f"route through {waypoints} revisits its own pixels")
    return out


def _resample(xy: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    t = np.linspace(0, s[-1], max(2, round(s[-1] / STEP) + 1))
    xy = np.column_stack([np.interp(t, s, xy[:, 0]), np.interp(t, s, xy[:, 1])])
    w = np.interp(t, s, w)
    k = np.ones(2 * SMOOTH + 1) / (2 * SMOOTH + 1)    # smooth the pixel stair-steps
    pad = np.pad(xy, ((SMOOTH, SMOOTH), (0, 0)), mode="edge")
    sm = np.column_stack([np.convolve(pad[:, i], k, mode="valid") for i in (0, 1)])
    sm[0], sm[-1] = xy[0], xy[-1]
    return sm, w


def _radii(xy: np.ndarray) -> np.ndarray:
    """Radius of curvature at each interior point (circle through it and its two
    neighbours); inf where straight."""
    a, b, c = xy[:-2], xy[1:-1], xy[2:]
    area2 = np.abs((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1])
                   - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]))
    prod = (np.linalg.norm(b - a, axis=1) * np.linalg.norm(c - b, axis=1)
            * np.linalg.norm(c - a, axis=1))
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(area2 > 1e-9, prod / (2 * area2), np.inf)


def _relax(xy: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Smooth the centre line only where it bends tighter than BEND_MARGIN x the band's
    half-width (pixel kinks at junctions and at a snapped start): a U swept round such
    a bend folds over itself. The ends stay put."""
    xy = xy.copy()
    for _ in range(500):
        bad = np.flatnonzero(_radii(xy) < BEND_MARGIN * w[1:-1] / 2) + 1
        if not len(bad):
            return xy
        xy[bad] = 0.5 * xy[bad] + 0.25 * (xy[bad - 1] + xy[bad + 1])
    raise ValueError("centre line does not relax")


def _eye_end(xy: np.ndarray, w: np.ndarray) -> int:
    """Number of points kept: up to where the curvature gets too tight to sweep. Only
    the second half is searched: the eye is at a spiral's end (a kink at a junction
    near the start is not an eye)."""
    for i in range(len(xy) // 2, len(xy) - 1):
        a, b, c = xy[i - 1], xy[i], xy[i + 1]
        area2 = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
        if area2 > 1e-9:
            radius = np.linalg.norm(b - a) * np.linalg.norm(c - b) * np.linalg.norm(c - a) / (2 * area2)
            if radius < EYE_MARGIN * w[i] / 2:
                return i
    return len(xy)


def _halves(name: str) -> tuple:
    """(mirror sign, tag) for each half a band is measured in."""
    return ((-1, "C"),) if name in ACROSS else ((-1, "L"), (1, "R"))


def _branch_start(parent: dict, xy: np.ndarray) -> int:
    """First point of a branch at least BRANCH_START x the parent's half-width away
    from the parent's centre line."""
    pp, pw = np.array(parent["pts"]), np.array(parent["w"])
    for i, q in enumerate(xy):
        d = np.linalg.norm(pp - q, axis=1)
        j = int(np.argmin(d))
        if d[j] >= BRANCH_START * pw[j] / 2:
            return i
    raise ValueError("the branch never leaves its parent")


def measure() -> dict:
    mask, dist = raster()
    sk = thin(mask)
    out = {}
    for name, wps in BANDS.items():
        for side, tag in _halves(name):
            p = route(sk, [(x * -side if side > 0 else x, y) for x, y in wps])
            xy = np.array([_mm(q) for q in p])
            w = np.array([2 * dist[q] for q in p])
            win = max(3, int(WIDTH_WINDOW * np.median(w) / RES))
            w = ndi.grey_opening(w, size=win, mode="nearest")
            w = np.minimum(w, WIDTH_CAP * np.median(w))
            xy, w = _resample(xy, w)
            n = _eye_end(xy, w) if name.endswith("spiral") else len(xy)
            trimmed = n < len(xy)
            i0 = _branch_start(out[f"{BRANCH[name]}_{tag}"], xy) if name in BRANCH else 0
            xy, w = xy[i0:n], w[i0:n]
            xy = _relax(xy, w)
            out[f"{name}_{tag}"] = {"pts": np.round(xy, 2).tolist(),
                                    "w": np.round(w, 2).tolist(),
                                    "eye_trimmed": trimmed}
    return out


def figure(lay: dict) -> None:
    fig, ax = plt.subplots(figsize=(15, 14.5), dpi=90)
    if PHOTO.exists():
        sys.path.insert(0, str(HERE))
        import trace_crown as C
        import trace_outline as T
        im = np.asarray(Image.open(PHOTO).convert("RGB"))
        _m, px, axis_x, *_ = C.images()
        ax.imshow(im, extent=[-axis_x / px, (im.shape[1] - axis_x) / px,
                              -T.MOTIF_H / 2 + (T.FOOT_Y - im.shape[0]) / px,
                              -T.MOTIF_H / 2 + T.FOOT_Y / px], alpha=0.55)
    for k, (name, b) in enumerate(sorted(lay.items())):
        xy, w = np.array(b["pts"]), np.array(b["w"])
        col = f"C{k // 2}"
        ax.plot(xy[:, 0], xy[:, 1], "-", color=col, lw=1.5)
        d = np.gradient(xy, axis=0)
        n = np.column_stack([-d[:, 1], d[:, 0]]) / np.linalg.norm(d, axis=1)[:, None]
        for s in (1, -1):                                 # the band's measured width
            e = xy + s * n * w[:, None] / 2
            ax.plot(e[:, 0], e[:, 1], "-", color=col, lw=0.6)
        if name[-2:] in ("_L", "_C"):
            i = len(xy) // 2
            ax.annotate(f"{name[:-2]}\nw {np.median(w):.1f} ({w.min():.1f}-{w.max():.1f})",
                        xy[i], fontsize=7, color="black", xytext=(6, 6),
                        textcoords="offset points",
                        bbox={"fc": "white", "alpha": 0.7, "lw": 0})
    ax.set_xlim(-95, 95)
    ax.set_ylim(-105, 78)
    ax.set_aspect("equal")
    ax.grid(lw=0.3)
    ax.set_title("Bands below the crown: measured centre lines and widths (outline mm, "
                 "300 mm motif)", fontsize=10)
    fig.savefig(FIG, bbox_inches="tight")


def table(lay: dict) -> str:
    rows = []
    for name in BANDS:
        for _s, tag in _halves(name):
            b = lay[f"{name}_{tag}"]
            xy, w = np.array(b["pts"]), np.array(b["w"])
            length = float(np.sum(np.linalg.norm(np.diff(xy, axis=0), axis=1)))
            rows.append(f"| {name} | {tag} | {length:.0f} | {w[0]:.1f} | {np.median(w):.1f} | "
                        f"{w[-1]:.1f} | {w.min():.1f}-{w.max():.1f} | "
                        f"({xy[0][0]:.0f}, {xy[0][1]:.0f}) -> ({xy[-1][0]:.0f}, {xy[-1][1]:.0f})"
                        f"{' (eye trimmed)' if b['eye_trimmed'] else ''} |")
    body = "\n".join(rows)
    return f"""# Band layout (measured)

Generated by `references/band_layout.py` from the traced outline; do not edit by hand.
Figure: `band_layout.png` (local). The model sweeps a U-shaped section along each band.

The bands below the crown, per half (the trace is not symmetric, so each half is
measured on its own; half C = one band across the axis): centre line = the outline's
thinned centre line along the
band's route; width = twice the distance to the edge, with the bumps at junctions
removed. Spiral bands end where their eye curls tighter than {EYE_MARGIN} x their
half-width. Outline mm (300 mm motif); the model scales them by `motif_h` / 300.

| band | half | length | w start | w median | w end | w range | from -> to |
|---|---|---|---|---|---|---|---|
{body}

Not banded (stay flat for now): the sheath leaves, the calyx, the small arches and
tendrils beside the stalks, the acanthus.
"""


def main() -> None:
    lay = measure()
    OUT.write_text(json.dumps(lay, indent=0))
    figure(lay)
    TABLE.write_text(table(lay))
    print(TABLE.read_text())


if __name__ == "__main__":
    main()
