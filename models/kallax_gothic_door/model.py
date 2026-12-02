"""KALLAX gothic tracery door (lift-off, magnet-held).

An inset cover for one empty IKEA KALLAX cell (33.6 x 33.6 cm), styled as a Geometric /
Rayonnant gothic church window. The tracery is glued onto an opal (milky) acrylic sheet
behind it; the door rests on four printed holders taped inside the cell and is held by
magnets. A carved boss in the rose window is the grip.

The model is assembled from swappable components, each chosen by name in ``Params``
(see README "How to add a variant"):

=================  ===========================  ======================================
Params field       registry                     default
=================  ===========================  ======================================
``layout``         ``TRACERY_LAYOUTS``          ``"rose_two_lancets"`` (2D tracery)
``profile``        ``PROFILES``                 ``"roll_fillet"`` (bar cross-section)
``split``          ``SPLITS``                   ``"rose_and_quarters"`` (print pieces)
``mount``          ``MOUNTS``                   ``"ledge_holders"`` (holders + pockets)
``grip``           ``GRIPS``                    ``"rose_boss"`` (pull)
=================  ===========================  ======================================

How the geometry is made:

1. Layout -> 2D ``front_elevation`` sketch (front view, X right, Y up, origin = door
   centre): frame + bars + cusps; its holes are the lights.
2. Profile: every bar point's height is a monotone function of its distance ``d`` from
   the nearest light edge (:func:`mullion_profile`), realised as a stack of draft prisms
   of the lights offset by ``d``. Junctions mitre like real tracery and the part is a
   pure height field: flat back on the bed, no overhangs.
3. Grip and mount features are added / cut, then the split strategy cuts the front into
   bed-sized, pinned pieces.

Print coordinates: X = door width, Y = door height (front view), Z = out of the front
face (back on the bed). Assembly coordinates follow AGENTS.md (Y = depth, Z = up).

Modeling idioms (AGENTS.md 3a): repeated features are one shape built at the origin x
a location pattern x one boolean. Known deviations, each commented at the spot:

- the bar profile is sampled into points and realised as one draft prism per light and
  segment (``_arc_pts``, ``_light_cutters``) - rule 7, the construction needs segments;
- the door is modelled in print coordinates and moved to the assembly by
  ``to_assembly`` - rule 8 (the front is a height field over the 2D elevation, which
  lives on XY like every sketch).
"""
from __future__ import annotations

import itertools
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache

from build123d import (
    Align,
    Axis,
    Box,
    Circle,
    Cylinder,
    Face,
    GridLocations,
    Kind,
    Location,
    Locations,
    Part,
    Plane,
    PolarLocations,
    Polygon,
    Pos,
    Rectangle,
    RegularPolygon,
    Rot,
    Sketch,
    chamfer,
    extrude,
    mirror,
    offset,
)

from tools.checks import BED


