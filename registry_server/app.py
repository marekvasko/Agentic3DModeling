"""Model registry: builds models from git snapshots on demand; web viewer + downloads.

CI does not upload anything. After its tests pass it sends a *sync* event naming the
repository, branch and commit; the registry fetches that commit and records a new
version for each affected model. The files of a version (STL, STEP, sketches, renders,
viewer scenes) are built from the snapshot the first time someone opens the version or
downloads from it, and are kept in a file-system cache from then on. Builds use the
toolchain installed in the registry image; nothing is installed at run time.

    $REGISTRY_DATA/repo.git                        bare git repository: every synced commit
    $REGISTRY_DATA/models/<model>/<sha>/meta.json  a version: commit, branch, PR, tag, ...
    $REGISTRY_DATA/cache/                          the builds (disposable)

HTTP API (JSON); reads are public, writes need ``Authorization: Bearer $REGISTRY_TOKEN``:

    POST   /api/sync                                  the deploy event (see SyncRequest)
    POST   /api/import                                every version in the git history
    GET    /api/models[?commit=<sha>]                 models with their newest version
    GET    /api/models/<model>                        all versions, newest first
    GET    /api/models/<model>/versions/<ver>         one version; starts its build
    DELETE /api/models/<model>/versions/<sha>
    GET    /files/<model>/<ver>/<path>                a file; ``?download=1`` forces save
    GET    /files/<model>/<ver>/steps/<id>.json       3D scene of one build step
    GET    /files/<model>/<ver>/steps/index.json      the steps that have one, their boxes
    GET    /files/<model>/<ver>.zip                   everything printable in one zip

``/files/...`` requests of a version that is not built yet wait for the build.
``<ver>`` is a full commit sha, a unique prefix of one (>= 7 chars), a git tag the
version was synced with, or ``latest`` (newest commit from the default branch, else
newest commit).
"""
from __future__ import annotations

import asyncio
import gzip
import hmac
import os
import re
import shutil
import threading
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi import Path as FastApiPath
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles

from registry_server.schemas import (
    CommitSha,
    DeleteResult,
    Error,
    Health,
    ImportRequest,
    ImportResult,
    ModelEntry,
    ModelList,
    ModelName,
    ModelVersions,
    SyncRequest,
    SyncResult,
    Version,
    VersionRecord,
    VersionRef,
)
from registry_server.sources import (
    MODEL_RE,
    STEP_SCENES,
    Builder,
    Builds,
    GitError,
    Repo,
    ToolchainBuilder,
    same_repo,
)

STATIC = Path(__file__).parent / "static"
SHA_RE = re.compile(r"[0-9a-f]{40}")
# Built files are never trusted as pages of this site, whatever their type.
FILE_HEADERS = {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox",
                # A version can be rebuilt (cache dropped, failed build retried), so
                # nothing is cached blindly; clients revalidate with FileResponse's ETag.
                "Cache-Control": "no-cache"}
NOT_FOUND = {404: {"model": Error}}
BUILD_ERRORS = {**NOT_FOUND, 500: {"model": Error, "description": "the build failed"}}
WRITE_ERRORS = {401: {"model": Error, "description": "missing or wrong token"},
                503: {"model": Error, "description": "writes disabled (no token configured)"}}
bearer = HTTPBearer(auto_error=False, description="the registry token")


