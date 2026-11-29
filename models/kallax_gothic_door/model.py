"""KALLAX gothic tracery door.

An inset door for one empty IKEA KALLAX cell (33.6 x 33.6 cm), styled as a Geometric /
Rayonnant gothic church window: one big pointed (equilateral-family) arch, two lancets
each subdivided into two cusped sub-lancets with a quatrefoil oculus, a large rose
window (ruzica) with radial spokes and pointed petals in the arch head, and glazed
spandrels with trefoil roundels. Everything between the tracery bars is open; an opal
(milky) acrylic sheet sits behind, located in the rebate of a printed back frame.

How the geometry is made (see REQUIREMENTS.md for the why):

1. 2D layout (front view, X right, Y up, origin = door centre). Each tracery bar is a
   "stroke" region of a given width around a centre-line (arc / line / circle).
   ``lights = inner field - union(strokes) - cusps``.
2. Moulded bar section ("wein" profile): every bar point's height is a monotone
   function of its distance ``d`` from the nearest light edge, see
   :func:`mullion_profile`. Realised as a stack of draft-angle prisms of
   ``door - offset(lights, d_k)``. Because the height only depends on ``d``, junctions
   mitre exactly like real tracery and the part is a pure height field: no overhangs,
   flat back on the bed.
3. The front is split into printable segments (glued, pinned) and a back frame with the
   acrylic rebate is added; small hinge / knob parts complete the set.

Print coordinates: X = door width, Y = door height (front view), Z = out of the front
face (back on the bed). Assembly coordinates follow AGENTS.md (Y = depth, Z = up).
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from functools import lru_cache

from build123d import (
    Align,
    Box,
    Circle,
    Cylinder,
    Face,
    Kind,
    Part,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    RegularPolygon,
    Rot,
    Sketch,
    extrude,
    mirror,
    offset,
)


@dataclass(frozen=True)
class Params:
    # --- KALLAX cell (IKEA customer service: compartments are 33.6 x 33.6 cm) ---
    cell_w: float = 336.0          # mm, inner width of the cell opening
    cell_h: float = 336.0          # mm, inner height of the cell opening
    cell_d: float = 390.0          # mm, cell depth (reference geometry only)
    board_t: float = 15.0          # mm, shelf board thickness (reference geometry only)
    ref_cell_depth: float = 60.0   # mm, depth of the cell boards drawn in assembly renders
    gap_side: float = 2.0          # mm, clearance door edge <-> cell side walls
    gap_tb: float = 1.5            # mm, clearance door edge <-> pivot plate top/bottom
    # --- door body ---
    frame_w: float = 16.0          # mm, outer frame (stile/rail) width in the front view
    frame_h: float = 14.0          # mm, frame height above the back plane (print Z)
    frame_chamfer_start: float = 0.0   # mm, extra land before the frame chamfer starts
    frame_chamfer_angle: float = 30.0  # deg from vertical, inner frame chamfer
    edge_chamfer: float = 3.0      # mm, 45 deg chamfer on the outer front edges (hinge swing)
    # --- tracery layout ---
    arch_k: float = 0.85           # radius / span of all pointed arches (1.0 = equilateral)
    springing_y: float | None = None   # mm, main springing line; None = apex touches top rail
    bar_primary: float = 12.0      # mm, main arch, lancet arches, central mullion, rose ring
    bar_secondary: float = 8.0     # mm, sub-lancets, sub-mullions, oculi, spokes, roundels
    rose_spokes: int = 8           # number of radial spokes in the rose window
    rose_hub_frac: float = 0.20    # hub centre-line radius / rose centre-line radius
    rose_head_frac: float = 0.55   # spoke outer end radius / rose clear radius
    sub_trefoil_top: float = 0.62  # top foil = head scaled by this about the apex
    sub_trefoil_side: float = 0.55  # side foil radius / clear half width of sub-lancet
    spoke_overlap: float = 0.5     # mm, spokes run this far into the petal heads
    min_light_area: float = 25.0   # mm2, smaller slivers are filled solid (not printable)
    light_tip_r: float = 0.6       # mm, acute light corners are rounded to this radius
    # --- moulded bar section (the "wein" profile), heights above the back plane ---
    reveal_h: float = 3.0          # mm, vertical glass reveal at the light edge
    roll_r: float = 2.0            # mm, outer roll (bowtell) radius, first "half arch"
    cove_r: float = 1.2            # mm, hollow (cavetto) radius rising to the fillet
    fillet_land: float = 0.2       # mm, flat land beyond the secondary fillet
    step_h: float = 0.6            # mm, quirk step up to the primary roll
    roll2_r: float = 1.0           # mm, primary-order roll radius
    arc_segments: int = 4          # facets per profile arc (draft-prism stack)
    # --- glazing (opal acrylic sheet behind the tracery) ---
    sheet_t: float = 3.0           # mm, nominal acrylic thickness
    sheet_clear_t: float = 0.4     # mm, extra pocket depth (sheet tolerance, AGENTS.md 6)
    sheet_overlap: float = 3.5     # mm, sheet overlap behind the frame on each side
    sheet_clear_xy: float = 0.5    # mm, pocket clearance around the sheet per side
    lip_t: float = 2.0             # mm, back frame lip thickness holding the sheet
    # --- segmentation (bed 250 x 210 x 220) ---
    bed: tuple[float, float, float] = (250.0, 210.0, 220.0)
    split_y: float = -85.5         # mm, horizontal seam just below the springing line, where
    # it only crosses straight stiles / mullions (vertical seam on the central mullion x=0)
    pin_d: float = 3.0             # mm, alignment pin (steel/brass rod or 3 mm dowel)
    pin_hole_clear: float = 0.3    # mm, diameter clearance of pin holes
    pin_depth: float = 10.0        # mm, pin hole depth on each side of a seam
    pin_z: float = 5.0             # mm, pin axis height above the back plane
    mullion_pin_d: float = 1.75    # mm, pins across the seam in the sub-mullions (filament)
    mullion_pin_z: float = 2.6     # mm, their axis height (inside the bar's reveal)
    ring_seams: tuple[float, float, float, float] = (60.0, -10.0, -60.0, 60.0)
    # back-frame seams: top x, right y, bottom x, left y (pinwheel, staggered vs front)
    screw_hole_d: float = 3.4      # mm, back frame clearance hole (3 mm screw)
    screw_pilot_d: float = 2.5     # mm, pilot hole in the door back
    screw_pilot_depth: float = 10.0  # mm
    screws_tb: tuple[float, ...] = (-125.0, -30.0, 30.0, 125.0)   # x on top/bottom sides
    screws_lr: tuple[float, ...] = (-125.0, -35.0, 110.0)         # y on left/right sides
    ring_screw_len: float = 12.0   # mm, back-frame screw length (BOM)
    # --- hinge (pivot pins) / stop / knob ---
    hinge_left: bool = True        # hinge on the left stile (seen from the front)
    pivot_a: float = 7.0           # mm, pivot axis distance from the door hinge-side edge
    pivot_b: float = 7.5           # mm, pivot axis distance behind the door front face
    pivot_pin_d: float = 6.0       # mm, printed pivot pin diameter
    pivot_pin_h: float = 8.0       # mm, pin length into the door
    pivot_hole_clear: float = 0.4  # mm, diameter clearance of the pivot holes (sliding)
    pivot_plate_t: float = 3.0     # mm, plate thickness on the cell board
    pivot_plate: tuple[float, float] = (40.0, 34.0)  # mm, plate x/y size
    pivot_collar_d: float = 12.0   # mm, bearing collar under the door
    pivot_collar_h: float = 1.0    # mm, collar height (< gap_tb: leaves vertical play)
    pivot_hole_extra: float = 1.0  # mm, pivot hole depth beyond pin engagement + play
    wood_screw_d: float = 3.8      # mm, hole for 3.5 mm wood screws in plates
    screw_head_d: float = 7.0      # mm, wood screw head diameter (must sit behind the door)
    plate_screw_margin: float = 2.0  # mm, screw head clearance behind the door back
    plate_screw_x: tuple[float, float] = (9.0, 30.0)  # mm, screw x from the cell wall
    stop_block: tuple[float, float, float] = (20.0, 8.0, 12.0)  # mm x, depth, height
    stop_inset: float = 2.0        # mm, stop block distance from the cell wall
    stop_gap: float = 0.5          # mm, door back <-> stop block when closed
    stop_plate_extra: float = 12.0  # mm, plate length beyond the block (screw area), x
    magnet_d: float = 6.0          # mm, neodymium disc magnet (catch), 2 pcs
    magnet_t: float = 3.0          # mm
    magnet_clear: float = 0.2      # mm, diameter / depth clearance of magnet pockets
    knob_y: float = 30.0           # mm, knob height on the free stile
    knob_x_in: float = 8.5         # mm, knob axis distance from the door free edge
    knob_d: float = 11.0           # mm, knob across-corners diameter
    knob_h: float = 16.0           # mm
    knob_cap_frac: float = 0.45    # pyramidal cap height / knob radius
    knob_cap_taper: float = 40.0   # deg, cap face angle from vertical
    knob_boss_clear: float = 0.5   # mm, flat boss on the stile extends this beyond the knob
    knob_screw_d: float = 4.4      # mm, M4 clearance
    knob_screw_engage: float = 13.0  # mm, depth of the screw hole in the knob
    knob_nut_af: float = 7.3       # mm, M4 nut across flats + clearance
    knob_nut_t: float = 3.5        # mm, nut trap depth

    # ---- derived ----
    @property
    def door_w(self) -> float:
        return self.cell_w - 2 * self.gap_side

    @property
    def door_h(self) -> float:
        return self.cell_h - 2 * (self.gap_tb + self.pivot_plate_t)

    @property
    def inner_w(self) -> float:
        return self.door_w - 2 * self.frame_w

    @property
    def inner_h(self) -> float:
        return self.door_h - 2 * self.frame_w

    @property
    def pocket_t(self) -> float:
        return self.sheet_t + self.sheet_clear_t

    @property
    def ring_t(self) -> float:
        return self.pocket_t + self.lip_t

    @property
    def sheet_w(self) -> float:
        return self.inner_w + 2 * self.sheet_overlap

    @property
    def sheet_h(self) -> float:
        return self.inner_h + 2 * self.sheet_overlap


# --------------------------------------------------------------------------------------
# Moulded bar section
# --------------------------------------------------------------------------------------
def _arc_pts(d0, z0, r, convex, n):
    """Quarter arc from (d0, z0) rising by r in d and z. convex = roll, else cove."""
    pts = []
    for i in range(1, n + 1):
        t = (math.pi / 2) * i / n
        if convex:   # centre (d0 + r, z0): starts vertical, ends horizontal
            pts.append((d0 + r - r * math.cos(t), z0 + r * math.sin(t)))
        else:        # centre (d0, z0 + r): starts horizontal... rising concave
            pts.append((d0 + r * math.sin(t), z0 + r - r * math.cos(t)))
    return pts


def mullion_profile(p: Params | None = None) -> list[tuple[float, float]]:
    """Half section of a tracery bar as (d, z) points.

    ``d`` = distance from the light (glass) edge into the bar, ``z`` = height above the
    flat back. Monotone in both coordinates (a height field: printable without supports).
    Reading from the glass edge inwards: vertical reveal, a convex roll (bowtell, the
    first "half arch"), a concave hollow rising to the secondary fillet; wider (primary)
    bars continue with a quirk step and a second roll up to the raised central fillet.
    A bar of width w shows the part ``d <= w/2`` mirrored about its centre line.
    """
    p = p or Params()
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
# 2D helpers
# --------------------------------------------------------------------------------------
def _disk(x, y, r) -> Sketch:
    return Pos(x, y) * Circle(r)


def _rect(x0, y0, x1, y1) -> Sketch:
    return Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rectangle(abs(x1 - x0), abs(y1 - y0))


def _pointed(cx, half, rho, ys) -> Sketch:
    """Pointed-arch region above ys: intersection of two disks of radius rho whose
    boundaries are vertical at x = cx +- half on the springing line."""
    left = _disk(cx - half + rho, ys, rho)
    right = _disk(cx + half - rho, ys, rho)
    return left & right & _rect(cx - half - 1, ys, cx + half + 1, ys + 2 * rho)


def _apex_y(half, rho, ys):
    return ys + math.sqrt(rho**2 - (rho - half) ** 2)


def _ring(x, y, r, w) -> Sketch:
    return _disk(x, y, r + w / 2) - _disk(x, y, r - w / 2)


def _line_stroke(x0, y0, x1, y1, w) -> Sketch:
    ln = math.hypot(x1 - x0, y1 - y0)
    ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
    return Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rot(0, 0, ang) * Rectangle(ln, w)


def _foils(x, y, r_clear, n, phase_deg, rf_frac=0.5) -> Sketch:
    """Cusp material for an n-foil inside a circle of clear radius r_clear."""
    rf = r_clear * rf_frac
    a = r_clear - rf
    lobes = None
    for i in range(n):
        t = math.radians(phase_deg + 360 * i / n)
        d = _disk(x + a * math.cos(t), y + a * math.sin(t), rf)
        lobes = d if lobes is None else lobes + d
    assert rf >= a, "foils must cover the centre (rf_frac >= 0.5)"
    return _disk(x, y, r_clear + 0.01) - lobes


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


def layout(p: Params) -> Layout:
    span = p.inner_w
    R = p.arch_k * span
    rise = math.sqrt(R**2 - (R - span / 2) ** 2)
    ys = p.springing_y if p.springing_y is not None else p.inner_h / 2 - rise
    rose = _oculus(0.0, span, p.arch_k, ys)
    oculi = tuple(_oculus(s * span / 4, span / 2, p.arch_k, ys) for s in (-1, 1))
    # spandrel roundels: centre-line tangent to the frame top & side edges and to the
    # main arch centre-line, so the bars merge with full overlap (never a zero-width
    # touching point, which would make the solid non-manifold).
    roundels = []
    hx, hy = p.inner_w / 2, p.inner_h / 2
    for s in (-1, 1):
        # arch arc on side s is centred at (-s*(R - span/2), ys)
        cxa = -s * (R - span / 2)
        lo, hi = 1.0, 200.0
        for _ in range(60):
            rr = (lo + hi) / 2
            qx, qy = s * (hx - rr), hy - rr
            if math.hypot(qx - cxa, qy - ys) - (R + rr) > 0:
                lo = rr
            else:
                hi = rr
        roundels.append((s * (hx - lo), hy - lo, lo))
    return Layout(ys, span, rose, oculi, tuple(roundels))


def _arch_band(cx, span, k, ys, w) -> Sketch:
    """Bar region of a pointed arch whose centre-line springs at cx +- span/2."""
    R = k * span
    half = span / 2
    outer = _pointed(cx, half + w / 2, R + w / 2, ys)
    inner = _pointed(cx, half - w / 2, R - w / 2, ys)
    return outer - inner


def strokes(p: Params) -> Sketch:
    """Union of all tracery bar regions inside the field (frame not included)."""
    L = layout(p)
    w1, w2 = p.bar_primary, p.bar_secondary
    hx, hy = p.inner_w / 2, p.inner_h / 2
    ys, span, k = L.ys, L.span, p.arch_k
    parts: list[Sketch] = []
    # main arch + its jambs (half buried in the frame)
    parts.append(_arch_band(0, span, k, ys, w1))
    parts += [_rect(s * hx - w1 / 2, -hy - 1, s * hx + w1 / 2, ys) for s in (-1, 1)]
    # two lancets + central mullion
    for s in (-1, 1):
        parts.append(_arch_band(s * span / 4, span / 2, k, ys, w1))
    parts.append(_rect(-w1 / 2, -hy - 1, w1 / 2, ys))
    # four sub-lancets + sub-mullions
    for s in (-1, 1):
        for t in (-1, 1):
            parts.append(_arch_band(s * span / 4 + t * span / 8, span / 4, k, ys, w2))
        parts.append(_rect(s * span / 4 - w2 / 2, -hy - 1, s * span / 4 + w2 / 2, ys))
    # oculi in the lancet heads
    for x, y, r in L.oculi:
        parts.append(_ring(x, y, r, w2))
    # rose window
    x, y, r = L.rose
    parts.append(_ring(x, y, r, w1))
    parts += _rose_strokes(p, x, y, r - w1 / 2)
    # spandrel roundels
    for x, y, r in L.roundels:
        parts.append(_ring(x, y, r, w2))
    out = parts[0]
    for s_ in parts[1:]:
        out = out + s_
    return out & _rect(-hx - 1, -hy - 1, hx + 1, hy + 1)


def _rose_geometry(p: Params, x, y, rc):
    """Spoke angles, spoke end radius, petal head arcs for a rose of clear radius rc."""
    n = p.rose_spokes
    r_tip = rc  # petal tips end on the ring's inner edge (they merge into the ring)
    r_hub = p.rose_hub_frac * (rc + p.bar_primary / 2)
    r_end = p.rose_head_frac * rc
    phase = 90 + 180 / n   # no spoke on the vertical seam
    angles = [math.radians(phase + 360 * i / n) for i in range(n)]
    return n, r_hub, r_end, r_tip, angles


def _petal_arcs(x, y, a0, a1, r_end, r_tip):
    """Two arcs of a pointed petal between spokes at angles a0 < a1.

    Each arc starts tangent to its spoke at radius r_end and meets the other at the tip
    (radius r_tip, mid angle). Returns [(cx, cy, rho), (cx, cy, rho)].
    """
    am = (a0 + a1) / 2
    tip = (x + r_tip * math.cos(am), y + r_tip * math.sin(am))
    arcs = []
    for a, sgn in ((a0, 1), (a1, -1)):
        A = (x + r_end * math.cos(a), y + r_end * math.sin(a))
        nrm = (-math.sin(a) * sgn, math.cos(a) * sgn)   # tangential, into the petal
        dx, dy = tip[0] - A[0], tip[1] - A[1]
        rho = (dx * dx + dy * dy) / (2 * (dx * nrm[0] + dy * nrm[1]))
        arcs.append((A[0] + rho * nrm[0], A[1] + rho * nrm[1], rho))
    return arcs


def _rose_strokes(p: Params, x, y, rc) -> list[Sketch]:
    n, r_hub, r_end, r_tip, angles = _rose_geometry(p, x, y, rc)
    w2 = p.bar_secondary
    out = [_ring(x, y, r_hub, w2)]
    for a in angles:
        out.append(_line_stroke(x + r_hub * math.cos(a), y + r_hub * math.sin(a),
                                x + (r_end + p.spoke_overlap) * math.cos(a),
                                y + (r_end + p.spoke_overlap) * math.sin(a), w2))
    for i in range(n):
        a0, a1 = angles[i], angles[i] + 2 * math.pi / n
        (c0x, c0y, rho0), (c1x, c1y, rho1) = _petal_arcs(x, y, a0, a1, r_end, r_tip)
        outer = _disk(c0x, c0y, rho0 + w2 / 2) & _disk(c1x, c1y, rho1 + w2 / 2)
        inner = _disk(c0x, c0y, rho0 - w2 / 2) & _disk(c1x, c1y, rho1 - w2 / 2)
        # keep only the outer (tip) side of the chord between the spoke ends
        wedge = Polygon((x, y),
                        (x + 3 * rc * math.cos(a0), y + 3 * rc * math.sin(a0)),
                        (x + 3 * rc * math.cos((a0 + a1) / 2),
                         y + 3 * rc * math.sin((a0 + a1) / 2)),
                        (x + 3 * rc * math.cos(a1), y + 3 * rc * math.sin(a1)),
                        align=None)
        ea = (x + r_end * math.cos(a0), y + r_end * math.sin(a0))
        eb = (x + r_end * math.cos(a1), y + r_end * math.sin(a1))
        chord_cut = Polygon((x, y), ea, eb, align=None)
        band = (outer - inner) & (wedge - chord_cut)
        out.append(band)
    return out


def cusps(p: Params) -> Sketch | None:
    """Cusp material (foils) added inside lights: trefoil sub-lancet heads, quatrefoil
    oculi, trefoil spandrel roundels."""
    L = layout(p)
    _w1, w2 = p.bar_primary, p.bar_secondary
    span, k, ys = L.span, p.arch_k, L.ys
    parts = []
    for x, y, r in L.oculi:
        parts.append(_foils(x, y, r - w2 / 2, 4, 45, 0.5))
    for x, y, r in L.roundels:
        parts.append(_foils(x, y, r - w2 / 2, 3, 90, 0.54))
    # trefoil heads of the sub-lancets
    for s in (-1, 1):
        for t in (-1, 1):
            cx = s * span / 4 + t * span / 8
            sub = span / 4
            half_c = sub / 2 - w2 / 2          # clear half width of the light
            rho_c = k * sub - w2 / 2           # intrados radius
            head = _pointed(cx, half_c, rho_c, ys)
            apex = _apex_y(half_c, rho_c, ys)
            # top foil: a smaller pointed lens sharing the apex, left unclipped below its
            # own springing so it overlaps the side foils -> two cusps per side
            f = p.sub_trefoil_top
            h_t, r_t = f * half_c, f * rho_c
            y_t = apex - f * (apex - ys)
            top_foil = _disk(cx - h_t + r_t, y_t, r_t) & _disk(cx + h_t - r_t, y_t, r_t)
            rf = p.sub_trefoil_side * half_c
            side = _disk(cx - half_c + rf, ys, rf) + _disk(cx + half_c - rf, ys, rf)
            parts.append(head - top_foil - side)
    out = parts[0]
    for s_ in parts[1:]:
        out = out + s_
    return out


@lru_cache(maxsize=4)
def front_elevation(p: Params | None = None) -> Sketch:
    """THE tracery layout: front view of the door material (frame + bars + cusps) as a
    2D sketch (XY, Y up, origin = door centre). The 3D front is built from exactly this
    sketch (its holes are the lights), so the approved 2D layout and the part can't drift.
    """
    p = p or Params()
    hx, hy = p.inner_w / 2, p.inner_h / 2
    field = _rect(-hx, -hy, hx, hy)
    open_ = field - (strokes(p) + cusps(p))
    glazed = [f for f in open_.faces() if f.area >= p.min_light_area]
    # round the acute tips of the lights (r = light_tip_r): no knife-edge corners for
    # the nozzle to trace and no degenerate near-tangent vertices for the offsets
    r = p.light_tip_r
    glazed = [g for f in glazed for g in offset(offset(f, -r, kind=Kind.ARC), r,
                                                  kind=Kind.ARC).faces()]
    out = Rectangle(p.door_w, p.door_h)
    for f in glazed:
        out = out - f
    return out


@lru_cache(maxsize=4)
def lights(p: Params) -> tuple[Face, ...]:
    """All open (glazed) regions = the holes of :func:`front_elevation`."""
    (mat,) = front_elevation(p).faces()
    return tuple(Face(w) for w in mat.inner_wires())


def plexi_sheet(p: Params | None = None) -> Sketch:
    """Cutting outline of the opal acrylic sheet (centred on the door)."""
    p = p or Params()
    return Rectangle(p.sheet_w, p.sheet_h)


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """2D deliverables: the approved tracery layout and the acrylic cutting outline."""
    p = p or Params()
    return {"front_elevation": front_elevation(p), "plexi_sheet": plexi_sheet(p)}


# --------------------------------------------------------------------------------------
# 3D front
# --------------------------------------------------------------------------------------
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
    W, H, e = p.door_w, p.door_h, p.edge_chamfer
    env = Box(W, H, p.frame_h - e, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return env + Pos(0, 0, p.frame_h - e) * extrude(Rectangle(W, H), e, taper=45)


def pin_holes(p: Params) -> list[tuple[str, tuple[float, float, float], float]]:
    """Alignment pin holes on the front seams: (axis 'x'|'y', centre xyz, pin diameter).

    Ø3 pins in the frame on both seams; Ø1.75 (filament) pins in the two sub-mullions
    that cross the horizontal seam."""
    W, H, fw = p.door_w, p.door_h, p.frame_w
    out = [("y", (s * (W / 2 - fw / 2), p.split_y, p.pin_z), p.pin_d) for s in (-1, 1)]
    out += [("x", (0.0, s * (H / 2 - fw / 2), p.pin_z), p.pin_d) for s in (-1, 1)]
    out += [("y", (s * p.inner_w / 4, p.split_y, p.mullion_pin_z), p.mullion_pin_d)
            for s in (-1, 1)]
    return out


def ring_screws(p: Params) -> list[tuple[float, float]]:
    """(x, y) of the back-frame screws (centred in the back-frame wall)."""
    W, H = p.door_w, p.door_h
    xs = (W / 2 + (p.sheet_w / 2 + p.sheet_clear_xy)) / 2
    ys = (H / 2 + (p.sheet_h / 2 + p.sheet_clear_xy)) / 2
    pts = [(x, s * ys) for x in p.screws_tb for s in (-1, 1)]
    pts += [(s * xs, y) for y in p.screws_lr for s in (-1, 1)]
    return pts


def pivot_axis(p: Params) -> tuple[float, float]:
    """(x, z) of the pivot axis in door print coordinates."""
    s = -1 if p.hinge_left else 1
    return s * (p.door_w / 2 - p.pivot_a), p.frame_h - p.pivot_b


def vertical_play(p: Params) -> float:
    """Total vertical play of the door between the two pivot collars."""
    return 2 * (p.gap_tb - p.pivot_collar_h)


def pivot_hole_depth(p: Params) -> float:
    """Pin engagement + the door's vertical play + a margin (the pin never bottoms)."""
    return p.pivot_pin_h + vertical_play(p) + p.pivot_hole_extra


