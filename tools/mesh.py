"""Helpers to turn build123d shapes into trimesh meshes for checks and renders."""
from __future__ import annotations

import tempfile
from pathlib import Path

import trimesh
from build123d import Shape, export_stl


def to_trimesh(shape: Shape, tolerance: float = 0.05, angular_tolerance: float = 0.2) -> trimesh.Trimesh:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "m.stl"
        export_stl(shape, str(p), tolerance=tolerance, angular_tolerance=angular_tolerance)
        mesh = trimesh.load_mesh(p, file_type="stl")
    return mesh
