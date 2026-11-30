"""Requirement-traced tests for filament_dry_box (IDs refer to REQUIREMENTS.md)."""
import itertools
import math

import pytest
from build123d import Cylinder, Pos

from tools.checks import (
    assert_fits_bed,
    assert_min_feature_width,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
    bbox,
)
from tools.mesh import to_trimesh
from tools.registry import load_model

M = load_model("filament_dry_box")
P = M.Params()
EPS = 0.05  # mm3, boolean noise


@pytest.fixture(scope="module")
def parts():
    return M.build(P)


@pytest.fixture(scope="module")
def placed():
    return M.placed(P)


@pytest.fixture(scope="module")
def ref():
    return M.reference(P)


def _ivol(a, b) -> float:
    r = a & b
    return 0.0 if r is None else r.volume


# ------------------------------------------------------------------ R1 Prusament spool
def test_r1_spool_dimensions_are_prusament():
    assert (P.spool_d, P.spool_w, P.spool_bore) == (200.0, 67.0, 52.0)


def test_r1_spool_fits_with_the_stated_padding(placed, ref):
    for name in ("tub", "cover"):
        assert _ivol(placed[name], ref["ref_spool"]) < EPS, f"spool collides with {name}"
    # the spool grown by (almost) the padding still clears the wall and the seal rib
    r = P.spool_d / 2
    fat = Pos(0, 0, P.back_t + P.depth / 2) * Cylinder(r + P.pad_r - 0.05, P.spool_w)
    wall_only = M.extrude(M.ring(P, P.wall, 0), P.z_rim)
    assert _ivol(wall_only, fat) < EPS
    rib_gap = P.pad_r - P.groove_play - P.rib_t
    assert rib_gap >= 1.0, "cover rib too close to the flange"
    assert P.depth - P.spool_w == pytest.approx(2 * P.pad_ax)


def test_r1_spool_can_be_inserted_past_the_front_bearings():
    # lifted until it touches the top of the wall, the flange clears the front bearings
    bx, by = P.bearing_xy
    lift = P.pad_r - P.groove_play - P.rib_t          # up to the cover rib radius
    gap = math.hypot(bx, by - lift) - (P.spool_d + P.bearing_od) / 2
    assert gap > 0.5


# ------------------------------------------------------------------ R2 bearings
def test_r2_four_608_bearings_tangent_to_the_flanges(ref):
    bs = [v for k, v in ref.items() if k.startswith("ref_bearing")]
    assert len(bs) == 4
    assert (P.bearing_id, P.bearing_od, P.bearing_w) == (8.0, 22.0, 7.0)
    for b in bs:
        c = b.center()
        assert math.hypot(c.X, c.Y) == pytest.approx((P.spool_d + P.bearing_od) / 2, abs=1e-3)
        assert _ivol(b, ref["ref_spool"]) < EPS


def test_r2_bearings_run_free_of_the_printed_parts(placed, ref):
    for k, b in ref.items():
        if not k.startswith("ref_bearing"):
            continue
        # the outer race (everything outside the shoulder diameter) touches nothing
        c = b.center()
        race = b - Pos(c.X, c.Y, c.Z) * Cylinder(P.pin_shoulder_d / 2 + 0.3, P.bearing_w + 1)
        grown = Pos(c.X, c.Y, c.Z) * Cylinder(P.bearing_od / 2 + 1.0, P.bearing_w + 1.0) - \
            Pos(c.X, c.Y, c.Z) * Cylinder(P.pin_shoulder_d / 2 + 0.3, P.bearing_w + 2)
        for name in ("tub", "cover"):
            assert _ivol(placed[name], race) < EPS, f"{k} rubs on {name}"
            assert _ivol(placed[name], grown) < EPS, f"{k}: < 0.5 mm running clearance to {name}"
        # the pin fills the bore
        assert _ivol(placed["tub"], b) < EPS


def test_r2_each_flange_runs_on_the_bearings():
    back = (P.back_t + P.pad_ax, P.back_t + P.pad_ax + P.flange_t)
    front = (P.z_cover - P.pad_ax - P.flange_t, P.z_cover - P.pad_ax)
    for (f0, f1), z in ((back, P.z_bearing_back), (front, P.z_bearing_front)):
        for shift in (-P.pad_ax, 0.0, P.pad_ax):     # spool anywhere in its axial play
            overlap = min(f1 + shift, z + P.bearing_w) - max(f0 + shift, z)
            assert overlap >= 2.0, "flange nearly off the bearing"