def door_depth(p: Params) -> float:
    return p.frame_h + p.ring_t


def knob_xy(p: Params) -> tuple[float, float]:
    s = 1 if p.hinge_left else -1
    return s * (p.door_w / 2 - p.knob_x_in), p.knob_y


def stop_magnet(p: Params) -> tuple[float, float]:
    """(x, y) of the catch magnet in door coordinates (free side, bottom rail)."""
    s = 1 if p.hinge_left else -1
    bx, _, bz = p.stop_block
    x = s * (p.cell_w / 2 - p.stop_inset - bx / 2)
    # magnet height above the board minus the door bottom (resting on the collar)
    y = -p.door_h / 2 + (p.pivot_plate_t + bz / 2) - (p.pivot_plate_t + p.pivot_collar_h)
    return x, y


def _cyl_along(axis: str, c, d, length) -> Part:
    cyl = Cylinder(d / 2, length)
    if axis == "x":
        cyl = Rot(0, 90, 0) * cyl
    elif axis == "y":
        cyl = Rot(90, 0, 0) * cyl
    return Pos(*c) * cyl


@lru_cache(maxsize=4)
def front_body(p: Params) -> Part:
    """Frame + moulded tracery + knob boss, without drilled holes (a pure height field)."""
    body = _envelope(p).cut(*_light_cutters(p))
    # frame above the tracery: chamfer up to frame_h. It must start outside every light
    # offset (max profile d), otherwise the frame would overhang the moulding.
    zt = tracery_top(p)
    c0 = mullion_profile(p)[-1][0] + p.frame_chamfer_start
    clear = Rectangle(p.inner_w + 2 * c0, p.inner_h + 2 * c0)
    body = body - Pos(0, 0, zt) * extrude(clear, p.frame_h - zt + 1,
                                          taper=-p.frame_chamfer_angle)
    # flat round boss on the stile so the knob seats on a plane (spot face)
    kx, ky = knob_xy(p)
    boss = Pos(kx, ky, 0) * Cylinder(p.knob_d / 2 + p.knob_boss_clear, p.frame_h,
                                     align=(Align.CENTER, Align.CENTER, Align.MIN))
    return body + (boss & _envelope(p))


