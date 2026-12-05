"""Ray cast of the STEP head, for tests (numpy, so it lives outside ``model.py``).

    from models.sprite_printhead.surface import surface_x
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from tools.mesh import to_trimesh
from tools.registry import load_model

M = load_model("sprite_printhead")


@lru_cache(maxsize=1)
def _meshes(tip, rx, rz):
    parts = M._step_parts(M.STEP_PATH, tip, rx, rz)
    return {k: to_trimesh(v, tolerance=0.05, angular_tolerance=0.2) for k, v in parts.items()}


def surface_x(points, p=None, skip: tuple[str, ...] = ("30mm_fan_ASM",)):
    """For each (Y, Z): X where a ray from +X first meets the STEP head (-99 = no hit).

    None when the STEP file is absent. Plain numpy, no spatial index: fine for a few
    hundred points."""
    p = p or M.Params()
    if not M.STEP_PATH.exists():
        return None
    g = np.asarray(points, float)
    out = np.full(len(g), -99.0)
    for name, m in _meshes(p.step_nozzle_tip, p.step_rot_x, p.step_rot_z).items():
        if name in skip:
            continue
        tri = m.triangles
        for k in range(0, len(tri), 4000):
            t = tri[k:k + 4000]
            a, v0, v1 = t[:, 0, 1:], t[:, 1, 1:] - t[:, 0, 1:], t[:, 2, 1:] - t[:, 0, 1:]
            den = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]
            ok = np.abs(den) > 1e-12
            t, a, v0, v1, den = t[ok], a[ok], v0[ok], v1[ok], den[ok]
            w = g[:, None, :] - a[None]
            u = (w[..., 0] * v1[None, :, 1] - w[..., 1] * v1[None, :, 0]) / den
            v = (v0[None, :, 0] * w[..., 1] - v0[None, :, 1] * w[..., 0]) / den
            hit = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
            x = t[None, :, 0, 0] + u * (t[None, :, 1, 0] - t[None, :, 0, 0]) + v * (t[None, :, 2, 0] - t[None, :, 0, 0])
            out = np.maximum(out, np.where(hit, x, -99.0).max(axis=1))
    return out
