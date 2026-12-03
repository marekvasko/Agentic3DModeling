"""The Parthenon floral acroterion's middle section as simple parts (user: model the
work in simple parts, then stitch them together).

``kallax_acroterion_door`` loads this model (``load_model("acroterion_parts")``) and
stitches the parts into its front. Each part is a simple, parametric shape whose few
numbers are fitted to the bands measured in the door's traced outline
(``references/fit_parts.py`` -> ``parts_fit.json``, table ``docs/parts_fit.md``):

=============  =====================================================================
part           shape
=============  =====================================================================
lower_stem     band: from the acanthus up to the ring under the sheath
sheath         band: the stem-like piece where the side stems branch off; it
               continues the lower stem into the diagonal seamlessly
diagonal       band, both halves: from the sheath across the X into the calyx
top_arc        band across the axis: the loop's free top arc
upper_volute   volute with a run-in from under the calyx, and the stalk under it
outer_volute   volute, growing sideways out of the sheath's flank
inner_volute   volute, branching off the inner arm, which runs to the axis
arch           band: the small arch over the sheath, outer volute to diagonal
=============  =====================================================================

A **band** has a U section on a flat back (user: rounded, U-shaped since the back is
flat): vertical sides up to ``wall_h``, a half-ellipse top up to ``top_h``, swept along
a smooth curve, its width tapering from end to end. A **volute** is such a band along a
log spiral, its end rounded by a domed eye; a **dome** has the U's profile all round, on an ellipse (the eyes).

Coordinates: outline mm, the 300 mm motif with its axis at x = 0 (as the door's trace);
parts are given for the left half, ``assembly()`` mirrors them. Back on Z = 0.
``build()`` returns each part (left half) laid on the bed for a test print.
"""
from __future__ import annotations

import bisect
import itertools
import math
from dataclasses import dataclass, replace

from build123d import (
    Ellipse,
    EllipticalCenterArc,
    Face,
    Line,
    Part,
    Plane,
    Pos,
    PositionMode,
    Spline,
    Vector,
    Wire,
    extrude,
    loft,
    mirror,
)

XY = tuple[float, float]


@dataclass(frozen=True)
class Band:
    """A band along a smooth curve through `pts`; width tapers from w[0] to w[1]."""

    pts: tuple[XY, ...]            # outline mm, along the band
    w: tuple[float, float]         # mm, width at the first and the last point


@dataclass(frozen=True)
class Volute:
    """A log spiral r = r0 exp(-b t) about `centre`, t the angle turned (rad) from
    theta0 in the sense `hand` (+1 counter-clockwise), for `turns` turns; width
    w = w_k r + w_0. An optional run-in (points the path passes through first, width
    run_in_w) leads into it."""

    centre: XY                     # outline mm, the eye
    theta0: float                  # rad, polar angle of the spiral's first point
    r0: float                      # mm, its radius
    b: float                       # 1/rad, decay of the radius per radian turned
    hand: int                      # +1 counter-clockwise inwards, -1 clockwise
    turns: float                   # turns from the first point to the eye end
    w_k: float                     # width per mm of radius
    w_0: float                     # mm, width at radius 0
    run_in: tuple[XY, ...] = ()    # outline mm, points before the spiral
    run_in_w: float | None = None  # mm, width along the run-in