@dataclass(frozen=True)
class Params:
    # --- component selection (see the registries) ---
    layout: str = "rose_two_lancets"   # TRACERY_LAYOUTS key
    profile: str = "roll_fillet"       # PROFILES key
    split: str = "rose_and_quarters"   # SPLITS key
    mount: str = "ledge_holders"       # MOUNTS key
    grip: str = "rose_boss"            # GRIPS key
    # --- KALLAX cell (IKEA customer service: compartments are 33.6 x 33.6 cm) ---
    cell_w: float = 336.0          # mm, inner width of the cell opening
    cell_h: float = 336.0          # mm, inner height of the cell opening
    board_t: float = 15.0          # mm, shelf board thickness (reference geometry only)
    ref_cell_depth: float = 60.0   # mm, depth of the cell boards drawn in assembly renders
    gap_side: float = 2.0          # mm, door edge <-> cell side walls
    gap_tb: float = 2.0            # mm, door edge <-> cell top / bottom boards (#7: 2 mm
    # all round; nothing of the mount may sit in any gap)
    # --- printer (Creality Ender 3 S1, repo default tools.checks.BED) ---
    bed: tuple[float, float, float] = BED
    bed_margin: float = 5.0        # mm, every part must fit (bed - margin) in X and Y
    # --- door body ---
    frame_w: float = 16.0          # mm, outer frame (stile/rail) width in the front view
    frame_h: float = 14.0          # mm, frame height above the back plane (print Z)
    frame_chamfer_start: float = 0.0   # mm, extra land before the frame chamfer starts
    frame_chamfer_angle: float = 30.0  # deg from vertical, inner frame chamfer
    edge_chamfer: float = 3.0      # mm, 45 deg chamfer on the outer front edges
    # --- tracery layout "rose_two_lancets" ---
    arch_k: float = 0.85           # radius / span of all pointed arches (1.0 = equilateral)
    springing_y: float | None = None   # mm, main springing line; None = apex touches top rail
    bar_primary: float = 12.0      # mm, main arch, lancet arches, central mullion, rose ring
    bar_secondary: float = 8.0     # mm, sub-lancets, sub-mullions, oculi, spokes, roundels
    rose_spokes: int = 8           # number of radial spokes in the rose window
    rose_hub_frac: float = 0.20    # hub centre-line radius / rose centre-line radius
    rose_head_frac: float = 0.55   # spoke outer end radius / rose clear radius
    sub_trefoil_top: float = 0.62  # top foil = head scaled by this about the apex
    sub_trefoil_side: float = 0.55  # side foil radius / clear half width of sub-lancet
    oculus_foils: int = 4          # foils in each oculus (quatrefoil)
    oculus_foil_phase: float = 45.0  # deg, direction of the first oculus foil, from +X
    oculus_foil_frac: float = 0.5  # quatrefoil foil radius / oculus clear radius
    roundel_foils: int = 3         # foils in each spandrel roundel (trefoil)
    roundel_foil_phase: float = 90.0  # deg, direction of the first roundel foil, from +X
    roundel_foil_frac: float = 0.54  # trefoil foil radius / roundel clear radius
    roundel_r_min: float = 1.0     # mm, lower bound of the roundel radius search
    roundel_r_max: float = 200.0   # mm, upper bound of the roundel radius search
    roundel_solver_steps: int = 60  # bisection steps of the roundel radius search
    roundel_solver_tol: float = 1e-9  # mm, the search must close its bracket to this
    rose_clip_factor: float = 3.0  # petal clip sector radius / rose clear radius (any
    # value that reaches past the rose ring; the ring covers the petal tips)
    spoke_overlap: float = 0.5     # mm, spokes run this far into the petal heads
    min_light_area: float = 25.0   # mm2, smaller slivers are filled solid (not printable)
    light_tip_r: float = 0.6       # mm, acute light corners are rounded to this radius
    # --- profile "roll_fillet" (heights above the back plane) ---
    reveal_h: float = 3.0          # mm, vertical glass reveal at the light edge
    roll_r: float = 2.0            # mm, outer roll (bowtell) radius, first "half arch"
    cove_r: float = 1.2            # mm, hollow (cavetto) radius rising to the fillet
    fillet_land: float = 0.2       # mm, flat land beyond the secondary fillet
    step_h: float = 0.6            # mm, quirk step up to the primary roll
    roll2_r: float = 1.0           # mm, primary-order roll radius
    arc_segments: int = 4          # facets per profile arc (draft-prism stack)
    # --- glazing: opal acrylic glued to the flat back, same outline as the door ---
    sheet_t: float = 3.0           # mm, nominal acrylic thickness
    # --- split "rose_and_quarters" ---
    split_y: float = 44.0          # mm, horizontal seam, clear above the lancet apexes (it
    # cuts stile, main arch and rose-ring half per side; bottom piece 210 mm <= 215)
    pin_d: float = 3.0             # mm, frame alignment pins (steel/brass rod, 3 mm dowel)
    pin_hole_clear: float = 0.3    # mm, diameter clearance of pin holes
    pin_depth: float = 10.0        # mm, frame pin hole depth on each side of a seam
    pin_z: float = 5.0             # mm, frame pin axis height above the back plane
    rose_pin_d: float = 1.75       # mm, radial pins across the rose seam (filament)
    rose_pin_depth: float = 3.5    # mm, on each side of the rose seam
    rose_pin_z: float = 2.6        # mm, axis height (inside the bar reveal)
    rose_pin_angles: tuple[float, ...] = (45.0, 135.0, 225.0, 315.0)  # deg, at petal tips
    # (all rose / seam-crossing pins run along y so the pieces can be assembled:
    #  TL+TR and BL+BR along x, then rose onto the bottom half and top half along y)
    seam_pin_min_w: float = 3.75   # mm, bars the seam crosses at least this wide get a pin
    seam_pin_full_w: float = 8.0   # mm, narrower crossings get the short pin depth
    seam_pin_short_depth: float = 2.0  # mm, pin depth per side in narrow / oblique bars
    seam_probe_h: float = 0.01     # mm, height of the strip that probes the seam line for
    # the bars it crosses; seam pins sit mid-way across what the strip finds, so on
    # oblique bars their x follows it slightly (keep it small)
    pin_min_wall: float = 1.2      # mm, material around every pin hole (AGENTS.md 6)
    pin_end_clear: float = 0.5     # mm, extra hole depth per side (pin never bottoms)
    # --- mount "magnet_holders" ---
    magnet_d: float = 8.0          # mm, neodymium disc magnet diameter (8 pcs)
    magnet_t: float = 3.0          # mm, magnet thickness
    magnet_clear: float = 0.2      # mm, pocket diameter / depth clearance (glue fit)
    tape_w: float = 19.0           # mm, double-sided foam tape width (holder pad width)
    tape_min_len: float = 20.0     # mm, minimum tape pad length
    tape_t: float = 1.0            # mm, foam tape thickness (acrylic foam / VHB type)
    holder_front_recess: float = 1.0   # mm, holder tongue stops this far behind the front
    holder_block_depth: float = 10.0   # mm, stop block behind the door (magnet carrier)
    holder_block_h: float = 20.0   # mm, stop block height above the board
    tongue_min_t: float = 1.0      # mm, thinnest printable tongue (else ValueError)
    tongue_clear: float = 0.75     # mm, tongue = gap_tb - tongue_clear - tape_t; the door
    # has 2 x tongue_clear vertical clearance (lift-off + cell tolerance)
    holder_wall: float = 2.0       # mm, holder wall beside the magnet pocket
    lip_clear: float = 0.3         # mm, side lip thickness = gap_side - lip_clear
    lip_h: float = 10.0            # mm, side lip height above the tongue
    lip_chamfer: float = 3.0       # mm, lead-in chamfer on the lip front
    # --- mount "ledge_holders" (default): the door hangs on hidden ledges ---
    ledge_pocket_x0: float = 2.5   # mm, pocket in the door back: distance from side edge
    ledge_pocket_y0: float = 2.5   # mm, ... and from the bottom edge
    ledge_pocket_w: float = 8.0    # mm, pocket width (x)
    ledge_pocket_h: float = 8.0    # mm, pocket height (y); top face bears on the ledge
    ledge_engage: float = 4.5      # mm, ledge reach into the frame beyond its back plane
    ledge_tip_clear: float = 1.0   # mm, pocket deeper than the ledge reach (bridge sag)
    ledge_side_clear: float = 0.3  # mm, per side, pocket vs ledge (self-centring)
    ledge_lift: float = 1.0        # mm, MAX lift while hooking on: the window is 0..ledge_lift
    ledge_mouth_chamfer: float = 0.75  # mm, lead-in chamfer at the pocket mouth (height)
    ledge_mouth_angle: float = 45.0  # deg from vertical, flare of that lead-in
    ledge_notch: float = 13.0      # mm, square notch in the acrylic at each bottom corner
    notch_relief_d: float = 3.0    # mm, relief hole drilled at the notch's inner corner
    holder_wall_gap: float = 1.0   # mm, holders stop short of the side wall (cell tolerance)
    bottom_magnet_x_in: float = 21.0  # mm, bottom door magnets: distance from the side edge
    holder_base_t: float = 3.0     # mm, holder base plate thickness
    holder_block_clear: float = 3.0  # mm, block height above the ledge top / magnet
    # --- modelling (no effect on the finished shape) ---
    cut_overshoot: float = 1.0     # mm, cutters stick out of the faces they cut by this
    fuse_overlap: float = 0.01     # mm, added features sink into their parent by this
    # --- grip "rose_boss" ---
    boss_sides: int = 8            # sides of the boss polygon (octagon)
    boss_r: float = 13.0           # mm, octagonal boss circumradius (covers the hub light)
    boss_shaft_h: float = 3.0      # mm, straight octagon above the frame front
    boss_neck: float = 2.5         # mm, height of each flank of the necking groove (finger
    # hold); its radial depth is boss_neck * tan(boss_neck_angle)
    boss_neck_angle: float = 45.0  # deg from vertical, both flanks of the necking groove
    # (the upper flank is an overhang: keep <= 45)
    boss_cap_taper: float = 50.0   # deg from vertical, faces of the pyramidal finial
    boss_cap_frac: float = 0.97    # finial height / height of the full pyramid (< 1: the
    # tip is a small flat, not a degenerate point)
    boss_collar: float = 2.0       # mm, collar step (wider ring) height at the boss foot
    boss_collar_extra: float = 2.0  # mm, collar radius beyond the boss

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

    @property
    def door_depth(self) -> float:
        return self.frame_h + self.sheet_t


# --------------------------------------------------------------------------------------
# Moulded bar section
# --------------------------------------------------------------------------------------
def _arc_pts(d0, z0, r, convex, n):
    """Quarter arc from (d0, z0) rising by r in d and z. convex = roll, else cove.

    Sampled into n points on purpose (AGENTS.md 3a rule 7): the profile is realised as
    a stack of draft prisms, one per segment (:func:`_light_cutters`). Replacing it by
    true arcs / a sweep is a separate spike (issue #25)."""
    pts = []
    for i in range(1, n + 1):
        t = (math.pi / 2) * i / n
        if convex:   # centre (d0 + r, z0): starts vertical, ends horizontal
            pts.append((d0 + r - r * math.cos(t), z0 + r * math.sin(t)))
        else:        # centre (d0, z0 + r): starts horizontal... rising concave
            pts.append((d0 + r * math.sin(t), z0 + r - r * math.cos(t)))
    return pts


def profile_roll_fillet(p: Params) -> list[tuple[float, float]]:
    """Profile ``"roll_fillet"``: half section of a tracery bar as (d, z) points.

    ``d`` = distance from the light (glass) edge into the bar, ``z`` = height above the
    flat back. Monotone in both coordinates (a height field: printable without supports).
    Reading from the glass edge inwards: vertical reveal, a convex roll (bowtell, the
    first "half arch"), a concave hollow rising to the secondary fillet; wider (primary)
    bars continue with a quirk step and a second roll up to the raised central fillet.
    A bar of width w shows the part ``d <= w/2`` mirrored about its centre line.
    """
    n = p.arc_segments
    pts = [(0.0, 0.0), (0.0, p.reveal_h)]
    pts += _arc_pts(0.0, p.reveal_h, p.roll_r, True, n)
    d, z = pts[-1]
    pts += _arc_pts(d, z, p.cove_r, False, n)
    d, z = pts[-1]
    # secondary fillet: flat land up to secondary half width (+0.2 land)
    d_land = p.bar_secondary / 2 + p.fillet_land
    pts += [(d_land, z), (d_land, z + p.step_h)]
    d, z = pts[-1]
    pts += _arc_pts(d, z, p.roll2_r, True, n)
    return pts


