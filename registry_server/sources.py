"""Where the registry's files come from: git snapshots of the model repository, built
on demand, kept in a file-system cache.

    Repo        bare git repository holding every synced commit (the source snapshots)
    ToolchainBuilder  exports one model from a checkout with the image's toolchain
    Builds      runs builds in the background and stores their output under a cache key

Nothing in the cache is precious: every entry can be rebuilt from the git snapshot.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import zipfile
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import tomllib
from pydantic import TypeAdapter

from registry_server.schemas import (
    MODEL_PATTERN,
    BuildResult,
    FileEntry,
    PartInfo,
    SketchInfo,
    VersionRecord,
)

MODEL_RE = re.compile(MODEL_PATTERN)
# Names end up in URLs, in a shell command the UI offers to copy, and on disk: keep them
# to a boring alphabet. Applies to part / sketch names and every path segment built.
NAME_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")
MANIFEST = TypeAdapter(dict[str, PartInfo | SketchInfo])
SKETCH_PREFIX = "sketch:"   # manifest.json keys of 2D sketches (tools/build.py)
# data of the web viewer, not deliverables
NOT_IN_BUNDLE = ("viewer/", "buildtree.json", "steps.zip")
STEP_SCENES = "steps.zip"   # one viewer scene per build step, <step id>.json (tools/steps.py)
LOG_TAIL = 6000             # characters of build output kept
# What of a commit a build depends on; commits that agree on it share one cache entry
# (a PR head and its squash merge, a release tag, a docs commit). The other input is the
# toolchain of the image (packages + tools/), which Builds adds to the key.
BUILD_INPUTS = ("models",)
CACHE_FORMAT = "v1"         # bump to drop every cached build after a layout change
RETRY_FAILED_AFTER = 600    # seconds until a failed build is tried again on request

# (checkout dir, model name, output dir) -> build log. Must write the model's exports to
# ``<out>/exports/<model>/`` and may write renders to ``<out>/renders/<model>/``.
Builder = Callable[[Path, str, Path], str]


class GitError(RuntimeError):
    pass


class BuildError(RuntimeError):
    pass


def same_repo(a: str, b: str) -> bool:
    def norm(u: str) -> str:
        return u.strip().rstrip("/").removesuffix(".git")
    return norm(a) == norm(b)


class Repo:
    """Bare git repository with one pinned ref per synced commit."""

    def __init__(self, path: Path, url: str = "", git_token: str = "", timeout: int = 300):
        self.path, self.configured, self.timeout = path, url, timeout
        self._auth: list[str] = []
        if git_token:      # private repositories: a token with read access to the contents
            basic = base64.b64encode(f"x-access-token:{git_token}".encode()).decode()
            self._auth = ["-c", f"http.extraHeader=Authorization: Basic {basic}"]
        self._lock = threading.Lock()

    def _git(self, *args: str, text: bool = True):
        env = {"PATH": os.environ.get("PATH", ""), "GIT_TERMINAL_PROMPT": "0",
               "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
        try:
            p = subprocess.run(["git", "--git-dir", str(self.path), *args], env=env, text=text,
                               check=False, capture_output=True, timeout=self.timeout)
        except subprocess.TimeoutExpired as e:
            raise GitError(f"git {args[0]} timed out") from e
        if p.returncode:
            err = p.stderr if text else p.stderr.decode(errors="replace")
            raise GitError(err.strip()[-500:] or f"git {args[0]} failed")
        return p.stdout

    def url(self) -> str | None:
        """The repository this registry tracks: configured, else the first one synced."""
        if self.configured or not (self.path / "HEAD").is_file():
            return self.configured or None
        return self._git("config", "--get", "remote.origin.url").strip()

    def has(self, commit: str) -> bool:
        try:
            self._git("cat-file", "-e", f"{commit}^{{commit}}")
            return True
        except GitError:
            return False

    def fetch(self, commit: str, url: str | None = None) -> None:
        """Make ``commit`` available locally and pin it (a no-op when it already is)."""
        with self._lock:
            url = url or self.url()
            if not url:
                raise GitError("no repository yet: nothing has been synced")
            if not (self.path / "HEAD").is_file():
                self.path.mkdir(parents=True, exist_ok=True)
                self._git("init", "--bare", "--quiet")
                self._git("remote", "add", "origin", url)
            if not self.has(commit):
                self._git(*self._auth, "fetch", "--quiet", "--no-tags", "origin", commit)
            # a ref of its own, so no gc ever drops a snapshot whose branch is gone
            self._git("update-ref", f"refs/snapshots/{commit}", commit)

    def fetch_all(self, url: str | None = None) -> None:
        """Fetch the whole repository: every branch (as ``origin/<name>``) and every tag."""
        with self._lock:
            url = url or self.url()
            if not url:
                raise GitError("no repository yet: set REGISTRY_REPO or sync once")
            if not (self.path / "HEAD").is_file():
                self.path.mkdir(parents=True, exist_ok=True)
                self._git("init", "--bare", "--quiet")
                self._git("remote", "add", "origin", url)
            self._git(*self._auth, "fetch", "--quiet", "--force", "--tags", "origin",
                      "+refs/heads/*:refs/remotes/origin/*")

    def branches(self) -> list[str]:
        out = self._git("for-each-ref", "--format=%(refname)", "refs/remotes/origin/")
        return [r.removeprefix("refs/remotes/origin/") for r in out.splitlines()]

    def tags(self) -> dict[str, str]:
        """``{tag name: commit sha}``."""
        out = self._git("for-each-ref", "--format=%(refname:short) %(objecttype) %(objectname) "
                                        "%(*objectname)", "refs/tags/")
        tags = {}
        for line in out.splitlines():
            name, kind, sha, *peeled = line.split()
            if kind == "commit" or peeled:      # lightweight / annotated tag of a commit
                tags[name] = peeled[0] if peeled else sha
        return tags

    def history(self, revs: str) -> list[tuple[str, datetime, str, set[str]]]:
        """Commits of ``revs`` (a ref or ``a..b``) that touch ``models/``, oldest first:
        (sha, commit date, subject, names of the model directories they change).

        Follows first parents only, so a merged branch counts as the one merge commit.
        """
        out = self._git("log", "--first-parent", "-m", "--reverse", "--name-only",
                        "--format=%x01%H%x00%cI%x00%s", revs, "--", "models/")
        commits = []
        for block in out.split("\x01")[1:]:
            head, *paths = block.strip("\n").split("\n")
            sha, date, subject = head.split("\x00", 2)
            touched = {p.split("/")[1] for p in paths if p.count("/") >= 2}
            commits.append((sha, datetime.fromisoformat(date), subject[:300], touched))
        return commits

    def commit_info(self, commit: str) -> tuple[str, datetime]:
        """(subject, commit date)."""
        date, _, subject = self._git("show", "-s", "--format=%cI%n%s", commit).partition("\n")
        return subject.strip()[:300], datetime.fromisoformat(date.strip())

    def models(self, commit: str) -> dict[str, str]:
        """``{model name: git tree sha of models/<name>}`` for every model in the commit."""
        files = set(self._git("ls-tree", "-r", "--name-only", commit, "models/").splitlines())
        out = {}
        for line in self._git("ls-tree", commit, "models/").splitlines():
            (_, kind, sha), name = line.split("\t")[0].split(), line.split("\t")[1][7:]
            if kind == "tree" and MODEL_RE.fullmatch(name) and f"models/{name}/model.py" in files:
                out[name] = sha
        return out

    def build_key(self, commit: str, model: str) -> str:
        """Cache key of a model's build: the same for commits with the same build inputs."""
        try:
            inputs = self._git("rev-parse", *(f"{commit}:{p}" for p in BUILD_INPUTS))
        except GitError:    # not this repository's layout: one build per commit
            inputs = commit
        return hashlib.sha256(f"{model}\n{inputs}".encode()).hexdigest()[:40]

    def checkout(self, commit: str, dest: Path) -> None:
        """Write the commit's files into ``dest``."""
        tar = self._git("archive", "--format=tar", commit, text=False)
        dest.mkdir(parents=True, exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(tar)) as t:
            t.extractall(dest, filter="data")


