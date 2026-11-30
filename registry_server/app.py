"""Model registry: versioned storage + download + web viewer for CI-built models.

One *version* = the exports of one model at one git commit. Plain files on disk, no
database:

    $REGISTRY_DATA/models/<model>/<commit sha>/
        meta.json            commit, ref, PR, tag, message, upload time, file list
        bundle.zip           everything a user prints/cuts (no viewer data)
        files/               <part>.stl|.step, manifest.json, sketches/, renders/, viewer/

HTTP API (JSON), all reads are public, writes need ``Authorization: Bearer $REGISTRY_TOKEN``:

    GET    /api/models[?commit=<sha>]                 models with their newest version
    GET    /api/models/<model>                        all versions, newest first
    GET    /api/models/<model>/versions/<ver>         one version (meta + files)
    PUT    /api/models/<model>/versions/<sha>         upload a .tar.gz (see tools/publish.py)
    DELETE /api/models/<model>/versions/<sha>
    GET    /files/<model>/<ver>/<path>                a file; ``?download=1`` forces save
    GET    /files/<model>/<ver>.zip                   bundle.zip

``<ver>`` is a full commit sha, a unique prefix of one (>= 7 chars), a git tag the
version was published with, or ``latest`` (newest commit from the default branch,
else newest commit).
"""
from __future__ import annotations

import hmac
import os
import re
import shutil
import tarfile
import tempfile
import threading
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import TypeAdapter, ValidationError

from registry_server.schemas import (
    CommitSha,
    DeleteResult,
    Error,
    FileEntry,
    Health,
    ModelEntry,
    ModelList,
    ModelName,
    ModelVersions,
    PartInfo,
    PublishInfo,
    SketchInfo,
    UploadResult,
    Version,
    VersionRef,
)

STATIC = Path(__file__).parent / "static"
MODEL_RE = re.compile(r"[a-z0-9][a-z0-9_]{0,63}")
SHA_RE = re.compile(r"[0-9a-f]{40}")
MAX_UPLOAD = int(os.environ.get("REGISTRY_MAX_UPLOAD_MB", "300")) * 1024 * 1024
MAX_UNPACKED = 4 * MAX_UPLOAD
MAX_FILES = 2000
NOT_IN_BUNDLE = ("viewer/",)
SKETCH_PREFIX = "sketch:"   # manifest.json keys of 2D sketches (tools/build.py)
# Names end up in URLs, in a shell command the UI offers to copy, and on disk: keep them
# to a boring alphabet. Applies to part / sketch names and every path segment uploaded.
NAME_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")
# Uploaded files are never trusted as pages of this site, whatever their type.
FILE_HEADERS = {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox",
                # A commit can be re-published (CI re-run), so nothing is cached blindly;
                # clients revalidate with the ETag that FileResponse sends.
                "Cache-Control": "no-cache"}
MANIFEST = TypeAdapter(dict[str, PartInfo | SketchInfo])
NOT_FOUND = {404: {"model": Error}}
WRITE_ERRORS = {401: {"model": Error, "description": "missing or wrong token"},
                503: {"model": Error, "description": "uploads disabled (no token configured)"}}
bearer = HTTPBearer(auto_error=False, description="the registry upload token")