#: Bar profiles: name -> f(Params) -> monotone [(d, z), ...] half section.
PROFILES: dict[str, Callable[[Params], list[tuple[float, float]]]] = {
    "roll_fillet": profile_roll_fillet,
}


def mullion_profile(p: Params | None = None) -> list[tuple[float, float]]:
    """The selected bar profile (``Params.profile``)."""
    p = p or Params()
    return PROFILES[p.profile](p)


def profile_height(p: Params, d: float) -> float:
    """Bar height at distance d from the light edge (piecewise linear in the profile)."""
    pts = mullion_profile(p)
    best = 0.0
    for (d0, z0), (d1, z1) in itertools.pairwise(pts):
        if d0 <= d <= d1:
            best = max(best, z1 if d1 == d0 else z0 + (z1 - z0) * (d - d0) / (d1 - d0))
    if d >= pts[-1][0]:
        best = pts[-1][1]
    return best


def bar_section(p: Params, width: float) -> list[tuple[float, float]]:
    """Closed cross-section polygon (x across the bar, z up) of a bar of given width."""
    half = width / 2
    pts = [(d, z) for d, z in mullion_profile(p) if d <= half]
    if pts[-1][0] < half:
        pts.append((half, profile_height(p, half)))
    left = [(-half + d, z) for d, z in pts]
    right = [(half - d, z) for d, z in reversed(pts)]
    return left + right


def tracery_top(p: Params) -> float:
    return mullion_profile(p)[-1][1]


# --------------------------------------------------------------------------------------
# 2D helpers: every shape is built at the origin and placed by the caller (AGENTS.md 3a)
# --------------------------------------------------------------------------------------
def _disk(x, y, r) -> Sketch:
    """Disk by absolute centre: for one-off features only (the rose split, tests)."""
    return Pos(x, y) * Circle(r)


def _rect(x0, y0, x1, y1) -> Sketch:
    """Rectangle by absolute corners: for one-off regions bounded by layout coordinates
    (split regions, the seam probe), never for a repeated feature."""
    return Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rectangle(abs(x1 - x0), abs(y1 - y0))


def _pointed(half, rho, overshoot) -> Sketch:
    """Pointed-arch region above the X axis (the springing line), centred on the origin:
    intersection of two disks of radius rho whose boundaries are vertical at x = +-half
    on the springing line."""
    disk_a, disk_b = GridLocations(2 * (rho - half), 0, 2, 1) * Circle(rho)
    above = Rectangle(2 * (half + overshoot), 2 * rho, align=(Align.CENTER, Align.MIN))
    return disk_a & disk_b & above


def _apex_y(half, rho):
    """Apex height of :func:`_pointed` above its springing line."""
    return math.sqrt(rho**2 - (rho - half) ** 2)


def _ring(r, w) -> Sketch:
    """Circular bar of width w on a centre-line of radius r, centred on the origin."""
    return Circle(r + w / 2) - Circle(r - w / 2)


def _foils(r_clear, n, phase_deg, rf_frac, overlap) -> Sketch:
    """Cusp material for an n-foil inside a circle of clear radius r_clear, centred on
    the origin. It reaches `overlap` into the surrounding ring so that the two fuse
    over an area, not along a coincident boundary."""
    rf = r_clear * rf_frac
    a = r_clear - rf
    assert rf >= a, "foils must cover the centre (rf_frac >= 0.5)"
    lobes = PolarLocations(a, n, phase_deg, rotate=False) * Circle(rf)
    return Circle(r_clear + overlap) - lobes


# --------------------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Layout:
    ys: float           # springing line of all arches
    span: float         # main arch centre-line span
    rose: tuple[float, float, float]      # x, y, centre-line radius
    oculi: tuple[tuple[float, float, float], ...]
    roundels: tuple[tuple[float, float, float], ...]


def _oculus(cx, span, k, ys):
    """Circle tangent to a pointed arch (span, radius k*span) and its two half-span
    sub-arches (radius k*span/2), centre-line geometry. Returns (x, y, r)."""
    R = k * span
    r = span * (R - span / 4) / (3 * R)
    h = math.sqrt((R / 2 + r) ** 2 - (R / 2) ** 2)
    return cx, ys + h, r


def _roundel(p: Params, R, ys):
    """Right-hand spandrel roundel (x, y, r): centre-line tangent to the frame top and
    side edges and to the main arch centre-line (radius R), so the bars merge with full
    overlap (never a zero-width touching point, which would make the solid
    non-manifold). Solved by bisection on the radius."""
    hx, hy = p.inner_w / 2, p.inner_h / 2
    cxa = -(R - p.inner_w / 2)       # centre of the right-hand arc of the main arch

    def gap(rr):   # > 0: a roundel of radius rr does not reach the arch yet
        return math.hypot(hx - rr - cxa, hy - rr - ys) - (R + rr)

    lo, hi = p.roundel_r_min, p.roundel_r_max
    if not (gap(lo) > 0 >= gap(hi)):
        raise ValueError(f"roundel radius is not between roundel_r_min = {lo} and "
                         f"roundel_r_max = {hi} mm: widen the search bounds")
    for _ in range(p.roundel_solver_steps):
        rr = (lo + hi) / 2
        if gap(rr) > 0:
            lo = rr
        else:
            hi = rr
    if hi - lo > p.roundel_solver_tol:
        raise ValueError(f"roundel radius search did not converge ({hi - lo:.3g} mm "
                         f"left): raise roundel_solver_steps")
    return hx - lo, hy - lo, lo


def _twins(circle):
    """A right-hand circle (x, y, r) and its mirror image about the door axis, left
    one first."""
    x, y, r = circle
    return (-x, y, r), (x, y, r)


def layout(p: Params) -> Layout:
    """Construction geometry of the ``"rose_two_lancets"`` layout."""
    span = p.inner_w
    R = p.arch_k * span
    rise = math.sqrt(R**2 - (R - span / 2) ** 2)
    ys = p.springing_y if p.springing_y is not None else p.inner_h / 2 - rise
    rose = _oculus(0.0, span, p.arch_k, ys)
    oculi = _twins(_oculus(span / 4, span / 2, p.arch_k, ys))
    roundels = _twins(_roundel(p, R, ys))
    return Layout(ys, span, rose, oculi, roundels)


def _centres(circles) -> Locations:
    """The centres of layout circles ((x, y, r), ...) as a location pattern."""
    return Locations(*[(x, y) for x, y, _ in circles])


def _common_radius(circles) -> float:
    """The radius mirrored layout circles share (they are one shape, placed twice)."""
    r = circles[0][2]
    assert all(math.isclose(c[2], r) for c in circles), "twin circles differ in radius"
    return r


def _arch_band(span, k, w, overshoot) -> Sketch:
    """Bar region of a pointed arch whose centre-line springs at (+-span/2, 0)."""
    R = k * span
    half = span / 2
    outer = _pointed(half + w / 2, R + w / 2, overshoot)
    inner = _pointed(half - w / 2, R - w / 2, overshoot)
    return outer - inner