def lock_versions(lock: Path) -> dict[str, str]:
    """``{package: version}`` of a ``uv.lock`` ({} if there is none / it is unreadable)."""
    try:
        data = tomllib.loads(lock.read_text())
    except (OSError, ValueError):
        return {}
    return {p["name"]: p["version"] for p in data.get("package", [])
            if isinstance(p, dict) and "name" in p and "version" in p}


class ToolchainBuilder:
    """Export a model with the toolchain that is installed in the registry image.

    The image is built with the Python environment of this repository's ``uv.lock``
    and with a copy of ``tools/`` (registry_server/Dockerfile); at run time the registry
    never installs, updates or syncs anything. A build is ``<toolchain python> -m
    tools.build <model>`` with the image's tools and the checkout's ``models/`` - no
    tests: CI ran them before it asked for the sync. Only the models come from the
    commit, so every version, however old, gets what the current tools export (viewer
    scenes, sketches, renders). Model code needs nothing but build123d and those tools
    (AGENTS.md), so one toolchain builds every commit; where a commit's own ``uv.lock``
    pins other versions than the image has, the build still runs and the differences
    are reported with it.
    """

    def __init__(self, cache: Path, python: str = "", lock: str = "", tools: str = "",
                 timeout: int = 1800):
        self.cache, self.timeout = cache, timeout
        self.python = python or sys.executable
        self.versions = lock_versions(Path(lock)) if lock else {}
        # the directory that holds the ``tools`` package; default: this repository
        self.root = Path(tools) if tools else Path(__file__).resolve().parent.parent
        code = [(f.name, hashlib.sha256(f.read_bytes()).hexdigest())
                for f in sorted((self.root / "tools").glob("*.py"))]
        # part of every build's cache key: another toolchain, another build
        self.id = hashlib.sha256(json.dumps(
            [self.python, sorted(self.versions.items()), code]).encode()).hexdigest()[:16]

    def differences(self, src: Path) -> list[str]:
        """Packages the commit pins to another version than the image's toolchain has."""
        wanted = lock_versions(src / "uv.lock")
        if not self.versions or not wanted:
            return []
        return [f"{name} {have} (commit pins {wanted[name]})"
                for name, have in sorted(self.versions.items())
                if name in wanted and wanted[name] != have]

    def __call__(self, src: Path, model: str, out: Path) -> str:
        # A fresh environment: the code being built must not see the registry's secrets.
        home = self.cache / "home"
        home.mkdir(parents=True, exist_ok=True)
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(home), "MPLBACKEND": "Agg",
               "MPLCONFIGDIR": str(home / "matplotlib"), "LANG": "C.UTF-8",
               "PYTHONDONTWRITEBYTECODE": "1", "MODELS_DIR": str(src / "models")}
        cmd = [self.python, "-m", "tools.build", model,
               "--out", str(out / "exports"), "--renders", str(out / "renders")]
        try:
            p = subprocess.run(cmd, cwd=self.root, env=env, text=True, check=False,
                               errors="replace", stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=self.timeout)
        except subprocess.TimeoutExpired as e:
            raise BuildError(f"the build timed out after {self.timeout} s") from e
        except OSError as e:
            raise BuildError(f"cannot run the toolchain ({self.python}): {e}") from e
        if p.returncode:
            raise BuildError(f"$ python -m tools.build {model}\n{p.stdout}")
        return p.stdout


