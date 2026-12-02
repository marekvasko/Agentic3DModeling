"""Quiz organizers' trophy: a revolved plinth with the JF + DNA logo and a name plaque, a
double helix that twists up from it, widening as it rises, and a tulip cup that the two
strands climb to the rim.

Modelled as assembled (Z up, the front plaque faces -Y): the base stands on Z = 0, the
trophy (helix stem + cup, one part) sits on the base's top face. `build()` only moves the
trophy down onto the bed.

- Base, collar and cup are **revolves** of (r, z) profiles (`*_profile()`).
- Each helix strand is **one round section swept along one path** (`strand_path()`): a
  spline through points of a helix whose radius follows the stem's cone and then the
  cup's outside, at a constant angle to the horizontal (so the strands print without
  support everywhere and run on smoothly from the stem onto the cup). The second strand
  is the first turned half a turn.
- The rungs (base pairs) are horizontal through the axis: a revolved rod whose ends flare
  out (a smooth S-curve) into the strands.
- The logo is the medal's monogram (`quiz_medal.monogram()`), the lettering uses the
  medal's font (`quiz_medal.lettering()`), so the two awards match.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cache
from types import MappingProxyType

from build123d import (
    Axis,
    Bezier,
    Box,
    Circle,
    Line,
    Part,
    Plane,
    PolarLocations,
    Polyline,
    Pos,
    Rectangle,
    Rot,
    Sketch,
    Sphere,
    Spline,
    ThreePointArc,
    Vector,
    extrude,
    make_face,
    revolve,
    sweep,
)

from tools.registry import load_model

PATH_STEP = 2.0   # mm of height between the points the strand path spline runs through
THETA_STEPS = 8   # integration steps per path step (for the strand's turn angle)


@dataclass(frozen=True)
class Params:
    # --- base (revolved plinth) ------------------------------------------------------
    base_r: float = 62.0            # mm, radius of the foot (Ø 124)
    base_foot_h: float = 8.0        # mm, height of the vertical foot band
    base_drum_r: float = 58.0       # mm, radius of the drum above the foot (45 deg step in)
    base_drum_top: float = 61.0     # mm, top of the drum
    base_h: float = 64.0            # mm, top face of the base (45 deg step in to it)
    bed_chamfer: float = 0.6        # mm, bottom outer edge (hides elephant foot)
    # front plaque: a flat cut through the front of the drum, leaning back; from the
    # bottom up it carries the awardee line, the title line and the logo. Heights (v) are
    # measured up the face from its bottom edge.
    plaque_depth: float = 9.0       # mm, cut into the drum at the plaque's bottom edge
    plaque_tilt: float = 20.0       # deg, plaque face leaning back from vertical
    plaque_margin: float = 3.0      # mm, lettering / logo <-> plaque edge, at the least
    awarded_to: str = "ORGANIZERS"  # lower, bigger line: who the trophy goes to
    awarded_cap_h: float = 6.5      # mm, capital height (shrinks if the line is too long)
    min_cap_h: float = 4.0          # mm, a line may shrink to this, no further (strokes
    #                                 stay >= 0.8 mm); a longer name is refused
    awarded_v: float = 4.0          # mm, baseline
    title: str = "QUIZ 2026"        # the line above it, smaller
    title_cap_h: float = 5.0        # mm
    title_v: float = 15.0           # mm, baseline
    text_relief: float = 1.0        # mm, lettering and logo stand proud of the plaque
    logo_h: float = 28.0            # mm, monogram height (top of the J to the foot of the F)
    logo_v: float = 37.0            # mm, centre of the logo's bounding box
    logo_extra: float = 0.4         # mm, the front strand above the rest (as on the medal)
    # joint: D-shaped peg on the base, socket in the trophy's collar, glued
    peg_r: float = 6.0              # mm
    peg_h: float = 5.0              # mm
    peg_flat: float = 1.5           # mm, the D's flat is this far inside the circle (at +Y)
    peg_chamfer: float = 0.6        # mm, top edge of the peg
    joint_clearance: float = 0.2    # mm per side, socket over peg
    socket_chamfer: float = 0.4     # mm, 45 deg lead-in at the socket's mouth (elephant foot)
    # --- trophy: collar, helix stem, cup ---------------------------------------------
    collar_r: float = 15.0          # mm, the knop the helix rises from
    collar_h: float = 18.0          # mm
    collar_chamfer: float = 4.0     # mm, 45 deg top edge
    strand_d: float = 6.0           # mm, round section of each strand
    helix_r0: float = 6.0           # mm, strand centre radius at the collar's top
    helix_r1: float = 15.0          # mm, at the top of the stem (it widens linearly)
    stem_h: float = 90.0            # mm, collar top to the cup's foot
    helix_angle: float = 50.0       # deg, strands' slope from horizontal on the stem; the
    #                                 horizontal twist rate is kept up the cup (where the
    #                                 wall also leans out, a little flatter: >= 90 -
    #                                 max_overhang is checked)
    helix_phase: float = 0.0        # deg, where strand A leaves the collar (0 = +X)
    strand_sink: float = 5.0        # mm, strands start this far down inside the collar
    rung_d: float = 3.0             # mm, rod of a rung
    rung_flare_d: float = 5.2       # mm, a rung's end, at the strand's centre line
    rung_taper: float = 2.5         # mm, flare length outside the strand's surface
    rung_min_rod: float = 1.5       # mm, straight rod left between the two flares, at least
    rung_pitch: float = 7.0         # mm, height between rungs
    rung_first: float = 6.0         # mm, lowest rung above the collar's top
    rung_max_span: float = 25.0     # mm, longest allowed bridge between the strands
    # cup outside: a neck that continues the stem's cone and opens to bowl_slope, then a
    # bowl that rounds up to the rim (two cubic pieces, slope continuous)
    cup_h: float = 75.0             # mm, cup foot to the rim
    cup_neck_h: float = 18.0        # mm, height of the neck
    cup_neck_r: float = 19.0        # mm, outside radius at the top of the neck
    cup_bowl_slope: float = 0.5     # dr/dz where neck and bowl meet (its steepest)
    cup_rim_r: float = 40.0         # mm, outside radius at the rim
    cup_rim_slope: float = 0.1      # dr/dz of the outside at the rim
    cup_wall: float = 2.8           # mm, wall, measured horizontally
    cup_floor: float = 20.0         # mm, cavity floor above the cup's foot (above the neck)
    strand_proud: float = 1.8       # mm, strand centre outside the cup's surface
    strand_top_gap: float = 7.0     # mm, strand's end below the rim
    ball_d: float = 8.0             # mm, the ball each strand ends in (the logo's dots)
    belly_max_angle: float = 45.0   # deg from vertical, cone under the cup (to the top rung)
    max_overhang: float = 45.0      # deg from vertical, printable without support
    cut_overshoot: float = 1.0      # mm, cutters stick out of the faces they cut by this
    fuse_overlap: float = 0.01      # mm, added features sink this far into their parent
    pole_flat: float = 0.05         # mm, a sphere's pole / a cone's tip is cut flat by this:
    #                                 OCCT meshes a point there as an open edge (STL not
    #                                 watertight)

    def __post_init__(self) -> None:
        if not 45.0 <= self.helix_angle < 90.0:
            raise ValueError("helix_angle must be 45..90 deg (strands print without support)")
        if self.helix_r0 + self.strand_d / 2 >= self.collar_r - self.collar_chamfer + 1e-9:
            raise ValueError("strands must leave the collar's flat top face")
        if self.rung_flare_d > self.strand_d or self.rung_d >= self.rung_flare_d:
            raise ValueError("need rung_d < rung_flare_d <= strand_d")
        if self.peg_r + self.joint_clearance >= self.collar_r - self.bed_chamfer:
            raise ValueError("the socket must fit inside the collar")
        if self.peg_h + self.peg_r + 2 * self.joint_clearance >= self.collar_h - self.strand_sink:
            raise ValueError("socket and strand roots overlap: raise collar_h")
        if not 0 <= self.plaque_tilt < 45:
            raise ValueError("plaque_tilt must be 0..45 deg")
        if self.base_drum_r >= self.base_r or self.base_h <= self.base_drum_top:
            raise ValueError("the base must step in going up")
        if not self.cup_neck_h <= self.cup_floor < self.cup_h - self.cup_wall:
            raise ValueError("the cavity's floor must be above the neck and below the rim")
        if self.helix_r1 <= self.helix_r0:
            raise ValueError("the helix must widen: helix_r1 > helix_r0")
        if max(self.strand_d, self.ball_d) / 2 - self.strand_proud >= self.cup_wall:
            raise ValueError("strand / ball would break through the cup's wall")
        _check_layout(self)

    # derived layout -------------------------------------------------------------------
    @property
    def strand_r(self) -> float:
        return self.strand_d / 2

    @property
    def base_top_r(self) -> float:
        """Radius of the base's top face (45 deg step in from the drum)."""
        return self.base_drum_r - (self.base_h - self.base_drum_top)

    @property
    def drum_bottom(self) -> float:
        """Bottom of the drum (45 deg step in from the foot band)."""
        return self.base_foot_h + (self.base_r - self.base_drum_r)

    @property
    def stem_z0(self) -> float:
        """Collar top: where the strands leave it (assembled frame)."""
        return self.base_h + self.collar_h

    @property
    def cup_z0(self) -> float:
        """The cup's foot: top of the stem."""
        return self.stem_z0 + self.stem_h

    @property
    def rim_z(self) -> float:
        return self.cup_z0 + self.cup_h

    @property
    def cup_foot_r(self) -> float:
        """Cup outside radius at its foot: the strand there is strand_proud outside it."""
        return self.helix_r1 - self.strand_proud

    @property
    def stem_slope(self) -> float:
        """dr/dz of the stem's helix (a cone)."""
        return (self.helix_r1 - self.helix_r0) / self.stem_h


