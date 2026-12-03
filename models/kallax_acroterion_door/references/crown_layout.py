"""Measure the crown's layout (proportions) in the reference photo.

    uv run python models/kallax_acroterion_door/references/crown_layout.py

The crown is modelled from a few rules (user: "7 ribs and 6 in between ridges, above
the ridges are the holes"), mirrored about the axis. This script measures the numbers
the rules need, from the same photo, scale and axis as ``trace_outline.py``, with the
right half mirrored onto the left and the two halves averaged:

- fan centre: the point the bands radiate from. It is the least-squares meeting point
  of the root tangents of the band chains measured by ``trace_crown.py``.
- holes: the dark spindles between the ribs (see-through openings of the cast plus
  the dark structure behind the bands), in polar coordinates about the fan centre: the
  angle of each, the radius of its lowest point (where the ridge below it ends) and of
  its highest point (where the rim covers it). The first spindle, at the axis, is the
  lancet.
- twist: how fast the bands turn towards the apex (degrees per mm of radius): the
  slope of each hole's angle over its radius.
- hole width: the widest row of each hole (angular extent x radius) and its radius.
- crown ellipse: the traced crown outline (above ELLIPSE_Y) fitted by an ellipse
  centred on the axis.
- rim ellipse: the same fit through the hole tops (both halves): the rim's inner
  edge, where it covers the holes.

Writes ``crown_layout.json`` (the numbers), ``../docs/crown_layout.png`` (the
dimensioned layout over the photo) and ``../docs/crown_layout.md`` (the table). The model's ``Params`` carry these numbers,
rounded; ``test_model.py`` checks that they still match this file.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2]))

import matplotlib as mpl
import numpy as np
from scipy import ndimage as ndi

mpl.use("Agg")
import matplotlib.pyplot as plt
import trace_crown as C
import trace_outline as T

OUT = HERE / "crown_layout.json"
FIG = HERE.parent / "docs" / "crown_layout.png"
TABLE = HERE.parent / "docs" / "crown_layout.md"

ROOT_SAMPLES = 4       # chain points used for a band's root tangent
POLAR_DR, POLAR_DTH = 0.25, 0.25   # mm, deg: polar sampling
POLAR_R = (15.0, 105.0)            # mm, radius range scanned
POLAR_TH = (65.0, 195.0)           # deg, angle range scanned (left half, from +x)
JOIN = (9, 5)          # polar closing (radius x angle samples): a hole with its gap
MIN_HOLE = (6.0, 4.0)  # mm radial extent, deg*mm area: smaller dark specks are ignored
ELLIPSE_Y = 50.0       # mm, crown outline points above this are fitted
N_HOLES = 6            # holes per half (plus the lancet at the axis)


def fan_centre() -> np.ndarray:
    data = json.loads(C.OUT.read_text())
    a, b = np.zeros((2, 2)), np.zeros(2)
    for band in data["bands"]:
        p = np.array(band["pts"])
        if len(p) <= ROOT_SAMPLES:
            continue
        if p[0, 0] > 0:
            p[:, 0] *= -1                       # right half mirrored onto the left
        d = p[ROOT_SAMPLES - 1] - p[0]
        d /= np.linalg.norm(d)
        n = np.outer([-d[1], d[0]], [-d[1], d[0]])
        a += n
        b += n @ p[0]
    return np.linalg.solve(a, b)


def holes(c: np.ndarray) -> dict[str, list]:
    m, px, ax, _detail, gold, gaps, _inner = C.images()
    fill = ndi.binary_fill_holes(m)
    dark = (gaps | (fill & ~m)) & ~gold
    r = np.arange(*POLAR_R, POLAR_DR)
    th = np.arange(*POLAR_TH, POLAR_DTH)
    out = {}
    for side, name in ((-1, "L"), (1, "R")):
        cx = c[0] * (1 if side < 0 else -1)
        rr, tt = np.meshgrid(r, np.radians(th if side < 0 else 180 - th), indexing="ij")
        x, y = cx + rr * np.cos(tt), c[1] + rr * np.sin(tt)
        rows, cols = T.FOOT_Y - (y + T.MOTIF_H / 2) * px, ax + x * px
        d = (ndi.map_coordinates(dark.astype(float), [rows, cols], order=0) > 0.5) & (y > 42)
        d = ndi.binary_closing(d, np.ones(JOIN))
        lab, n = ndi.label(d)
        found = []
        for i in range(1, n + 1):
            ri, ti = np.nonzero(lab == i)
            if np.ptp(r[ri]) < MIN_HOLE[0] or len(ri) * POLAR_DR * POLAR_DTH < MIN_HOLE[1]:
                continue
            slope = np.polyfit(r[ri], th[ti], 1)[0] if np.ptp(r[ri]) > 0 else 0.0
            # width across the hole at each radius (angular extent x radius); the
            # widest row and where it is
            rows = {k: np.ptp(th[ti[ri == k]]) + POLAR_DTH for k in np.unique(ri)}
            kw = max(rows, key=lambda k: rows[k] * r[k])
            found.append({"angle": float(th[ti].mean()), "r_min": float(r[ri].min()),
                          "r_max": float(r[ri].max()), "twist": float(slope),
                          "w": float(np.radians(rows[kw]) * r[kw]), "r_w": float(r[kw])})
        out[name] = sorted(found, key=lambda h: h["angle"])
    return out


def ellipse() -> tuple[float, float, float]:
    """Axis-centred ellipse x^2/a^2 + (y - yc)^2/b^2 = 1 through the crown outline
    (A x^2 + B y^2 + D y = 1, linear least squares; right half mirrored)."""
    from tools.sketch import import_reference

    o = import_reference(T.OUT)
    face = max(o.faces(), key=lambda f: f.area)
    pts = np.array([(v.X, v.Y) for v in face.outer_wire().vertices()])
    return _fit_ellipse(pts[pts[:, 1] > ELLIPSE_Y])


def _fit_ellipse(pts: np.ndarray) -> tuple[float, float, float]:
    a_ = np.column_stack([pts[:, 0] ** 2, pts[:, 1] ** 2, pts[:, 1]])
    (aa, bb, dd), *_ = np.linalg.lstsq(a_, np.ones(len(pts)), rcond=None)
    yc = -dd / (2 * bb)
    k = 1 + bb * yc**2
    return float(np.sqrt(k / aa)), float(np.sqrt(k / bb)), float(yc)


def _pair(left: list, right: list, tol: float = 6.0) -> list[dict]:
    """Average the halves where both have the hole (angles within tol)."""
    out = []
    for h in left:
        m = [g for g in right if abs(g["angle"] - h["angle"]) < tol
             and abs(g["r_min"] - h["r_min"]) < 2 * tol]
        m.sort(key=lambda g: abs(g["angle"] - h["angle"]) + abs(g["r_min"] - h["r_min"]))
        both = [h, m[0]] if m else [h]
        out.append({k: float(np.mean([g[k] for g in both])) for k in h} | {"halves": len(both)})
    return out


def measure() -> dict:
    c = fan_centre()
    hs = holes(c)
    paired = _pair(hs["L"], hs["R"])
    lancet, rest = paired[0], paired[1:]
    rest = sorted(rest, key=lambda h: -h["r_max"] + h["r_min"])[:N_HOLES]   # largest
    rest = sorted(rest, key=lambda h: h["angle"])
    a, b, yc = ellipse()
    # rim: the ellipse (axis-centred) through the hole tops, where the rim covers them
    tops = np.array([(c[0] + hh["r_max"] * np.cos(np.radians(hh["angle"])),
                      c[1] + hh["r_max"] * np.sin(np.radians(hh["angle"]))) for hh in rest])
    ra, rb, ryc = _fit_ellipse(np.vstack([tops, tops * (-1, 1)]))
    return {"fan_centre": [round(float(v), 2) for v in c],
            "lancet": {k: round(v, 2) for k, v in lancet.items()},
            "holes": [{k: round(v, 2) for k, v in h.items()} for h in rest],
            "twist_deg_per_mm": round(float(np.median([h["twist"] for h in rest])), 3),
            "ellipse": {"a": round(a, 2), "b": round(b, 2), "yc": round(yc, 2)},
            "rim_ellipse": {"a": round(ra, 2), "b": round(rb, 2), "yc": round(ryc, 2)},
            "raw": hs}


def figure(lay: dict) -> None:
    _m, px, ax, detail, *_ = C.images()
    h, w = detail.shape
    ext = [-ax / px, (w - ax) / px, -T.MOTIF_H / 2 + (T.FOOT_Y - h) / px,
           -T.MOTIF_H / 2 + T.FOOT_Y / px]
    fig, a = plt.subplots(figsize=(16, 13), dpi=90)
    a.imshow(np.clip(detail / 25, -1, 1), extent=ext, cmap="gray", alpha=0.6)
    cx, cy = lay["fan_centre"]
    e = lay["ellipse"]
    t = np.linspace(0, 2 * np.pi, 400)
    a.plot(e["a"] * np.cos(t), e["yc"] + e["b"] * np.sin(t), "c-", lw=1.5,
           label=f"crown ellipse a={e['a']} b={e['b']} yc={e['yc']}")
    e = lay["rim_ellipse"]
    a.plot(e["a"] * np.cos(t), e["yc"] + e["b"] * np.sin(t), "m--", lw=1.2,
           label=f"rim ellipse (through the hole tops) a={e['a']} b={e['b']} yc={e['yc']}")
    for s in (-1, 1):
        x0 = cx if s < 0 else -cx
        a.plot([x0], [cy], "r+", ms=14, mew=2)
        for i, hh in enumerate([lay["lancet"], *lay["holes"]]):
            th = np.radians(hh["angle"] if s < 0 else 180 - hh["angle"])
            r = np.array([0, hh["r_max"]])
            a.plot(x0 + r * np.cos(th), cy + r * np.sin(th), "-", color="orange", lw=0.8)
            for rad, col in ((hh["r_min"], "red"), (hh["r_max"], "lime")):
                a.plot(x0 + rad * np.cos(th), cy + rad * np.sin(th), "o", color=col, ms=5)
            if s < 0:
                a.annotate(f"{'lancet' if i == 0 else f'hole {i}'}: {hh['angle']:.1f}°\n"
                           f"r {hh['r_min']:.1f}–{hh['r_max']:.1f}"
                           + ("" if i == 0 else f", w {hh['w']:.1f} @ r {hh['r_w']:.0f}"),
                           (x0 + hh["r_max"] * np.cos(th), cy + hh["r_max"] * np.sin(th)),
                           fontsize=8, color="yellow", xytext=(-80, 4),
                           textcoords="offset points",
                           bbox={"fc": "black", "alpha": 0.6, "lw": 0})
    a.annotate(f"fan centre ({cx:.1f}, {cy:.1f})\ntwist {lay['twist_deg_per_mm']} deg/mm",
               (cx, cy), color="red", fontsize=9, xytext=(10, -30), textcoords="offset points")
    a.set_xlim(-85, 85)
    a.set_ylim(30, 158)
    a.set_aspect("equal")
    a.grid(color="white", lw=0.3, alpha=0.4)
    a.legend(loc="lower center", fontsize=9)
    a.set_title("Crown layout measured in the photo (mm, 300 mm motif; red = ridge tip, "
                "green = rim covers the hole)", fontsize=10)
    fig.savefig(FIG, bbox_inches="tight")


def table(lay: dict) -> str:
    c, e, r = lay["fan_centre"], lay["ellipse"], lay["rim_ellipse"]
    rows = "\n".join(
        f"| hole {i} | {h['angle']:.1f} | {h['r_min']:.1f} | {h['w']:.1f} | {h['r_w']:.1f} "
        f"| {h['r_max']:.1f} | {h['twist']:.2f} | {h['halves']} |"
        for i, h in enumerate(lay["holes"], 1))
    la = lay["lancet"]
    return f"""# Crown layout (measured)

