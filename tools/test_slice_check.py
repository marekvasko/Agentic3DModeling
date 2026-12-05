"""tools/slice_check.py and slicer/orca_cli.py.

The pure parts run everywhere. The Docker tests slice small shapes and run only where
the slicer image exists (``docker build -t agentic3d/orca-slicer:2.5.3 slicer/``). CI
does not build it, so they skip there.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from tools import slice_check as sc

ROOT = Path(__file__).resolve().parent.parent


def _orca_cli():
    spec = importlib.util.spec_from_file_location("orca_cli", ROOT / "slicer" / "orca_cli.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --- pure ------------------------------------------------------------------------------


def test_ranges_merge_close_heights():
    assert sc._ranges([0.2, 0.4, 0.6, 3.0, 3.36, 10.0], 1.0) == [(0.2, 0.6), (3.0, 3.36), (10.0, 10.0)]
    assert sc._ranges([], 1.0) == []


def test_off_bed_features(tmp_path):
    g = tmp_path / "plate_1.gcode"
    g.write_text(
        ";TYPE:Skirt\nG1 X10 Y-2.5 E1\nG1 X12 Y222 E1\n"
        ";TYPE:Outer wall\nG1 X50 Y50 E1\nG1 X60 E1\n"
        "G0 X-5 Y-5\n"  # travel outside the bed is not an extrusion
    )
    assert sc.off_bed_features(g) == {"Skirt": [10.0, 12.0, -2.5, 222.0]}


def test_flatten_merges_inheritance_chain(tmp_path):
    oc = _orca_cli()
    sysdir = tmp_path / "system"
    (sysdir / "Vendor" / "process").mkdir(parents=True)
    (sysdir / "OrcaFilamentLibrary" / "filament").mkdir(parents=True)
    base = {"name": "base", "layer_height": "0.2", "wall_loops": "2", "setting_id": "x"}
    child = {"name": "child", "inherits": "base", "wall_loops": "3", "instantiation": "true"}
    (sysdir / "Vendor" / "process" / "base.json").write_text(json.dumps(base))
    (sysdir / "Vendor" / "process" / "child.json").write_text(json.dumps(child))
    lib = {"name": "Generic PLA @System", "nozzle_temperature": ["210"]}
    (sysdir / "OrcaFilamentLibrary" / "filament" / "pla.json").write_text(json.dumps(lib))
    index = oc._index(sysdir)

    user = {"type": "process", "name": "mine", "inherits": "child", "enable_support": "1"}
    flat = oc.flatten(user, index)
    assert flat == {"name": "mine", "type": "process", "layer_height": "0.2",
                    "wall_loops": "3", "enable_support": "1", "from": "User"}
    assert oc.flatten({"name": "f", "inherits": "Generic PLA @System"}, index)[
        "nozzle_temperature"] == ["210"]
    with pytest.raises(SystemExit, match="unknown parent"):
        oc.flatten({"name": "x", "inherits": "nope"}, index)


def test_committed_profiles_inherit_stock_presets():
    for f in (ROOT / "slicer" / "profiles").glob("*.json"):
        data = json.loads(f.read_text())
        assert data["type"] in {"machine", "process", "filament"}, f
        assert data.get("inherits"), f"{f.name} must inherit a stock preset"


# --- docker ----------------------------------------------------------------------------


def _have_image() -> bool:
    return shutil.which("docker") is not None and sc.image_exists()


docker = pytest.mark.skipif(not _have_image(), reason=f"slicer image {sc.IMAGE} not built")


def _stl(tmp_path: Path, name: str, shape) -> Path:
    from build123d import export_stl

    path = tmp_path / name / f"{name}.stl"
    path.parent.mkdir(parents=True)
    export_stl(shape, str(path))
    return path


@docker
def test_flat_block_passes(tmp_path):
    from build123d import Align, Box

    stl = _stl(tmp_path, "block", Box(20, 20, 5, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    rep = sc.check_part("t", "block", stl, {})
    assert rep.ok, rep.errors
    assert rep.support_mm3 == 0 and rep.layers == 25 and rep.filament_g > 0


@docker
def test_mushroom_reports_floating_cantilever(tmp_path):
    from build123d import Align, Cylinder, Pos

    a = (Align.CENTER, Align.CENTER, Align.MIN)
    shape = Cylinder(5, 20, align=a) + Pos(0, 0, 20) * Cylinder(25, 3, align=a)
    stl = _stl(tmp_path, "mushroom", shape)
    rep = sc.check_part("t", "mushroom", stl, {})
    assert not rep.ok
    assert any("floating cantilever" in e for e in rep.errors), rep.errors
    assert rep.support_mm3 > 0 and rep.support_z_ranges[-1][1] >= 19

    # the same part declared as printed on supports passes, within its limit
    ok = sc.check_part("t", "mushroom", stl, {"parts": {"mushroom": {"supports": True}}})
    assert ok.ok, ok.errors
    capped = {"parts": {"mushroom": {"supports": True, "max_support_mm3": 1}}}
    assert not sc.check_part("t", "mushroom", stl, capped).ok


@docker
def test_part_larger_than_bed_fails(tmp_path):
    from build123d import Align, Box

    stl = _stl(tmp_path, "plank", Box(240, 30, 5, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    rep = sc.check_part("t", "plank", stl, {})
    assert not rep.ok and any("print volume" in e for e in rep.errors), rep.errors


def test_docker_cli_missing_is_reported(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _: None)
    with pytest.raises(SystemExit, match="docker not found"):
        sc._docker()


def test_image_tag_matches_dockerfile():
    text = (ROOT / "slicer" / "Dockerfile").read_text()
    assert f"ARG ORCA_VERSION={sc.ORCA_VERSION}" in text