def _check_layout(p: Params) -> None:
    """Checks that need the derived layout (called by Params; the functions are below)."""
    if not rung_heights(p):
        raise ValueError("no rung fits on the stem: lower rung_first / rung_pitch")
    if 2 * helix_r_at(p, rung_heights(p)[0]) < 2 * (p.strand_r + p.rung_taper) + p.rung_min_rod:
        raise ValueError("the lowest rung is too short for its flares: lower rung_taper, "
                         "or widen helix_r0")
    if max(rung_spans(p)) > p.rung_max_span:
        raise ValueError(f"rungs bridge more than rung_max_span ({max(rung_spans(p)):.1f} mm)")
    if not any(z <= belly_lowest(p) for z in rung_heights(p)):
        raise ValueError("no rung low enough to hold the tip of the cone under the cup")
    run = max(math.hypot(1 / math.tan(math.radians(p.helix_angle)), s) for s in cup_slopes(p))
    if run > math.tan(math.radians(p.max_overhang)) + 1e-9:
        raise ValueError("on the cup the strands would climb flatter than 90 - max_overhang: "
                         "make the cup open less steeply or raise helix_angle")
    if inward_curvature(p) <= 0:
        raise ValueError("the cup's neck bends the strands outwards harder than the helix "
                         "bends them in (their Frenet sweep would fold): make the neck "
                         "longer / gentler (cup_neck_h, cup_neck_r, cup_bowl_slope) or "
                         "lower helix_angle")