def strokes(p: Params) -> Sketch:
    """Union of all tracery bar regions inside the field (frame not included)."""
    L = layout(p)
    w1, w2 = p.bar_primary, p.bar_secondary
    hx, hy = p.inner_w / 2, p.inner_h / 2
    span, k, o = L.span, p.arch_k, p.cut_overshoot
    # every arch springs from the line y = ys and every mullion hangs from it, down to
    # (past) the bottom of the field; jambs are half buried in the frame
    spring = Pos(0, L.ys)
    drop = L.ys + hy + o
    mullion1 = Rectangle(w1, drop, align=(Align.CENTER, Align.MAX))
    mullion2 = Rectangle(w2, drop, align=(Align.CENTER, Align.MAX))
    halves = GridLocations(span / 2, 0, 2, 1)       # the two lancets
    quarters = GridLocations(span / 4, 0, 4, 1)     # the four sub-lancets
    rose_x, rose_y, rose_r = L.rose
    rose = Pos(rose_x, rose_y)
    bars = (
        [spring * _arch_band(span, k, w1, o)]                          # main arch
        + spring * GridLocations(span / 2, 0, 3, 1) * mullion1         # jambs, mullion
        + spring * halves * _arch_band(span / 2, k, w1, o)             # lancets
        + spring * quarters * _arch_band(span / 4, k, w2, o)           # sub-lancets
        + spring * halves * mullion2                                   # sub-mullions
        + _centres(L.oculi) * _ring(_common_radius(L.oculi), w2)       # oculi
        + [rose * _ring(rose_r, w1)]                                   # rose window
        + rose * _rose_strokes(p, rose_r - w1 / 2)
        + _centres(L.roundels) * _ring(_common_radius(L.roundels), w2)  # roundels
    )
    return (Sketch() + bars) & Rectangle(2 * (hx + o), 2 * (hy + o))


def _rose_phase(p: Params) -> float:
    """Angle (deg) of the first spoke: no spoke on the vertical axis (the x = 0 seam of
    a quarters split)."""
    return 90 + 180 / p.rose_spokes


def _rose_geometry(p: Params, x, y, rc):
    """Spoke angles, spoke end radius, petal head arcs for a rose of clear radius rc."""
    n = p.rose_spokes
    r_tip = rc  # petal tips end on the ring's inner edge (they merge into the ring)
    r_hub = p.rose_hub_frac * (rc + p.bar_primary / 2)
    r_end = p.rose_head_frac * rc
    # spoke angles for the tests; the geometry places the spokes with PolarLocations
    # from the same phase and count (_rose_strokes)
    angles = [math.radians(_rose_phase(p) + 360 * i / n) for i in range(n)]
    return n, r_hub, r_end, r_tip, angles


def _polar(r, a) -> tuple[float, float]:
    """Point at radius r, angle a (rad) from the origin."""
    return r * math.cos(a), r * math.sin(a)


def _petal_arcs(a0, a1, r_end, r_tip):
    """Two arcs of a pointed petal between spokes at angles a0 < a1 (rad), rose centre
    on the origin.

    Each arc starts tangent to its spoke at radius r_end and meets the other at the tip
    (radius r_tip, mid angle). Returns [(cx, cy, rho), (cx, cy, rho)].
    """
    tip = _polar(r_tip, (a0 + a1) / 2)
    arcs = []
    for a, sgn in ((a0, 1), (a1, -1)):
        A = _polar(r_end, a)
        nrm = (-math.sin(a) * sgn, math.cos(a) * sgn)   # tangential, into the petal
        dx, dy = tip[0] - A[0], tip[1] - A[1]
        rho = (dx * dx + dy * dy) / (2 * (dx * nrm[0] + dy * nrm[1]))
        arcs.append((A[0] + rho * nrm[0], A[1] + rho * nrm[1], rho))
    return arcs


def _rose_petal(p: Params, rc, r_end, r_tip) -> Sketch:
    """One pointed petal head of the rose (centre on the origin), lying along +X
    between the spokes at -half and +half of the spoke pitch."""
    w2 = p.bar_secondary
    half = math.pi / p.rose_spokes
    (c0x, c0y, rho0), (c1x, c1y, rho1) = _petal_arcs(-half, half, r_end, r_tip)
    outer = Pos(c0x, c0y) * Circle(rho0 + w2 / 2) & Pos(c1x, c1y) * Circle(rho1 + w2 / 2)
    inner = Pos(c0x, c0y) * Circle(rho0 - w2 / 2) & Pos(c1x, c1y) * Circle(rho1 - w2 / 2)
    # keep only the petal's own sector, on the outer (tip) side of the chord between
    # the spoke ends; the sector reaches well beyond the rose
    far = p.rose_clip_factor * rc
    keep = Polygon(_polar(r_end, -half), _polar(far, -half), _polar(far, 0),
                   _polar(far, half), _polar(r_end, half), align=None)
    return (outer - inner) & keep


def _rose_strokes(p: Params, rc) -> list[Sketch]:
    """Bars inside a rose of clear radius rc centred on the origin: hub ring, radial
    spokes, one pointed petal head between each pair of spokes."""
    n, r_hub, r_end, r_tip, _ = _rose_geometry(p, 0, 0, rc)
    w2 = p.bar_secondary
    spoke = Rectangle(r_end + p.spoke_overlap - r_hub, w2, align=(Align.MIN, Align.CENTER))
    return (
        [_ring(r_hub, w2)]
        + PolarLocations(r_hub, n, _rose_phase(p)) * spoke
        + PolarLocations(0, n, _rose_phase(p) + 180 / n) * _rose_petal(p, rc, r_end, r_tip)
    )


def _sub_lancet_cusps(p: Params, sub) -> Sketch:
    """Cusp material of one trefoil sub-lancet head (centre-line span `sub`), centred
    on the origin with the springing line on the X axis."""
    w2, o = p.bar_secondary, p.cut_overshoot
    half_c = sub / 2 - w2 / 2          # clear half width of the light
    rho_c = p.arch_k * sub - w2 / 2    # intrados radius
    head = _pointed(half_c, rho_c, o)
    # top foil: a smaller pointed lens sharing the apex, left unclipped below its
    # own springing so it overlaps the side foils -> two cusps per side
    f = p.sub_trefoil_top
    h_t, r_t = f * half_c, f * rho_c
    y_t = (1 - f) * _apex_y(half_c, rho_c)
    top_a, top_b = Pos(0, y_t) * GridLocations(2 * (r_t - h_t), 0, 2, 1) * Circle(r_t)
    rf = p.sub_trefoil_side * half_c
    side_foils = GridLocations(2 * (half_c - rf), 0, 2, 1) * Circle(rf)
    return head - [top_a & top_b, *side_foils]


def cusps(p: Params) -> Sketch:
    """Cusp material (foils) added inside lights: trefoil sub-lancet heads, quatrefoil
    oculi, trefoil spandrel roundels."""
    L = layout(p)
    w2 = p.bar_secondary
    # oculi and roundels: the right-hand one and its mirror image, so the door stays
    # symmetric for any foil count and phase (the layout lists the left twin first)
    (_, (ox, oy, o_r)), (_, (rx, ry, r_r)) = L.oculi, L.roundels
    right = [
        Pos(ox, oy) * _foils(o_r - w2 / 2, p.oculus_foils, p.oculus_foil_phase,
                             p.oculus_foil_frac, p.fuse_overlap),
        Pos(rx, ry) * _foils(r_r - w2 / 2, p.roundel_foils, p.roundel_foil_phase,
                             p.roundel_foil_frac, p.fuse_overlap),
    ]
    sub_lancets = Pos(0, L.ys) * GridLocations(L.span / 4, 0, 4, 1)
    return Sketch() + (
        right
        + [mirror(foils, Plane.YZ) for foils in right]
        + sub_lancets * _sub_lancet_cusps(p, L.span / 4)
    )


# --------------------------------------------------------------------------------------
# Tracery layouts (pluggable)
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class TraceryLayout:
    """Result of a layout function.

    material: bars + cusps inside the glazed field (the frame is added generically).
    features: named construction features other components may use, e.g.
              ``{"rose": (x, y, centre-line radius)}`` for the rose split / rose boss.
    """
    material: Sketch
    features: dict = field(default_factory=dict)