def collect(model: str, out: Path, dest: Path, started: float, log: str) -> BuildResult:
    """Turn a builder's output into a cache entry in ``dest``: files/, bundle.zip."""
    files, exports, renders = dest / "files", out / "exports" / model, out / "renders" / model
    if not exports.is_dir():
        raise BuildError(f"the build wrote nothing to exports/{model}\n{log}")
    exports.rename(files)
    if renders.is_dir():
        renders.rename(files / "renders")

    listing = []
    for p in sorted(files.rglob("*")):
        rel = p.relative_to(files)
        if p.is_symlink() or not all(NAME_RE.fullmatch(seg) for seg in rel.parts):
            raise BuildError(f"{rel.as_posix()!r}: built files must be regular files named "
                             "with A-Z a-z 0-9 _ . - only")
        if p.is_file():
            listing.append(FileEntry(path=rel.as_posix(), size=p.stat().st_size))
    manifest: dict[str, PartInfo | SketchInfo] = {}
    if (files / "manifest.json").is_file():
        manifest = MANIFEST.validate_json((files / "manifest.json").read_bytes())
    for name in manifest:
        if not NAME_RE.fullmatch(name.removeprefix(SKETCH_PREFIX)):
            raise BuildError(f"bad part / sketch name in manifest.json: {name!r}")

    with zipfile.ZipFile(dest / "bundle.zip", "w", zipfile.ZIP_DEFLATED,
                         strict_timestamps=False) as z:
        for e in listing:
            if not e.path.startswith(NOT_IN_BUNDLE):
                z.write(files / e.path, f"{model}/{e.path}")
    paths = {e.path for e in listing}
    return BuildResult(
        status="ready", built_at=datetime.now(timezone.utc),
        seconds=round(time.monotonic() - started, 1), log=log[-LOG_TAIL:],
        parts={k: v for k, v in manifest.items() if isinstance(v, PartInfo)},
        sketches={k.removeprefix(SKETCH_PREFIX): v for k, v in manifest.items()
                  if isinstance(v, SketchInfo)},
        files=listing,
        scenes=sorted((p[7:-5] for p in paths if p.startswith("viewer/") and p.endswith(".json")),
                      key=lambda s: (s != "assembly", s)),
        thumbnail=next((p for p in (f"renders/{model}_iso.png", f"renders/{model}.png")
                        if p in paths), None))