# ------------------------------------------------------------------- shared helpers
@cache
def medal():
    """The quiz_medal model module: the logo and the lettering come from it."""
    return load_model("quiz_medal")


def lettering(txt: str, cap_h: float) -> Sketch:
    """Text in the medal's font, capital height cap_h, centred in X, baseline on Y = 0."""
    return medal().lettering(txt, cap_h)


def _revolve_profile(pts_or_edges) -> Part:
    """Revolve a closed (r, z) profile (on Plane.XZ: r -> X, z -> Z) about the Z axis."""
    return revolve(Plane.XZ * make_face(pts_or_edges), Axis.Z)


# --------------------------------------------------------------------------- base
def base_r_at(p: Params, z: float) -> float:
    """Outside radius of the revolved base at height z (0 <= z <= base_h)."""
    if z < p.base_foot_h:
        return p.base_r
    if z < p.drum_bottom:
        return p.base_r - (z - p.base_foot_h)
    if z < p.base_drum_top:
        return p.base_drum_r
    return p.base_drum_r - (z - p.base_drum_top)


def base_profile(p: Params) -> list[tuple[float, float]]:
    """(r, z) outline of the plinth and its peg: foot band, 45 deg step, drum, 45 deg
    step, top face, peg. The bed and peg chamfers are drawn into the profile (AGENTS.md
    §3a rule 4: the revolve gives true cones; chamfering the revolved edges would add a
    step for nothing)."""
    pc = p.peg_chamfer
    return [(0, 0), (p.base_r - p.bed_chamfer, 0), (p.base_r, p.bed_chamfer),
            (p.base_r, p.base_foot_h), (p.base_drum_r, p.drum_bottom),
            (p.base_drum_r, p.base_drum_top), (p.base_top_r, p.base_h),
            (p.peg_r, p.base_h), (p.peg_r, p.base_h + p.peg_h - pc),
            (p.peg_r - pc, p.base_h + p.peg_h), (0, p.base_h + p.peg_h)]