def test_r2_snap_pin_retains_the_bearing():
    pin = M.snap_pin(P, P.bearing_gap)
    z_top = P.bearing_gap + P.bearing_w
    head = pin & Pos(0, 0, z_top + P.snap_head_h / 2) * Cylinder(10, P.snap_head_h)
    s = head.bounding_box().size
    assert max(s.X, s.Y) == pytest.approx(P.bearing_id - P.pin_play + 2 * P.snap_bead, abs=0.02)
    assert max(s.X, s.Y) > P.bearing_id + 0.3              # bead holds the bearing
    # the tip is smaller than the bore (lead-in)
    assert P.bearing_id - P.pin_play - 2 * P.snap_lead < P.bearing_id - 0.5
    # the bead exists only on the flanks: every bead point must get through the bore by
    # closing the slot. Worst point = end of the flat (x = snap_flat_w / 2).
    rb, rbore, xf = (P.bearing_id - P.pin_play) / 2 + P.snap_bead, P.bearing_id / 2, P.snap_flat_w / 2
    level = Pos(0, 0, z_top + P.snap_bead * 1.5) * Cylinder(10, P.snap_bead / 2)
    bead = head & level - Cylinder(rb - P.snap_bead + 0.01, 50)       # what sticks out of the pin
    s2 = bead.bounding_box().size
    assert s2.X == pytest.approx(P.snap_flat_w, abs=0.02) and s2.Y == pytest.approx(2 * rb, abs=0.02)
    defl = math.sqrt(rb**2 - xf**2) - math.sqrt(rbore**2 - xf**2)
    assert defl >= rb - rbore
    assert P.snap_slot_w / 2 >= defl + 0.3                 # halves can close that far
    # strain of each pin half (cantilever, < 2.5 %)
    half_t = (P.bearing_id - P.pin_play - P.snap_slot_w) / 2
    length = P.bearing_w + P.snap_head_h
    assert 1.5 * defl * half_t / length**2 < 0.025


def test_r2_front_pin_clears_the_cover(placed):
    assert placed["tub"].bounding_box().max.Z <= P.z_cover - 0.5 + 1e-6


def test_r2_bearings_stable_support():
    assert 30 <= P.bearing_angle <= 50
    _, dist = M._bracket_frame(P)
    assert dist - P.bearing_od / 2 >= 2.0, "bearing too close to the corner wall"
    assert P.r_in + P.bearing_xy[1] - P.bearing_od / 2 >= 2.0, "bearing too close to the floor"


# ------------------------------------------------------------------ R3 filament port
def test_r3_single_port_for_m6_insert_and_ptfe(parts):
    tub = parts["tub"]
    # filament path: a 4 mm rod along the port axis passes through freely
    rod = M._x_cyl(4.0, P.port_x_start - 10, P.port_x_end + 5, P.port_r, P.z_port)
    assert _ivol(tub, rod) < EPS
    # ... and plastic surrounds the insert hole for its full length
    x0 = P.port_x_end - P.insert_len
    sleeve = M._x_cyl(P.insert_hole_d + 2 * P.boss_wall - 0.1, x0, P.port_x_end, P.port_r, P.z_port) \
        - M._x_cyl(P.insert_hole_d, x0 - 1, P.port_x_end + 1, P.port_r, P.z_port)
    assert _ivol(tub, sleeve) == pytest.approx(sleeve.volume, rel=1e-3)
    assert P.insert_hole_d == 8.0 and P.insert_len + P.insert_extra >= 10.0
    assert P.passage_d >= 4.2
    # the insert hole does not break into the cavity (only the small passage does)
    hole = M._x_cyl(P.insert_hole_d, P.port_hole_x0, P.port_x_end, P.port_r, P.z_port)
    cavity = Pos(0, 0, P.back_t) * M.extrude(M.profile(P), P.depth)
    assert hole.distance(cavity) >= 1.2


