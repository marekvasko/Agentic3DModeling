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
version was published with, or ``latest`` (newest upload from the default branch,
else newest upload).
"""
from __future__ import annotations

import hmac
import json
import os
import re
import shutil
import tarfile
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

STATIC = Path(__file__).parent / "static"
MODEL_RE = re.compile(r"[a-z0-9][a-z0-9_]{0,63}")
SHA_RE = re.compile(r"[0-9a-f]{40}")
MAX_UPLOAD = int(os.environ.get("REGISTRY_MAX_UPLOAD_MB", "300")) * 1024 * 1024
MAX_UNPACKED = 4 * MAX_UPLOAD
MAX_FILES = 2000
META_FIELDS = ("ref", "pr", "tag", "message", "repo", "run_url", "committed_at")
NOT_IN_BUNDLE = ("viewer/",)


def create_app(data_dir: Path | None = None, token: str | None = None,
               default_branch: str | None = None) -> FastAPI:
    data = Path(data_dir or os.environ.get("REGISTRY_DATA", "/data"))
    token = token if token is not None else os.environ.get("REGISTRY_TOKEN", "")
    default_branch = default_branch or os.environ.get("REGISTRY_DEFAULT_BRANCH", "main")
    models_dir = data / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    app = FastAPI(title="3D model registry", docs_url="/api/docs", redoc_url=None,
                  openapi_url="/api/openapi.json")
    app.add_middleware(GZipMiddleware, minimum_size=2048)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        resp = await call_next(request)
        if request.method == "GET":
            # Slicers, scripts and other sites may fetch models straight from here.
            resp.headers.setdefault("Access-Control-Allow-Origin", "*")
        return resp

    # ---- storage helpers -------------------------------------------------------
    def check_model(model: str) -> Path:
        if not MODEL_RE.fullmatch(model):
            raise HTTPException(404, "no such model")
        return models_dir / model

    def versions(model: str) -> list[dict]:
        d = check_model(model)
        out = []
        if d.is_dir():
            for v in d.iterdir():
                meta = v / "meta.json"
                if SHA_RE.fullmatch(v.name) and meta.is_file():
                    out.append(json.loads(meta.read_text()))
        return sorted(out, key=lambda m: m["uploaded_at"], reverse=True)

    def resolve(model: str, ver: str) -> dict:
        vs = versions(model)
        if not vs:
            raise HTTPException(404, "no such model")
        if ver == "latest":
            return next((v for v in vs if v.get("ref") == default_branch), vs[0])
        hit = [v for v in vs if v.get("tag") == ver]
        if not hit and re.fullmatch(r"[0-9a-f]{7,40}", ver):
            hit = [v for v in vs if v["commit"].startswith(ver)]
        if len(hit) != 1:
            raise HTTPException(404, "no such version" if not hit else "ambiguous version")
        return hit[0]

    def summary(v: dict) -> dict:
        s = {k: v.get(k) for k in ("model", "commit", "uploaded_at", "thumbnail", *META_FIELDS)}
        s["parts"] = sorted(k for k in v.get("manifest", {}) if not k.startswith("sketch:"))
        s["sketches"] = sorted(k[7:] for k in v.get("manifest", {}) if k.startswith("sketch:"))
        return s

    def require_token(request: Request) -> None:
        if not token:
            raise HTTPException(503, "uploads are disabled: REGISTRY_TOKEN is not set")
        given = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        if not hmac.compare_digest(given.encode(), token.encode()):
            raise HTTPException(401, "invalid token", {"WWW-Authenticate": "Bearer"})

    # ---- read API --------------------------------------------------------------
    @app.get("/api/models")
    def list_models(commit: str | None = None):
        out = []
        for d in sorted(models_dir.iterdir()):
            vs = versions(d.name) if MODEL_RE.fullmatch(d.name) else []
            if commit:
                vs_shown = [v for v in vs if v["commit"].startswith(commit)]
            else:
                vs_shown = [v for v in vs if v.get("ref") == default_branch] or vs
            if vs_shown:
                out.append({"name": d.name, "versions": len(vs), "latest": summary(vs_shown[0])})
        return {"models": out, "default_branch": default_branch}

    @app.get("/api/models/{model}")
    def list_versions(model: str):
        vs = versions(model)
        if not vs:
            raise HTTPException(404, "no such model")
        return {"name": model, "latest": resolve(model, "latest")["commit"],
                "versions": [summary(v) for v in vs]}

    @app.get("/api/models/{model}/versions/{ver}")
    def get_version(model: str, ver: str):
        return resolve(model, ver)

    @app.get("/files/{model}/{ver}.zip")
    def get_bundle(model: str, ver: str):
        v = resolve(model, ver)
        return FileResponse(models_dir / model / v["commit"] / "bundle.zip",
                            media_type="application/zip",
                            filename=f"{model}-{v['commit'][:10]}.zip")

    @app.get("/files/{model}/{ver}/{path:path}")
    def get_file(model: str, ver: str, path: str, download: bool = False):
        v = resolve(model, ver)
        root = (models_dir / model / v["commit"] / "files").resolve()
        f = (root / path).resolve()
        if not f.is_relative_to(root) or not f.is_file():
            raise HTTPException(404, "no such file")
        immutable = ver == v["commit"]
        return FileResponse(
            f, filename=f"{model}-{f.name}" if download else None,
            headers={"Cache-Control": "public, max-age=31536000, immutable" if immutable
                     else "no-cache"})

    # ---- write API -------------------------------------------------------------
    @app.put("/api/models/{model}/versions/{commit}")
    async def upload(model: str, commit: str, request: Request):
        require_token(request)
        if not MODEL_RE.fullmatch(model):
            raise HTTPException(422, "model name must be snake_case [a-z0-9_]")
        if not SHA_RE.fullmatch(commit):
            raise HTTPException(422, "version must be a full 40-char git commit sha")
        meta = {"model": model, "commit": commit}
        for k in META_FIELDS:
            val = request.query_params.get(k)
            meta[k] = val[:500] if val else None

        mdir = models_dir / model
        mdir.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix=".upload-", dir=mdir))
        try:
            archive, size = tmp / "upload.tar.gz", 0
            with archive.open("wb") as fh:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > MAX_UPLOAD:
                        raise HTTPException(413, "upload too large")
                    fh.write(chunk)
            files = tmp / "files"
            files.mkdir()
            try:
                _extract(archive, files)
            except (tarfile.TarError, OSError, ValueError) as e:
                raise HTTPException(422, f"bad archive: {e}") from e
            archive.unlink()

            listing = sorted(
                ({"path": p.relative_to(files).as_posix(), "size": p.stat().st_size}
                 for p in files.rglob("*") if p.is_file()), key=lambda e: e["path"])
            if not listing:
                raise HTTPException(422, "archive contains no files")
            manifest = {}
            if (files / "manifest.json").is_file():
                try:
                    manifest = json.loads((files / "manifest.json").read_text())
                except ValueError as e:
                    raise HTTPException(422, f"bad manifest.json: {e}") from e
            paths = {e["path"] for e in listing}
            meta.update(
                uploaded_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                manifest=manifest,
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
                    if not e["path"].startswith(NOT_IN_BUNDLE):
                        z.write(files / e["path"], f"{model}/{e['path']}")
            (tmp / "meta.json").write_text(json.dumps(meta, indent=1))

            # Re-publishing a commit (CI re-run) replaces the previous upload.
            final = mdir / commit
            if final.exists():
                old = Path(tempfile.mkdtemp(prefix=".old-", dir=mdir))
                final.rename(old / "v")
                tmp.rename(final)
                shutil.rmtree(old, ignore_errors=True)
            else:
                tmp.rename(final)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return {"model": model, "commit": commit, "files": len(listing),
                "url": f"/m/{model}/{commit}"}

    @app.delete("/api/models/{model}/versions/{commit}")
    def delete(model: str, commit: str, request: Request):
        require_token(request)
        d = check_model(model) / commit
        if not SHA_RE.fullmatch(commit) or not d.is_dir():
            raise HTTPException(404, "no such version")
        shutil.rmtree(d)
        if not any(check_model(model).iterdir()):
            check_model(model).rmdir()
        return {"deleted": f"{model}@{commit}"}

    # ---- frontend --------------------------------------------------------------
    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    @app.get("/")
    @app.get("/m/{rest:path}")
    def index(rest: str = ""):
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
            # the 'data' filter rejects '..' escapes and special files, and makes
            # absolute names relative to dest
            tar.extract(m, dest, filter="data")