def plaque_plane(p: Params) -> Plane:
    """The plaque's face: origin in the middle of its bottom edge, x along +X, y up the
    face (leaning back by plaque_tilt), z its outward normal (to the front, -Y, and up)."""
    t = math.radians(p.plaque_tilt)
    origin = (0, -(p.base_drum_r - p.plaque_depth), p.drum_bottom)
    return Plane(origin=origin, x_dir=(1, 0, 0), z_dir=(0, -math.cos(t), math.sin(t)))


def plaque_height(p: Params) -> float:
    """Length of the plaque face, up the face from its bottom edge to the base's top."""
    return (p.base_h - p.drum_bottom) / math.cos(math.radians(p.plaque_tilt))


def plaque_half_width(p: Params, v: float) -> float:
    """Half the plaque's width at distance v up the face (where it meets the revolve)."""
    pt = plaque_plane(p).from_local_coords((0, v))
    r = base_r_at(p, pt.Z)
    return math.sqrt(max(r * r - pt.Y * pt.Y, 0.0))


def plaque_cutter(p: Params) -> Part:
    """Everything in front of the plaque plane, above its bottom edge: a prism of the
    side outline (y, z), extruded across the base."""
    pl, o = plaque_plane(p), p.cut_overshoot
    top = pl.from_local_coords((0, plaque_height(p) + o / math.cos(math.radians(p.plaque_tilt))))
    side = [(pl.origin.Y, pl.origin.Z), (top.Y, top.Z), (-p.base_r - o, top.Z),
            (-p.base_r - o, pl.origin.Z)]
    return extrude(Plane.YZ * make_face(Polyline(*side, close=True)), p.base_r + o, both=True)


def _fit(txt: str, cap_h: float, width: float, min_cap_h: float) -> Sketch:
    """Lettering at cap_h, or smaller so that it is no wider than `width` (centred); a
    line that would need capitals under min_cap_h is refused."""
    def half(sk):             # centred by advance width: the ink is not quite symmetric
        bb = sk.bounding_box()
        return max(-bb.min.X, bb.max.X)

    sk = lettering(txt, cap_h)
    while half(sk) > width / 2:  # the width is not quite proportional to the size
        cap_h *= width / 2 / half(sk)
        if cap_h < min_cap_h:
            raise ValueError(f"{txt!r} does not fit the plaque with capitals of "
                             f"{min_cap_h} mm: shorten it or split it")
        sk = lettering(txt, cap_h)
    return sk


def _line_width(p: Params, v: float, cap_h: float) -> float:
    """Room for a line of text with its baseline at v: the narrowest plaque width over
    the line's height, less the margins."""
    return 2 * min(plaque_half_width(p, v), plaque_half_width(p, v + cap_h)) - 2 * p.plaque_margin