def front_holes(p: Params) -> dict[str, list[Part]]:
    holes = {"pins": [_cyl_along(a, c, d + p.pin_hole_clear, 2 * p.pin_depth)
                      for a, c, d in pin_holes(p)]}
    holes["screws"] = [Pos(x, y, 0) * Cylinder(p.screw_pilot_d / 2, 2 * p.screw_pilot_depth)
                       for x, y in ring_screws(p)]
    kx, ky = knob_xy(p)
    holes["knob"] = [Pos(kx, ky, 0) * Cylinder(p.knob_screw_d / 2, 4 * p.frame_h)]
    ax, az = pivot_axis(p)
    holes["pivot"] = [_cyl_along("y", (ax, s * p.door_h / 2, az),
                                 p.pivot_pin_d + p.pivot_hole_clear, 2 * pivot_hole_depth(p))
                      for s in (-1, 1)]
    return holes


@lru_cache(maxsize=4)
def front(p: Params) -> Part:
    """The complete (unsplit) front with pin, screw, knob and pivot holes; back on Z=0.

    The horizontal pin / pivot holes are the only overhangs (bridges <= 6.4 mm)."""
    return front_body(p).cut(*[h for hs in front_holes(p).values() for h in hs])


def _quadrants(p: Params) -> dict[str, tuple[float, float, float, float]]:
    big = 1000.0
    return {
        "tl": (-big, p.split_y, 0.0, big),
        "tr": (0.0, p.split_y, big, big),
        "bl": (-big, -big, 0.0, p.split_y),
        "br": (0.0, -big, big, p.split_y),
    }


