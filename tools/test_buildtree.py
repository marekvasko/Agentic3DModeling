"""Build tree capture (tools/buildtree.py): what a model's build() did, step by step."""
from __future__ import annotations

import importlib.util
import json
import sys
import textwrap

import pytest

from tools.buildtree import trace_build

MODEL = """
    from functools import lru_cache
    from build123d import (Align, Axis, Box, Circle, Cylinder, Face, Part, Plane, Pos, Rot,
                           extrude, fillet)

    def margin(x):                       # no geometry: not in the tree
        return x + 1

    def _hole(d, h):
        return Rot(90, 0, 0) * Cylinder(d / 2, h)

    @lru_cache
    def blank(w):
        return Box(w, 20, 4, align=Align.MIN)

    def plate(w):
        part = blank(w) + Pos(0, 0, 4) * Box(w, 4, margin(9), align=Align.MIN)
        part = fillet(part.edges().filter_by(Axis.X).sort_by(Axis.Z)[-1:], 1)
        for x in (5, 15):
            part -= Pos(x, 10, 0) * _hole(3, 50)     # screw
        return part

    def knob():
        return extrude(Circle(4), 6)

    def build():
        return {"plate": plate(20), "knob": knob(), "spare": blank(20)}

    def gathered():
        part = Part()                                # empty start: nothing to show, no error
        for x in (0, 5):
            part += Pos(x, 0, 0) * Box(1, 1, 1)
        return part

    def stood_up():
        return Plane.XZ * Box(1, 2, 3)               # Shape.__rmul__: the reflected operator

    def moved():
        return Box(1, 1, 1).move(Pos(5, 0, 0))

    def row():
        for i in range(2):
            yield Pos(i * 10, 0, 0) * Box(1, 1, 1)

    def rows():
        return list(row())

    def tolerant():
        try:
            Part(1, 2, 3, 4, 5, 6)                   # a constructor that raises
        except Exception:
            pass
        try:
            fillet(Box(1, 1, 1).edges(), 5)          # an operation that raises
        except Exception:
            pass
        return Face.make_rect(4, 5)

    def nest(n):
        return Box(1, 1, 1) if n == 0 else nest(n - 1)

    def busy():
        for i in range(300):
            margin(i)
        return {"a": Box(1, 1, 1), "b": (Box(2, 2, 2) + Pos(5, 0, 0) * Box(1, 1, 1)).solids()[0]}

    def huge(n=10 ** 5000, text="x" * 100000):
        return Box(1, 1, 1)

    def broken():
        Box(1, 1, 1)
        raise RuntimeError("boom")

    def patterned():
        from build123d import GridLocations, Locations
        part = Box(40, 20, 2)
        part -= Pos(0, 5, 0) * GridLocations(10, 0, 3, 1) * Box(2, 4, 6)
        pegs = Locations((-15, -6, 2), (15, -6, 2)) * Cylinder(1, 2)
        return {"plate": part + pegs}
"""