class Builds:
    """Build cache: ``<cache>/builds/<format>/<key>/{build.json, bundle.zip, files/}``."""

    def __init__(self, cache: Path, repo: Repo, builder: Builder, workers: int = 1):
        self.root, self.tmp = cache / "builds" / CACHE_FORMAT, cache / "tmp"
        self.repo, self.builder = repo, builder
        self.toolchain = getattr(builder, "id", "")
        shutil.rmtree(self.tmp, ignore_errors=True)     # builds cut short by a restart
        for d in (self.root, self.tmp):
            d.mkdir(parents=True, exist_ok=True)
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="build")
        self._jobs: dict[str, Future] = {}
        self._lock = threading.Lock()
        self._results: dict[str, tuple[int, BuildResult]] = {}

    def key(self, rec: VersionRecord) -> str:
        # versions recorded before builds had keys: one build per (model, commit)
        sources = rec.build_key or f"{rec.model}\n{rec.commit}"
        return hashlib.sha256(f"{sources}\n{self.toolchain}".encode()).hexdigest()[:40]

    def dir(self, rec: VersionRecord) -> Path:
        return self.root / self.key(rec)

    def result(self, rec: VersionRecord) -> BuildResult | None:
        """The finished build of a version (ready or failed), None if there is none."""
        key, f = self.key(rec), self.dir(rec) / "build.json"
        try:
            mtime = f.stat().st_mtime_ns
            hit = self._results.get(key)
            if hit is None or hit[0] != mtime:
                hit = self._results[key] = (mtime, BuildResult.model_validate_json(f.read_text()))
            return hit[1]
        except (OSError, ValueError):
            self._results.pop(key, None)
            return None

    def building(self, rec: VersionRecord) -> bool:
        return self.key(rec) in self._jobs

    def ensure(self, rec: VersionRecord) -> Future | None:
        """Start (or join) the build of a version; None when it is already in the cache."""
        key = self.key(rec)
        with self._lock:
            done = self.result(rec)
            stale = (done is not None and done.status == "failed" and RETRY_FAILED_AFTER <
                     (datetime.now(timezone.utc) - done.built_at).total_seconds())
            if done is not None and not stale:
                return None
            if key not in self._jobs:
                fut = self._jobs[key] = self._pool.submit(self._build, rec)
                fut.add_done_callback(lambda _: self._jobs.pop(key, None))
            return self._jobs.get(key) or None

    def forget_failure(self, rec: VersionRecord) -> None:
        """Let a failed build be tried again."""
        with self._lock:
            r = self.result(rec)
            if r is not None and r.status == "failed":
                shutil.rmtree(self.dir(rec), ignore_errors=True)

    def _build(self, rec: VersionRecord) -> None:
        started = time.monotonic()
        tmp = Path(tempfile.mkdtemp(dir=self.tmp))
        entry = tmp / "entry"
        try:
            entry.mkdir()
            try:
                self.repo.fetch(rec.commit)     # only fetches if the snapshot is gone
                self.repo.checkout(rec.commit, tmp / "src")
                log = self.builder(tmp / "src", rec.model, tmp / "out")
                result = collect(rec.model, tmp / "out", entry, started, log)
                if hasattr(self.builder, "differences"):
                    result.toolchain_differences = self.builder.differences(tmp / "src")
            except Exception as e:  # noqa: BLE001 - whatever went wrong is the build result
                shutil.rmtree(entry, ignore_errors=True)
                entry.mkdir()
                result = BuildResult(status="failed", built_at=datetime.now(timezone.utc),
                                     seconds=round(time.monotonic() - started, 1),
                                     log=f"{type(e).__name__}: {e}"[-LOG_TAIL:])
            (entry / "build.json").write_text(result.model_dump_json(indent=1))
            final = self.dir(rec)
            with self._lock:
                shutil.rmtree(final, ignore_errors=True)
                entry.rename(final)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
