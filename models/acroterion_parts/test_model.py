"""Requirement-traced tests for acroterion_parts (IDs refer to REQUIREMENTS.md)."""
import json
import math
from pathlib import Path

import pytest
from build123d import Edge, Plane, Sketch, mirror

from tools.checks import (
    assert_fits_bed,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
)
from tools.registry import load_model
from tools.sketch import import_reference, section_2d

M = load_model("acroterion_parts")
P = M.Params()
HERE = Path(__file__).parent
FIT = json.loads((HERE / "references" / "parts_fit.json").read_text())
TRACE = HERE.parent / "kallax_acroterion_door" / "references" / "acroterion_outline.dxf"


@pytest.fixture(scope="module")
def parts():
    return M.parts(P)


@pytest.fixture(scope="module")
def assembly():
    return M.assembly(P)


@pytest.fixture(scope="module")
def trace():
    """The traced silhouette and its mirror image: the parts are fitted to both halves
    averaged (the trace is not symmetric), so they are checked against both."""
    faces = [f if f.normal_at().Z > 0 else -f for f in import_reference(TRACE).faces()]
    return Sketch() + faces + [mirror(f, Plane.YZ) for f in faces]


# --- R1: the parts are the fit ------------------------------------------------------------
def test_r1_params_are_the_fit():
    """The Params equal fit_parts.py's numbers (parts_fit.json)."""
    for name, f in FIT["volutes"].items():
        v = getattr(P, name)
        assert (v.r0, v.b, v.turns, v.w_k, v.w_0, v.theta0) == pytest.approx(
            (f["r0"], f["b"], f["turns"], f["w_k"], f["w_0"], f["theta0"]), abs=1e-9), name
        assert v.centre == pytest.approx(tuple(f["centre"])) and v.hand == f["hand"], name
        assert [c for q in f["run_in"] for c in q] == pytest.approx(
            [c for q in v.run_in for c in q]), name
    for name, f in FIT["bands"].items():
        b = getattr(P, name)
        assert [c for q in f["pts"] for c in q] == pytest.approx([c for q in b.pts for c in q]), name
        assert b.w == pytest.approx((f["w"][0], f["w"][-1])), name


def test_r1_the_fit_is_close():
    """The volutes are log spirals within 0.5 mm rms of the measured centre lines, the
    bands' curves within 3 mm of theirs."""
    for name, f in FIT["volutes"].items():
        assert f["rms"] <= 0.5 and f["max"] <= 2.0, name
    for name, f in FIT["bands"].items():
        assert f["dev_max"] <= 3.0, name


@pytest.mark.parametrize("name", sorted(M.PARTS))
def test_r1_footprint_inside_the_trace(assembly, trace, name):
    """Each part stands on the traced silhouette (either half's): at least 90 % of
    its footprint."""
    for key, part in assembly.items():
        if key == name or key.rsplit("_", 1)[0] == name:
            foot = section_2d(part, Plane.XY.offset(P.wall_h / 2))
            inside = foot & trace
            assert inside.area >= 0.9 * foot.area, (key, inside.area / foot.area)


# --- R2: U section on a flat back -----------------------------------------------------------
@pytest.mark.parametrize("name", sorted(M.PARTS))
def test_r2_each_part_one_valid_body_on_a_flat_back(parts, name):
    part = parts[name]
    assert_valid_solid(part)
    assert_single_body(part)
    bb = part.bounding_box()
    assert bb.min.Z == pytest.approx(0, abs=1e-6)
    assert bb.max.Z == pytest.approx(P.top_h, abs=0.02)


@pytest.mark.parametrize("name", sorted(M.PARTS))
def test_r2_sides_vertical_up_to_the_wall(parts, name):
    """The footprint is the same just above the back and just below wall_h."""
    part = parts[name]
    lo = section_2d(part, Plane.XY.offset(0.1)).area
    hi = section_2d(part, Plane.XY.offset(P.wall_h - 0.1)).area
    assert hi == pytest.approx(lo, rel=2e-3)


def _top(part, x, y):
    hit = part.intersect(Edge.make_line((x, y, -1), (x, y, P.top_h + 1)))
    zs = [] if hit is None else [v.Z for v in hit.vertices()]
    return max(zs) if zs else None


@pytest.mark.parametrize("name", ["lower_stem", "stalk", "arch", "inner_arm", "top_arc"])
def test_r2_u_profile_of_the_bands(name):
    """Across the middle of a band: the crest (top_h) on its centre line, lower
    towards its sides (a half ellipse: wall_h + 0.6 x the rise at 0.8 of the
    half-width)."""
    b = getattr(P, name)
    part = M.band(P, b)
    (x0, y0), (x1, y1) = b.pts[len(b.pts) // 2 - 1], b.pts[len(b.pts) // 2 + 1]
    cx, cy = b.pts[len(b.pts) // 2]
    ln = math.hypot(x1 - x0, y1 - y0)
    nx, ny = -(y1 - y0) / ln, (x1 - x0) / ln
    half = (b.w[0] + b.w[1]) / 4
    assert _top(part, cx, cy) == pytest.approx(P.top_h, abs=0.1)
    want = P.wall_h + (P.top_h - P.wall_h) * 0.6
    for s in (1, -1):
        assert _top(part, cx + s * 0.8 * half * nx, cy + s * 0.8 * half * ny) == pytest.approx(
            want, abs=0.6)


# --- R3: printable ------------------------------------------------------------------------------
def test_r3_bands_wide_enough():
    """Every band and volute is at least 1.2 mm wide (minimum wall), to its eye."""
    for name in FIT["bands"]:
        assert min(getattr(P, name).w) >= 1.2, name
    for name in FIT["volutes"]:
        v = getattr(P, name)
        assert v.w_k * M.end_radius(v) + v.w_0 >= 1.2, name


@pytest.mark.parametrize("name", sorted(M.PARTS))
def test_r3_test_prints(name):
    part = M.build(P)[name]
    assert_watertight(part)
    assert_fits_bed(part)


def test_r3_assembly_mirrors_the_halves(assembly):
    assert set(assembly) == {f"{n}_{s}" for n in M.PARTS if n not in M.WHOLE for s in "lr"} | M.WHOLE
    for n in M.PARTS:
        if n not in M.WHOLE:
            a, b = assembly[f"{n}_l"].bounding_box(), assembly[f"{n}_r"].bounding_box()
            assert a.min.X == pytest.approx(-b.max.X, abs=1e-6)