def layout_rose_two_lancets(p: Params) -> TraceryLayout:
    """Pointed main arch, 2 lancets x 2 cusped sub-lancets, quatrefoil oculi, 8-spoke
    rose window, trefoil spandrel roundels (approved in issue #1)."""
    return TraceryLayout(strokes(p) + cusps(p), {"rose": layout(p).rose})


#: Tracery layouts: name -> f(Params) -> TraceryLayout.
TRACERY_LAYOUTS: dict[str, Callable[[Params], TraceryLayout]] = {
    "rose_two_lancets": layout_rose_two_lancets,
}


@lru_cache(maxsize=4)
def tracery(p: Params) -> TraceryLayout:
    return TRACERY_LAYOUTS[p.layout](p)


@lru_cache(maxsize=4)
def front_elevation(p: Params | None = None) -> Sketch:
    """THE tracery layout: front view of the door material (frame + bars + cusps) as a
    2D sketch (XY, Y up, origin = door centre). The 3D front is built from exactly this
    sketch (its holes are the lights), so the approved 2D layout and the part can't drift.
    """
    p = p or Params()
    open_ = Rectangle(p.inner_w, p.inner_h) - tracery(p).material
    glazed = [f for f in open_.faces() if f.area >= p.min_light_area]
    # round the acute tips of the lights (r = light_tip_r): no knife-edge corners for
    # the nozzle to trace and no degenerate near-tangent vertices for the offsets
    r = p.light_tip_r
    glazed = [g for f in glazed for g in offset(offset(f, -r, kind=Kind.ARC), r,
                                                  kind=Kind.ARC).faces()]
    return Rectangle(p.door_w, p.door_h) - glazed


@lru_cache(maxsize=4)
def lights(p: Params) -> tuple[Face, ...]:
    """All open (glazed) regions = the holes of :func:`front_elevation`, every face
    with its normal along +Z.

    A hole wire can come out of the boolean with either orientation, and a face made
    from a reversed wire points down: its draft prisms (:func:`_light_cutters`) would
    then be extruded the wrong way and leave that light's moulding uncut."""
    (mat,) = front_elevation(p).faces()
    faces = (Face(w) for w in mat.inner_wires())
    return tuple(f if f.normal_at().Z > 0 else -f for f in faces)


def plexi_sheet(p: Params | None = None) -> Sketch:
    """Cutting outline of the opal acrylic sheet: the door outline (glued flush), minus
    any notches the mount needs (hidden behind the opaque frame border)."""
    p = p or Params()
    sheet = Rectangle(p.door_w, p.door_h)
    cut = mount(p).sheet_cutouts
    return sheet if cut is None else sheet - cut


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """2D deliverables: the approved tracery layout and the acrylic cutting outline."""
    p = p or Params()
    return {"front_elevation": front_elevation(p), "plexi_sheet": plexi_sheet(p)}


# --------------------------------------------------------------------------------------
# Generic 3D helpers
# --------------------------------------------------------------------------------------
def _box2(x0, y0, x1, y1, z0, z1) -> Part:
    """Box by absolute corners: for one-off features bounded by layout coordinates (the
    holder base / block / lip, tape pads), never for a repeated feature."""
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def _cyl_along(axis: str, c, d, length) -> Part:
    """Cylinder of diameter d centred at c along 'x' or 'y'."""
    turn = {"x": Rot(0, 90, 0), "y": Rot(90, 0, 0)}[axis]
    return Pos(*c) * turn * Cylinder(d / 2, length)


def _light_cutters(p: Params) -> list[Part]:
    """Air above the moulding of every light: one draft prism per light and profile
    segment (the light offset by d grows into the bar as the height rises)."""
    pts = mullion_profile(p)
    out = []
    for f in lights(p):
        for (d0, z0), (d1, z1) in itertools.pairwise(pts):
            if z1 <= z0:
                continue
            g = offset(f, d0, kind=Kind.ARC) if d0 > 0 else f
            ang = math.degrees(math.atan2(d1 - d0, z1 - z0))
            try:
                c = extrude(g, z1 - z0, taper=-ang)
                if not c.is_valid:
                    raise ValueError
            except Exception:  # noqa: BLE001 - OCCT raises assorted StdFail types
                # draft prism failed (sharp cusp topology): use a straight terrace at the
                # mean offset instead - a sub-0.3 mm local deviation of the profile
                c = extrude(offset(f, (d0 + d1) / 2, kind=Kind.ARC), z1 - z0)
            out.append(Pos(0, 0, z0) * c)
    return out


