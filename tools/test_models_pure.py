"""Model code is pure build123d (AGENTS.md section 2).

The model registry builds every commit with one fixed toolchain, so a ``model.py`` may
import only the standard library, build123d and this repository's own code.
"""
from __future__ import annotations

import ast
import sys

import pytest

from tools.registry import MODELS_DIR, model_names

ALLOWED = {"build123d", "tools", "models"}


def third_party_imports(source: str) -> set[str]:
    roots = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            roots |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".")[0])
    return roots - set(sys.stdlib_module_names) - ALLOWED


def test_detects_foreign_imports():
    assert third_party_imports("import numpy as np\nfrom cadquery import Workplane") == {
        "numpy", "cadquery"}
    assert not third_party_imports("import math\nfrom build123d import Box\nfrom . import x")


@pytest.mark.parametrize("name", model_names())
def test_model_imports_only_build123d(name):
    extra = third_party_imports((MODELS_DIR / name / "model.py").read_text())
    assert not extra, f"models/{name}/model.py imports {sorted(extra)}: only build123d is allowed"
