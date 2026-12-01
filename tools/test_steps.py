"""Step scenes (tools/steps.py): what each step of a build tree kept, removed and added."""
from __future__ import annotations

import gzip
import json
import zipfile

import pytest
from build123d import Box, Circle, Compound, Cylinder, Pos, Rectangle, extrude, fillet

from tools import steps
from tools.buildtree import trace_build
from tools.steps import ARCHIVE, INDEX, STYLES, export_steps, iter_nodes, step_objects, step_scene

W, D, H, HOLE_R = 30.0, 20.0, 10.0, 3.0
HOLE_V = 3.141592653589793 * HOLE_R**2 * H


def node(nid: int, kind: str = "boolean", **more) -> dict:
    return {"id": nid, "kind": kind, "name": kind, **more}


@pytest.fixture
def block():
    return Box(W, D, H)


def test_cut_shows_what_is_gone_and_what_is_left(block):
    tool = Cylinder(HOLE_R, H * 3)
    objs = step_objects(node(3, inputs=[1, 2], target=1), {1: block, 2: tool, 3: block - tool})
    assert set(objs) == {"kept", "removed"}
    assert objs["removed"].volume == pytest.approx(HOLE_V, rel=1e-6)     # not the whole tool
    assert objs["kept"].volume == pytest.approx(W * D * H - HOLE_V, rel=1e-6)


def test_fuse_shows_only_the_new_material(block):
    boss = Pos(0, 0, H / 2) * Cylinder(HOLE_R, H)       # half of it is inside the block
    objs = step_objects(node(3, inputs=[1, 2], target=1), {1: block, 2: boss, 3: block + boss})
    assert set(objs) == {"kept", "added"}
    assert objs["added"].volume == pytest.approx(HOLE_V / 2, rel=1e-6)
    assert objs["kept"].volume == pytest.approx(W * D * H, rel=1e-6)


def test_step_that_removes_and_adds(block):
    moved = Pos(W / 2, 0, 0) * Box(W, D, H)
    objs = step_objects(node(2, "operation", inputs=[1], target=1), {1: block, 2: moved})
    assert set(objs) == {"kept", "removed", "added"}
    for name in objs:
        assert objs[name].volume == pytest.approx(W * D * H / 2, rel=1e-6)


def test_fillet_removes_the_corner(block):
    rounded = fillet(block.edges(), 2)
    objs = step_objects(node(2, "operation", inputs=[1], target=1), {1: block, 2: rounded})
    assert set(objs) == {"kept", "removed"}
    assert objs["removed"].volume == pytest.approx(block.volume - rounded.volume, rel=1e-6)


def test_place_shows_where_the_shape_was(block):
    placed = Pos(50, 0, 0) * block
    objs = step_objects(node(2, "transform", inputs=[1], target=1), {1: block, 2: placed})
    assert objs == {"result": placed, "before": block}


def test_extrude_is_all_new_with_its_sketch_as_before():
    sketch = Circle(4)
    solid = extrude(sketch, 6)
    objs = step_objects(node(2, "operation", inputs=[1], target=1), {1: sketch, 2: solid})
    assert objs == {"added": solid, "before": sketch}


def test_new_object_and_step_without_target(block):
    assert step_objects(node(1, "create", inputs=[]), {1: block}) == {"result": block}
    a, b = Box(1, 1, 1), Pos(5, 0, 0) * Box(1, 1, 1)
    objs = step_objects(node(3, "operation", inputs=[1, 2]), {1: a, 2: b, 3: block})
    assert objs == {"result": block, "input_1": a, "input_2": b}


def test_nothing_to_draw(block):
    assert step_objects(node(7), {}) == {}                      # no shape recorded
    assert step_scene(node(7), {}) is None
    # a target that is the result itself (changed in place) is not compared with itself
    assert step_objects(node(2, inputs=[1], target=2), {2: block}) == {"result": block}


def test_sketch_booleans_are_compared_by_area():
    plate, hole = Rectangle(20, 10), Circle(2)
    objs = step_objects(node(3, inputs=[1, 2], target=1), {1: plate, 2: hole, 3: plate - hole})
    assert set(objs) == {"kept", "removed"}
    assert objs["removed"].area == pytest.approx(3.141592653589793 * 4, rel=1e-6)


def test_step_that_leaves_nothing_shows_all_of_its_target_as_removed(block):
    gone = block - Box(W * 2, D * 2, H * 2)
    assert step_objects(node(3, inputs=[1, 2], target=1), {1: block, 3: gone}) == {"removed": block}
    assert step_objects(node(3, inputs=[]), {3: gone}) == {}          # nothing there to show


@pytest.mark.parametrize("failing", [("cut",), ("intersect",), ("cut", "intersect")])
def test_a_boolean_that_fails_is_not_shown_as_a_difference(block, monkeypatch, failing):
    real = steps._boolean

    def flaky(op, a, b, dim, floor):
        if op in failing:
            raise steps.BooleanFailed("OCCT said no")
        return real(op, a, b, dim, floor)

    monkeypatch.setattr(steps, "_boolean", flaky)
    moved = Pos(W / 2, 0, 0) * Box(W, D, H)                # removes and adds: needs all three
    objs = step_objects(node(2, "operation", inputs=[1], target=1), {1: block, 2: moved})
    assert objs == {"result": moved, "before": block}


def test_boolean_tells_failure_from_no_difference(block):
    assert steps._boolean("cut", block, block, 3, 1e-4) is None        # nothing left: not a failure
    with pytest.raises(steps.BooleanFailed):
        steps._boolean("cut", block, object(), 3, 1e-4)


def test_assembly_compound_is_one_named_object(block):
    pair = Compound(children=[Box(4, 4, 4), Pos(10, 0, 0) * Box(4, 4, 4)])
    alone = step_scene(node(1, "create", inputs=[]), {1: pair})
    assert [p["name"] for p in alone["shapes"]["parts"]] == ["result"]
    placed = Pos(0, 0, 9) * pair
    both = step_scene(node(2, "transform", inputs=[1], target=1), {1: pair, 2: placed})
    assert {p["name"]: p.get("parts") for p in both["shapes"]["parts"]} == {"result": None, "before": None}


def test_scene_is_viewer_data_with_the_step_colours(block):
    tool = Cylinder(HOLE_R, H * 3)
    scene = step_scene(node(3, inputs=[1, 2], target=1), {1: block, 2: tool, 3: block - tool})
    assert set(scene) == {"instances", "shapes"}
    parts = {p["name"]: p for p in scene["shapes"]["parts"]}
    assert set(parts) == {"kept", "removed"}
    assert parts["removed"]["color"] == STYLES["removed"][0]
    assert parts["removed"]["alpha"] == STYLES["removed"][1] < 1 == parts["kept"]["alpha"]
    json.dumps(scene)


MODEL = """
    from build123d import Box, Cylinder, Pos

    def build():
        part = Box(30, 20, 10)
        part -= Pos(5, 0, 0) * Cylinder(3, 30)
        return {"plate": part}
"""


@pytest.fixture
def traced(tmp_path):
    import importlib.util
    import textwrap

    root = tmp_path / "models"
    (root / "demo").mkdir(parents=True)
    path = root / "demo" / "model.py"
    path.write_text(textwrap.dedent(MODEL))
    spec = importlib.util.spec_from_file_location("steps_demo_model", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return trace_build(mod.build, [root])


def test_export_packs_one_scene_per_step(traced, tmp_path):
    out = tmp_path / ARCHIVE
    index = export_steps(traced.tree, traced.shapes, out)
    steps = [n["id"] for n in iter_nodes(traced.tree) if n["kind"] != "function"]
    assert index["steps"] == steps and index["skipped"] == 0 and len(steps) == 4
    assert set(index["boxes"]) == {str(i) for i in steps}
    assert index["boxes"][str(steps[-1])] == [-15, -10, -5, 15, 10, 5]     # the finished plate
    placed = next(n for n in iter_nodes(traced.tree) if n["name"] == "place")
    assert index["boxes"][str(placed["id"])] == [2, -3, -15, 8, 3, 15]       # where it was put
    with zipfile.ZipFile(out) as z:
        assert sorted(z.namelist()) == sorted([INDEX, *(f"{i}.json.gz" for i in steps)])
        assert json.loads(z.read(INDEX)) == index
        cut = next(n for n in iter_nodes(traced.tree) if n["name"] == "cut")
        scene = json.loads(gzip.decompress(z.read(f"{cut['id']}.json.gz")))
        names = {p["name"] for p in scene["shapes"]["parts"]}
    assert names == {"kept", "removed"}
    assert not list(tmp_path.glob("*.tmp"))


def test_export_stops_when_the_time_is_up(traced, tmp_path):
    index = export_steps(traced.tree, traced.shapes, tmp_path / ARCHIVE, budget=-1)
    assert index["steps"] == [] and index["skipped"] == 4
    with zipfile.ZipFile(tmp_path / ARCHIVE) as z:
        assert z.namelist() == [INDEX]


def test_failed_export_leaves_no_file_behind(traced, tmp_path, monkeypatch):
    (tmp_path / ARCHIVE).write_text("the archive of an earlier build")
    monkeypatch.setattr(steps, "result_box", lambda shape: 1 / 0)       # outside the per-step guard
    with pytest.raises(ZeroDivisionError):
        export_steps(traced.tree, traced.shapes, tmp_path / ARCHIVE)
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(ARCHIVE)] == [ARCHIVE]


def test_one_bad_step_does_not_cost_the_others(traced, tmp_path, monkeypatch):
    real = steps.step_scene
    first = next(n["id"] for n in iter_nodes(traced.tree) if n["kind"] != "function")

    def flaky(n, shapes):
        if n["id"] == first:
            raise RuntimeError("boom")
        return real(n, shapes)

    monkeypatch.setattr(steps, "step_scene", flaky)
    index = export_steps(traced.tree, traced.shapes, tmp_path / ARCHIVE)
    assert first not in index["steps"] and len(index["steps"]) == 3 and index["skipped"] == 1
