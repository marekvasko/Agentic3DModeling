"""Viewer scene export (tools/viewer.py) used by the model registry."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from build123d import Box

from tools.viewer import export_viewer


def test_one_scene_per_part_plus_assembly(tmp_path):
    parts = {"lid": Box(10, 10, 2), "body": Box(10, 10, 8)}
    mod = SimpleNamespace(assembly=lambda: {**parts, "ref_glass": Box(8, 8, 1)})
    written = export_viewer(mod, parts, tmp_path / "viewer")
    assert written == {"assembly": "viewer/assembly.json", "lid": "viewer/lid.json",
                       "body": "viewer/body.json"}
    scene = json.loads((tmp_path / "viewer" / "assembly.json").read_text())
    assert set(scene) == {"instances", "shapes"}        # three-cad-viewer instanced format
    by_name = {p["name"]: p for p in scene["shapes"]["parts"]}
    assert set(by_name) == {"lid", "body", "ref_glass"}
    assert by_name["ref_glass"]["alpha"] < 1 and by_name["lid"]["alpha"] == 1
    assert scene["instances"][0]["vertices"]["codec"] == "b64"


def test_assembly_without_printable_parts(tmp_path):
    mod = SimpleNamespace(assembly=lambda: {"ref_board": Box(5, 5, 1)})
    assert export_viewer(mod, {}, tmp_path / "viewer") == {"assembly": "viewer/assembly.json"}


def test_model_without_assembly(tmp_path):
    assert export_viewer(SimpleNamespace(), {"p": Box(1, 1, 1)}, tmp_path / "v") == {"p": "v/p.json"}


def test_part_cannot_take_the_assembly_scene_name(tmp_path):
    with pytest.raises(ValueError, match="reserved"):
        export_viewer(SimpleNamespace(), {"assembly": Box(1, 1, 1)}, tmp_path / "v")
