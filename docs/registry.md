# Model registry

<https://models-3d-registry.spis-ai.com> hosts what CI builds: every model, every
published commit, with a 3D viewer, renders and downloads (STL, STEP, DXF/SVG, zip).

```
CI build job ──exports/ + renders/──▶ publish job ──PUT tar.gz + token──▶ registry_server
                                                                            │  /data volume
browser / slicer / script ◀── pages, /files/..., /api/... (public read) ────┘
```

## Versions

A version is **one model at one git commit** (full 40-char sha). CI publishes a version
for each model it exports (AGENTS.md §8): PR builds, pushes to `main`, release tags
(all models) and manual runs. Re-running CI for a commit replaces that version.

A version can be addressed as:

| `<ver>` | Meaning |
|---|---|
| `0123abc…` (full sha) | the build of that commit (a CI re-run replaces it; clients revalidate by ETag) |
| `0123abc` (≥ 7 chars) | unique sha prefix |
| `v0.3.0` | the build published for that release tag (a moved tag moves; tag builds do not count as `main`) |
| `latest` | build of the newest `main` commit (by commit date); newest commit of anything if `main` has none |

PR versions are tagged with the PR's **head** commit (the build itself is GitHub's merge
of that head into the base, as for the CI tests).

## URLs

| URL | What |
|---|---|
| `/` , `/?commit=<sha>` | all models / models published at a commit |
| `/m/<model>` , `/m/<model>/<ver>#<scene>` | model page (version switcher, 3D view, downloads) |
| `/files/<model>/<ver>/<part>.stl` `.step` | a part; add `?download=1` to force a download |
| `/files/<model>/<ver>/sketches/<name>.dxf` `.svg` `.png` | 2D deliverables |
| `/files/<model>/<ver>/renders/<model>_iso.png` | renders |
| `/files/<model>/<ver>.zip` | everything above in one zip |
| `/api/models`, `/api/models/<model>`, `/api/models/<model>/versions/<ver>` | JSON metadata |
| `/api/docs`, `/api/openapi.json` | OpenAPI UI / schema |

The API is typed: every request parameter and JSON response is a Pydantic model
(`registry_server/schemas.py`), so the OpenAPI schema is complete and can be used to
generate clients.

Reads are public and CORS-enabled, so anything that can fetch a URL can consume the
registry, e.g. `curl -LO https://models-3d-registry.spis-ai.com/files/room_sensor/latest/base.stl`.

**Slicers.** Each part has *Open in* buttons for OrcaSlicer, Bambu Studio and Cura
(`orcaslicer://`, `bambustudio://`, `cura://open?file=<url>`; the slicer must be
installed and registered for its URL scheme — not yet tried against real installs).
PrusaSlicer also has a handler (`prusaslicer://open?file=`), but its source
(`src/slic3r/GUI/Downloader.cpp`) only accepts `https://` links on printables.com and
thingiverse.com, so a link to this registry is refused. The *PrusaSlicer* button
therefore copies a shell command (`curl … && prusa-slicer <file>`) instead.

## 3D viewer

The pages use [three-cad-viewer](https://github.com/bernhard-42/three-cad-viewer) (the
viewer of the OCP CAD Viewer VS Code extension). It renders tessellated B-rep data, not
STL/STEP, so `tools/build.py` also writes `exports/<model>/viewer/<scene>.json` with
[ocp-tessellate](https://github.com/bernhard-42/ocp-tessellate) (`tools/viewer.py`): one
scene per printable part (as it lies on the bed) and `assembly` when the model has
`assembly()` (`ref_*` geometry translucent). Viewer data is not part of the zip.

## Publishing

```bash
uv run python -m tools.build room_sensor
REGISTRY_URL=https://models-3d-registry.spis-ai.com REGISTRY_TOKEN=... \
    uv run python -m tools.publish room_sensor        # commit/branch taken from git
```

`tools/publish.py` is standard-library only. Upload protocol:
`PUT /api/models/<model>/versions/<sha>?ref=&pr=&tag=&message=&repo=&run_url=` with
`Authorization: Bearer <token>` and a tar.gz body (exports at the root, renders under
`renders/`). `DELETE` on the same URL removes a version. There is no automatic pruning
of old PR builds yet.

CI needs two repository settings (Settings → Secrets and variables → Actions):
variable `REGISTRY_URL` and secret `REGISTRY_TOKEN`. Without the variable the publish
job is skipped; fork PRs never publish.

## Server

`registry_server/` is a small FastAPI app storing plain files (no database):
`/data/models/<model>/<sha>/{meta.json, bundle.zip, files/…}`.

Deployment is described step by step in the README (*Host your own registry*). Two
compose files:

| File | Use |
|---|---|
| `compose.yaml` | behind an existing Traefik: joins its Docker network (`TRAEFIK_NETWORK`) and routes `REGISTRY_HOST` via labels (`TRAEFIK_ENTRYPOINT`, `TRAEFIK_CERTRESOLVER`) |
| `compose.standalone.yaml` | no proxy: HTTP on `127.0.0.1:${REGISTRY_PORT:-8000}`; put HTTPS in front (e.g. `tailscale funnel --bg 8000`) |

Settings are read from `.env` (template: `.env.example`). Data lives in the
`models-3d-registry_registry-data` Docker volume — back that up to keep history.
To rotate the token: change `.env`, `docker compose up -d`, `gh secret set REGISTRY_TOKEN`.

GitHub-hosted runners can only reach a **public** HTTPS URL. To keep the registry
private to a tailnet instead of using Funnel, the publish job would have to join the
tailnet first (e.g. `tailscale/github-action`) or run on a self-hosted runner; neither
is set up here.

Local development: `uv run uvicorn registry_server.app:create_app --factory --reload`
with `REGISTRY_DATA=./.registry-data REGISTRY_TOKEN=dev`, after copying
`three-cad-viewer.esm.min.js` and `.css` from the npm package into
`registry_server/static/vendor/` (the Docker build does this itself).