@cache
def plaque_text(p: Params) -> Sketch:
    """The plaque's two lines of lettering in its own frame (x across, y up the face,
    0 = the middle of its bottom edge)."""
    lines = ((p.title, p.title_cap_h, p.title_v), (p.awarded_to, p.awarded_cap_h, p.awarded_v))
    return Sketch() + [Pos(0, v) * _fit(txt, cap, _line_width(p, v, cap), p.min_cap_h)
                       for txt, cap, v in lines if txt]


@cache
def logo(p: Params) -> MappingProxyType:
    """The medal's monogram, logo_h high, centred on its bounding box: 'base' (letters,
    back strand, rungs) and 'raised' (front strand and its dot)."""
    m = medal().monogram(medal().Params(monogram_h=p.logo_h))
    c = m["all"].bounding_box().center()
    return MappingProxyType({k: Pos(-c.X, -c.Y) * m[k] for k in ("base", "raised", "all")})


def plaque_art(p: Params) -> dict[str, Sketch]:
    """What stands on the plaque, in its frame: 'low' (lettering and the logo but its
    front strand) and 'high' (the logo's front strand and its dot, logo_extra higher)."""
    lg = logo(p)
    at = Pos(0, p.logo_v)
    return {"low": Sketch() + [*plaque_text(p).faces(), *(at * lg["base"]).faces()],
            "high": at * lg["raised"]}


def base(p: Params) -> Part:
    """The plinth, as it stands (and prints): revolved, the plaque cut flat in front
    with the lettering and the logo on it, the D-shaped peg on top."""
    body = _revolve_profile(Polyline(*base_profile(p), close=True))
    # the peg's flat (at +Y), which keys the helix to the logo
    flat = Pos(0, p.peg_r - p.peg_flat, p.base_h) * extrude(
        Pos(0, p.peg_r) * Rectangle(2 * p.peg_r + 2 * p.cut_overshoot, 2 * p.peg_r),
        p.peg_h + p.cut_overshoot)
    body = body - [plaque_cutter(p), flat]
    # the relief stands on the plaque, sunk fuse_overlap into it
    ov = p.fuse_overlap
    face = plaque_plane(p).offset(-ov)
    art = plaque_art(p)
    return body + [extrude(face * art["low"], p.text_relief + ov),
                   extrude(face * art["high"], p.text_relief + p.logo_extra + ov)]


# ------------------------------------------------------------------- helix stem + cup
def cup_pieces(p: Params) -> tuple[tuple[float, float, float, float, float, float], ...]:
    """The cup's outside as two cubic (Hermite) pieces, (z0, z1, r0, r1, slope0, slope1)
    each: the neck continues the stem's cone (radius and slope) and opens to
    cup_bowl_slope; the bowl rounds up from there to the rim."""
    zn = p.cup_z0 + p.cup_neck_h
    return ((p.cup_z0, zn, p.cup_foot_r, p.cup_neck_r, p.stem_slope, p.cup_bowl_slope),
            (zn, p.rim_z, p.cup_neck_r, p.cup_rim_r, p.cup_bowl_slope, p.cup_rim_slope))


def _piece(p: Params, z: float):
    pieces = cup_pieces(p)
    return pieces[0] if z <= pieces[0][1] else pieces[1]


@cache
def cup_slopes(p: Params) -> tuple[float, ...]:
    """dr/dz of the cup's outside every 0.2 mm (and of the stem's cone)."""
    return (p.stem_slope, *(cup_slope_at(p, p.cup_z0 + i * 0.2)
                            for i in range(int(p.cup_h / 0.2) + 1)))


def cup_r_at(p: Params, z: float) -> float:
    """Cup outside radius at height z."""
    z0, z1, r0, r1, s0, s1 = _piece(p, z)
    h = z1 - z0
    t = (z - z0) / h
    return ((2 * t**3 - 3 * t**2 + 1) * r0 + (t**3 - 2 * t**2 + t) * h * s0
            + (-2 * t**3 + 3 * t**2) * r1 + (t**3 - t**2) * h * s1)