@dataclass(frozen=True)
class Params:
    # --- the U section (user: rounded bands, U-shaped on the flat back)
    wall_h: float = 5.5            # mm, vertical sides up to here
    top_h: float = 10.0            # mm, top of the rounded crest (the door's relief height)
    station: float = 6.0           # mm, sections of a band sweep at most this far apart
    spiral_step: float = 15.0      # deg turned between the points of a spiral path
    eye_k: float = 1.0             # eye radius / the band's half-width at its end
    dome_steps: int = 8            # ellipses the top of a dome is lofted through
    dome_flat: float = 0.05        # radius of a dome's flat top / its base radius
    cross_tol: float = 0.01        # mm, fuzzy fuse where crests touch level (the X, eyes)
    branch_start: float = 0.6      # a branch starts this x its parent's half-width out
    # from the parent's centre line: there the parent's top is lower than the branch's
    # crest, so the two cross cleanly (level crests touching break OCCT's fuse)
    # --- the parts, fitted by references/fit_parts.py (= parts_fit.json)
    upper_volute: Volute = Volute(
        centre=(-42.98, 12.95), theta0=-3.0, r0=23.93, b=0.23,
        hand=1, turns=1.41, w_k=0.08, w_0=3.7,
        run_in=((-45.6, 42.4), (-54.18, 32.45), (-62.88, 22.7)), run_in_w=6.64)
    outer_volute: Volute = Volute(
        centre=(-70.31, -33.93), theta0=0.68, r0=17.8, b=0.18,
        hand=1, turns=1.83, w_k=0.31, w_0=1.65,
        run_in=(), run_in_w=None)
    inner_volute: Volute = Volute(
        centre=(-13.48, -50.82), theta0=2.52, r0=6.35, b=0.25,
        hand=-1, turns=0.71, w_k=0.2, w_0=1.27,
        run_in=(), run_in_w=None)
    lower_stem: Band = Band(
        pts=((-43.3, -98.9), (-42.29, -89.61), (-42.85, -80.05), (-43.01, -70.5), (-43.08, -60.94)),
        w=(15.78, 15.78))
    diagonal: Band = Band(
        pts=((-30.3, -23.8), (-20.56, -11.92), (-11.32, 0.5), (-0.35, 10.72), (7.2, 22.8)),
        w=(11.69, 11.69))
    stalk: Band = Band(
        pts=((-41.9, -37.5), (-43.67, -30.13), (-43.82, -22.11), (-44.04, -14.1), (-44.5, -6.1)),
        w=(4.88, 4.88))
    arch: Band = Band(
        pts=((-54.0, -24.5), (-49.77, -19.51), (-42.83, -18.2), (-36.07, -19.92), (-30.3, -23.8)),
        w=(3.87, 3.87))
    inner_arm: Band = Band(
        pts=((-27.6, -38.7), (-22.4, -44.86), (-20.07, -52.29), (-15.35, -58.46), (-7.4, -57.6)),
        w=(2.95, 2.95))
    top_arc: Band = Band(
        pts=((-20.5, 66.3), (-10.29, 68.05), (-0.18, 70.88), (10.19, 69.08), (20.3, 66.1)),
        w=(4.02, 4.02))


# --------------------------------------------------------------------------------------
# Primitives
# --------------------------------------------------------------------------------------
def u_section(p: Params, w: float) -> Face:
    """The U, in a plane's XY (x across the band, y up), base centred on the origin."""
    h = w / 2
    top = EllipticalCenterArc((0, p.wall_h), h, p.top_h - p.wall_h, 0, arc_size=180)
    return Face(Wire([Line((-h, p.wall_h), (-h, 0)), Line((-h, 0), (h, 0)),
                      Line((h, 0), (h, p.wall_h)), top]))


def _shares(pts: list[XY]) -> list[float]:
    """Each point's position along the polyline through them, as a share of its length."""
    chord = [0.0]
    for a, b in itertools.pairwise(pts):
        chord.append(chord[-1] + math.dist(a, b))
    return [c / chord[-1] for c in chord]


def u_band(p: Params, pts: list[XY], widths: list[float],
           tangents: tuple[XY, XY] | None = None) -> Part:
    """The U lofted through sections along a smooth curve through `pts`, at most
    `station` apart and at every point; widths[i] at pts[i], linear between them by
    length. A loft, not a sweep along the curve: OCCT's multisection sweep ignores
    the sections between its ends, or fails, when the width varies. `tangents` fix the
    curve's direction at its ends (to continue a neighbouring part seamlessly)."""
    path = Spline(*pts, tangents=tangents) if tangents else Spline(*pts)
    at = _shares(pts)
    n = max(len(pts), math.ceil(path.length / p.station) + 1)
    sections = []
    for i in range(n):         # sections differ in width: a loop, lofted once
        u = i / (n - 1)
        o = path.position_at(u * path.length, position_mode=PositionMode.LENGTH)
        d = path.tangent_at(u * path.length, position_mode=PositionMode.LENGTH)
        j = min(bisect.bisect_right(at, u) - 1, len(pts) - 2)
        w = widths[j] + (widths[j + 1] - widths[j]) * (u - at[j]) / (at[j + 1] - at[j])
        pl = Plane(origin=(o.X, o.Y, 0), x_dir=(-d.Y, d.X, 0), z_dir=(d.X, d.Y, 0))
        sections.append(pl * u_section(p, w))
    return loft(sections)