def _envelope(p: Params) -> Part:
    """Door outline with a 45 deg chamfer on the outer front edges."""
    env = Box(p.door_w, p.door_h, p.frame_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return chamfer(env.faces().sort_by(Axis.Z)[-1].edges(), p.edge_chamfer)


@lru_cache(maxsize=4)
def front_moulded(p: Params) -> Part:
    """Frame + moulded tracery (layout x profile), back on Z=0, no grip, no holes."""
    body = _envelope(p).cut(*_light_cutters(p))
    # frame above the tracery: chamfer up to frame_h. It must start outside every light
    # offset (max profile d), otherwise the frame would overhang the moulding.
    zt = tracery_top(p)
    c0 = mullion_profile(p)[-1][0] + p.frame_chamfer_start
    clear = Rectangle(p.inner_w + 2 * c0, p.inner_h + 2 * c0)
    return body - Pos(0, 0, zt) * extrude(clear, p.frame_h - zt + p.cut_overshoot,
                                          taper=-p.frame_chamfer_angle)


# --------------------------------------------------------------------------------------
# Grips (pluggable): name -> f(Params) -> Grip
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Grip:
    solid: Part | None          # added to the front (door print coordinates)
    footprint: Sketch | None    # its outline on the back plane (fills lights there)


def grip_none(p: Params) -> Grip:
    return Grip(None, None)


def boss_top(p: Params) -> float:
    """Height of the rose boss finial tip above the back plane."""
    r_in = p.boss_r * math.cos(math.pi / p.boss_sides)
    cap_h = p.boss_cap_frac * r_in / math.tan(math.radians(p.boss_cap_taper))
    return p.frame_h + p.boss_shaft_h + 2 * p.boss_neck + cap_h


def grip_rose_boss(p: Params) -> Grip:
    """Carved octagonal boss in the rose hub - the classic central boss of a wheel
    window - ending in a pointed pyramidal finial. A 45 deg necking groove under the
    finial gives the fingers a positive hold to pull the door off its magnets."""
    feats = tracery(p).features
    assert "rose" in feats, "grip 'rose_boss' needs a layout with a rose window"
    x, y, _ = feats["rose"]
    r, n, sides, ang = p.boss_r, p.boss_neck, p.boss_sides, p.boss_neck_angle
    oct_ = RegularPolygon(r, sides)
    z1 = p.frame_h + p.boss_shaft_h
    collar = extrude(RegularPolygon(r + p.boss_collar_extra, sides),
                     tracery_top(p) + p.boss_collar)
    shaft = extrude(oct_, z1)
    neck_in = Pos(0, 0, z1) * extrude(oct_, n, taper=ang)                # shrinks: OK
    # circumradius at the bottom of the groove: the faces moved in by n * tan(ang)
    r_neck = r - n * math.tan(math.radians(ang)) / math.cos(math.pi / sides)
    neck_out = Pos(0, 0, z1 + n) * extrude(RegularPolygon(r_neck, sides),
                                           n, taper=-ang)                # overhang
    cap_h = boss_top(p) - (z1 + 2 * n)
    cap = Pos(0, 0, z1 + 2 * n) * extrude(oct_, cap_h, taper=p.boss_cap_taper)
    boss = Pos(x, y, 0) * (collar + [shaft, neck_in, neck_out, cap])
    foot = Pos(x, y) * RegularPolygon(r + p.boss_collar_extra, sides)
    return Grip(boss, foot)


GRIPS: dict[str, Callable[[Params], Grip]] = {
    "rose_boss": grip_rose_boss,
    "none": grip_none,
}


@lru_cache(maxsize=4)
def grip(p: Params) -> Grip:
    return GRIPS[p.grip](p)


# --------------------------------------------------------------------------------------
# Mounts (pluggable): name -> f(Params) -> Mount
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Mount:
    door_cuts: list[Part]          # pockets etc. cut into the front (door coordinates)
    parts: dict[str, Part]         # printable parts (print orientation)
    placed: dict[str, Part]        # parts in assembly coordinates (incl. ref_* items)
    door_z: float                  # assembly Z of the door centre (where the mount holds it)
    sheet_cutouts: Sketch | None = None   # notches the acrylic needs (e.g. for ledges)


def door_magnets(p: Params) -> list[tuple[float, float]]:
    """(x, y) of the door magnets: in the frame corners, behind the glued acrylic.
    (Assumes a rectangular frame of width frame_w, as every layout here has.)"""
    return _xy(GridLocations(p.door_w - p.frame_w, p.door_h - p.frame_w, 2, 2))


def _xy(locations) -> list[tuple[float, float]]:
    """(x, y) of each location of a pattern (the form the tests and docs use)."""
    return [(loc.position.X, loc.position.Y) for loc in locations]


def magnet_pocket(p: Params) -> tuple[float, float]:
    """(diameter, depth) of every magnet pocket."""
    return p.magnet_d + p.magnet_clear, p.magnet_t + p.magnet_clear


def _magnet_pocket_cutter(p: Params) -> Part:
    """Cutter of one magnet pocket, at the origin: mouth on the XY plane, pocket into
    +Z; it sticks cut_overshoot out of the mouth."""
    md, mt = magnet_pocket(p)
    return Pos(0, 0, -p.cut_overshoot) * Cylinder(
        md / 2, mt + p.cut_overshoot, align=(Align.CENTER, Align.CENTER, Align.MIN))


#: turns a pocket cutter (mouth on XY, into +Z) to face the cell front: mouth on XZ, into +Y
_FACING_FRONT = Rot(-90, 0, 0)


def tongue_t(p: Params) -> float:
    t = p.gap_tb - p.tongue_clear - p.tape_t
    if t <= p.tongue_min_t:
        raise ValueError(f"mount 'magnet_holders' needs gap_tb > "
                         f"{p.tongue_clear + p.tape_t + p.tongue_min_t} mm "
                         f"(tongues sit in the gap)")
    return t


def top_clearance(p: Params) -> float:
    """Door top edge <-> top holder tongues when the door rests on the bottom ones."""
    return p.cell_h - p.door_h - 2 * (p.tape_t + tongue_t(p))


def holder_dims(p: Params) -> tuple[float, float]:
    """(width along the wall-to-door direction x, depth y) of the holder base = tape pad."""
    width = max(p.tape_w, p.gap_side + p.frame_w / 2 + magnet_pocket(p)[0] / 2
                + p.holder_wall)
    depth = p.door_depth + p.holder_block_depth - p.holder_front_recess
    return width, depth


def holder_magnet_z(p: Params, top: bool = False) -> float:
    """Holder magnet axis height above its tape face (door resting on the bottom
    tongues; the top holders see the door's top edge `top_clearance` further away)."""
    return tongue_t(p) + p.frame_w / 2 + (top_clearance(p) if top else 0.0)


def magnet_holder(p: Params, top: bool = False) -> Part:
    """Holder taped to a cell board in a corner, print orientation (tape face on Z=0).

    Local axes: x from the cell side wall (x=0) inwards, y from the cell front plane
    (y=0) into the cell, z from the board (tape face). The door's bottom edge rests on
    the tongue, its back (acrylic) against the stop block whose magnet faces the door
    magnet; the thin side lip sits in the side gap and centres the door. `top` holders
    (mounted upside down under the top board) have their magnet shifted to match."""
    width, depth = holder_dims(p)
    y0, yd = p.holder_front_recess, p.door_depth
    t = tongue_t(p)
    base = _box2(0, y0, width, y0 + depth, 0, t)                             # tongue/base
    block = _box2(0, yd, width, y0 + depth, 0, p.holder_block_h)             # stop block
    lip = _box2(0, y0, p.gap_side - p.lip_clear, yd, t, t + p.lip_h)
    # lead-in chamfer on the lip's top front edge
    top_front = lip.edges().filter_by(Axis.X).group_by(Axis.Z)[-1].sort_by(Axis.Y)[0]
    lip = chamfer(top_front, p.lip_chamfer)
    mx = p.gap_side + p.frame_w / 2
    pocket = Pos(mx, yd, holder_magnet_z(p, top)) * _FACING_FRONT * _magnet_pocket_cutter(p)
    return base + [block, lip] - pocket


def holder_placements(p: Params) -> dict[str, tuple[int, int]]:
    """holder name -> (side sx, board sy): sx=-1 left wall, sy=-1 bottom board."""
    return {"holder_bl": (-1, -1), "holder_br": (1, -1), "holder_tl": (-1, 1),
            "holder_tr": (1, 1)}


def _corner_holders(p: Params, holder: Callable[[bool], Part], tape: Part
                    ) -> tuple[dict[str, Part], dict[str, Part]]:
    """The four corner holders of a mount: (printable parts in print orientation, the
    same parts with their tape pads in assembly coordinates).

    `holder(top)` is the left-wall holder, `tape` its pad (reference geometry). A loop
    and not a location pattern: the four are named parts that differ in shape (left /
    right mirror images, top / bottom variants), not one shape in four places."""
    parts, placed = {}, {}
    for name, (sx, sy) in holder_placements(p).items():
        both = [holder(sy > 0), tape]
        if sx > 0:
            both = [mirror(b, Plane.YZ) for b in both]
        parts[name] = both[0]
        if sy > 0:
            both = [mirror(b, Plane.XY) for b in both]
        corner = Pos(sx * p.cell_w / 2, 0, sy * (p.cell_h / 2 - p.tape_t))
        placed[name], placed[f"ref_tape_{name[-2:]}"] = corner * both
    return parts, placed


def mount_magnet_holders(p: Params) -> Mount:
    cuts = Locations(*door_magnets(p)) * _magnet_pocket_cutter(p)
    width, depth = holder_dims(p)
    tape = _box2(0, p.holder_front_recess, width, p.holder_front_recess + depth,
                 -p.tape_t, 0)
    parts, placed = _corner_holders(p, lambda top: magnet_holder(p, top), tape)
    door_z = -p.cell_h / 2 + p.tape_t + tongue_t(p) + p.door_h / 2
    return Mount(cuts, parts, placed, door_z)


# ---- mount "ledge_holders" (default, #7): nothing in the 2 mm gaps --------------------
# Bottom holders carry the door on a ledge that reaches through a notch in the acrylic
# into a pocket in the back of the frame border (bottom corners, invisible from the
# front). Top holders carry a magnet facing a magnet in each top frame corner.
def ledge_pocket_centres(p: Params) -> list[Location]:
    """Centres of the two ledge pockets on the door back (door coordinates)."""
    between = p.door_w - 2 * p.ledge_pocket_x0 - p.ledge_pocket_w   # centre to centre
    cy = -p.door_h / 2 + p.ledge_pocket_y0 + p.ledge_pocket_h / 2
    return Pos(0, cy) * GridLocations(between, 0, 2, 1)


def ledge_pockets(p: Params) -> list[tuple[float, float, float, float]]:
    """(x0, x1, y0, y1) of the two ledge pockets in the door back (door coordinates)."""
    w, h = p.ledge_pocket_w, p.ledge_pocket_h
    return [(x - w / 2, x + w / 2, y - h / 2, y + h / 2)
            for x, y in _xy(ledge_pocket_centres(p))]


def ledge_pocket_depth(p: Params) -> float:
    return p.ledge_engage + p.ledge_tip_clear


def ledge_profile(p: Params) -> dict[str, float]:
    """Ledge geometry in holder coordinates (y from the cell front, z from the tape
    face). Top face bears on the pocket top; the underside rises at 45 deg towards the
    tip so it prints without support and clears the frame while hooking on."""
    z_door = p.gap_tb - p.tape_t                       # door bottom edge, resting
    z_top = z_door + p.ledge_pocket_y0 + p.ledge_pocket_h
    y_back = p.door_depth                              # door back / holder front face
    y_tip = p.frame_h - p.ledge_engage
    # underside at the frame back must clear the pocket bottom while lifted
    z_root = z_door + p.ledge_pocket_y0 + p.ledge_lift - p.sheet_t
    z_tip_under = z_root + (y_back - y_tip)
    return {"z_door": z_door, "z_top": z_top, "y_back": y_back, "y_tip": y_tip,
            "z_root": z_root, "z_tip_under": z_tip_under, "tip_t": z_top - z_tip_under}


def top_magnets(p: Params) -> list[tuple[float, float]]:
    """(x, y) of the door's top magnets: top frame corners, under the acrylic."""
    my = p.door_h / 2 - p.frame_w / 2
    return _xy(Pos(0, my) * GridLocations(p.door_w - p.frame_w, 0, 2, 1))


def bottom_magnets(p: Params) -> list[tuple[float, float]]:
    """(x, y) of the door's bottom magnets: in the bottom rail beside the ledge pockets
    (under the acrylic). They keep the bottom from sliding forward off the ledges."""
    my = p.door_h / 2 - p.frame_w / 2
    return _xy(Pos(0, -my) * GridLocations(p.door_w - 2 * p.bottom_magnet_x_in, 0, 2, 1))


def ledge_holder_dims(p: Params) -> tuple[float, float]:
    """(width x, depth y) of the holder base = tape pad (behind the door). The base
    starts holder_wall_gap from the side wall, so the door (not the wall) locates it."""
    reach = p.gap_side + p.bottom_magnet_x_in + magnet_pocket(p)[0] / 2 + p.holder_wall
    width = max(p.tape_w, reach - p.holder_wall_gap)
    return width, p.holder_block_depth + p.tape_min_len


def ledge_holder(p: Params, top: bool = False) -> Part:
    """Holder in print orientation (tape face on Z=0), for the left wall (x=0 wall,
    x inwards, y from the cell front into the cell). Everything stays behind the door
    back (y >= door_depth) except the ledge, which is inside the door's own outline.
    Bottom holders: ledge + magnet; top holders: magnet."""
    width, depth = ledge_holder_dims(p)
    xw = p.holder_wall_gap
    yb = p.door_depth
    lp = ledge_profile(p)
    mz = lp["z_door"] + p.frame_w / 2                  # door magnet height (rail centre)
    md, _ = magnet_pocket(p)
    block_h = max(mz + md / 2, lp["z_top"] if not top else 0.0) + p.holder_block_clear
    base = _box2(xw, yb, xw + width, yb + depth, 0, p.holder_base_t)
    raised = [_box2(xw, yb, xw + width, yb + p.holder_block_depth, 0, block_h)]   # block
    mx = p.gap_side + (p.frame_w / 2 if top else p.bottom_magnet_x_in)
    pocket = Pos(mx, yb, mz) * _FACING_FRONT * _magnet_pocket_cutter(p)
    if not top:
        x0 = p.gap_side + p.ledge_pocket_x0 + p.ledge_side_clear
        x1 = p.gap_side + p.ledge_pocket_x0 + p.ledge_pocket_w - p.ledge_side_clear
        # the ledge roots fuse_overlap inside the block; its underside line is continued
        # there, but never below the tape face
        o = p.fuse_overlap
        prof = Polygon((yb + o, max(lp["z_root"] - o, 0.0)), (yb, lp["z_root"]),
                       (lp["y_tip"], lp["z_tip_under"]), (lp["y_tip"], lp["z_top"]),
                       (yb + o, lp["z_top"]), align=None)
        raised.append(extrude(Plane.YZ.offset(x0) * prof, x1 - x0, dir=(1, 0, 0)))  # ledge
    return base + raised - pocket


def acrylic_notches(p: Params) -> Sketch:
    """Square notches at the two bottom corners (behind the frame border) with a relief
    hole at each inner corner (drill first, then two saw cuts)."""
    W, H, n, o = p.door_w, p.door_h, p.ledge_notch, p.cut_overshoot
    # one notch with its inner corner on the origin, open towards +X and -Y
    notch = (Rectangle(n + o, n + o, align=(Align.MIN, Align.MAX))
             + Circle(p.notch_relief_d / 2))
    right = Pos(W / 2 - n, -H / 2 + n) * notch
    return right + mirror(right, Plane.YZ)


def mount_ledge_holders(p: Params) -> Mount:
    w, h, c, o = p.ledge_pocket_w, p.ledge_pocket_h, p.ledge_mouth_chamfer, p.cut_overshoot
    # one ledge pocket at the origin, mouth on the door back (XY), pocket into +Z
    pocket = Pos(0, 0, -o) * Box(w, h, ledge_pocket_depth(p) + o,
                                 align=(Align.CENTER, Align.CENTER, Align.MIN))
    # lead-in at the mouth (widens towards the bed: no overhang beyond its angle). The
    # cutter flares (rule 5); the door's edges exist only after the cut.
    flare = c * math.tan(math.radians(p.ledge_mouth_angle))
    mouth = extrude(Rectangle(w + 2 * flare, h + 2 * flare), c, taper=p.ledge_mouth_angle)
    cuts = (Locations(*(top_magnets(p) + bottom_magnets(p))) * _magnet_pocket_cutter(p)
            + ledge_pocket_centres(p) * pocket + ledge_pocket_centres(p) * mouth)
    width, depth = ledge_holder_dims(p)
    xw = p.holder_wall_gap
    tape = _box2(xw, p.door_depth, xw + width, p.door_depth + depth, -p.tape_t, 0)
    parts, placed = _corner_holders(p, lambda top: ledge_holder(p, top), tape)
    door_z = -p.cell_h / 2 + p.gap_tb + p.door_h / 2
    return Mount(cuts, parts, placed, door_z, acrylic_notches(p))


MOUNTS: dict[str, Callable[[Params], Mount]] = {
    "ledge_holders": mount_ledge_holders,
    "magnet_holders": mount_magnet_holders,   # needs gap_tb >= ~3.5 (tongues in the gap)
}


@lru_cache(maxsize=4)
def mount(p: Params) -> Mount:
    return MOUNTS[p.mount](p)


# --------------------------------------------------------------------------------------
# Split strategies (pluggable): name -> f(Params) -> Split
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Split:
    regions: dict[str, Sketch]                       # piece name -> 2D region (front view)
    pins: list[tuple[str, tuple[float, float, float], float, float]]
    # (axis, centre xyz, pin diameter, hole depth per side); axis 'x' | 'y'


def _frame_pins(p: Params, split_y: float) -> list:
    """Pins in the frame: along y in the stiles (across the horizontal seam), along x
    in the rails (across the vertical seam), on the frame centre-lines."""
    stiles = Pos(0, split_y, p.pin_z) * GridLocations(p.door_w - p.frame_w, 0, 2, 1)
    rails = Pos(0, 0, p.pin_z) * GridLocations(0, p.door_h - p.frame_w, 1, 2)
    return ([("y", tuple(loc.position), p.pin_d, p.pin_depth) for loc in stiles]
            + [("x", tuple(loc.position), p.pin_d, p.pin_depth) for loc in rails])


def seam_crossings(material: Sketch, y: float, x0: float, x1: float,
                   probe_h: float | None = None) -> list[tuple[float, float]]:
    """x intervals where the horizontal seam line y crosses material (x0..x1), found
    with a strip of height probe_h on the line (default: Params.seam_probe_h)."""
    if probe_h is None:
        probe_h = Params.seam_probe_h
    band = (material & _rect(x0, y - probe_h / 2, x1, y + probe_h / 2))
    if band is None:
        return []
    out = sorted((f.bounding_box().min.X, f.bounding_box().max.X) for f in band.faces())
    return out


def _seam_pins(p: Params, material: Sketch, y: float) -> list:
    """A y-axis pin through the middle of every tracery bar the horizontal seam cuts
    (the stiles get the frame pins)."""
    hx = p.inner_w / 2
    pins = []
    for a, b in seam_crossings(material, y, -hx, hx, p.seam_probe_h):
        if b - a >= p.seam_pin_min_w and not (a < 0 < b):
            depth = p.rose_pin_depth if b - a >= p.seam_pin_full_w else p.seam_pin_short_depth
            pins.append(("y", ((a + b) / 2, y, p.rose_pin_z), p.rose_pin_d, depth))
    return pins


def _quarter_regions(p: Params) -> dict[str, Sketch]:
    """The four pieces around the seams x = 0 and y = split_y, reaching cut_overshoot
    past the door outline. One-off regions bounded by the seams: they differ in shape
    (split_y is not the middle), so they are not a pattern."""
    x, y, s = p.door_w / 2 + p.cut_overshoot, p.door_h / 2 + p.cut_overshoot, p.split_y
    return {"front_tl": _rect(-x, s, 0, y), "front_tr": _rect(0, s, x, y),
            "front_bl": _rect(-x, -y, 0, s), "front_br": _rect(0, -y, x, s)}


def split_quarters(p: Params) -> Split:
    s = p.split_y
    return Split(_quarter_regions(p),
                 _frame_pins(p, s) + _seam_pins(p, front_elevation(p), s))


def split_rose_and_quarters(p: Params) -> Split:
    """The rose window is one round piece (cut along its ring's centre-line, so the hub
    is never split); the rest is cut into quarters at x=0 and y=split_y."""
    feats = tracery(p).features
    assert "rose" in feats, "split 'rose_and_quarters' needs a layout with a rose window"
    x, y, r = feats["rose"]
    s = p.split_y
    disk = _disk(x, y, r)
    regions = {k: v - disk for k, v in _quarter_regions(p).items()}
    regions["front_rose"] = disk
    pins = _frame_pins(p, s) + _seam_pins(p, front_elevation(p) - disk, s)
    # on the rose seam, along y (see assembly order). rose_pin_angles is a free list of
    # angles, not an even division of the circle, hence no PolarLocations.
    on_seam = [Pos(x, y, p.rose_pin_z) * Rot(0, 0, a) * Pos(r, 0) for a in p.rose_pin_angles]
    pins += [("y", tuple(loc.position), p.rose_pin_d, p.rose_pin_depth)
             for loc in on_seam]
    return Split(regions, pins)


SPLITS: dict[str, Callable[[Params], Split]] = {
    "rose_and_quarters": split_rose_and_quarters,
    "quarters": split_quarters,
}


@lru_cache(maxsize=4)
def split(p: Params) -> Split:
    return SPLITS[p.split](p)


# --------------------------------------------------------------------------------------
# Assembled front and its pieces
# --------------------------------------------------------------------------------------
@lru_cache(maxsize=4)
def front_body(p: Params) -> Part:
    """Moulded front + grip, without drilled holes / pockets (a pure height field)."""
    body = front_moulded(p)
    g = grip(p)
    return body if g.solid is None else body + g.solid


def front_holes(p: Params) -> dict[str, list[Part]]:
    # a comprehension, not a pattern: the pins differ in shape (axis, diameter, depth);
    # all holes are cut in one boolean in front()
    holes = {"pins": [_cyl_along(a, c, d + p.pin_hole_clear,
                                 2 * (depth + p.pin_end_clear))
                      for a, c, d, depth in split(p).pins]}
    holes["mount"] = mount(p).door_cuts
    return holes


@lru_cache(maxsize=4)
def front(p: Params) -> Part:
    """The complete (unsplit) front with pin holes and magnet pockets; back on Z=0.
    The horizontal pin holes are the only overhangs (bridges <= 3.3 mm)."""
    return front_body(p).cut(*[h for hs in front_holes(p).values() for h in hs])


@lru_cache(maxsize=4)
def front_segments(p: Params) -> dict[str, Part]:
    """Front split into glued pieces (door print coordinates, not yet on the bed)."""
    f = front(p)
    o = p.cut_overshoot
    zt = f.bounding_box().max.Z + 2 * o
    # one intersection per named piece: the regions differ in shape
    return {k: f & Pos(0, 0, -o) * extrude(r, zt) for k, r in split(p).regions.items()}


# --------------------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------------------
def usable_bed(p: Params) -> tuple[float, float, float]:
    return p.bed[0] - p.bed_margin, p.bed[1] - p.bed_margin, p.bed[2]


def _on_bed(part: Part, bed) -> Part:
    """Move to the bed origin; rotate 90 deg about Z if that is needed to fit X/Y."""
    bb = part.bounding_box()
    if bb.size.X > bed[0] or bb.size.Y > bed[1]:
        part = Rot(0, 0, 90) * part
        bb = part.bounding_box()
    return part.translate((-bb.min.X, -bb.min.Y, -bb.min.Z))


def build(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    parts: dict[str, Part] = {}
    parts.update(front_segments(p))
    extra = mount(p).parts
    assert not set(extra) & set(parts), "mount part names collide with split pieces"
    parts.update(extra)
    return {k: _on_bed(v, usable_bed(p)) for k, v in parts.items()}


def to_assembly(p: Params, part: Part) -> Part:
    """Door print coordinates -> assembly: front flush with the cell front (Y=0), at
    the height where the selected mount holds the door.

    Deviation from AGENTS.md 3a rule 8 (model in the as-used frame): the front is a
    height field over the 2D elevation and is built where that sketch lives (XY, back
    on Z=0), which is also its print orientation."""
    return Pos(0, p.frame_h, mount(p).door_z) * Rot(90, 0, 0) * part


def assembly(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    out: dict[str, Part] = {k: to_assembly(p, v) for k, v in front_segments(p).items()}
    sheet = Pos(0, 0, -p.sheet_t) * extrude(plexi_sheet(p), p.sheet_t)
    out["ref_plexi"] = to_assembly(p, sheet)
    out.update(mount(p).placed)
    out["ref_kallax_cell"] = _ref_cell(p)
    return out


def _ref_cell(p: Params) -> Part:
    """The KALLAX cell boards around the opening (reference geometry), in assembly
    coordinates: front edges on Y=0, opening centred on the origin."""
    cw, ch, t, d = p.cell_w, p.cell_h, p.board_t, p.ref_cell_depth
    top = Pos(0, 0, ch / 2) * Box(cw + 2 * t, d, t,
                                  align=(Align.CENTER, Align.MIN, Align.MIN))
    right = Pos(cw / 2, 0, 0) * Box(t, d, ch, align=(Align.MIN, Align.MIN, Align.CENTER))
    return top + [mirror(top, Plane.XY), right, mirror(right, Plane.YZ)]