def test_r3_no_other_opening(parts):
    # with the port plugged and a lid on the rim the cavity is closed: the solid that
    # fills the tub up to the rim has exactly the outline's volume (no holes in the shell)
    tub = parts["tub"]
    plug = M._x_cyl(P.insert_hole_d + 1, P.port_x_start - 5, P.port_x_end + 1, P.port_r, P.z_port)
    block = M.extrude(M.profile(P, P.wall), P.z_rim)
    shell = block - Pos(0, 0, P.back_t) * M.extrude(M.profile(P), P.z_rim)
    missing = shell - tub - plug
    assert missing is None or missing.volume < EPS


def test_r3_port_is_tangential_and_inside_the_footprint():
    assert P.spool_core_d / 2 < P.port_r < P.spool_d / 2
    assert P.port_x_end < P.r_in + P.wall, "port boss widens the tub"
    assert P.z_port - P.boss_h - (P.port_x_end - P.port_x_start) > 0, "boss gusset below the bed"


# ------------------------------------------------------------------ R4 silica cartridge
def test_r4_cartridge_fits_the_hub_and_is_removable(placed, ref):
    assert P.cart_od <= P.spool_bore - 1.5
    assert P.cart_len <= P.spool_w - 2.0
    for k in ("cartridge", "cartridge_lid"):
        assert _ivol(placed[k], ref["ref_spool"]) < EPS
        for other in ("tub", "cover"):
            assert _ivol(placed[k], placed[other]) < EPS
    assert bbox(placed["cartridge"] + placed["cartridge_lid"])[2] == pytest.approx(P.cart_len, abs=0.01)


def test_r4_capacity_and_pour_opening(parts):
    assert M.silica_capacity_g(P) >= 60.0
    # the body is an open cup: full-bore opening to pour the gel in
    body = parts["cartridge"]
    top = body & Pos(0, 0, P.cart_body_len - 0.5) * Cylinder(P.cart_od / 2 - P.cart_wall - 0.05, 0.5)
    assert top is None or top.volume < EPS
    floor = body & Pos(0, 0, P.cart_wall / 2) * Cylinder(P.cart_od / 2, P.cart_wall)
    assert floor.volume == pytest.approx(math.pi * (P.cart_od / 2) ** 2 * P.cart_wall, rel=1e-3)


def test_r4_lid_presses_in_and_beads_stay_in(parts):
    lid = parts["cartridge_lid"]
    s = (lid & Pos(0, 0, P.cart_wall + P.lid_plug_h / 2) * Cylinder(40, P.lid_plug_h - 0.2)).bounding_box().size
    assert P.cart_od - 2 * P.cart_wall - s.X == pytest.approx(P.lid_fit, abs=0.01)
    assert 0.0 <= P.lid_fit <= 0.2
    assert P.cart_slot_w <= 1.8, "2 mm beads would fall out"
    assert P.cart_slot_w >= 0.8
    pitch = math.pi * P.cart_od / P.cart_slots
    assert pitch - P.cart_slot_w >= 2.0, "bars between the vent slots too thin"


# ------------------------------------------------------------------ R5 two-part box
def test_r5_tub_is_one_face_plus_sides_and_cover_is_plain(parts):
    tub, cov = parts["tub"], parts["cover"]
    assert bbox(tub)[2] == pytest.approx(P.z_cover - P.cover_clear, abs=0.01)  # pin tips
    assert bbox(cov)[2] == pytest.approx(P.cover_t + P.groove_depth)
    # cover = plate + the two seal ribs, nothing else
    ribs = 2 * P.rib_t * P.groove_depth * M.cord_length(P)
    plate = M.profile(P, P.cover_off).area * P.cover_t
    assert cov.volume == pytest.approx(plate + ribs, rel=0.02)


# ------------------------------------------------------------------ R6 seal
def test_r6_groove_for_3mm_silicone_cord(placed):
    assert P.cord_d == 3.0
    groove_w = P.wall + 2 * P.groove_play
    assert P.cord_d <= groove_w <= P.cord_d + 0.5            # cord stays put, not pinched
    fill = math.pi * P.cord_d**2 / 4 / (groove_w * (P.cord_d - P.cord_squeeze))
    assert fill <= 0.90, "closed gland over-filled: the cord has nowhere to go"
    assert P.groove_depth >= P.cord_d + 0.5                  # cord fully inside the ribs
    assert 0.15 <= P.cord_squeeze / P.cord_d <= 0.30         # usual static seal squeeze
    assert P.z_cover - P.z_rim == pytest.approx(P.cord_d - P.cord_squeeze)
    # the groove runs all round: a cord-sized ring fits between rim and cover everywhere
    h = P.cord_d - P.cord_squeeze
    cord = Pos(0, 0, P.z_rim) * M.extrude(M.ring(P, P.wall, 0), h)
    assert _ivol(placed["tub"], cord) < EPS and _ivol(placed["cover"], cord) < EPS
    assert M.cord_length(P) == pytest.approx(710, abs=5)     # BOM: buy 0.75 m