def cup_slope_at(p: Params, z: float) -> float:
    """dr/dz of the cup's outside at height z."""
    z0, z1, r0, r1, s0, s1 = _piece(p, z)
    h = z1 - z0
    t = (z - z0) / h
    return ((6 * t**2 - 6 * t) * r0 / h + (3 * t**2 - 4 * t + 1) * s0
            + (-6 * t**2 + 6 * t) * r1 / h + (3 * t**2 - 2 * t) * s1)


def cup_bezier(p: Params, z0: float, z1: float, dr: float = 0.0) -> Bezier:
    """The cup's outside between z0 and z1 (within one piece; moved dr outwards) as an
    exact cubic Bezier in the (r, z) plane: a Hermite cubic that is linear in z."""
    d = (z1 - z0) / 3
    r0, r1 = cup_r_at(p, z0) + dr, cup_r_at(p, z1) + dr
    return Bezier((r0, z0), (r0 + d * cup_slope_at(p, z0), z0 + d),
                  (r1 - d * cup_slope_at(p, z1), z1 - d), (r1, z1))


def helix_r_at(p: Params, z: float) -> float:
    """Radius of the strands' centre line at height z: the stem's cone, then the cup's
    outside + strand_proud."""
    if z <= p.cup_z0:
        return p.helix_r0 + (z - p.stem_z0) * p.stem_slope
    return cup_r_at(p, z) + p.strand_proud


def strand_top(p: Params) -> float:
    return p.rim_z - p.strand_top_gap


@cache
def helix_samples(p: Params) -> tuple[tuple[float, float, float], ...]:
    """(z, r, theta) along strand A's centre line, every PATH_STEP mm of height. The strand
    goes round the axis at a constant rate: r dtheta/dz = cot(helix_angle), so on the stem
    (a narrow cone) it climbs at helix_angle. On the cup the wall also leans out and the
    strand climbs a little flatter (Params checks it stays printable); keeping the twist
    up there keeps the path's curvature pointing at the axis (see strands()).
    theta in radians, from helix_phase."""
    z, z1 = p.stem_z0 - p.strand_sink, strand_top(p)
    th, cot = math.radians(p.helix_phase), 1 / math.tan(math.radians(p.helix_angle))
    out = [(z, helix_r_at(p, z), th)]
    n = math.ceil((z1 - z) / PATH_STEP)
    dz = (z1 - z) / n / THETA_STEPS
    for i in range(n * THETA_STEPS):
        zm = z + (i + 0.5) * dz
        th += dz * cot / helix_r_at(p, zm)
        if (i + 1) % THETA_STEPS == 0:
            zz = z + (i + 1) * dz
            out.append((zz, helix_r_at(p, zz), th))
    return tuple(out)


def theta_at(p: Params, z: float) -> float:
    """Strand A's angle (radians) at height z, interpolated between the samples."""
    s = helix_samples(p)
    i = min(max(int((z - s[0][0]) / (s[1][0] - s[0][0])), 0), len(s) - 2)
    (za, _, ta), (zb, _, tb) = s[i], s[i + 1]
    return ta + (tb - ta) * (z - za) / (zb - za)


def strand_path(p: Params) -> Spline:
    """Strand A's centre line, bottom to top: one spline through the helix samples."""
    pts = [(r * math.cos(t), r * math.sin(t), z) for z, r, t in helix_samples(p)]
    return Spline(*pts)


def inward_curvature(p: Params) -> float:
    """Smallest component of strand A's curvature (1/mm) towards the axis, above the
    collar. Positive: the Frenet frame of the sweep follows the helix and turns steadily.
    Where it is negative, a concave neck bends the path away from the axis harder than
    the helix bends it in, the frame spins half a turn there and the swept tube folds."""
    pts = [Vector(r * math.cos(t), r * math.sin(t), z) for z, r, t in helix_samples(p)]
    worst = math.inf
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        if b.Z <= p.stem_z0:
            continue
        t0, t1 = (b - a).normalized(), (c - b).normalized()
        k = (t1 - t0) / (((c - b).length + (b - a).length) / 2)
        worst = min(worst, k.dot(Vector(-b.X, -b.Y, 0).normalized()))
    return worst