def band(p: Params, b: Band) -> Part:
    return u_band(p, list(b.pts), [b.w[0] + (b.w[1] - b.w[0]) * a for a in _shares(b.pts)])


def dome(p: Params, centre: XY, rx: float, ry: float) -> Part:
    """A boss with the U's profile all round: vertical sides up to wall_h, then a
    half-ellipsoid top to top_h, on an ellipse with semi-axes rx, ry. The top is lofted
    through dome_steps ellipses, up to a tiny flat (dome_flat of the radius), instead
    of revolved: a revolved surface's pole does not mesh watertight."""
    rise = p.top_h - p.wall_h
    levels = []
    for i in range(p.dome_steps + 1):   # the levels differ in size: a loop, lofted once
        a = math.acos(p.dome_flat) * i / p.dome_steps    # elevation on the ellipse
        levels.append(Pos(0, 0, p.wall_h + rise * math.sin(a))
                      * Ellipse(rx * math.cos(a), ry * math.cos(a)))
    return Pos(*centre) * (extrude(Ellipse(rx, ry), p.wall_h) + loft(levels))


def spiral_path(p: Params, v: Volute) -> tuple[list[XY], list[float]]:
    """Points and widths of a volute's path: the run-in, then the spiral sampled every
    spiral_step degrees (a curve given by its equation, not a pattern of features)."""
    n = max(2, math.ceil(v.turns * 360 / p.spiral_step) + 1)
    pts, ws = list(v.run_in), [v.run_in_w] * len(v.run_in)
    for i in range(n):
        t = v.turns * 2 * math.pi * i / (n - 1)
        r = v.r0 * math.exp(-v.b * t)
        a = v.theta0 + v.hand * t
        pts.append((v.centre[0] + r * math.cos(a), v.centre[1] + r * math.sin(a)))
        ws.append(v.w_k * r + v.w_0)
    return pts, ws


def end_radius(v: Volute) -> float:
    return v.r0 * math.exp(-v.b * v.turns * 2 * math.pi)


def volute(p: Params, v: Volute) -> Part:
    """The band along the spiral, its end rounded off by a domed eye (the photo's eye
    is the coil's rounded end; the spiral's centre stays open)."""
    pts, ws = spiral_path(p, v)
    eye_r = p.eye_k * ws[-1] / 2
    # the eye's top and the band's crest meet level (tangent): a fuzzy fuse, as at the X
    return u_band(p, pts, ws).fuse(dome(p, pts[-1], eye_r, eye_r), tol=p.cross_tol)


# --------------------------------------------------------------------------------------
# Parts (left half; the diagonal and the top arc span the axis)
# --------------------------------------------------------------------------------------
def lower_stem(p: Params) -> Part:
    return band(p, p.lower_stem)


def _end_tangents(b: Band) -> tuple[XY, XY]:
    """A band's direction at its first and its last point."""
    path = Spline(*b.pts)
    t0, t1 = path % 0, path % 1
    return (t0.X, t0.Y), (t1.X, t1.Y)


def sheath_band(p: Params) -> tuple[list[XY], list[float], tuple[XY, XY]]:
    """The sheath piece's path: from the lower stem's top to the diagonal's foot,
    leaving and arriving in their directions, its width going from the stem's to the
    diagonal's. Not fitted: in the trace this zone merges with the side stems' roots.
    Returns points along it (every sheath_step of its length), their widths, and the
    end tangents."""
    a, b = p.lower_stem, p.diagonal
    tangents = (_end_tangents(a)[1], _end_tangents(b)[0])
    path = Spline(a.pts[-1], b.pts[0], tangents=tangents)
    n = max(2, math.ceil(path.length / p.station) + 1)
    pts = [(q.X, q.Y) for q in (path.position_at(i / (n - 1) * path.length,
                                                 position_mode=PositionMode.LENGTH)
                                for i in range(n))]
    widths = [a.w[1] + (b.w[0] - a.w[1]) * u for u in _shares(pts)]
    return pts, widths, tangents


def sheath(p: Params) -> Part:
    """The stem-like piece where the side stems branch off (the photo's leafy sheath;
    the stem looks seamless): a band continuing the lower stem into the diagonal, in
    their directions and at their widths at the joins."""
    pts, widths, tangents = sheath_band(p)
    return u_band(p, pts, widths, tangents)


def diagonal(p: Params) -> Part:
    """Both diagonals: they cross at the X with their crests level, which OCCT's exact
    fuse loses (tangent crests); fused with a fuzzy tolerance."""
    left = band(p, p.diagonal)
    return left.fuse(mirror(left, Plane.YZ), tol=p.cross_tol)


def top_arc(p: Params) -> Part:
    return band(p, p.top_arc)


def upper_volute(p: Params) -> Part:
    return volute(p, p.upper_volute) + band(p, p.stalk)


def branch_root(p: Params, parent: tuple[list[XY], list[float]], start: XY) -> XY:
    """Where a branch whose path begins at `start` leaves its parent band (points and
    widths): on the parent's flank, branch_start x its half-width from its centre
    line, towards `start`."""
    pts, widths = parent
    path = Spline(*pts)
    # nearest point of the parent's centre line, to 1/400 of its length
    k = min((i / 400 for i in range(401)),
            key=lambda u: (path.position_at(u * path.length, position_mode=PositionMode.LENGTH)
                           - Vector(*start, 0)).length)
    c = path.position_at(k * path.length, position_mode=PositionMode.LENGTH)
    at = _shares(pts)
    j = min(bisect.bisect_right(at, k) - 1, len(pts) - 2)
    half = (widths[j] + (widths[j + 1] - widths[j]) * (k - at[j]) / (at[j + 1] - at[j])) / 2
    d = math.dist((c.X, c.Y), start)
    return (c.X + (start[0] - c.X) * p.branch_start * half / d,
            c.Y + (start[1] - c.Y) * p.branch_start * half / d)


def inner_arm(p: Params) -> tuple[list[XY], list[float]]:
    """The inner arm's path and widths, from a root on the sheath piece's flank."""
    arm = p.inner_arm
    root = branch_root(p, sheath_band(p)[:2], arm.pts[0])
    pts = [root, *arm.pts]
    return pts, [arm.w[0] + (arm.w[1] - arm.w[0]) * a for a in _shares(pts)]


def inner_volute(p: Params) -> Part:
    """The inner arm (out of the stem's flank, to the axis) and the volute that
    branches off it, from the arm's flank."""
    v = p.inner_volute
    arm = inner_arm(p)
    root = branch_root(p, arm, spiral_path(p, v)[0][0])
    v = replace(v, run_in=(root,), run_in_w=v.w_k * v.r0 + v.w_0)
    return u_band(p, *arm) + volute(p, v)


def outer_volute(p: Params) -> Part:
    """The volute that grows sideways out of the sheath piece's flank."""
    v = p.outer_volute
    root = branch_root(p, sheath_band(p)[:2], spiral_path(p, v)[0][0])
    return volute(p, replace(v, run_in=(root,), run_in_w=v.w_k * v.r0 + v.w_0))


def arch(p: Params) -> Part:
    return band(p, p.arch)


PARTS = {
    "lower_stem": lower_stem, "sheath": sheath, "diagonal": diagonal, "top_arc": top_arc,
    "upper_volute": upper_volute, "outer_volute": outer_volute,
    "inner_volute": inner_volute, "arch": arch,
}
#: parts that span the axis: placed once, not mirrored
WHOLE = {"diagonal", "top_arc"}


def parts(p: Params | None = None) -> dict[str, Part]:
    """Every part as modelled (outline coordinates, left half)."""
    p = p or Params()
    return {name: f(p) for name, f in PARTS.items()}


def assembly(p: Params | None = None) -> dict[str, Part]:
    """All parts in place, both halves."""
    out = {}
    for name, part in parts(p).items():
        if name in WHOLE:
            out[name] = part
        else:
            out[f"{name}_l"] = part
            out[f"{name}_r"] = mirror(part, Plane.YZ)
    return out


def build(p: Params | None = None) -> dict[str, Part]:
    """Each part (left half) on its own for a test print: back on the bed, centred."""
    out = {}
    for name, part in parts(p).items():
        c = part.bounding_box().center()
        out[name] = Pos(-c.X, -c.Y, 0) * part
    return out