# ------------------------------------------------------------------ R7 press-on cover
def test_r7_cover_presses_over_the_rim(placed):
    assert _ivol(placed["tub"], placed["cover"]) < EPS
    engage = P.groove_depth - (P.cord_d - P.cord_squeeze)
    assert engage >= 1.5, "rim barely enters the groove"
    assert 0.3 <= P.groove_play <= 1.0                        # sliding fit, see AGENTS §6
    # the ribs straddle the rim: a probe just inside / outside the wall hits them
    z = P.z_rim - engage / 2
    for off0, off1 in ((P.wall + P.groove_play, P.cover_off), (-P.groove_play - P.rib_t, -P.groove_play)):
        probe = Pos(0, 0, z - 0.25) * M.extrude(M.ring(P, off1, off0), 0.5)
        assert _ivol(placed["cover"], probe) == pytest.approx(probe.volume, rel=1e-3)


# ------------------------------------------------------------------ R8 latches
def test_r8_latches_squeeze_the_seal(placed):
    sites = M.latch_sites(P)
    clips = [v for k, v in placed.items() if k.startswith("clip")]
    assert len(clips) == len(sites) >= 4
    for c in clips:
        assert _ivol(c, placed["tub"]) < EPS, "clip collides with the tub"
        # the only interference is the preload on the cover's outer face
        inter = _ivol(c, placed["cover"])
        nominal = P.clip_preload * P.clip_w * (P.clip_reach - P.clip_lead)
        assert 0.5 * nominal < inter < 1.5 * nominal
    assert 0.2 <= P.clip_preload <= P.cord_squeeze
    # the clips together can actually compress the cord to the design squeeze
    assert len(clips) * P.clip_force >= P.cord_force * M.cord_length(P)


def test_r8_clip_hooks_under_the_catch(placed):
    # a probe right above the lower jaw (on the hook face) is inside the catch
    for i, site in enumerate(M.latch_sites(P)):
        probe = M._on_wall(site, Pos(P.catch_proud / 2 + 0.5, 0, P.z_hook + 0.3)
                           * M.Box(P.catch_proud - 1.5, P.clip_w, 0.4))
        assert _ivol(placed["tub"], probe) == pytest.approx(probe.volume, rel=1e-3), f"latch {i}"
    assert P.catch_window >= P.clip_w + 0.8
    assert P.catch_window <= 10.0                             # bridge limit
    assert (P.catch_w - P.catch_window) / 2 >= 2.0            # gussets carrying the bridge


def test_r8_clip_is_a_spring_not_a_brick():
    # opening the jaws by twice the preload (fitting it) keeps the spine strain < 2 %
    arm = P.catch_proud + P.clip_play + P.clip_t / 2          # jaw load to spine axis
    curvature = 2 * P.clip_preload / (arm * P.clip_span)
    assert curvature * P.clip_t / 2 < 0.02
    assert 10.0 <= P.clip_force <= 60.0                       # N: holds, still fits by hand


# ------------------------------------------------------------------ R9 minimum plastic
def test_r9_plastic_budget(parts):
    n_clip = len(M.latch_sites(P))
    vol = sum(v.volume * (n_clip if k == "clip" else 1) for k, v in parts.items()) / 1000
    assert vol <= 215.0, f"{vol:.0f} cm3 of plastic"
    box = parts["tub"].volume + parts["cover"].volume
    skin = (2 * M.profile(P).area * P.back_t + M.cord_length(P) * P.depth * P.wall)
    assert box <= 1.25 * skin, "more than 25 % of the box is not skin"