Generated by `references/crown_layout.py` from the reference photo; do not edit by hand.
The model's `Params` carry these numbers (`test_r15_params_are_the_measured_layout`).
Figure: `crown_layout.png`.

**The rule** (user): per half, **7 ribs with 6 ridges between them; above each ridge is
a hole**, which the rim covers at its top. Mirrored about the axis; the lancet (the
see-through slot at the axis, between the two innermost ribs) comes from the trace.

Outline coordinates: mm for a 300 mm motif, axis x = 0, motif centre y = 0 (the door
scales them by `motif_h` / 300). Angles are about the fan centre, from +X,
counter-clockwise (left half; the right half is the mirror image).

| What | Value |
|---|---|
| fan centre (left half) | ({c[0]:.2f}, {c[1]:.2f}); right half ({-c[0]:.2f}, {c[1]:.2f}) |
| crown outline, fitted ellipse | a {e['a']:.2f}, b {e['b']:.2f}, centre y {e['yc']:.2f} |
| rim inner edge (ellipse through the hole tops) | a {r['a']:.2f}, b {r['b']:.2f}, centre y {r['yc']:.2f} |
| lancet | {la['angle']:.1f} deg, r {la['r_min']:.1f}-{la['r_max']:.1f} |

Holes, from the axis outwards. The ridge below a hole runs along the same line and
ends in a point at the tip; the hole is widest at r(w); the rim covers it at the top.
Its line turns towards the apex by *twist* degrees per mm of radius.

| | angle (deg) | tip r | widest w | at r(w) | top r | twist (deg/mm) | halves measured |
|---|---|---|---|---|---|---|---|
{rows}

The 7 ribs per half lie between: the lancet and hole 1, hole *i* and hole *i*+1
(5 ribs), and beyond hole 6.
"""


def main() -> None:
    lay = measure()
    OUT.write_text(json.dumps(lay, indent=1))
    figure(lay)
    TABLE.write_text(table(lay))
    print(json.dumps({k: v for k, v in lay.items() if k != "raw"}, indent=1))


if __name__ == "__main__":
    main()