def create_app(data_dir: Path | None = None, token: str | None = None,
               default_branch: str | None = None, repo_url: str | None = None,
               builder: Builder | None = None, prebuild: bool | None = None,
               auto_import: bool | None = None) -> FastAPI:
    env = os.environ.get
    data = Path(data_dir or env("REGISTRY_DATA", "/data"))
    token = token if token is not None else env("REGISTRY_TOKEN", "")
    default_branch = default_branch or env("REGISTRY_DEFAULT_BRANCH", "main")
    # The one repository this registry tracks. Unset: the first sync decides.
    repo_url = repo_url or env("REGISTRY_REPO", "")
    prebuild = prebuild if prebuild is not None else env("REGISTRY_PREBUILD", "") == "1"
    if auto_import is None:
        auto_import = env("REGISTRY_IMPORT", "1") != "0"
    models_dir, cache = data / "models", data / "cache"
    models_dir.mkdir(parents=True, exist_ok=True)
    for stale in models_dir.glob("*/.*-*"):      # leftovers of the upload-based registry
        shutil.rmtree(stale, ignore_errors=True)
    for old in models_dir.glob("*/*/files"):     # uploaded builds: now built from source
        shutil.rmtree(old, ignore_errors=True)
        (old.parent / "bundle.zip").unlink(missing_ok=True)
    repo = Repo(data / "repo.git", url=repo_url, git_token=env("REGISTRY_GIT_TOKEN", ""))
    builds = Builds(cache, repo,
                    builder or ToolchainBuilder(
                        cache, python=env("REGISTRY_TOOLCHAIN_PYTHON", ""),
                        lock=env("REGISTRY_TOOLCHAIN_LOCK", ""),
                        tools=env("REGISTRY_TOOLCHAIN_TOOLS", ""),
                        timeout=int(env("REGISTRY_BUILD_TIMEOUT", "1800"))),
                    workers=int(env("REGISTRY_BUILD_WORKERS", "1")))
    locks: dict[str, threading.Lock] = {}        # one writer per model
    meta_cache: dict[Path, tuple[int, VersionRecord]] = {}

    app = FastAPI(title="3D model registry", docs_url="/api/docs", redoc_url=None,
                  openapi_url="/api/openapi.json", description=__doc__)
    app.add_middleware(GZipMiddleware, minimum_size=2048)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        resp = await call_next(request)
        if request.method in ("GET", "HEAD"):
            # Slicers, scripts and other sites may fetch models straight from here.
            resp.headers.setdefault("Access-Control-Allow-Origin", "*")
        return resp

    # ---- storage helpers -------------------------------------------------------
    def read_meta(meta: Path) -> VersionRecord | None:
        """Parsed meta.json, cached until the file changes; None if unreadable."""
        try:
            mtime = meta.stat().st_mtime_ns
            hit = meta_cache.get(meta)
            if hit is None or hit[0] != mtime:
                hit = meta_cache[meta] = (
                    mtime, VersionRecord.model_validate_json(meta.read_text()))
            return hit[1]
        except (OSError, ValueError):
            meta_cache.pop(meta, None)
            return None

    def records(model: str) -> list[VersionRecord]:
        """Newest first by commit date (sync date when unknown / equal)."""
        d = models_dir / model
        out = []
        if MODEL_RE.fullmatch(model) and d.is_dir():
            for v in d.iterdir():
                meta = read_meta(v / "meta.json") if SHA_RE.fullmatch(v.name) else None
                if meta is not None:
                    out.append(meta)
        return sorted(out, key=lambda m: (m.committed_at or m.synced_at, m.synced_at),
                      reverse=True)

    def resolve(model: str, ver: str) -> VersionRecord:
        vs = records(model)
        if not vs:
            raise HTTPException(404, "no such model")
        if ver == "latest":
            return next((v for v in vs if v.ref == default_branch), vs[0])
        hit = [v for v in vs if v.tag == ver][:1]     # a tag names one version (see sync)
        if not hit and re.fullmatch(r"[0-9a-f]{7,40}", ver):
            hit = [v for v in vs if v.commit.startswith(ver)]
        if len(hit) != 1:
            raise HTTPException(404, "no such version" if not hit else "ambiguous version")
        return hit[0]

    def version(rec: VersionRecord) -> Version:
        """A version record together with the state of its build."""
        built = builds.result(rec)
        if built is None:
            return Version(**rec.model_dump(),
                           status="building" if builds.building(rec) else "pending")
        return Version(**rec.model_dump(), **built.model_dump(exclude={"seconds"}))

    async def built_dir(rec: VersionRecord) -> Path:
        """The cache entry of a version, building it first if there is none yet."""
        job = builds.ensure(rec)
        if job is not None:
            # shield: a client that hangs up must not cancel the build for the others
            await asyncio.shield(asyncio.wrap_future(job))
        result = builds.result(rec)
        if result is None or result.status != "ready":
            raise HTTPException(500, f"the build of {rec.model}@{rec.commit[:10]} failed; "
                                     f"see /m/{rec.model}/{rec.commit} for the log")
        return builds.dir(rec)

    def register(name: str, commit: str, *, tree: str, message: str, committed_at: datetime,
                 repo: str | None, ref: str | None, pr: int | None = None,
                 tag: str | None = None, run_url: str | None = None) -> VersionRecord:
        """Write (or replace) the record of a version."""
        mdir = models_dir / name
        with locks.setdefault(name, threading.Lock()):
            previous = read_meta(mdir / commit / "meta.json")
            rec = VersionRecord(
                model=name, commit=commit, repo=repo, ref=ref, pr=pr,
                # A re-run of a branch build must not drop the release tag of the commit.
                tag=tag or (previous.tag if previous else None),
                message=message, committed_at=committed_at, run_url=run_url,
                synced_at=datetime.now(timezone.utc), tree=tree,
                build_key=builds.repo.build_key(commit, name))
            # A tag names exactly one version: a moved tag leaves its old commit.
            if rec.tag:
                for other in records(name):
                    if other.tag == rec.tag and other.commit != commit:
                        (mdir / other.commit / "meta.json").write_text(
                            other.model_copy(update={"tag": None}).model_dump_json(indent=1))
            (mdir / commit).mkdir(parents=True, exist_ok=True)
            tmp = mdir / commit / ".meta.json.tmp"
            tmp.write_text(rec.model_dump_json(indent=1))
            tmp.replace(mdir / commit / "meta.json")
        return rec

    def require_token(
        cred: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> None:
        if not token:
            raise HTTPException(503, "writes are disabled: REGISTRY_TOKEN is not set")
        given = cred.credentials if cred else ""
        if not hmac.compare_digest(given.encode(), token.encode()):
            raise HTTPException(401, "invalid token", {"WWW-Authenticate": "Bearer"})

    # ---- read API --------------------------------------------------------------
    @app.get("/api/models", tags=["models"])
    def list_models(
        commit: Annotated[str | None, Query(
            pattern=r"^[0-9a-f]{7,40}$",
            description="only models with a version at this commit (sha or prefix)")] = None,
    ) -> ModelList:
        """All models, each with its newest version."""
        out = []
        for d in sorted(models_dir.iterdir()):
            vs = records(d.name)
            if commit:
                shown = [v for v in vs if v.commit.startswith(commit)]
            else:
                shown = [v for v in vs if v.ref == default_branch] or vs
            if shown:
                out.append(ModelEntry(name=d.name, versions=len(vs),
                                      latest=version(shown[0]).summary()))
        return ModelList(models=out, default_branch=default_branch)

    @app.get("/api/models/{model}", tags=["models"], responses=NOT_FOUND)
    def list_versions(model: ModelName) -> ModelVersions:
        """All versions of a model, newest first."""
        vs = records(model)
        if not vs:
            raise HTTPException(404, "no such model")
        return ModelVersions(name=model, latest=resolve(model, "latest").commit,
                             versions=[version(v).summary() for v in vs])

    @app.get("/api/models/{model}/versions/{ver}", tags=["models"], responses=NOT_FOUND)
    def get_version(model: ModelName, ver: VersionRef) -> Version:
        """One version: where it comes from and, once built, its parts, sketches and files.

        Asking for a version that is not built yet starts its build (`status` goes from
        `pending` to `building`); ask again until it is `ready` or `failed`.
        """
        rec = resolve(model, ver)
        builds.ensure(rec)
        return version(rec)

    @app.api_route("/files/{model}/{ver}.zip", methods=["GET", "HEAD"], tags=["files"],
                   response_class=FileResponse,
                   responses={**BUILD_ERRORS, 200: {"content": {"application/zip": {}}}})
    async def get_bundle(model: ModelName, ver: VersionRef) -> FileResponse:
        """Everything printable / cuttable of a version as one zip (built if need be)."""
        rec = resolve(model, ver)
        return FileResponse(await built_dir(rec) / "bundle.zip",
                            media_type="application/zip", headers=FILE_HEADERS,
                            filename=f"{model}-{rec.commit[:10]}.zip")

    def read_member(archive: Path, name: str, etag: str | None) -> tuple[bytes | None, str]:
        """(a member of the step archive, its ETag); no bytes when the client has it
        already. Raises LookupError when there is no such member to send."""
        try:
            with zipfile.ZipFile(archive) as z:
                info = z.getinfo(name)
                tag = f'"{info.CRC:08x}-{info.file_size:x}"'
                return (None if etag_matches(etag, tag) else z.read(info)), tag
        except (OSError, KeyError, zipfile.BadZipFile, zlib.error) as e:
            raise LookupError(name) from e

    def etag_matches(header: str | None, tag: str) -> bool:
        given = [t.strip().removeprefix("W/") for t in (header or "").split(",")]
        return tag in given or "*" in given

    def accepts_gzip(header: str) -> bool:
        for part in header.lower().split(","):
            coding, _, params = part.strip().partition(";")
            if coding.strip() in ("gzip", "*"):
                q = params.replace(" ", "").removeprefix("q=")
                try:
                    return float(q) > 0 if q else True
                except ValueError:
                    return True
        return False

    @app.api_route("/files/{model}/{ver}/steps/index.json", methods=["GET", "HEAD"],
                   tags=["files"], response_class=Response, responses=BUILD_ERRORS)
    async def get_step_index(request: Request, model: ModelName, ver: VersionRef) -> Response:
        """Which steps of the build tree have a 3D scene, and the bounding box of each
        step's result (`[xmin, ymin, zmin, xmax, ymax, zmax]`, mm)."""
        rec = resolve(model, ver)
        archive = await built_dir(rec) / "files" / STEP_SCENES
        try:
            data, tag = await asyncio.to_thread(
                read_member, archive, "index.json", request.headers.get("if-none-match"))
        except LookupError as e:
            raise HTTPException(404, "this version has no step scenes") from e
        headers = {**FILE_HEADERS, "ETag": tag}
        if data is None:
            return Response(status_code=304, headers=headers)
        return Response(data, media_type="application/json", headers=headers)

    @app.api_route("/files/{model}/{ver}/steps/{step}.json", methods=["GET", "HEAD"],
                   tags=["files"], response_class=Response, responses=BUILD_ERRORS)
    async def get_step(request: Request, model: ModelName, ver: VersionRef,
                       step: Annotated[int, FastApiPath(ge=0, le=10**9)]) -> Response:
        """The 3D scene of one step of the build tree: what it kept, removed and added.

        `step` is the id of a step in `buildtree.json`. 404 for a step without a scene.
        """
        rec = resolve(model, ver)
        archive = await built_dir(rec) / "files" / STEP_SCENES
        try:
            data, tag = await asyncio.to_thread(
                read_member, archive, f"{step}.json.gz", request.headers.get("if-none-match"))
        except LookupError as e:
            raise HTTPException(404, "no scene for this step") from e
        # A build's scenes do not change, so a client that has one asks and gets a 304.
        headers = {**FILE_HEADERS, "ETag": tag}
        if data is None:
            return Response(status_code=304, headers={**headers, "Vary": "Accept-Encoding"})
        if accepts_gzip(request.headers.get("accept-encoding", "")):
            # sent as it is stored (the gzip middleware leaves an encoded response alone)
            headers |= {"Content-Encoding": "gzip", "Vary": "Accept-Encoding"}
        else:
            try:
                data = await asyncio.to_thread(gzip.decompress, data)
            except (OSError, EOFError, zlib.error) as e:
                raise HTTPException(404, "no scene for this step") from e
        return Response(data, media_type="application/json", headers=headers)

    @app.api_route("/files/{model}/{ver}/{path:path}", methods=["GET", "HEAD"], tags=["files"],
                   response_class=FileResponse, responses=BUILD_ERRORS)
    async def get_file(
        model: ModelName, ver: VersionRef, path: str,
        download: Annotated[bool, Query(description="send as attachment")] = False,
    ) -> FileResponse:
        """One file of a version (STL, STEP, DXF, SVG, PNG, viewer JSON), built if need be."""
        rec = resolve(model, ver)
        root = (await built_dir(rec) / "files").resolve()
        try:
            f = (root / path).resolve()
            found = f.is_relative_to(root) and f.is_file()
        except (OSError, ValueError):       # NUL bytes, over-long names, ...
            found = False
        if not found:
            raise HTTPException(404, "no such file")
        return FileResponse(f, filename=f"{model}-{f.name}" if download else None,
                            headers=FILE_HEADERS)

    # ---- write API -------------------------------------------------------------
    @app.post("/api/sync", tags=["sync"], dependencies=[Depends(require_token)],
              responses={**WRITE_ERRORS, 409: {"model": Error, "description": "another "
                         "repository than the one this registry tracks"}})
    def sync(req: SyncRequest) -> SyncResult:
        """Take a snapshot of a commit and give its affected models a new version.

        Nothing is built here: a version is built when it is first viewed or downloaded.
        """
        tracked = repo.url()
        if tracked and not same_repo(tracked, req.repo):
            raise HTTPException(409, f"this registry tracks {tracked}")
        if not tracked and not req.repo.startswith("https://"):
            raise HTTPException(422, "repo must be an https:// clone URL")
        try:
            repo.fetch(req.commit, req.repo)
            message, committed_at = repo.commit_info(req.commit)
            trees = repo.models(req.commit)
        except GitError as e:
            raise HTTPException(422, f"cannot get {req.commit[:10]} from {req.repo}: {e}") from e

        if req.models is not None:
            if missing := sorted(set(req.models) - set(trees)):
                raise HTTPException(422, f"no such model in {req.commit[:10]}: "
                                         f"{', '.join(missing)}")
            affected = sorted(set(req.models))
        else:   # every model whose sources differ from its newest version on this branch
            affected = []
            for name, tree in trees.items():
                last = next((v for v in records(name) if v.ref == req.branch), None)
                if last is None or last.tree != tree:
                    affected.append(name)

        for name in affected:
            rec = register(name, req.commit, repo=req.repo, ref=req.branch, pr=req.pr,
                           tag=req.tag, run_url=req.run_url, message=message,
                           committed_at=committed_at, tree=trees[name])
            builds.forget_failure(rec)      # CI asked again: give a failed build another go
            if prebuild:
                builds.ensure(rec)
        url = f"/m/{affected[0]}/{req.commit}" if len(affected) == 1 else f"/?commit={req.commit}"
        return SyncResult(commit=req.commit, models=affected, url=url if affected else "/",
                          unchanged=sorted(set(trees) - set(affected)))

    def import_history(url: str | None = None) -> ImportResult:
        """Register a version for every commit, on any branch, that changes a model."""
        repo.fetch_all(url)
        url = url or repo.url()
        branches = repo.branches()
        if default_branch not in branches:
            raise GitError(f"the repository has no branch {default_branch!r}")
        commits = added = 0
        # the default branch first: a commit that is on it belongs to it
        ranges = [(default_branch, f"origin/{default_branch}")] + [
            (b, f"origin/{default_branch}..origin/{b}")
            for b in branches if b not in (default_branch, "HEAD")]
        for branch, revs in ranges:
            for sha, date, subject, touched in repo.history(revs):
                commits += 1
                trees = repo.models(sha)
                for name in sorted(touched & set(trees)):
                    if read_meta(models_dir / name / sha / "meta.json") is None:
                        register(name, sha, repo=url, ref=branch, message=subject,
                                 committed_at=date, tree=trees[name])
                        added += 1
        # a release tag names a version of every model, as a release build in CI does
        for tag, sha in repo.tags().items():
            trees = repo.models(sha)
            message, date = repo.commit_info(sha)
            for name in trees:
                old = read_meta(models_dir / name / sha / "meta.json")
                if old is None or old.tag != tag:
                    added += old is None
                    register(name, sha, repo=url, ref=old.ref if old else None,
                             pr=old.pr if old else None, run_url=old.run_url if old else None,
                             tag=tag, message=message, committed_at=date, tree=trees[name])
        return ImportResult(commits=commits, added=added, models=sorted(
            d.name for d in models_dir.iterdir() if records(d.name)))

    @app.post("/api/import", tags=["sync"], dependencies=[Depends(require_token)],
              responses={**WRITE_ERRORS, 409: {"model": Error}})
    def import_all(req: ImportRequest) -> ImportResult:
        """Fill the registry from the repository alone: one version for every commit, on
        every branch, that changes a model, and one of every model for every tag.

        Versions that exist are kept as they are. Nothing is built (see `/api/sync`).
        """
        tracked = repo.url()
        if tracked and req.repo and not same_repo(tracked, req.repo):
            raise HTTPException(409, f"this registry tracks {tracked}")
        if not tracked and not (req.repo or "").startswith("https://"):
            raise HTTPException(422, "repo must be an https:// clone URL")
        try:
            return import_history(req.repo)
        except GitError as e:
            raise HTTPException(422, f"cannot import {req.repo or tracked}: {e}") from e

    if auto_import and repo_url and not any(models_dir.iterdir()):
        # A new registry that knows its repository fills itself from the history.
        def first_import() -> None:
            try:
                r = import_history()
                print(f"[registry] imported {r.added} versions of {len(r.models)} models "
                      f"from {repo_url}", flush=True)
            except Exception as e:  # noqa: BLE001 - the registry still serves without it
                print(f"[registry] could not import {repo_url}: {e} "
                      "(retry: POST /api/import)", flush=True)
        threading.Thread(target=first_import, name="import", daemon=True).start()

    @app.delete("/api/models/{model}/versions/{commit}", tags=["sync"],
                dependencies=[Depends(require_token)], responses={**WRITE_ERRORS, **NOT_FOUND})
    def delete(model: ModelName, commit: CommitSha) -> DeleteResult:
        """Remove one version (and the model, when it was its last version)."""
        d = models_dir / model / commit
        with locks.setdefault(model, threading.Lock()):
            if not d.is_dir():
                raise HTTPException(404, "no such version")
            shutil.rmtree(d)
            try:
                d.parent.rmdir()        # the model goes with its last version
            except OSError:
                pass
        return DeleteResult(deleted=f"{model}@{commit}")

    # ---- frontend --------------------------------------------------------------
    @app.get("/healthz", tags=["service"])
    def healthz() -> Health:
        return Health(ok=True)

    @app.get("/", include_in_schema=False)
    @app.get("/m/{rest:path}", include_in_schema=False)
    def index(rest: str = "") -> FileResponse:
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