@pytest.fixture
def model(tmp_path):
    path = tmp_path / "models" / "demo" / "model.py"
    path.parent.mkdir(parents=True)
    path.write_text(textwrap.dedent(MODEL))
    spec = importlib.util.spec_from_file_location("buildtree_demo_model", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, tmp_path / "models"


def flat(node, depth=0):
    yield depth, node
    for child in node.get("children", []):
        yield from flat(child, depth + 1)


def test_tree_follows_the_evaluation_order(model):
    mod, root = model
    parts, tree, _ = trace_build(mod.build, [root])
    assert set(parts) == {"plate", "knob", "spare"}      # build()'s own result, untouched
    json.dumps(tree)                                     # plain data
    nodes = list(flat(tree["root"]))
    assert [n["id"] for _, n in nodes] == list(range(len(nodes)))
    assert [(d, n["name"]) for d, n in nodes] == [
        (0, "build"),
        (1, "plate"),
        (2, "blank"), (3, "Box"),
        (2, "Box"), (2, "place"), (2, "fuse"), (2, "fillet"),
        (2, "_hole"), (3, "Cylinder"), (3, "place"), (2, "place"), (2, "cut"),
        (2, "_hole"), (3, "Cylinder"), (3, "place"), (2, "place"), (2, "cut"),
        (1, "knob"), (2, "Circle"), (2, "extrude"),
    ]   # margin() made no geometry; the cached blank(20) of "spare" did not run again
    assert tree["steps"] == sum(n["kind"] != "function" for _, n in nodes) == 15
    assert not tree["truncated"]


def test_nodes_describe_the_call(model):
    mod, root = model
    _, tree, _ = trace_build(mod.build, [root])
    by_name: dict[str, list[dict]] = {}
    for _, n in flat(tree["root"]):
        by_name.setdefault(n["name"], []).append(n)

    box = by_name["Box"][0]
    assert box["kind"] == "create" and box["file"] == "models/demo/model.py"
    assert box["args"] == "length=20, width=20, height=4, align=MIN"     # defaults left out
    assert box["src"] == "return Box(w, 20, 4, align=Align.MIN)"
    assert box["result"] == {"type": "Box", "bbox": [20.0, 20.0, 4.0], "volume": 1600.0}
    assert by_name["Circle"][0]["result"]["area"] == pytest.approx(50.27, abs=0.01)

    assert by_name["place"][0]["kind"] == "transform"
    assert by_name["place"][0]["args"] == "Pos(0, 0, 4)"
    assert by_name["place"][1]["args"] == "Rot(90, 0, 0)"
    cut = by_name["cut"][0]
    assert cut["kind"] == "boolean" and cut["src"].endswith("# screw")
    lines = textwrap.dedent(MODEL).splitlines()
    assert lines[cut["line"] - 1].strip() == cut["src"]

    plate = by_name["plate"][0]
    assert plate["kind"] == "function" and plate["args"] == "w=20"
    assert lines[plate["line"] - 1] == "def plate(w):"
    assert lines[by_name["blank"][0]["line"] - 1] == "def blank(w):"      # not its decorator
    assert plate["result"]["type"] == "Part" and plate["ms"] >= by_name["fillet"][0]["ms"] > 0


def test_steps_link_to_the_steps_that_made_their_inputs(model):
    mod, root = model
    _, tree, _ = trace_build(mod.build, [root])
    nodes = {n["id"]: n for _, n in flat(tree["root"])}
    name = {i: n["name"] for i, n in nodes.items()}
    fuse = next(n for n in nodes.values() if n["name"] == "fuse")
    assert [name[i] for i in fuse["inputs"]] == ["Box", "place"]     # left, right
    assert name[fuse["target"]] == "Box"
    fillet_ = next(n for n in nodes.values() if n["name"] == "fillet")
    assert fillet_["inputs"] == [fuse["id"]]            # via the edges picked from the part
    assert fillet_["target"] == fuse["id"]
    cuts = [n for n in nodes.values() if n["name"] == "cut"]
    assert cuts[0]["inputs"] == [fillet_["id"], cuts[0]["id"] - 1]   # what is cut, then the tool
    assert cuts[0]["target"] == fillet_["id"] and cuts[1]["target"] == cuts[0]["id"]
    extrude = next(n for n in nodes.values() if n["name"] == "extrude")
    assert name[extrude["target"]] == "Circle"
    assert all("target" not in n for n in nodes.values() if n["kind"] in ("create", "function"))
    for n in nodes.values():                            # a target is always one of the inputs
        assert n.get("target", -1) in [*n.get("inputs", []), -1]


def test_place_steps_carry_the_placement(model):
    mod, root = model
    _, tree, _ = trace_build(mod.build, [root])
    places = [n for _, n in flat(tree["root"]) if n["name"] == "place"]
    assert places[0]["placement"] == {"position": [0, 0, 4], "rotation": [0, 0, 0]}
    assert places[1]["placement"]["rotation"] == pytest.approx([90, 0, 0])
    assert places[2]["placement"]["position"] == [5, 10, 0]
    assert all(n["inputs"] == [n["target"]] for n in places)


def test_a_location_pattern_is_one_step_linked_to_what_uses_it(model):
    mod, root = model
    parts, tree, shapes = trace_build(mod.patterned, [root])
    nodes = [n for _, n in flat(tree["root"])]
    assert [n["name"] for n in nodes] == [
        "patterned", "Box", "Box", "pattern", "cut", "Cylinder", "pattern", "fuse"]
    slots, cut, pegs, fuse = nodes[3], nodes[4], nodes[6], nodes[7]
    assert (slots["kind"], slots["count"], slots["args"]) == ("transform", 3, "3 locations")
    assert slots["inputs"] == [2] and slots["target"] == 2 and "placement" not in slots
    assert slots["result"]["volume"] == pytest.approx(3 * 2 * 4 * 6)
    assert cut["inputs"] == [1, 3] and cut["target"] == 1       # the copies are the tool
    assert pegs["count"] == 2 and fuse["inputs"] == [4, 6]
    assert tree["parts"]["plate"] == {"result": 7, "nodes": list(range(8))}
    assert len(shapes[3].solids()) == 3                         # all copies, for the step view
    assert "count" not in cut and parts["plate"].is_valid


def test_reflected_operator_is_read_left_to_right(model):
    mod, root = model
    _, tree, _ = trace_build(mod.stood_up, [root])
    nodes = [n for _, n in flat(tree["root"])]
    assert [n["name"] for n in nodes] == ["stood_up", "Box", "place"]
    place = nodes[2]
    assert place["kind"] == "transform" and place["args"] == "Plane"
    assert place["inputs"] == [1] and place["target"] == 1
    assert place["placement"]["position"] == [0, 0, 0]
    assert place["result"]["bbox"] == [1.0, 3.0, 2.0]


def test_functions_name_the_step_that_made_their_result(model):
    mod, root = model
    _, tree, _ = trace_build(mod.build, [root])
    nodes = {n["id"]: n for _, n in flat(tree["root"])}
    by_name = {n["name"]: n for n in reversed(list(nodes.values()))}    # first of each name
    assert "output" not in by_name["build"]                          # returned a dict
    assert nodes[by_name["blank"]["output"]]["name"] == "Box"
    assert nodes[by_name["knob"]["output"]]["name"] == "extrude"
    last_cut = [n for n in nodes.values() if n["name"] == "cut"][-1]
    assert by_name["plate"]["output"] == last_cut["id"]
    assert all("output" not in n for n in nodes.values() if n["kind"] != "function")


def test_shapes_of_the_steps_are_returned(model):
    mod, root = model
    parts, tree, shapes = trace_build(mod.build, [root])
    steps = {n["id"]: n for _, n in flat(tree["root"]) if n["kind"] != "function"}
    assert set(shapes) == set(steps)
    for i, shape in shapes.items():
        assert type(shape).__name__ == steps[i]["result"]["type"]
    assert shapes[tree["parts"]["plate"]["result"]] is parts["plate"]
    assert shapes[tree["parts"]["knob"]["result"]] is parts["knob"]

    # a shape changed in place belongs to the step that changed it last
    result, tree, shapes = trace_build(mod.moved, [root])
    assert [n["name"] for _, n in flat(tree["root"])] == ["moved", "Box", "move"]
    assert set(shapes) == {2} and shapes[2] is result


def test_parts_list_the_nodes_each_part_is_made_of(model):
    mod, root = model
    _, tree, _ = trace_build(mod.build, [root])
    nodes = {n["id"]: n for _, n in flat(tree["root"])}
    names = {part: [nodes[i]["name"] for i in p["nodes"]] for part, p in tree["parts"].items()}
    assert all(set(p) == {"result", "nodes"} and p["result"] in p["nodes"]
               for p in tree["parts"].values())
    assert [nodes[tree["parts"][p]["result"]]["name"] for p in ("plate", "knob", "spare")] == \
        ["cut", "extrude", "Box"]
    assert names["knob"] == ["build", "knob", "Circle", "extrude"]
    assert names["spare"] == ["build", "plate", "blank", "Box"]     # where it was made
    assert len(names["plate"]) == 18 and "knob" not in names["plate"]


def test_tracing_leaves_no_hook_behind_and_passes_exceptions_on(model):
    mod, root = model
    before = sys.getprofile()
    with pytest.raises(RuntimeError, match="boom"):
        trace_build(mod.broken, [root])
    assert sys.getprofile() is before


def test_generator_steps_keep_their_own_source_line(model):
    mod, root = model
    _, tree, _ = trace_build(mod.rows, [root])
    nodes = [n for _, n in flat(tree["root"])]
    assert [n["name"] for n in nodes] == ["rows", "Box", "place", "Box", "place"]
    assert {n["src"] for n in nodes[1:]} == {"yield Pos(i * 10, 0, 0) * Box(1, 1, 1)"}


def test_failed_calls_leave_no_step_and_classmethods_are_constructors(model):
    mod, root = model
    result, tree, shapes = trace_build(mod.tolerant, [root])
    nodes = [n for _, n in flat(tree["root"])]
    assert [(n["kind"], n["name"]) for n in nodes] == [
        ("function", "tolerant"), ("create", "Box"), ("create", "Face.make_rect")]
    assert nodes[2]["args"] == "width=4, height=5"       # no cls, no default plane
    assert shapes[2] is result and set(shapes) == {1, 2}


def test_an_empty_object_is_no_step_and_does_not_stop_the_capture(model):
    mod, root = model
    result, tree, shapes = trace_build(mod.gathered, [root])
    assert tree is not None                              # ``.wrapped`` of an empty Part asserts
    steps = [(n["kind"], n["name"]) for _, n in flat(tree["root"]) if n["kind"] != "function"]
    assert steps == [("create", "Box"), ("transform", "place"), ("boolean", "fuse")] * 2
    assert shapes[max(shapes)] is result


def test_deep_recursion_is_recorded(model):
    mod, root = model
    _, tree, _ = trace_build(lambda: mod.nest(600), [root])
    depth, node = 0, tree["root"]
    while node.get("children"):
        depth, node = depth + 1, node["children"][0]
    assert depth == 601 and node["name"] == "Box"


def test_calls_without_geometry_do_not_use_up_the_tree(model, monkeypatch):
    mod, root = model
    import tools.buildtree as bt
    monkeypatch.setattr(bt, "MAX_NODES", 50)             # busy() calls margin() 300 times
    _, tree, _ = trace_build(mod.busy, [root])
    assert not tree["truncated"] and tree["steps"] == 5
    assert set(tree["parts"]) == {"a", "b"}              # "b": a solid picked from a step's result
    names = {n["id"]: n["name"] for _, n in flat(tree["root"])}
    assert names[tree["parts"]["b"]["result"]] == "fuse"


def test_odd_arguments_are_shortened_not_fatal(model):
    mod, root = model
    _, tree, _ = trace_build(lambda: mod.huge(10 ** 4999, "y" * 100000), [root])
    assert tree["root"]["name"] == "huge"
    assert tree["root"]["args"].startswith("n=?, text='yyyy") and len(tree["root"]["args"]) < 60


def test_a_profiler_that_was_installed_is_restored(model):
    mod, root = model

    def mine(frame, event, arg):
        pass

    sys.setprofile(mine)
    try:
        trace_build(mod.knob, [root])
        assert sys.getprofile() is mine
    finally:
        sys.setprofile(None)


def test_nothing_recorded_gives_no_tree(model):
    mod, root = model
    assert trace_build(lambda: mod.margin(1), [root]) == (2, None, {})
    assert trace_build(dict, [root]) == ({}, None, {})


def test_a_failing_tracer_does_not_fail_the_build(model, monkeypatch, capsys):
    mod, root = model
    import tools.buildtree as bt
    monkeypatch.setattr(bt.Tracer, "_summary", lambda self, shape: 1 / 0)
    parts, tree, shapes = trace_build(mod.knob, [root])
    assert parts.volume > 0 and tree is None and shapes == {}
    assert "build tree not captured" in capsys.readouterr().out


def test_tree_is_capped(model, monkeypatch):
    mod, root = model
    import tools.buildtree as bt
    monkeypatch.setattr(bt, "MAX_NODES", 5)
    parts, tree, _ = trace_build(mod.build, [root])
    assert set(parts) == {"plate", "knob", "spare"}
    assert tree["truncated"] and len(list(flat(tree["root"]))) <= 6


def test_build_writes_the_tree(tmp_path, monkeypatch):
    import tools.buildtree as bt
    from tools.build import BUILD_TREE, export_model

    (tmp_path / "example_bracket").mkdir()
    with monkeypatch.context() as m:                     # a failed capture: no stale file
        m.setattr(bt.Tracer, "_summary", lambda self, shape: 1 / 0)
        (tmp_path / "example_bracket" / BUILD_TREE).write_text("{}")
        export_model("example_bracket", tmp_path)
        assert not (tmp_path / "example_bracket" / BUILD_TREE).exists()

    export_model("example_bracket", tmp_path)
    tree = json.loads((tmp_path / "example_bracket" / BUILD_TREE).read_text())
    assert tree["root"]["name"] == "build" and tree["root"]["file"] == \
        "models/example_bracket/model.py"
    assert tree["format"] == 1          # the registry page shows no tree for another format
    assert tree["parts"]["bracket"] == {"result": tree["steps"],
                                        "nodes": list(range(tree["steps"] + 1))}
