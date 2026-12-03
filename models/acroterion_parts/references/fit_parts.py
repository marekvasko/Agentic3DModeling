"""Fit the acroterion's simple parts to the bands measured in the traced outline.

    uv run python models/acroterion_parts/references/fit_parts.py

Input: ``kallax_acroterion_door/references/band_layout.json`` (centre lines and widths
of the bands, per half, from ``band_layout.py``). Output: ``parts_fit.json`` and the
table ``../docs/parts_fit.md``; ``model.py``'s ``Params`` defaults equal the JSON
(``test_params_are_the_fit``).

Each part is described by a few numbers, fitted per half and averaged (the right half
mirrored onto the left), so the part is symmetric:

- a **volute** is a log spiral ``r = r0 exp(-b (theta - theta0))`` about its eye centre,
  fitted where the band really spirals; the centre is chosen so that ln r against the
  turning angle is the straightest line. Before it, an optional **run-in** (the upper
  volute comes in from under the calyx in a wider arc) is kept as a few points that
  the model's path passes through. The width tapers linearly with the radius
  (``w = w_k r + w_0``).
- a **band** (stem, diagonal, stalk, arch, inner arm, the loop's top arc) is a smooth
  curve through BAND_POINTS points spaced evenly along the measured centre line; its
  width is the median along its middle (WIDTH_SPAN: at the ends it runs into other
  elements, which inflate the measured width; a slope fitted on the middle alone is
  noise). The model can taper a band; the fit gives none.

Coordinates are outline mm (300 mm motif, axis x = 0), left half.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
LAYOUT = HERE.parents[1] / "kallax_acroterion_door" / "references" / "band_layout.json"
OUT = HERE / "parts_fit.json"
TABLE = HERE.parent / "docs" / "parts_fit.md"

BAND_POINTS = 5                 # points per fitted band curve
WIDTH_SPAN = (0.25, 0.75)       # a band's width is the median on this share of its
#                                 length: at its ends it runs into other elements
#: volute -> (measured band, fraction of its length that is run-in, run-in points kept)
VOLUTES = {
    "upper_volute": ("upper_spiral", 0.3, 3),
    "outer_volute": ("outer_spiral", 0.0, 0),
    "inner_volute": ("inner_spiral", 0.0, 0),
}
#: band -> (measured band, highest y kept or None); the C bands span the axis and are
#: fitted whole. The lower stem ends at the ring under the sheath (photo: y -60).
BANDS = {
    "lower_stem": ("stem", -60.0),
    "diagonal": ("diagonal", None),
    "stalk": ("stalk", None),
    "arch": ("arch", None),
    "inner_arm": ("inner_arm", None),
    "top_arc": ("loop_top", None),
}


def _halves(lay: dict, name: str) -> list[tuple[np.ndarray, np.ndarray]]:
    """(points, widths) of a measured band per half, the right half mirrored to the
    left (x -> -x). A band across the axis is returned once."""
    if f"{name}_C" in lay:
        b = lay[f"{name}_C"]
        return [(np.array(b["pts"]), np.array(b["w"]))]
    out = []
    for tag, sx in (("L", 1), ("R", -1)):
        b = lay[f"{name}_{tag}"]
        xy = np.array(b["pts"]) * [sx, 1]
        out.append((xy, np.array(b["w"])))
    return out


def _polar(xy: np.ndarray, c) -> tuple[np.ndarray, np.ndarray]:
    d = xy - c
    return np.hypot(d[:, 0], d[:, 1]), np.unwrap(np.arctan2(d[:, 1], d[:, 0]))


def _spiral_resid(c, xy):
    r, th = _polar(xy, c)
    co = np.polyfit(th, np.log(r), 1)
    return r - np.exp(np.polyval(co, th))


def fit_spiral(xy: np.ndarray, w: np.ndarray) -> dict:
    """Log spiral through the points: centre, r0 at theta0 (the first point), decay b
    per radian, turning sense, turns, width law; and the fit's error."""
    c0 = xy[-len(xy) // 3:].mean(axis=0)
    c = least_squares(_spiral_resid, c0, args=(xy,)).x
    r, th = _polar(xy, c)
    slope, icpt = np.polyfit(th, np.log(r), 1)
    hand = 1 if th[-1] > th[0] else -1               # +1 = counter-clockwise inwards
    err = _spiral_resid(c, xy)
    wk, w0 = np.polyfit(r, w, 1)
    return {"centre": c.tolist(), "theta0": float(th[0]), "r0": float(np.exp(icpt + slope * th[0])),
            "b": float(-slope * hand), "hand": hand, "turns": float(abs(th[-1] - th[0]) / (2 * np.pi)),
            "w_k": float(wk), "w_0": float(w0),
            "rms": float(np.sqrt(np.mean(err ** 2))), "max": float(np.abs(err).max()),
            "w_rms": float(np.sqrt(np.mean((np.polyval([wk, w0], r) - w) ** 2)))}


def _along(xy: np.ndarray, w: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    """n points evenly spaced along the polyline, and the width there."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    t = np.linspace(0, s[-1], n)
    return (np.column_stack([np.interp(t, s, xy[:, 0]), np.interp(t, s, xy[:, 1])]),
            np.interp(t, s, w))


def _deviation(xy: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """Distance of each ref point to the polyline xy (densely resampled)."""
    d, _ = _along(xy, np.zeros(len(xy)), 400)
    return np.min(np.linalg.norm(ref[:, None] - d[None], axis=2), axis=1)


def fit_volute(lay: dict, src: str, run_in: float, keep: int) -> dict:
    fits = []
    for xy, w in _halves(lay, src):
        i = int(run_in * len(xy))
        f = fit_spiral(xy[i:], w[i:])
        f["run_in"] = _along(xy[: i + 1], w[: i + 1], keep + 1)[0][:-1].tolist() if keep else []
        f["run_in_w"] = float(np.median(w[: i + 1])) if keep else None
        fits.append(f)
    return _average(fits)


def fit_band(lay: dict, src: str, y_max: float | None) -> dict:
    halves = [(xy[keep], w[keep]) for xy, w in _halves(lay, src)
              for keep in [slice(None) if y_max is None else xy[:, 1] <= y_max]]
    fits = []
    for xy, w in halves:
        pts, _ws = _along(xy, w, BAND_POINTS)
        sl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
        mid = (sl >= WIDTH_SPAN[0] * sl[-1]) & (sl <= WIDTH_SPAN[1] * sl[-1])
        ws = np.full(BAND_POINTS, np.median(w[mid]))
        fits.append({"pts": pts.tolist(), "w": ws.tolist()})
    out = _average(fits)
    out["dev_max"] = round(float(max(_deviation(np.array(out["pts"]), xy).max()
                                     for xy, _w in halves)), 2)
    return out


def _average(fits: list[dict]) -> dict:
    """Mean of the halves' fits, key by key (angles were fitted on the mirrored halves,
    so they average directly); 2 decimals."""
    out = {}
    for k, v in fits[0].items():
        vals = [f[k] for f in fits]
        if v is None:
            out[k] = None
        elif isinstance(v, int) and not isinstance(v, bool):
            assert len(set(vals)) == 1, (k, vals)
            out[k] = v
        else:
            out[k] = np.round(np.mean(np.array(vals, float), axis=0), 2).tolist()
    return out


def fit() -> dict:
    lay = json.loads(LAYOUT.read_text())
    return {"volutes": {n: fit_volute(lay, *a) for n, a in VOLUTES.items()},
            "bands": {n: fit_band(lay, *a) for n, a in BANDS.items()}}


def table(f: dict) -> str:
    vrows = "\n".join(
        f"| {n} | ({v['centre'][0]}, {v['centre'][1]}) | {v['r0']} | {v['b']} | {v['turns']} | "
        f"{v['w_k']} r + {v['w_0']} | {len(v['run_in'])} | {v['rms']} / {v['max']} | {v['w_rms']} |"
        for n, v in f["volutes"].items())
    brows = "\n".join(
        f"| {n} | " + " ".join(f"({x:.1f}, {y:.1f})" for x, y in b["pts"]) + " | "
        + " ".join(f"{w:.1f}" for w in b["w"]) + f" | {b['dev_max']} |"
        for n, b in f["bands"].items())
    return f"""# Parts fit (measured)

Generated by `references/fit_parts.py` from the door's band layout; do not edit by hand.
Outline mm (300 mm motif), left half; halves fitted separately and averaged.

## Volutes: log spiral r = r0 exp(-b (theta - theta0)), width w = w_k r + w_0

| volute | eye centre | r0 | b (1/rad) | turns | width | run-in points | fit rms / max (mm) | width rms |
|---|---|---|---|---|---|---|---|---|
{vrows}

## Bands: smooth curve through {BAND_POINTS} points, width at each

| band | points | widths | max deviation from the measured line (mm) |
|---|---|---|---|
{brows}
"""


def main() -> None:
    f = fit()
    OUT.write_text(json.dumps(f, indent=1))
    TABLE.parent.mkdir(exist_ok=True)
    TABLE.write_text(table(f))
    print(TABLE.read_text())


if __name__ == "__main__":
    main()
