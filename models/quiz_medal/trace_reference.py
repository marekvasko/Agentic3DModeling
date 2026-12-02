"""Trace the JF + DNA monogram from the reference image -> ``monogram_trace.json``.

    uv run python -m models.quiz_medal.trace_reference

The user asked for the monogram to follow the reference image as it is. The raised gold
of the image is much lighter than the field, so a brightness threshold separates it
cleanly; each connected region (J, hook, F, F arm, the helix strands, rungs, dots) is
outlined, simplified and written as a polygon in units of the letter height (top of the
J to the foot of the F), origin at the centre of the letters, Y up.

``model.py`` does not read the JSON: it draws the monogram from curves whose control
points (``GLYPH_*``) were measured on this trace. The tests compare the curve-built
monogram with the trace. This script is a tool like ``drawings.py``, run by hand when the
reference or the settings below change.
It also writes ``docs/trace.png``: the traced outlines over the image, to check them.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from contourpy import contour_generator
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).parent
REFERENCE = HERE / "references" / "medal_reference.jpg"
OUT = HERE / "monogram_trace.json"
CROP = (490, 170, 1010, 640)   # px of the reference: the monogram with its dots
UPSCALE = 4                    # the crop is enlarged before thresholding (smoother edges)
BLUR = 3.0                     # px (enlarged), Gaussian blur before the threshold
THRESHOLD = 165                # mean RGB: raised gold is above, field and grooves below
MIN_AREA = 1500                # px2 (enlarged): smaller specks are noise
SIMPLIFY = 1.5                 # px (enlarged) = 0.04 mm on a 90 mm medal
LOBE_GAP = 14                  # px (enlarged) = 0.36 mm: the two windows between the
#                                strands (where model.py puts the rungs) keep this
#                                distance from strands and letters
LINK_WIDTH = 44                # px (enlarged) = 1.1 mm, the back strand's width: see main()
SEAL = 40                      # px (enlarged): margin that closes the lobe tips, see main()
MIN_WIDTH = 8                  # px (enlarged) = 0.2 mm on a 90 mm medal: only hair-thin
#                                slivers are trimmed. The tapering tips of serifs and
#                                strand ends are kept as drawn (REQUIREMENTS.md, R10)

# A pixel (enlarged crop, x right / y down) inside each region, with its role:
#   letter - J and F;  front - the strand that passes over the other, and the dot at
#   its end;  back - the two pieces of the other strand and the dot at its end.
REGIONS = {
    "j": ("letter", (912, 357)), "j_hook": ("letter", (468, 1391)),
    "f": ("letter", (1226, 985)), "f_arm": ("letter", (1905, 537)),
    "strand_front": ("front", (976, 783)),
    "dot_front": ("front", (1547, 135)),
    "strand_back_upper": ("back", (1117, 606)), "strand_back_lower": ("back", (669, 1541)),
    "dot_back": ("back", (477, 1603)),
}
# The rungs are not traced: the image's are uneven. model.py lays out even ones inside
# the two windows between the strands, which are found here (WINDOWS: a pixel in each).
WINDOWS = {"window_upper": (1413, 437), "window_lower": (740, 1123)}
# Dots (user): only the one next to each strand end is kept, as that strand's
# cross-section; the image's other three at the bottom and two at the top are dropped.


def simplify(pts: np.ndarray, eps: float) -> np.ndarray:
    """Ramer-Douglas-Peucker on an open run of points."""
    if len(pts) < 3:
        return pts
    a, b = pts[0], pts[-1]
    d = b - a
    n = np.hypot(*d)
    rel = pts - a
    dist = np.abs(d[0] * rel[:, 1] - d[1] * rel[:, 0]) / n if n else np.hypot(*rel.T)
    i = int(dist.argmax())
    if dist[i] <= eps:
        return np.array([a, b])
    return np.vstack([simplify(pts[: i + 1], eps)[:-1], simplify(pts[i:], eps)])


def closed_simplify(ring: np.ndarray, eps: float) -> np.ndarray:
    """RDP on a closed ring (first point repeated at the end is dropped)."""
    ring = ring[:-1] if np.allclose(ring[0], ring[-1]) else ring
    far = int(np.hypot(*(ring - ring[0]).T).argmax())       # split at two far-apart points
    return np.vstack([simplify(ring[: far + 1], eps)[:-1],
                      simplify(np.vstack([ring[far:], ring[:1]]), eps)[:-1]])


def opened(comp: np.ndarray, r: float) -> np.ndarray:
    """Morphological opening with a disc of radius r: drops what is narrower than 2 r."""
    core = ndimage.distance_transform_edt(comp) >= r
    return ndimage.distance_transform_edt(~core) < r


def outline(region: np.ndarray) -> list[np.ndarray]:
    """Sub-pixel outline of a softened region: outer ring first, then holes."""
    soft = ndimage.gaussian_filter(region.astype(float), 1.5)
    loops = sorted((closed_simplify(np.asarray(ln), SIMPLIFY)
                    for ln in contour_generator(z=soft).lines(0.5)), key=lambda r: -abs(area(r)))
    return [r for r in loops if abs(area(r)) >= MIN_AREA / 10 and len(r) >= 3]


def fit_circle(pts: np.ndarray) -> tuple[np.ndarray, float]:
    """Least-squares circle through points: (centre, radius)."""
    x, y = pts.T
    sol, *_ = np.linalg.lstsq(np.column_stack([2 * x, 2 * y, np.ones_like(x)]),
                              x ** 2 + y ** 2, rcond=None)
    return sol[:2], float(np.sqrt(sol[2] + sol[:2] @ sol[:2]))


def area(ring: np.ndarray) -> float:
    x, y = ring.T
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def main() -> None:
    im = Image.open(REFERENCE).convert("RGB").crop(CROP)
    im = im.resize((im.width * UPSCALE, im.height * UPSCALE), Image.Resampling.LANCZOS)
    lum = np.asarray(im).astype(float).mean(axis=2)
    mask = ndimage.gaussian_filter(lum, BLUR) > THRESHOLD
    labels, _ = ndimage.label(mask)

    rings: dict[str, tuple[str, list[np.ndarray]]] = {}
    solid: dict[str, np.ndarray] = {}
    for name, (role, (sx, sy)) in REGIONS.items():
        lab = labels[sy, sx]
        assert lab, f"{name}: seed {sx, sy} is not on a raised region"
        comp = labels == lab
        assert comp.sum() >= MIN_AREA, name
        # trimming a hair-thin neck can split a region (a rung hangs on the lower back
        # strand by one): the largest piece is the region
        pieces, n = ndimage.label(opened(comp, MIN_WIDTH / 2))
        sizes = ndimage.sum_labels(np.ones_like(pieces), pieces, range(1, n + 1))
        solid[name] = pieces == 1 + int(np.argmax(sizes))
        rings[name] = (role, outline(solid[name]))

    # the windows: what the strands and letters enclose, LOBE_GAP away from them
    # (sealed with a wider margin first: the strands do not quite touch at the lobe tips)
    walls = np.any([m for name, m in solid.items() if not name.startswith("dot")], axis=0)
    # Keep-out (user): the back strand is in two pieces, but the rungs end as if it ran
    # on between them. A straight link of the strand's width, from the lowest point of
    # the upper piece to the highest point of the lower one, is a wall for the windows
    # only: nothing is raised there, the strip between the letters stays open.
    ys, xs = np.nonzero(solid["strand_back_upper"])
    a = np.array([xs[ys.argmax()], ys.max()], float)
    ys, xs = np.nonzero(solid["strand_back_lower"])
    b = np.array([xs[ys.argmin()], ys.min()], float)
    gy, gx = np.mgrid[: walls.shape[0], : walls.shape[1]]
    t = np.clip(((gx - a[0]) * (b - a)[0] + (gy - a[1]) * (b - a)[1]) / ((b - a) @ (b - a)), 0, 1)
    link = np.hypot(gx - a[0] - t * (b - a)[0], gy - a[1] - t * (b - a)[1]) <= LINK_WIDTH / 2
    walls |= link
    off = ndimage.distance_transform_edt(~walls)
    cores, _ = ndimage.label(ndimage.binary_fill_holes(off <= SEAL) & ~(off <= SEAL))
    for name, (sx, sy) in WINDOWS.items():
        assert cores[sy, sx], f"{name}: not enclosed by strands and letters"
        core = cores == cores[sy, sx]
        window = (ndimage.distance_transform_edt(~core) <= SEAL - LOBE_GAP) & (off > LOBE_GAP)
        # (the opening also drops the nub that runs up the strip between the two stems)
        rings[name] = ("window", outline(opened(window, 2 * LOBE_GAP)))

    # letter frame: top of the J to the foot of the F, hook tip to the F's arm
    letter_pts = np.vstack([r for role, loops in rings.values() if role == "letter"
                            for r in loops[:1]])
    lo, hi = letter_pts.min(axis=0), letter_pts.max(axis=0)
    centre, height = (lo + hi) / 2, hi[1] - lo[1]

    # The J's hook is a crescent between two circular arcs. The helix covers where it
    # runs on, so the two circles are fitted here and model.py continues the hook with
    # them where it shows between the strands.
    hook = rings["j_hook"][1][0]
    c0, r0 = fit_circle(hook)
    side = np.hypot(*(hook - c0).T) - r0
    ang = np.degrees(np.arctan2(*(hook - c0).T[::-1]))
    mid = (ang > np.percentile(ang, 15)) & (ang < np.percentile(ang, 85))   # not the ends
    arcs = {"outer": fit_circle(hook[mid & (side > 0)]), "inner": fit_circle(hook[mid & (side < 0)])}

    def norm(ring: np.ndarray) -> list[list[float]]:
        out = (ring - centre) / height * np.array([1, -1])   # Y up
        if area(out) < 0:                                    # counter-clockwise
            out = out[::-1]
        return [[round(float(x), 5), round(float(y), 5)] for x, y in out]

    data = {
        "source": f"references/{REFERENCE.name}, crop {CROP}, x{UPSCALE}, "
                  f"threshold {THRESHOLD}",
        "unit": "letter height (top of the J to the foot of the F); origin = centre of "
                "the letters; Y up",
        "letter_height_px": round(float(height) / UPSCALE, 2),
        "hook_arcs": {k: [round(float((c[0] - centre[0]) / height), 5),
                          round(float((centre[1] - c[1]) / height), 5),
                          round(float(r / height), 5)] for k, (c, r) in arcs.items()},
        "regions": [{"name": name, "role": role, "outer": norm(loops[0]),
                     "holes": [norm(h) for h in loops[1:]]}
                    for name, (role, loops) in rings.items()],
    }
    OUT.write_text(json.dumps(data, separators=(",", ":")) + "\n")
    n = sum(len(r["outer"]) + sum(map(len, r["holes"])) for r in data["regions"])
    print(f"{OUT}: {len(data['regions'])} regions, {n} points, "
          f"letter height {data['letter_height_px']} px of the reference")

    fig, ax = plt.subplots(figsize=(10, 9), dpi=110)
    ax.imshow(im)
    colour = {"letter": "#00e5ff", "front": "#ff2d2d", "back": "#39ff14", "window": "#ffffff"}
    for role, loops in rings.values():
        for r in loops:
            ax.plot(*np.vstack([r, r[:1]]).T, color=colour[role], lw=1.0)
    for c, r in arcs.values():
        ax.add_patch(plt.Circle(c, r, fill=False, color="#ffd400", lw=0.8, ls="--"))
    ax.set_xlim(0, im.width)
    ax.set_ylim(im.height, 0)
    ax.set_axis_off()
    ax.set_title("trace over the reference: letters cyan, front strand red, back green, "
                 "rung windows white, hook circles yellow",
                 fontsize=9)
    fig.savefig(HERE / "docs" / "trace.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
