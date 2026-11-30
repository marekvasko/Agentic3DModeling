"""Publish built models to the model registry (``registry_server/``).

Usage (after ``python -m tools.build``; standard library only, so CI needs no ``uv sync``):

    REGISTRY_URL=https://models-3d-registry.spis-ai.com REGISTRY_TOKEN=... \
        python -m tools.publish [<model>...] [--commit SHA] [--ref BRANCH] [--pr N] [--tag vX]

Each model becomes one registry version tagged by the git commit: everything under
``exports/<model>/`` plus ``renders/<model>/`` (as ``renders/``) is uploaded as one
tar.gz. Without model names every model found in ``exports/`` is published.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import tarfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _git(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True,
                              text=True).stdout.strip() or None
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def pack(model: str, exports: Path, renders: Path) -> bytes:
    """tar.gz of one model: exports at the archive root, renders under ``renders/``."""
    src = exports / model
    if not src.is_dir():
        raise FileNotFoundError(f"{src} not found - run `python -m tools.build {model}` first")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for base, prefix in ((src, ""), (renders / model, "renders/")):
            for f in sorted(base.rglob("*")) if base.is_dir() else []:
                if f.is_file():
                    tar.add(f, arcname=prefix + f.relative_to(base).as_posix())
    return buf.getvalue()


def publish(url: str, token: str, model: str, commit: str, payload: bytes, meta: dict) -> str:
    """Upload one version; returns the URL of its page in the registry."""
    query = urllib.parse.urlencode({k: v for k, v in meta.items() if v})
    req = urllib.request.Request(
        f"{url}/api/models/{model}/versions/{commit}?{query}", data=payload, method="PUT",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/gzip",
                 "User-Agent": "agentic-3d-modeling-publish"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return url + json.load(resp)["url"]
    except urllib.error.HTTPError as e:
        raise SystemExit(f"publish {model}@{commit[:10]} failed: HTTP {e.code} "
                         f"{e.read().decode(errors='replace')[:300]}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise SystemExit(f"publish {model}@{commit[:10]} failed: cannot reach {url}: {e}") from e


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("models", nargs="*")
    ap.add_argument("--url", default=os.environ.get("REGISTRY_URL", ""))
    ap.add_argument("--exports", type=Path, default=ROOT / "exports")
    ap.add_argument("--renders", type=Path, default=ROOT / "renders")
    ap.add_argument("--commit", help="full commit sha (default: git HEAD)")
    ap.add_argument("--ref", help="branch name (default: current branch)")
    ap.add_argument("--pr", help="pull request number")
    ap.add_argument("--tag", help="release tag, usable as version alias in URLs")
    ap.add_argument("--message", help="commit subject (default: from git)")
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY"))
    ap.add_argument("--run-url")
    ap.add_argument("--github-output", default=os.environ.get("GITHUB_OUTPUT"))
    ap.add_argument("--summary", default=os.environ.get("GITHUB_STEP_SUMMARY"))
    a = ap.parse_args()

    url, token = a.url.rstrip("/"), os.environ.get("REGISTRY_TOKEN", "")
    if not url or not token:
        raise SystemExit("REGISTRY_URL (or --url) and REGISTRY_TOKEN must be set")
    commit = a.commit or _git("rev-parse", "HEAD")
    if not commit or len(commit) != 40:
        raise SystemExit("--commit must be a full 40-character sha")
    meta = {
        # --ref "" means "no branch" (tag builds); only fall back to git when not given
        "ref": a.ref if a.ref is not None else _git("rev-parse", "--abbrev-ref", "HEAD"),
        "pr": a.pr, "tag": a.tag, "repo": a.repo, "run_url": a.run_url,
        "message": (a.message or _git("log", "-1", "--format=%s", commit) or "")[:300],
        "committed_at": _git("log", "-1", "--format=%cI", commit),
    }
    models = a.models or sorted(p.name for p in a.exports.iterdir() if p.is_dir())
    if not models:
        raise SystemExit(f"nothing to publish in {a.exports}")

    pages = {}
    for m in models:
        payload = pack(m, a.exports, a.renders)
        pages[m] = publish(url, token, m, commit, payload, meta)
        print(f"[publish] {m}@{commit[:10]} ({len(payload) / 1e6:.1f} MB) -> {pages[m]}")

    # One model: link straight to it; several: the registry filtered to this commit.
    landing = next(iter(pages.values())) if len(pages) == 1 else f"{url}/?commit={commit}"
    if a.github_output:
        with open(a.github_output, "a") as fh:
            fh.write(f"url={landing}\n")
    if a.summary:
        with open(a.summary, "a") as fh:
            fh.write(f"### Model registry — `{commit[:10]}`\n\n| Model | View | Download |\n|---|---|---|\n")
            for m, page in pages.items():
                fh.write(f"| `{m}` | [3D view]({page}) | [zip]({url}/files/{m}/{commit}.zip) |\n")


if __name__ == "__main__":
    sys.exit(main())
