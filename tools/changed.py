"""Decide which models CI must test and build, based on files changed vs a base ref.

Usage:
    uv run python -m tools.changed --base <git-ref-or-sha> [--github-output FILE]
    uv run python -m tools.changed --all

Rules:
- A model is *changed* when any file under ``models/<name>/`` changed.
  Changed models are tested AND built/exported (STL/STEP/sketches/renders).
- Shared code (``tools/``, ``pyproject.toml``, ``uv.lock``, CI workflow) changing means
  every model could break, so ALL models are *tested*, but only changed models are
  exported. Full rebuilds of every model happen only on release tags (``--all``).
- Invalid/missing base (first push, force-push) falls back to testing everything and
  building nothing extra.
"""
from __future__ import annotations

import argparse
import json
import subprocess

from tools.registry import model_names

SHARED_PREFIXES = ("tools/", "pyproject.toml", "uv.lock", ".github/workflows/")


def changed_files(base: str) -> list[str] | None:
    try:
        out = subprocess.run(
            ["git", "diff", "--name-only", f"{base}...HEAD"],
            check=True, capture_output=True, text=True,
        ).stdout
    except subprocess.CalledProcessError:
        return None
    return [line for line in out.splitlines() if line]


def plan(files: list[str] | None, all_models: list[str]) -> dict:
    if files is None:
        return {"build": [], "test": all_models, "shared": True}
    build = sorted({f.split("/")[1] for f in files
                    if f.startswith("models/") and f.count("/") >= 2} & set(all_models))
    shared = any(f.startswith(SHARED_PREFIXES) for f in files)
    return {"build": build, "test": all_models if shared else build, "shared": shared}


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--base")
    g.add_argument("--all", action="store_true")
    ap.add_argument("--github-output")
    a = ap.parse_args()
    models = model_names()
    p = ({"build": models, "test": models, "shared": True} if a.all
         else plan(changed_files(a.base), models))
    print(json.dumps(p, indent=2))
    if a.github_output:
        test_paths = " ".join(f"models/{m}" for m in p["test"])
        with open(a.github_output, "a") as fh:
            fh.write(f"build={' '.join(p['build'])}\n")
            fh.write(f"test_paths={test_paths}\n")
            fh.write(f"any_build={'true' if p['build'] else 'false'}\n")


if __name__ == "__main__":
    main()
