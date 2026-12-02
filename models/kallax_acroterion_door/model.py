"""KALLAX acroterion door: the Parthenon floral acroterion as openwork in a plain frame.

A cover for one empty IKEA KALLAX cell (33.6 x 33.6 cm). The front is an openwork
silhouette after the floral central akroterion of the Parthenon (Pheidian workshop,
437-432 BC; reconstruction Praschniker 1910 -> Gropengiesser 1961 -> Mark/Dinsmoor 1977,
cast reconstruction in the Acropolis Museum). It is re-proportioned from the tall
original (about 0.6 : 1) to the square cell: the stems are shortened and the crown
palmette is widened. Read from bottom to top:

1. acanthus base: a front leaf and two leaves curling outwards, standing on the
   bottom rail;
2. two stems rising from the acanthus into calyx cups;
3. from each calyx: an outer volute (touching the stile), a mid tendril spiralling
   inwards, a small inner volute, and a stem that crosses the axis;
4. above the crossing each stem becomes a sheath leaf; the two sheaths close into the
   heart-shaped loop;
5. from each sheath a half-palmette of double-curved flame petals fans out; the two
   innermost petals meet in the pointed arch under the top rail.

Phase 1 (sketch-first, AGENTS.md 5a): only the 2D ``front_elevation`` exists; it is
the concept for approval. ``build()`` returns no parts yet.

Coordinates: front view, X right, Y up, origin = door centre, millimetres. The motif is
symmetric; every element is defined for the right half and mirrored.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from functools import lru_cache

from build123d import (
    Circle,
    Edge,
    Face,
    Part,
    Plane,
    Pos,
    Rectangle,
    Sketch,
    Wire,
    mirror,
    scale,
)

Pt = tuple[float, float]
Profile = tuple[tuple[float, float], ...]   # ((t, width mm), ...), t = 0..1 along a stroke


@dataclass(frozen=True)
class Params:
    # --- KALLAX cell (IKEA customer service: compartments are 33.6 x 33.6 cm) ---
    cell_w: float = 336.0          # mm, inner width of the cell opening
    cell_h: float = 336.0          # mm, inner height of the cell opening
    gap_side: float = 2.0          # mm, door edge <-> cell side walls (as kallax_gothic_door)
    gap_tb: float = 2.0            # mm, door edge <-> cell top / bottom boards
    # --- plain frame ---
    frame_w: float = 16.0          # mm, frame (stile / rail) width in the front view
    # --- sampling ---
    seg_mm: float = 1.5            # mm, max chord length when sampling curves
    min_light_area: float = 20.0   # mm2, smaller enclosed openings are filled solid
    min_slit: float = 3.0          # mm, narrowest slit between petals (round slit end)
    # --- motif scale ---
    # All motif coordinates below are millimetres for a motif 300 mm tall, traced from
    # the cast reconstruction (Acropolis Museum photo, CC0) at its ORIGINAL proportions
    # (motif width : height = 178 : 300); the whole motif is scaled uniformly by
    # motif_h / 300. Default: the apex touches the top rail and the acanthus stands on
    # the bottom rail (that is what ties the motif to the frame).
    motif_h: float | None = None   # mm, motif height; None = field height (inner_h)
    # --- acanthus base ---
    leaf_c_h: float = 60.0         # mm, height of the front (centre) leaf
    leaf_c_prof: Profile = ((0.0, 26.0), (0.45, 29.0), (0.85, 12.0), (1.0, 3.0))
    leaf_c_lean: float = 0.0       # mm, the front leaf tip leans this far sideways (+x)
    leaf_s_root: Pt = (42.0, -150.0)    # mm, side leaf root on the rail
    leaf_s_tip: Pt = (89.0, -87.0)      # mm, side leaf tip (curls up and out)
    leaf_s_dirs: Pt = (75.0, 40.0)      # deg, tangent at root / at tip
    leaf_s_prof: Profile = ((0.0, 12.0), (0.4, 22.0), (0.8, 12.0), (1.0, 3.0))
    # --- stems (acanthus -> calyx) ---
    stem_root: Pt = (20.0, -148.0)      # mm
    stem_top: Pt = (41.0, -62.0)        # mm, calyx foot
    stem_dirs: Pt = (62.0, 92.0)        # deg, tangent at root / at calyx (bows outwards)
    stem_prof: Profile = ((0.0, 11.5), (1.0, 14.0))
    # --- calyx cup ---
    calyx_h: float = 34.0          # mm, foot -> rim
    calyx_w: Pt = (14.0, 24.0)     # mm, width at the foot / at the rim
    calyx_lip: Pt = (3.0, 2.0)     # mm, lip tip beyond the rim (out, up): curls outwards
    calyx_lip_w: float = 2.5       # mm, lip width at its tip (twice that at its root)
    # --- crossing stem + sheath leaf (right calyx -> left palmette) ---
    cross_pts: tuple[Pt, ...] = ((32.0, -24.0), (14.0, -5.0), (0.0, 11.0),
                                 (-12.0, 28.0), (-17.0, 45.0), (-14.0, 60.0),
                                 (-7.0, 69.0), (0.0, 72.0))   # mm, spline through these
    cross_prof: Profile = ((0.0, 10.0), (0.35, 10.0), (0.55, 13.0), (0.8, 9.0),
                           (1.0, 5.0))
    # --- outer volute (from the calyx rim) ---
    vol_o_from: Pt = (48.0, -28.0)      # mm, branch point on the calyx rim
    vol_o_c: Pt = (72.0, -31.0)         # mm, spiral centre
    vol_o_r: Pt = (13.0, 3.2)           # mm, start / end radius of the spiral
    vol_o_turn: float = 430.0           # deg, spiral sweep (clockwise)
    vol_o_prof: Profile = ((0.0, 6.5), (0.35, 6.0), (1.0, 3.5))
    # --- mid tendril (from the calyx rim, spirals inwards under the palmette) ---
    vol_m_from: Pt = (45.0, -27.0)      # mm
    vol_m_c: Pt = (48.0, 13.0)          # mm
    vol_m_r: Pt = (18.0, 4.0)           # mm
    vol_m_turn: float = 450.0           # deg (counter-clockwise)
    vol_m_prof: Profile = ((0.0, 7.0), (0.3, 6.5), (1.0, 3.5))
    # --- inner volute (from the calyx, towards the axis) ---
    vol_i_from: Pt = (36.0, -38.0)      # mm
    vol_i_c: Pt = (12.0, -44.0)         # mm
    vol_i_r: Pt = (8.6, 3.0)            # mm
    vol_i_turn: float = 400.0           # deg (counter-clockwise)
    vol_i_prof: Profile = ((0.0, 5.5), (1.0, 3.5))
    eye_frac: float = 0.62         # spiral eye disk radius / end stroke width
    # --- crown: two half-palmettes of flame petals ---
    petals: int = 9                # per half
    petal_root_in: Pt = (12.0, 64.0)   # mm, root of the innermost petal (on the sheath)
    petal_root_out: Pt = (24.0, 36.0)  # mm, root of the outermost petal
    crown_c: Pt = (0.0, 78.0)      # mm, centre of the crown outline (an ellipse)
    crown_ab: Pt = (71.0, 72.0)    # mm, semi-axes; top = crown_c.y + b = top of the motif
    crown_alpha: Pt = (0.0, 120.0)  # deg, petal tip positions on the outline, from the top
    crown_bend: Pt = (-1.3, 1.3)   # tip bend of the innermost / outermost petal
    # (along the outline tangent; < 0 bends towards the axis, > 0 outwards / down)
    crown_bend_root: float = 0.45  # start-direction bend, opposite sign (double curve)
    crown_root_up: float = 0.8     # petals leave the root this much more upright (fountain)
    petal_prof: Profile = ((0.0, 5.0), (0.3, 9.0), (0.6, 11.0), (0.88, 9.0), (1.0, 5.0))
    # (petals overlap; the slits separate them)
    petal_samples: int = 80        # points per petal centre-line (slits pair them up)
    slit_start: float = 0.25       # slits begin this far (0..1) along the petals
    slit_w_tip: float = 4.0        # mm, slit width at the petal tips
    slit_overrun: float = 0.5      # mm, slits run on past the tips (separates them)

    # ---- derived ----
    @property
    def door_w(self) -> float:
        return self.cell_w - 2 * self.gap_side

    @property
    def door_h(self) -> float:
        return self.cell_h - 2 * self.gap_tb

    @property
    def inner_w(self) -> float:
        return self.door_w - 2 * self.frame_w

    @property
    def inner_h(self) -> float:
        return self.door_h - 2 * self.frame_w


# --------------------------------------------------------------------------------------
# Curve helpers (pure python; points are (x, y) tuples)
#
# The motif is drawn as strokes: bands of varying width along free curves (Bezier,
# Catmull-Rom, logarithmic spirals). build123d has no variable-width offset of a curve,
# so the centre-lines are sampled and both band sides are rebuilt as smooth B-splines
# (AGENTS.md 3a.7: the construction needs the samples).
# --------------------------------------------------------------------------------------
def _unit(a_deg: float) -> Pt:
    a = math.radians(a_deg)
    return (math.cos(a), math.sin(a))


def _add(a: Pt, b: Pt, k: float = 1.0) -> Pt:
    return (a[0] + k * b[0], a[1] + k * b[1])


def _dist(a: Pt, b: Pt) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def _norm(v: Pt) -> Pt:
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n)


def _bezier(p0: Pt, p1: Pt, p2: Pt, p3: Pt, seg: float, n: int | None = None
            ) -> list[Pt]:
    n = n or max(8, int((_dist(p0, p1) + _dist(p1, p2) + _dist(p2, p3)) / seg))
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0]
                    + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1]
                    + t**3 * p3[1]))
    return out


def _hermite(p0: Pt, d0: Pt, p3: Pt, d3: Pt, seg: float, k: float = 0.38,
             n: int | None = None) -> list[Pt]:
    """Cubic from p0 to p3 leaving along unit d0 and arriving along unit d3."""
    c = _dist(p0, p3)
    return _bezier(p0, _add(p0, d0, k * c), _add(p3, d3, -k * c), p3, seg, n)


def _through(pts: tuple[Pt, ...], seg: float) -> list[Pt]:
    """Catmull-Rom spline through the points."""
    ext = [_add(pts[0], (pts[0][0] - pts[1][0], pts[0][1] - pts[1][1])), *pts,
           _add(pts[-1], (pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]))]
    out: list[Pt] = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        b1 = _add(p1, (p2[0] - p0[0], p2[1] - p0[1]), 1 / 6)
        b2 = _add(p2, (p3[0] - p1[0], p3[1] - p1[1]), -1 / 6)
        seg_pts = _bezier(p1, b1, b2, p2, seg)
        out += seg_pts if not out else seg_pts[1:]
    return out


def _spiral(c: Pt, r0: float, r1: float, a0: float, sweep: float, seg: float
            ) -> list[Pt]:
    """Logarithmic spiral around c from radius r0 at angle a0 (deg) through `sweep`
    degrees (> 0 counter-clockwise) down to radius r1."""
    k = math.log(r1 / r0) / abs(math.radians(sweep))
    length = abs(math.radians(sweep)) * (r0 + r1) / 2
    n = max(16, int(length / seg))
    out = []
    for i in range(n + 1):
        t = math.radians(sweep) * i / n
        r = r0 * math.exp(k * abs(t))
        a = math.radians(a0) + t
        out.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    return out


def _spiral_tangent(a0: float, sweep: float) -> Pt:
    return _unit(a0 + (90.0 if sweep > 0 else -90.0))


def _width(prof: Profile, t: float) -> float:
    for (t0, w0), (t1, w1) in itertools.pairwise(prof):
        if t <= t1:
            return w0 + (w1 - w0) * (t - t0) / (t1 - t0) if t1 > t0 else w1
    return prof[-1][1]


def _turn(a: Pt, b: Pt, c: Pt) -> float:
    """Absolute turning angle (deg) at b of the polyline a-b-c."""
    t1 = math.atan2(b[1] - a[1], b[0] - a[0])
    t2 = math.atan2(c[1] - b[1], c[0] - b[0])
    return abs(math.degrees((t2 - t1 + math.pi) % (2 * math.pi) - math.pi))


def _band(left: list[Pt], right: list[Pt]) -> Face:
    """Face between two side curves (smooth B-splines, closed by straight ends)."""
    sides = []
    for side in (left, right):
        pts = [side[0], *side[1:-1:2], side[-1]] if len(side) > 6 else side
        sides.append(Edge.make_spline([(x, y, 0.0) for x, y in pts]))
    ends = [Edge.make_line((*left[-1], 0.0), (*right[-1], 0.0)),
            Edge.make_line((*right[0], 0.0), (*left[0], 0.0))]
    return Face(Wire([sides[0], ends[0], sides[1], ends[1]]))


def _stroke(pts: list[Pt], prof: Profile, caps: tuple[bool, bool] = (True, True),
            max_turn: float = 120.0) -> Sketch:
    """A band of varying width along a polyline, with optional round end caps.

    The band is built as a union of pieces that each turn by at most `max_turn`
    degrees, so a tightly wound spiral never yields a self-intersecting polygon.
    """
    s = [0.0]
    for a, b in itertools.pairwise(pts):
        s.append(s[-1] + _dist(a, b))
    total = s[-1]
    left, right = [], []
    for i, p in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        tx, ty = _norm((b[0] - a[0], b[1] - a[1]))
        h = _width(prof, s[i] / total) / 2
        left.append((p[0] - ty * h, p[1] + tx * h))
        right.append((p[0] + ty * h, p[1] - tx * h))
    pieces, start, turned = [], 0, 0.0
    for i in range(1, len(pts) - 1):
        turned += _turn(pts[i - 1], pts[i], pts[i + 1])
        if turned > max_turn:
            pieces.append((start, i))
            start, turned = i, 0.0
    pieces.append((start, len(pts) - 1))
    faces = [_band(left[i:j + 1], right[i:j + 1]) for i, j in pieces]
    for on, p, w in ((caps[0], pts[0], prof[0][1]), (caps[1], pts[-1], prof[-1][1])):
        if on:
            faces.append(Pos(*p) * Circle(w / 2))
    return (Sketch() + faces).clean()


# --------------------------------------------------------------------------------------
# Motif elements (right half)
# --------------------------------------------------------------------------------------
def _acanthus(p: Params) -> list[Sketch]:
    y0 = -MOTIF_REF_H / 2
    centre = _hermite((0.0, y0), (0.0, 1.0), (p.leaf_c_lean, y0 + p.leaf_c_h),
                      _norm((0.35, 1.0)), p.seg_mm)
    side = _hermite(p.leaf_s_root, _unit(p.leaf_s_dirs[0]), p.leaf_s_tip,
                    _unit(p.leaf_s_dirs[1]), p.seg_mm, k=0.45)
    return [_stroke(centre, p.leaf_c_prof, caps=(False, True)),
            _stroke(side, p.leaf_s_prof, caps=(False, True))]


def _stem_and_calyx(p: Params) -> list[Sketch]:
    stem = _hermite(p.stem_root, _unit(p.stem_dirs[0]), p.stem_top,
                    _unit(p.stem_dirs[1]), p.seg_mm, k=0.5)
    x, y = p.stem_top
    top = (x, y + p.calyx_h)
    cup = _hermite((x, y - 2), (0.0, 1.0), top, (0.0, 1.0), p.seg_mm)
    r0 = (x + p.calyx_w[1] / 2 - 2 * p.calyx_lip_w, top[1] - p.calyx_lip_w)
    tip = (x + p.calyx_w[1] / 2 + p.calyx_lip[0], top[1] + p.calyx_lip[1])
    lip = _stroke(_hermite(r0, _norm((0.6, 1.0)), tip, _norm((1.0, -0.6)), p.seg_mm,
                           k=0.6), ((0.0, 2 * p.calyx_lip_w), (1.0, p.calyx_lip_w)))
    return [_stroke(stem, p.stem_prof),
            _stroke(cup, ((0.0, p.calyx_w[0]), (0.5, p.calyx_w[0] * 1.3),
                          (1.0, p.calyx_w[1] - 2 * p.calyx_lip_w)), caps=(False, False)),
            lip, mirror(lip, about=Plane.YZ.offset(x))]   # the lips curl out both ways


def _cross(p: Params) -> list[Sketch]:
    return [_stroke(_through(p.cross_pts, p.seg_mm), p.cross_prof)]


def _volute(p: Params, start: Pt, d_start: Pt, c: Pt, r: Pt, a0: float, sweep: float,
            prof: Profile) -> list[Sketch]:
    s0 = _add(c, _unit(a0), r[0])
    lead = _hermite(start, d_start, s0, _spiral_tangent(a0, sweep), p.seg_mm)
    path = lead + _spiral(c, r[0], r[1], a0, sweep, p.seg_mm)[1:]
    eye = _add(c, _unit(a0 + sweep), r[1])
    return [_stroke(path, prof),
            Pos(*eye) * Circle(prof[-1][1] * p.eye_frac + 0.5 * r[1])]


def _volutes(p: Params) -> list[Sketch]:
    out = []
    # outer: leaves the rim outwards, over the top of its centre, clockwise
    out += _volute(p, p.vol_o_from, _unit(30.0), p.vol_o_c, p.vol_o_r, 90.0,
                   -p.vol_o_turn, p.vol_o_prof)
    # mid: rises on the outside, over the top towards the axis, counter-clockwise
    out += _volute(p, p.vol_m_from, _unit(80.0), p.vol_m_c, p.vol_m_r, 0.0,
                   p.vol_m_turn, p.vol_m_prof)
    # inner: from the calyx towards the axis, over the top, counter-clockwise
    out += _volute(p, p.vol_i_from, _unit(160.0), p.vol_i_c, p.vol_i_r, 90.0,
                   p.vol_i_turn, p.vol_i_prof)
    return out


def _petal_paths(p: Params) -> list[list[Pt]]:
    cx, cy = p.crown_c
    a, b = p.crown_ab
    paths = []
    for i in range(p.petals):
        f = i / (p.petals - 1)
        al = math.radians(p.crown_alpha[0] + f * (p.crown_alpha[1] - p.crown_alpha[0]))
        tip = (cx + a * math.sin(al), cy + b * math.cos(al))
        t_cw = _norm((a * math.cos(al), -b * math.sin(al)))   # outline, outwards / down
        root = _add(p.petal_root_in, (p.petal_root_out[0] - p.petal_root_in[0],
                                      p.petal_root_out[1] - p.petal_root_in[1]), f)
        radial = _norm((tip[0] - root[0], tip[1] - root[1]))
        bend = p.crown_bend[0] + f * (p.crown_bend[1] - p.crown_bend[0])
        d_tip = _norm(_add(radial, t_cw, bend))
        d_root = _norm(_add(_add(radial, t_cw, -p.crown_bend_root * bend),
                            (0.0, 1.0), p.crown_root_up))
        paths.append(_hermite(root, d_root, tip, d_tip, p.seg_mm, k=0.4,
                              n=p.petal_samples))
    return paths


def _slit_paths(p: Params) -> list[list[Pt]]:
    """Centre-lines of the slits between neighbouring petals: the mid-line of the two
    petal centre-lines from t = slit_start, run on past the tips by slit_overrun."""
    paths = _petal_paths(p)
    k0 = int(p.slit_start * p.petal_samples)
    out = []
    for a, b in itertools.pairwise(paths):
        mid = [((u[0] + v[0]) / 2, (u[1] + v[1]) / 2) for u, v in zip(a[k0:], b[k0:])]
        d = _norm((mid[-1][0] - mid[-2][0], mid[-1][1] - mid[-2][1]))
        out.append(mid + [_add(mid[-1], d, p.slit_overrun)])
    return out


def _fan(p: Params) -> Sketch:
    """The petals of one half-palmette, overlapping near their roots."""
    return (Sketch() + [f for path in _petal_paths(p)
                        for f in _stroke(path, p.petal_prof).faces()]).clean()


def slit_profile(p: Params) -> Profile:
    return ((0.0, p.min_slit), (1.0, p.slit_w_tip))


def _slits(p: Params) -> list[Sketch]:
    """One slit between each pair of neighbouring petals, round-ended at its start."""
    return [_stroke(path, slit_profile(p), caps=(True, False)) for path in _slit_paths(p)]


def _crown(p: Params) -> list[Sketch]:
    """Half-palmette: the fan cut apart by slits at least min_slit wide."""
    return [_fan(p) - [f for sl in _slits(p) for f in sl.faces()]]


MOTIF_REF_H = 300.0   # mm, height the motif coordinates are given for

ELEMENTS = (_acanthus, _stem_and_calyx, _cross, _volutes, _crown)


@lru_cache(maxsize=4)
def motif(p: Params | None = None) -> Sketch:
    """The acroterion material (both halves), clipped to the field inside the frame."""
    p = p or Params()
    half = (Sketch() + [f for el in ELEMENTS for s in el(p) for f in s.faces()]).clean()
    both = (half + mirror(half, about=Plane.YZ)).clean()
    k = (p.motif_h or p.inner_h) / MOTIF_REF_H
    placed = Pos(0, -p.inner_h / 2 + k * MOTIF_REF_H / 2) * scale(both, k)
    return placed & Rectangle(p.inner_w, p.inner_h)


@lru_cache(maxsize=4)
def front_elevation(p: Params | None = None) -> Sketch:
    """THE layout for approval: front view of the door material (plain frame + motif).
    Its holes are the openings, glazed from behind."""
    p = p or Params()
    open_ = Rectangle(p.inner_w, p.inner_h) - motif(p)
    lights = [g for g in open_.faces() if g.area >= p.min_light_area]
    return Sketch() + Rectangle(p.door_w, p.door_h) - lights


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    p = p or Params()
    return {"front_elevation": front_elevation(p)}


def build(p: Params | None = None) -> dict[str, Part]:
    """No printed parts yet: the front elevation awaits approval (sketch-first)."""
    return {}