def test_r9_constant_wall_and_tight_padding():
    assert P.pad_r <= 4.0 and P.pad_ax <= 2.0
    assert P.wall >= 1.2 and P.back_t >= 1.2 and P.cover_t >= 1.2 and P.rib_t >= 1.2
    wall = M.ring(P, P.wall, 0)
    assert_min_feature_width(wall, P.wall - 0.05)
    assert wall.area == pytest.approx(M.cord_length(P) * P.wall, rel=0.01)   # same wall all round


# ------------------------------------------------------------------ R10 shape
def test_r10_round_top_flat_bottom():
    out = M.profile(P, P.wall)
    flat = [e for e in out.edges() if e.length > 50 and abs(e.center().Y + P.r_in + P.wall) < 1e-6]
    assert len(flat) == 1 and flat[0].length == pytest.approx(2 * (P.r_in - P.corner_r))
    assert flat[0].length >= 100.0
    # upper half is a semicircle round the spool axis
    half = out & Pos(0, 200) * M.Rectangle(600, 400)
    assert half.area == pytest.approx(math.pi * (P.r_in + P.wall) ** 2 / 2, rel=1e-4)


def test_r10_assembly_stands_on_its_flat_bottom():
    asm = M.assembly(P)
    bb = asm["tub"].bounding_box()
    assert bb.min.Z == pytest.approx(0.0, abs=1e-6)
    for k, v in asm.items():                                 # only the tub's skids touch the table
        if k != "tub":
            assert v.bounding_box().min.Z >= 0.5, f"{k} reaches the table"
    assert bb.max.Y == pytest.approx(0.0, abs=1e-6)          # back face at Y = 0
    cb = asm["cover"].bounding_box()
    assert cb.min.Y < bb.min.Y                               # cover on the viewer's side
    assert asm["ref_spool"].bounding_box().min.Z > 0


# ------------------------------------------------------------------ R11 printability
@pytest.mark.parametrize("name", ["tub", "cover", "clip", "cartridge", "cartridge_lid"])
def test_r11_valid_watertight_single_body_on_bed(parts, name):
    part = parts[name]
    assert_valid_solid(part)
    assert_watertight(part)
    assert_single_body(part)
    assert_fits_bed(part)
    x, y, _ = bbox(part)
    assert max(x, y) <= 215.0, "no room for a skirt"
    assert part.bounding_box().min.Z == pytest.approx(0.0, abs=1e-6)


# unsupported area allowed per part: bridges and roofs of small horizontal holes only
_BRIDGES = len(M.latch_sites(P)) * P.catch_window * P.catch_proud     # catch hook faces
_PORT_ROOFS = 90.0                                                    # two horizontal holes
OVERHANG_BUDGET = {"tub": _BRIDGES + _PORT_ROOFS, "cover": 1.0, "clip": 1.0,
                   "cartridge": 95.0, "cartridge_lid": 1.0}


@pytest.mark.parametrize("name", list(OVERHANG_BUDGET))
def test_r11_support_free(parts, name):
    """Faces steeper than 45 deg overhang, off the bed, must be bridges / small holes."""
    m = to_trimesh(parts[name], tolerance=0.02, angular_tolerance=0.1)
    down = m.face_normals[:, 2] < -math.cos(math.radians(43))
    off_bed = m.triangles_center[:, 2] > 0.05
    area = float(m.area_faces[down & off_bed].sum())
    assert area <= OVERHANG_BUDGET[name], f"{name}: {area:.0f} mm2 of unsupported overhang"


def test_r11_bridges_are_short():
    # the only flat overhangs: catch hook faces and cartridge slot tops (both bridges)
    assert P.catch_window <= 10.0 and P.cart_slot_w <= 10.0
    # horizontal holes of the port are small enough to print without support
    assert P.insert_hole_d <= 10.0


def test_r11_front_view_sketch_printable_features():
    s = M.sketches(P)["front_elevation"]
    assert s.area > 0
    bb = s.bounding_box().size
    assert (bb.X, bb.Y) == pytest.approx((2 * (P.r_in + P.wall),) * 2)


def test_parts_do_not_collide(placed, ref):
    printed = {k: v for k, v in placed.items() if not k.startswith("clip")}
    for (an, a), (bn, b) in itertools.combinations(printed.items(), 2):
        assert _ivol(a, b) < EPS, f"{an} collides with {bn}"
    for (pn, pp), (rn, r) in itertools.product(printed.items(), ref.items()):
        assert _ivol(pp, r) < EPS, f"{pn} collides with {rn}"