def create_app(data_dir: Path | None = None, token: str | None = None,
               default_branch: str | None = None) -> FastAPI:
    data = Path(data_dir or os.environ.get("REGISTRY_DATA", "/data"))
    token = token if token is not None else os.environ.get("REGISTRY_TOKEN", "")
    default_branch = default_branch or os.environ.get("REGISTRY_DEFAULT_BRANCH", "main")
    models_dir = data / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    for stale in models_dir.glob("*/.*-*"):      # leftovers of an upload cut short
        shutil.rmtree(stale, ignore_errors=True)
    locks: dict[str, threading.Lock] = {}        # one writer per model
    meta_cache: dict[Path, tuple[int, Version]] = {}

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
    def read_meta(meta: Path) -> Version | None:
        """Parsed meta.json, cached until the file changes; None if unreadable."""
        try:
            mtime = meta.stat().st_mtime_ns
            hit = meta_cache.get(meta)
            if hit is None or hit[0] != mtime:
                hit = meta_cache[meta] = (mtime, Version.model_validate_json(meta.read_text()))
            return hit[1]
        except (OSError, ValueError):
            meta_cache.pop(meta, None)
            return None

    def versions(model: str) -> list[Version]:
        """Newest first by commit date (upload date when unknown / equal)."""
        d = models_dir / model
        out = []
        if MODEL_RE.fullmatch(model) and d.is_dir():
            for v in d.iterdir():
                meta = read_meta(v / "meta.json") if SHA_RE.fullmatch(v.name) else None
                if meta is not None:
                    out.append(meta)
        return sorted(out, key=lambda m: (m.committed_at or m.uploaded_at, m.uploaded_at),
                      reverse=True)

    def resolve(model: str, ver: str) -> Version:
        vs = versions(model)
        if not vs:
            raise HTTPException(404, "no such model")
        if ver == "latest":
            return next((v for v in vs if v.ref == default_branch), vs[0])
        hit = [v for v in vs if v.tag == ver][:1]     # a tag names one version (see store)
        if not hit and re.fullmatch(r"[0-9a-f]{7,40}", ver):
            hit = [v for v in vs if v.commit.startswith(ver)]
        if len(hit) != 1:
            raise HTTPException(404, "no such version" if not hit else "ambiguous version")
        return hit[0]

    def require_token(
        cred: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> None:
        if not token:
            raise HTTPException(503, "uploads are disabled: REGISTRY_TOKEN is not set")
        given = cred.credentials if cred else ""
        if not hmac.compare_digest(given.encode(), token.encode()):
            raise HTTPException(401, "invalid token", {"WWW-Authenticate": "Bearer"})

    # ---- read API --------------------------------------------------------------
    @app.get("/api/models", tags=["models"])
    def list_models(
        commit: Annotated[str | None, Query(
            pattern=r"^[0-9a-f]{7,40}$",
            description="only models published at this commit (sha or prefix)")] = None,
    ) -> ModelList:
        """All models, each with its newest version."""
        out = []
        for d in sorted(models_dir.iterdir()):
            vs = versions(d.name)
            if commit:
                shown = [v for v in vs if v.commit.startswith(commit)]
            else:
                shown = [v for v in vs if v.ref == default_branch] or vs
            if shown:
                out.append(ModelEntry(name=d.name, versions=len(vs), latest=shown[0].summary()))
        return ModelList(models=out, default_branch=default_branch)

    @app.get("/api/models/{model}", tags=["models"], responses=NOT_FOUND)
    def list_versions(model: ModelName) -> ModelVersions:
        """All versions of a model, newest first."""
        vs = versions(model)
        if not vs:
            raise HTTPException(404, "no such model")
        return ModelVersions(name=model, latest=resolve(model, "latest").commit,
                             versions=[v.summary() for v in vs])

    @app.get("/api/models/{model}/versions/{ver}", tags=["models"], responses=NOT_FOUND)
    def get_version(model: ModelName, ver: VersionRef) -> Version:
        """One version: where it came from, its parts, sketches and files."""
        return resolve(model, ver)

    @app.api_route("/files/{model}/{ver}.zip", methods=["GET", "HEAD"], tags=["files"],
                   response_class=FileResponse,
                   responses={**NOT_FOUND, 200: {"content": {"application/zip": {}}}})
    def get_bundle(model: ModelName, ver: VersionRef) -> FileResponse:
        """Everything printable / cuttable of a version as one zip."""
        v = resolve(model, ver)
        return FileResponse(models_dir / model / v.commit / "bundle.zip",
                            media_type="application/zip", headers=FILE_HEADERS,
                            filename=f"{model}-{v.commit[:10]}.zip")

    @app.api_route("/files/{model}/{ver}/{path:path}", methods=["GET", "HEAD"], tags=["files"],
                   response_class=FileResponse, responses=NOT_FOUND)
    def get_file(
        model: ModelName, ver: VersionRef, path: str,
        download: Annotated[bool, Query(description="send as attachment")] = False,
    ) -> FileResponse:
        """One file of a version (STL, STEP, DXF, SVG, PNG, viewer JSON)."""
        v = resolve(model, ver)
        root = (models_dir / model / v.commit / "files").resolve()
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
    @app.put(
        "/api/models/{model}/versions/{commit}", tags=["publish"],
        dependencies=[Depends(require_token)],
        responses={**WRITE_ERRORS, 413: {"model": Error}},
        openapi_extra={"requestBody": {"required": True, "content": {"application/gzip": {
            "schema": {"type": "string", "format": "binary"}}},
            "description": "tar.gz: exports at the root, renders under `renders/`"}})
    async def upload(model: ModelName, commit: CommitSha,
                     info: Annotated[PublishInfo, Query()], request: Request) -> UploadResult:
        """Publish (or replace) the version of a model built from a commit."""
        mdir = models_dir / model
        mdir.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix=".upload-", dir=mdir))
        try:
            size = 0
            with (tmp / "upload.tar.gz").open("wb") as fh:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > MAX_UPLOAD:
                        raise HTTPException(413, "upload too large")
                    fh.write(chunk)
            # Unpacking and zipping can take seconds: keep the event loop (and with it
            # every other request and the health check) free meanwhile.
            count = await run_in_threadpool(store, model, commit, info, tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            try:
                mdir.rmdir()            # only succeeds if nothing was stored
            except OSError:
                pass
        return UploadResult(model=model, commit=commit, files=count, url=f"/m/{model}/{commit}")

    def store(model: str, commit: str, info: PublishInfo, tmp: Path) -> int:
        """Turn the uploaded archive in ``tmp`` into the version directory."""
        mdir, archive, files = models_dir / model, tmp / "upload.tar.gz", tmp / "files"
        files.mkdir()
        try:
            _extract(archive, files)
        except (tarfile.TarError, OSError, ValueError) as e:
            raise HTTPException(422, f"bad archive: {e}") from e
        archive.unlink()

        listing = sorted(
            (FileEntry(path=p.relative_to(files).as_posix(), size=p.stat().st_size)
             for p in files.rglob("*") if p.is_file()), key=lambda e: e.path)
        if not listing:
            raise HTTPException(422, "archive contains no files")
        manifest: dict[str, PartInfo | SketchInfo] = {}
        if (files / "manifest.json").is_file():
            try:
                manifest = MANIFEST.validate_json((files / "manifest.json").read_bytes())
            except ValidationError as e:
                raise HTTPException(422, f"bad manifest.json: {e}") from e
        for name in manifest:
            if not NAME_RE.fullmatch(name.removeprefix(SKETCH_PREFIX)):
                raise HTTPException(422, f"bad part / sketch name in manifest.json: {name!r}")
        paths = {e.path for e in listing}
        with locks.setdefault(model, threading.Lock()):
            final = mdir / commit
            previous = read_meta(final / "meta.json")
            version = Version(
                **info.model_dump(exclude={"tag"}), model=model, commit=commit,
                # A re-run of a branch build must not drop the release tag of this commit.
                tag=info.tag or (previous.tag if previous else None),
                uploaded_at=datetime.now(timezone.utc),
                parts={k: v for k, v in manifest.items() if isinstance(v, PartInfo)},
                sketches={k.removeprefix(SKETCH_PREFIX): v for k, v in manifest.items()
                          if isinstance(v, SketchInfo)},
                files=listing,
                scenes=sorted((p[7:-5] for p in paths
                               if p.startswith("viewer/") and p.endswith(".json")),
                              key=lambda s: (s != "assembly", s)),
                thumbnail=next((p for p in (f"renders/{model}_iso.png", f"renders/{model}.png")
                                if p in paths), None),
            )
            with zipfile.ZipFile(tmp / "bundle.zip", "w", zipfile.ZIP_DEFLATED,
                                 strict_timestamps=False) as z:
                for e in listing:
                    if not e.path.startswith(NOT_IN_BUNDLE):
                        z.write(files / e.path, f"{model}/{e.path}")
            (tmp / "meta.json").write_text(version.model_dump_json(indent=1))

            # A tag names exactly one version: a moved tag leaves its old commit.
            if version.tag:
                for other in versions(model):
                    if other.tag == version.tag and other.commit != commit:
                        meta = mdir / other.commit / "meta.json"
                        meta.write_text(other.model_copy(update={"tag": None})
                                        .model_dump_json(indent=1))
            # Re-publishing a commit (CI re-run) replaces the previous upload.
            if final.exists():
                old = Path(tempfile.mkdtemp(prefix=".old-", dir=mdir))
                final.rename(old / "v")
                tmp.rename(final)
                shutil.rmtree(old, ignore_errors=True)
            else:
                tmp.rename(final)
        return len(listing)

    @app.delete("/api/models/{model}/versions/{commit}", tags=["publish"],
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


def _extract(archive: Path, dest: Path) -> None:
    """Unpack an uploaded tar.gz: regular files only, bounded size, no path escapes."""
    total = count = 0
    with tarfile.open(archive, "r:gz") as tar:
        for m in tar:
            if m.isdir():
                continue
            if not m.isfile():
                raise ValueError(f"{m.name}: only regular files are allowed")
            count += 1
            total += m.size
            if count > MAX_FILES or total > MAX_UNPACKED:
                raise ValueError("archive too large")
            if not all(NAME_RE.fullmatch(seg) for seg in m.name.strip("/").split("/")):
                raise ValueError(f"{m.name!r}: file names may only use A-Z a-z 0-9 _ . -")
            # the 'data' filter rejects '..' escapes and special files, and makes
            # absolute names relative to dest
            tar.extract(m, dest, filter="data")