def _box2(x0, y0, x1, y1, z0, z1) -> Part:
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


@lru_cache(maxsize=4)
def front_segments(p: Params) -> dict[str, Part]:
    """Front split into glued segments (door print coordinates, not yet on the bed)."""
    f = front(p)
    return {f"front_{k}": f & _box2(*q, -1, p.frame_h + 1) for k, q in _quadrants(p).items()}


# --------------------------------------------------------------------------------------
# Back frame (acrylic rebate) - door coordinates z in [-ring_t, 0]; printed lip (z min)
# down, which is already its orientation in door coordinates.
# --------------------------------------------------------------------------------------
@lru_cache(maxsize=4)
def back_frame(p: Params) -> Part:
    W, H = p.door_w, p.door_h
    ring = _box2(-W / 2, -H / 2, W / 2, H / 2, -p.ring_t, 0)
    pw, ph = p.sheet_w / 2 + p.sheet_clear_xy, p.sheet_h / 2 + p.sheet_clear_xy
    ring -= _box2(-pw, -ph, pw, ph, -p.pocket_t, 1)
    hx, hy = p.inner_w / 2, p.inner_h / 2
    ring -= _box2(-hx, -hy, hx, hy, -p.ring_t - 1, 1)
    holes = [Pos(x, y, 0) * Cylinder(p.screw_hole_d / 2, 4 * p.ring_t)
             for x, y in ring_screws(p)]
    kx, ky = knob_xy(p)
    holes.append(Pos(kx, ky, 0) * Cylinder(p.knob_screw_d / 2, 4 * p.ring_t))
    mx, my = stop_magnet(p)
    md, mt = p.magnet_d + p.magnet_clear, p.magnet_t + p.magnet_clear
    holes.append(Pos(mx, my, -p.ring_t) * Cylinder(
        md / 2, mt, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    return ring.cut(*holes)


def _ring_regions(p: Params) -> dict[str, tuple[float, float, float, float]]:
    top_x, right_y, bottom_x, left_y = p.ring_seams
    big = 1000.0
    return {
        "tl": (-big, left_y, top_x, big),
        "tr": (top_x, right_y, big, big),
        "br": (bottom_x, -big, big, right_y),
        "bl": (-big, -big, bottom_x, left_y),
    }


@lru_cache(maxsize=4)
def back_segments(p: Params) -> dict[str, Part]:
    r = back_frame(p)
    return {f"back_{k}": r & _box2(*q, -p.ring_t - 1, 1) for k, q in _ring_regions(p).items()}


# --------------------------------------------------------------------------------------
# Hardware parts (print coordinates directly; origin = cell side wall / front edge)
# --------------------------------------------------------------------------------------
def plate_screw_y(p: Params) -> float:
    """Screw holes sit behind the door so the heads never touch it."""
    return door_depth(p) + p.plate_screw_margin + p.screw_head_d / 2


def pivot_plate(p: Params) -> Part:
    """Plate screwed to the cell board, flush with the cell front and side wall; collar
    and pin up. The pin carries the door through a hole in its top / bottom rail."""
    px, py = p.pivot_plate
    plate = _box2(0, 0, px, py, 0, p.pivot_plate_t)
    cx, cy = p.gap_side + p.pivot_a, p.pivot_b
    plate += Pos(cx, cy, p.pivot_plate_t) * Cylinder(
        p.pivot_collar_d / 2, p.pivot_collar_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    plate += Pos(cx, cy, p.pivot_plate_t + p.pivot_collar_h) * Cylinder(
        p.pivot_pin_d / 2, p.pivot_pin_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    for x in p.plate_screw_x:
        plate -= Pos(x, plate_screw_y(p), 0) * Cylinder(p.wood_screw_d / 2,
                                                         4 * p.pivot_plate_t)
    return plate


def stop_plate(p: Params) -> Part:
    """Door stop + magnetic catch on the free side of the bottom board. The block sits
    behind the door back; its magnet faces the magnet in the back frame."""
    bx, by, bz = p.stop_block
    y0 = door_depth(p) + p.stop_gap               # block front face
    y_scr2 = y0 + by + p.plate_screw_margin + p.screw_head_d / 2
    plate_x = p.stop_inset + bx + p.stop_plate_extra
    plate_y = y_scr2 + p.screw_head_d / 2 + p.plate_screw_margin
    plate = _box2(0, 0, plate_x, plate_y, 0, p.pivot_plate_t)
    plate += _box2(p.stop_inset, y0, p.stop_inset + bx, y0 + by, 0, p.pivot_plate_t + bz)
    md, mt = p.magnet_d + p.magnet_clear, p.magnet_t + p.magnet_clear
    plate -= _cyl_along("y", (p.stop_inset + bx / 2, y0, p.pivot_plate_t + bz / 2), md, 2 * mt)
    for x, y in ((p.stop_inset + bx + p.stop_plate_extra / 2, plate_screw_y(p)),
                 (p.stop_inset + bx / 2, y_scr2)):
        plate -= Pos(x, y, 0) * Cylinder(p.wood_screw_d / 2, 4 * p.pivot_plate_t)
    return plate


def knob(p: Params) -> Part:
    """Octagonal knob with a pyramidal (finial) top; M4 nut trap in the base."""
    r = p.knob_d / 2
    body_h = p.knob_h - r * p.knob_cap_frac
    k = extrude(RegularPolygon(r, 8), body_h)
    k += Pos(0, 0, body_h) * extrude(RegularPolygon(r, 8), p.knob_h - body_h,
                                     taper=p.knob_cap_taper)
    k -= Cylinder(p.knob_screw_d / 2, 2 * p.knob_screw_engage)
    k -= extrude(RegularPolygon(p.knob_nut_af / math.sqrt(3), 6), p.knob_nut_t)
    return k


# --------------------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------------------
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
    parts.update(back_segments(p))
    parts["pivot_plate_top"] = pivot_plate(p)
    parts["pivot_plate_bottom"] = pivot_plate(p)
    parts["stop_plate"] = stop_plate(p)
    parts["knob"] = knob(p)
    return {k: _on_bed(v, p.bed) for k, v in parts.items()}


def to_assembly(p: Params, part: Part) -> Part:
    """Door print coordinates -> assembly (front flush with the cell front at Y=0)."""
    return Pos(0, p.frame_h, 0) * Rot(90, 0, 0) * part


def assembly(p: Params | None = None) -> dict[str, Part]:
    """Door hanging on the bottom collar (lowest position of its vertical play)."""
    p = p or Params()
    dz = -(vertical_play(p) / 2)
    out: dict[str, Part] = {}
    for k, v in front_segments(p).items():
        out[k] = Pos(0, 0, dz) * to_assembly(p, v)
    out["back_frame"] = Pos(0, 0, dz) * to_assembly(p, back_frame(p))
    sheet = _box2(-p.sheet_w / 2, -p.sheet_h / 2, p.sheet_w / 2, p.sheet_h / 2,
                  -p.sheet_t, 0)
    out["ref_plexi"] = Pos(0, 0, dz) * to_assembly(p, sheet)
    kx, ky = knob_xy(p)
    out["knob"] = Pos(kx, 0, ky + dz) * Rot(90, 0, 0) * knob(p)
    # hinge plates (pins on the pivot axis), stop on the free side
    sgn = -1 if p.hinge_left else 1
    ax = sgn * (p.door_w / 2 - p.pivot_a)
    pl = pivot_plate(p).translate((-(p.gap_side + p.pivot_a), 0, 0))
    if not p.hinge_left:
        pl = mirror(pl, Plane.YZ)
    out["pivot_plate_bottom"] = Pos(ax, 0, -p.cell_h / 2) * pl
    out["pivot_plate_top"] = Pos(ax, 0, p.cell_h / 2) * mirror(pl, Plane.XY)
    st = stop_plate(p)
    st = mirror(st, Plane.YZ) if p.hinge_left else st
    out["stop_plate"] = Pos(-sgn * p.cell_w / 2, 0, -p.cell_h / 2) * st
    # KALLAX cell boards around the opening (shortened depth for the renders)
    cw, ch, t, d = p.cell_w, p.cell_h, p.board_t, p.ref_cell_depth
    cell = (
        _box2(-cw / 2 - t, ch / 2, cw / 2 + t, ch / 2 + t, 0, d)
        + _box2(-cw / 2 - t, -ch / 2 - t, cw / 2 + t, -ch / 2, 0, d)
        + _box2(-cw / 2 - t, -ch / 2, -cw / 2, ch / 2, 0, d)
        + _box2(cw / 2, -ch / 2, cw / 2 + t, ch / 2, 0, d)
    )
    out["ref_kallax_cell"] = Rot(-90, 0, 0) * cell
    return out