@cache
def strands(p: Params) -> tuple[Part, ...]:
    """Both strands: a round section swept (Frenet frame) along the path, ending in a
    ball; strand B is strand A turned half a turn.

    The Frenet frame follows the path's curvature. Where the cup's neck is concave, its
    curvature points away from the axis, against the helix's own curvature; on a short,
    steep neck the two cancel, the frame spins about the path and the tube's surface
    folds (test_r4_strand_surface_is_clean). Params refuses such a shape
    (inward_curvature()). The corrected-Frenet sweep does not fold, but its surface did
    not fuse reliably with the rungs and the ball."""
    path = strand_path(p)
    tube = sweep(Plane(origin=path @ 0, z_dir=path % 0) * Circle(p.strand_r), path,
                 is_frenet=True)
    r = p.ball_d / 2
    ball = Sphere(r) & Box(2 * r, 2 * r, 2 * (r - p.pole_flat))        # poles cut flat
    a = Part() + [tube, Plane(origin=path @ 1, z_dir=path % 1) * ball]
    return tuple(PolarLocations(0, 2) * a)


def rung_heights(p: Params) -> list[float]:
    """Heights of the rungs: every rung_pitch from rung_first above the collar, up to one
    rung pitch below the cup's foot."""
    z0 = p.stem_z0 + p.rung_first
    n = int((p.cup_z0 - p.rung_pitch - z0) // p.rung_pitch) + 1
    return [z0 + i * p.rung_pitch for i in range(n)]


def rung(p: Params, length: float) -> Part:
    """One rung along X, centred on the origin, `length` between the strand centre lines:
    a rod of rung_d whose ends flare (S-curve, tangent at both ends) to rung_flare_d at
    the strand's centre line; the flare ends rung_taper outside the strand's surface
    (Params checks that even the shortest rung keeps rung_min_rod of straight rod).
    Revolved."""
    h, rf, rr = length / 2, p.rung_flare_d / 2, p.rung_d / 2
    a = p.strand_r + p.rung_taper
    # cubic Bezier with level end tangents: an S that never leaves rr..rf
    right = Bezier((h - a, rr), (h - a / 2, rr), (h - a / 2, rf), (h, rf))
    left = Bezier((-h, rf), (-h + a / 2, rf), (-h + a / 2, rr), (-h + a, rr))
    edges = [Line((-h, 0), (-h, rf)), left, Line((-h + a, rr), (h - a, rr)), right,
             Line((h, rf), (h, 0)), Line((h, 0), (-h, 0))]
    return revolve(make_face(edges), Axis.X)


def rung_spans(p: Params) -> list[float]:
    """Free length of each rung between the two strands' surfaces."""
    return [2 * (helix_r_at(p, z) - p.strand_r) for z in rung_heights(p)]


@cache
def rungs(p: Params) -> tuple[Part, ...]:
    """Every rung, through the axis at its height, along the strands' direction there.
    The rungs differ in length (the helix widens), so each is its own shape (AGENTS.md
    §3a rule 1, last point); they are fused in one boolean by the caller."""
    return tuple(Pos(0, 0, z) * Rot(0, 0, math.degrees(theta_at(p, z)))
                 * rung(p, 2 * helix_r_at(p, z)) for z in rung_heights(p))


def collar_profile(p: Params) -> list[tuple[float, float]]:
    """(r, z) outline of the collar. Its edges (bed chamfer, 45 deg top) are drawn into
    the revolved profile rather than chamfered afterwards (AGENTS.md §3a rule 4): the
    profile is the one place both are defined, and the revolve gives true cones."""
    z0, z1, c = p.base_h, p.stem_z0, p.collar_chamfer
    return [(0, z0), (p.collar_r - p.bed_chamfer, z0), (p.collar_r, z0 + p.bed_chamfer),
            (p.collar_r, z1 - c), (p.collar_r - c, z1), (0, z1)]


def socket(p: Params) -> Part:
    """The D-shaped hole for the base's peg, from the collar's bottom, with a 45 deg
    lead-in at the mouth and a 45 deg cone roof (no bridge when the trophy prints
    standing on its collar)."""
    r, c = p.peg_r + p.joint_clearance, p.socket_chamfer
    z0, z1 = p.base_h - p.cut_overshoot, p.base_h + p.peg_h + p.joint_clearance
    f = p.pole_flat                                       # no point at the cone's tip
    hole = _revolve_profile(Polyline((0, z0), (r + c, z0), (r + c, p.base_h),
                                     (r, p.base_h + c), (r, z1), (f, z1 + r - f),
                                     (0, z1 + r - f), close=True))
    flat_y = p.peg_r - p.peg_flat + p.joint_clearance
    keep_out = Pos(0, flat_y + r, z0) * extrude(
        Rectangle(2 * r + 2 * p.cut_overshoot, 2 * r), z1 - z0)
    return hole - keep_out


def belly_lowest(p: Params) -> float:
    """Highest the tip of the cone under the cup may be (belly_max_angle from vertical)."""
    return p.cup_z0 - p.cup_foot_r / math.tan(math.radians(p.belly_max_angle))


def belly_apex(p: Params) -> float:
    """Height of the cone under the cup's floor: on the highest rung that keeps the
    cone within belly_max_angle of vertical (the rung holds its tip up)."""
    return max(z for z in rung_heights(p) if z <= belly_lowest(p))


def cup_profile(p: Params) -> list:
    """(r, z) edges of the cup: the cone under it (from its tip on the top rung), the
    outside (Bezier), the round rim, the inside (the outside moved in by cup_wall), the
    floor, the axis."""
    z0, zn, zr = p.cup_z0, cup_pieces(p)[1][0], p.rim_z
    zf, w = p.cup_z0 + p.cup_floor, p.cup_wall
    apex, foot = (0, belly_apex(p)), (p.cup_foot_r, z0)
    ro, ri = cup_r_at(p, zr), cup_r_at(p, zr) - w
    return [Line(apex, foot), cup_bezier(p, z0, zn), cup_bezier(p, zn, zr),
            ThreePointArc((ro, zr), ((ro + ri) / 2, zr + w / 2), (ri, zr)),
            cup_bezier(p, zr, zf, dr=-w), Line((cup_r_at(p, zf) - w, zf), (0, zf)),
            Line((0, zf), apex)]


def trophy(p: Params) -> Part:
    """Collar, double helix with rungs, and the cup, as assembled on the base."""
    collar = _revolve_profile(Polyline(*collar_profile(p), close=True))
    cup = _revolve_profile(cup_profile(p))
    return Part() + [collar, cup, *strands(p), *rungs(p)] - socket(p)


# ---------------------------------------------------------------------------- entries
@cache
def _parts(p: Params) -> dict[str, Part]:
    return {"base": base(p), "trophy": trophy(p)}


def assembly(p: Params | None = None) -> dict[str, Part]:
    return dict(_parts(p or Params()))


def build(p: Params | None = None) -> dict[str, Part]:
    """base: as it stands. trophy: stands on its collar, moved down onto the bed."""
    p = p or Params()
    parts = _parts(p)
    return {"base": parts["base"], "trophy": Pos(0, 0, -p.base_h) * parts["trophy"]}


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """1:1: `plaque` (lettering and logo as on the plaque face, origin in the middle of
    its bottom edge); `base_profile` and `trophy_profile` (collar and cup): the (r, z)
    half-sections that are revolved, r along X, z up, as assembled."""
    p = p or Params()
    art = plaque_art(p)
    return {"plaque": Sketch() + [*art["low"].faces(), *art["high"].faces()],
            "base_profile": Sketch() + make_face(Polyline(*base_profile(p), close=True)),
            "trophy_profile": Sketch() + [make_face(Polyline(*collar_profile(p), close=True)),
                                          make_face(cup_profile(p))]}
