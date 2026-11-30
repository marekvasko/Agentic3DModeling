"""Tell the model registry (``registry_server/``) to take a snapshot of a commit.

This is the *deploy event* CI sends once a commit passed its tests. Nothing is uploaded:
the registry fetches the commit from the repository itself and builds a model from that
snapshot when somebody views or downloads it (docs/registry.md).

Usage (standard library only, so CI needs no ``uv sync``):

    REGISTRY_URL=https://models-3d-registry.spis-ai.com REGISTRY_TOKEN=... \
        python -m tools.sync [<model>...] [--repo URL] [--commit SHA] [--branch NAME]

``<model>...`` are the models the commit affects; each gets a new version in the
registry. Without names (or with ``--changed``) the registry decides: every model whose
sources differ from its newest version on that branch. The commit must be pushed.

``--history`` instead fills the registry from the repository alone: one version for
every commit, on every branch, that changes a model (and for every tag).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _git(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True,
                              text=True).stdout.strip() or None
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def _origin() -> str | None:
    """The https clone URL of ``origin`` (the registry fetches anonymously or by token)."""
    url = _git("remote", "get-url", "origin")
    if url and url.startswith("git@"):          # git@github.com:owner/name.git
        url = "https://" + url[4:].replace(":", "/", 1)
    return url.removesuffix(".git") if url else None


def sync(url: str, token: str, event: dict, endpoint: str = "sync") -> dict:
    """POST the event; returns the registry's answer (models, unchanged, url)."""
    req = urllib.request.Request(
        f"{url}/api/{endpoint}", data=json.dumps(event).encode(), method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "agentic-3d-modeling-sync"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{endpoint} of {event.get('commit', 'history')[:10]} failed: HTTP {e.code} "
                         f"{e.read().decode(errors='replace')[:500]}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise SystemExit(f"{endpoint} failed: cannot reach {url}: {e}") from e


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("models", nargs="*", help="affected models (default: registry decides)")
    ap.add_argument("--url", default=os.environ.get("REGISTRY_URL", ""))
    ap.add_argument("--repo", help="https clone URL (default: git remote origin)")
    ap.add_argument("--commit", help="full commit sha (default: git HEAD)")
    ap.add_argument("--branch", help="branch name (default: current branch; '' for none)")
    ap.add_argument("--pr", help="pull request number")
    ap.add_argument("--tag", help="release tag, usable as version alias in URLs")
    ap.add_argument("--run-url", help="CI run that tested the commit")
    ap.add_argument("--history", action="store_true",
                    help="import every version found in the repository's history instead")
    ap.add_argument("--github-output", default=os.environ.get("GITHUB_OUTPUT"))
    ap.add_argument("--summary", default=os.environ.get("GITHUB_STEP_SUMMARY"))
    a = ap.parse_args(argv)

    url, token = a.url.rstrip("/"), os.environ.get("REGISTRY_TOKEN", "")
    if not url or not token:
        raise SystemExit("REGISTRY_URL (or --url) and REGISTRY_TOKEN must be set")
    if a.history:
        r = sync(url, token, {"repo": a.repo or _origin()}, "import")
        print(f"[import] {r['commits']} commits, {r['added']} new versions, "
              f"models: {', '.join(r['models'])}")
        return
    commit = a.commit or _git("rev-parse", "HEAD")
    if not commit or len(commit) != 40:
        raise SystemExit("--commit must be a full 40-character sha")
    repo = a.repo or _origin()
    if not repo:
        raise SystemExit("--repo is needed: no git remote 'origin' here")
    # --branch "" means "no branch" (tag builds); only fall back to git when not given
    branch = a.branch if a.branch is not None else _git("rev-parse", "--abbrev-ref", "HEAD")
    event = {"repo": repo, "commit": commit, "branch": branch or None,
             "pr": int(a.pr) if a.pr else None, "tag": a.tag or None,
             "run_url": a.run_url or None, "models": a.models or None}
    result = sync(url, token, event)

    print(f"[sync] {commit[:10]} -> {url}{result['url']}")
    for m in result["models"]:
        print(f"[sync]   new version: {m}")
    if a.github_output:
        with open(a.github_output, "a") as fh:
            fh.write(f"url={url}{result['url']}\n")
    if a.summary:
        with open(a.summary, "a") as fh:
            fh.write(f"### Model registry — `{commit[:10]}`\n\n"
                     "Built by the registry from this commit on first view / download.\n\n"
                     "| Model | View | Download |\n|---|---|---|\n")
            for m in result["models"]:
                fh.write(f"| `{m}` | [3D view]({url}/m/{m}/{commit}) "
                         f"| [zip]({url}/files/{m}/{commit}.zip) |\n")


if __name__ == "__main__":
    main()
