"""Model discovery.

Every model lives in ``models/<name>/model.py`` and must expose::

    def build(params: Params | None = None) -> dict[str, build123d.Part]

returning one entry per *printable part* (key = part name, used for file names).
Optionally it may expose ``ASSEMBLY`` -> callable returning a dict of
{name: Part} positioned as assembled (used only for renders).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parent.parent
# MODELS_DIR in the environment points the tools at another checkout's models: the model
# registry builds every commit's models with its own copy of these tools.
MODELS_DIR = Path(os.environ.get("MODELS_DIR") or ROOT / "models")


def model_names() -> list[str]:
    return sorted(
        p.name
        for p in MODELS_DIR.iterdir()
        if p.is_dir() and not p.name.startswith(("_", ".")) and (p / "model.py").exists()
    )


def load_model(name: str) -> ModuleType:
    path = MODELS_DIR / name / "model.py"
    spec = importlib.util.spec_from_file_location(f"models.{name}.model", path)
    assert spec and spec.loader
    mod = sys.modules.get(spec.name)
    if mod is not None:
        return mod
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod
