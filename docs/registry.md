# Model registry

<https://models-3d-registry.spis-ai.com> shows every model at every commit CI has
announced, with a 3D viewer, renders and downloads (STL, STEP, DXF/SVG, zip).

The registry **builds from source**. CI uploads nothing to it:

```
CI (tests pass) ──POST /api/sync {repo, branch, commit, models}──▶ registry_server
                                                                     │ git fetch <commit>      /data/repo.git
                                                                     │ new version per affected model
browser / slicer / script ──first view or download of a version──▶   │ checkout → tools.build (image toolchain)
                          ◀── pages, /files/..., /api/... ────────── ┘ result kept in /data/cache
```

1. **Sync** (the *deploy event*). CI's `deploy` job runs `python -m tools.sync`, which
   sends the repository URL, the branch, the commit and the models that commit affects.
   The registry fetches the commit into its own bare git repository (the *snapshot*) and
   records a version for each affected model. This takes a second or two; nothing is built.
2. **Build on demand.** The first time somebody opens a version, or downloads a file of
   it, the registry checks the snapshot out and runs `python -m tools.build <model>` in
   its models, with the toolchain and `tools/` installed in the registry image — exports and renders only,
   no tests (CI ran them before it sent the event). The page shows *Building from source…* meanwhile; a `/files/…` request simply waits.
3. **Cache.** The result is stored on disk and served from there from then on.

## Versions

A version is **one model at one git commit** (full 40-char sha). A sync creates versions
only for the models the commit *affects*; every other model keeps showing what it showed
before. CI names the affected models (the same selection it tests and builds,
AGENTS.md §8: models whose `models/<name>/` changed; all of them for release tags and
`models: all` runs). When a sync names none, the registry picks every model whose
`models/<name>/` tree differs from that model's newest version on the same branch.
Syncing a commit again updates its versions in place.

A version can be addressed as:

| `<ver>` | Meaning |
|---|---|
| `0123abc…` (full sha) | that commit |
| `0123abc` (≥ 7 chars) | unique sha prefix |
| `v0.3.0` | the commit synced for that release tag (a moved tag moves; tag builds do not count as `main`) |
| `latest` | newest `main` commit (by commit date); newest commit of anything if `main` has none |

PR versions are the PR's **head** commit, exactly as pushed (CI tests GitHub's merge of
that head into the base; the registry builds the head itself).

## URLs

| URL | What |
|---|---|
| `/` , `/?commit=<sha>` | all models / models with a version at a commit |
| `/m/<model>` , `/m/<model>/<ver>#<scene>` | model page (version switcher, 3D view, downloads) |
| `/files/<model>/<ver>/<part>.stl` `.step` | a part; add `?download=1` to force a download |
| `/files/<model>/<ver>/sketches/<name>.dxf` `.svg` `.png` | 2D deliverables |
| `/files/<model>/<ver>/renders/<model>_iso.png` | renders |
| `/files/<model>/<ver>.zip` | everything above in one zip |
| `/api/models`, `/api/models/<model>`, `/api/models/<model>/versions/<ver>` | JSON metadata |
| `/api/docs`, `/api/openapi.json` | OpenAPI UI / schema |

Every `/files/…` URL works whether or not the version has been built: the first request
waits for the build (typically seconds), later ones are served from the cache. So
`curl -LO https://models-3d-registry.spis-ai.com/files/room_sensor/latest/base.stl`
always works. If the build fails the answer is HTTP 500 and the model page shows the log.

`GET /api/models/<model>/versions/<ver>` reports `status`: `pending` → `building` →
`ready` | `failed` (asking starts the build), and once `ready` the parts, sketches,
scenes and files. The list endpoints never start a build; the index page shows a model's
thumbnail once its newest version has been built.

The API is typed: every request parameter and JSON response is a Pydantic model
(`registry_server/schemas.py`), so the OpenAPI schema is complete and can be used to
generate clients. Reads are public and CORS-enabled.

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

## Build tree

Beside the canvas, **Build tree** shows what the model's `build()` did, step by step,
in the order Python evaluated it:

- a *function* row for every function of the model's source that made geometry
  (`base`, `_box`, ...), holding the steps made inside it;
- a *step* row for every build123d call made from model code that yields a shape:
  `Box(...)`, `a - b` (cut), `Pos(...) * shape` (place), `extrude(...)`, `fillet(...)`.

A row shows the call's arguments (without those left at their default) and the size of
its result. Selecting it shows the source line, the result (type, bounding box, volume or
area), the time it took, a link to the line on GitHub, and *made from*: the earlier
steps whose results went into it. In a part's scene the tree is cut down to the steps
that part is made of, found by following those links back from the part; `assembly`
shows the whole `build()`.

![Build tree beside the 3D view, one cut step selected](registry-build-tree.png)

Model scripts are not changed or annotated for this. `tools/build.py` runs `build()`
under a profile hook (`sys.setprofile`, `tools/buildtree.py`) that records the calls
entering model code and build123d, and writes `exports/<model>/buildtree.json`. What
follows from that:

- a function with a cached result (`lru_cache`) appears where it actually ran, once;
- generators, comprehensions and lambdas belong to the function they are written in;
- model code written in build123d's *builder mode* (`with BuildPart() as bp:`) gets its
  steps listed, but without the links between them (the builder passes shapes on
  internally), so a part's scene shows little more than the final `bp.part`. Models
  here are written in algebra mode (`a + b`, `Pos(...) * shape`; AGENTS.md §2);
- only `build()` is recorded, not `assembly()` or `sketches()`;
- what build123d does inside a step is not shown, and neither are selections
  (`.edges()`, `.filter_by()`, ...);
- a part that reaches `build()`'s result without a recorded step (say, built with raw
  OCP calls) has no tree of its own; its scene shows the whole tree. A shape changed
  through an attribute (`shape.position = ...`) is not a step either;
- a tree stops at 20 000 nodes (functions that made no geometry do not count) and
  says so; parts finished after that point have no tree of their own;
- capturing never fails a build: if it goes wrong the model is exported without a tree.

Besides what the page shows, `buildtree.json` (format 1, described field by field at
the top of `tools/buildtree.py`) records what a viewer of step geometry needs:

- `inputs` of a step are in operand order (`a - b`: a, then b), and `target` names the
  one that is worked on (what is cut, added to, placed, filleted); the other inputs are
  the tools. `target` is left out when no recorded step made that operand, so do not
  read `inputs[0]` as the target;
- `count` of a `pattern` step (`GridLocations(...) * shape` and the other location
  patterns: one step for all copies);
- `placement` of a `place` step: position (mm) and rotation (degrees) as numbers;
- `output` of a function: the step that made the shape it returned, so a closed function
  can stand for one operation;
- `parts.<name>`: `result`, the part's last step, and `nodes`, everything it is made of.

Readers ignore fields they do not know; the page shows no tree (and no error) for a
`format` other than the one it reads. `trace_build` also hands the shapes of the steps
to `tools/build.py` (`{step id: shape}`), which makes the step view from them.

Like viewer data, the tree is not part of the zip. Every version gets one, old commits
included, because the registry builds all of them with its current `tools/`.

## Step view

Selecting a step in the build tree shows that step in the 3D view instead of the scene:

| Object | Drawn | What it is |
|---|---|---|
| `kept` | as the part | what the step left as it was |
| `removed` | red, translucent | what was in the step's target before and is gone after (the hole of a cut, not the whole tool) |
| `added` | green | what is new after the step (the boss of a fuse, the fillet in an inside corner, all of an extrusion) |
| `before` | grey, translucent | where a placed / moved shape was, or the sketch an extrusion started from |
| `result` | blue | a new object (`Box(...)`), a placed shape, or a step with no target to compare with; its inputs are then drawn grey (`input_<id>`) |
| *built before* | one colour each, translucent | the results of the earlier steps that are still there: made, and not yet used by a later step (the body so far while a tool is made, the tools waiting for a cut) |

A result that several steps use (a body one step measures and a later one cuts) stays
until the last of them. So every picture holds all the solids that exist at that step,
and only what the step changes moves. The frame is the same for all steps of a part - the box around every state
of the part itself; tools do not count, since a slab that trims the part would make the
part tiny - so the camera stays exactly where it was left from step to step.

A bar over the canvas names the step, says which of these it shows, walks to the
previous / next step of the scene and leads back to the scene. Its arrows stay in one
place whatever the text beside them (text that does not fit goes to a line above them),
so they can be clicked through; with the focus on the bar, ← and → do the same, and so
do the two buttons in the tree's header. The camera, the clip planes, the viewer's tool
tab and display toggles, and the objects hidden in its list carry over from step to
step. On a narrow window, where the tree lies over the canvas, selecting a step closes
the tree. A part's
steps end at the step that made the part. A function row shows the result of the
function (its `output` step) in one colour. The viewer's own object list can hide
`removed` / `added` / `kept` and each earlier solid (group *built before*) one by one.
At most 150 earlier solids are drawn with a step (the newest); the bar says when there
were more.

![Step view: a vent cutter placed on room_sensor's cover - the cutter in blue, where it was made in grey, the cover so far translucent](registry-step-view.png)

**Where the solids come from.** `tools/steps.py` makes them from the step shapes of the
trace: `removed` = target − result, `added` = result − target, `kept` = what both have
(only computed when a step both removes and adds). A step whose target is of another
kind than its result (sketch → solid) is all `added`; a step that leaves nothing is its
target as `removed`. When OCCT cannot work out a difference the step is drawn as its
`result` with the target as `before`, not as a guess. `tools/build.py` packs one scene
per step (gzip) into `exports/<model>/steps.zip`; the registry sends a single step from it,
still compressed, at
`/files/<model>/<ver>/steps/<step id>.json` and leaves the archive out of the download
zip. `steps/index.json` lists the steps that have a scene and the bounding box of each
step's result (for the frame). Both answers carry an `ETag`, so a browser that has a
scene asks and gets a 304 instead of the scene again. The earlier solids of a step are not stored with it: the
page works out from the tree's `inputs` which results are still there and draws them
from their own step scenes, which it keeps from step to step, so walking the steps
fetches one new scene at a time. A version without `steps.zip` simply has no step view.

**Why they are cached with the build and not made when a step is looked at** (#23 asked
for live solids if they are fast enough). Measured on the development machine:

| | `example_bracket` | `room_sensor` | `kallax_gothic_door` |
|---|---|---|---|
| steps | 10 | 142 | 2,440 |
| traced `build()` (what "live" has to repeat to get the shapes back) | < 0.1 s | 0.6 s | 44 s |
| memory of the process holding the shapes | 0.4 GB | 0.4 GB | 6.7 GB |
| one step's solids + tessellation: median / slowest | 3 ms / 62 ms | 1 ms / 59 ms | 3 ms / 7.5 s |
| all steps: time, `steps.zip` | 0.1 s, 0.04 MB | 1.1 s, 0.4 MB | 71 s, 45 MB |
| whole build of the version in a local registry (renders included) | 2 s | 15 s | 128 s, 71 s of it for the step scenes |
| a cached step from the registry: request | 2 ms | 2 ms | 7 ms; 15 ms for the largest (4.6 MB) |
| ... until it is on screen, earlier solids included (headless Chromium) | | | 0.2–0.9 s when walking; a few seconds for the first step of a door front |

Making one step's solids is real time for nearly every step (nine steps of the door, the
booleans on whole door fronts, take 3.7–7.5 s). Getting at the shapes is not: they only
exist while `build()` runs, so a live step needs a process per viewed version that has
run the traced build (44 s for the door before the first step shows) and keeps
its shapes (6.7 GB) for as long as someone might click. So the solids are made once, in
the build that is cached anyway, and a step is then a file read: a few milliseconds.

Limits:

- a build stops making step scenes after 15 minutes (`tools.steps.BUDGET_S`); the steps
  left over and steps whose shape a later step changed in place (`shape.move(...)`) have
  no 3D view, and the bar says so;
- a shape changed through an attribute after it was used (`a.position = ...`) is drawn
  where it ended up, also in the earlier steps that used it;
- a function row shows the function's result in one colour; it does not compare the
  result with what went into the function (#23 asks for that);
- `assembly()` is not traced, so the `assembly` scene steps through the parts as they lie
  on the bed, not as assembled;
- clicking a face to find the step that made it is not implemented;
- the page logic (which solids are still there, the frame, the scene cache) has no
  automated tests: the repository has no JavaScript test setup.

## Importing the history

The registry can fill itself from the repository alone, without CI:

```bash
REGISTRY_URL=… REGISTRY_TOKEN=… python -m tools.sync --history    # POST /api/import
```

It fetches every branch and tag and registers a version for every commit that changes a
model: the first-parent history of `main` (a merged PR counts as its merge commit), then
the commits other branches have on top of `main`, and for every tag a version of every
model (as a release build in CI does). Versions that already exist are left alone, so it
is safe to repeat. As everywhere, nothing is built until it is opened. Old commits are
built with the current `tools/`, so they get the same outputs as new ones.

A registry that starts **empty with `REGISTRY_REPO` set** does this by itself at
start-up (`REGISTRY_IMPORT=0` turns that off). Imported versions carry no PR number or
CI-run link; those come only with CI's sync events.

## The sync event

```bash
REGISTRY_URL=https://models-3d-registry.spis-ai.com REGISTRY_TOKEN=... \
    python -m tools.sync room_sensor      # repo / commit / branch taken from git; must be pushed
```

`tools/sync.py` is standard-library only. It sends

```
POST /api/sync                      Authorization: Bearer <token>
{"repo": "https://github.com/<owner>/<name>", "commit": "<40-char sha>", "branch": "main",
 "models": ["room_sensor"], "pr": null, "tag": null, "run_url": "https://github.com/…/runs/1"}
```

and gets back `{"models": [...], "unchanged": [...], "url": "/m/room_sensor/<sha>"}`.
`models` may be omitted (see *Versions*). Commit subject and date are read from git, not
taken from the request. `DELETE /api/models/<model>/versions/<sha>` removes a version.
There is no automatic pruning of old PR versions yet.

CI needs two repository settings (Settings → Secrets and variables → Actions):
variable `REGISTRY_URL` and secret `REGISTRY_TOKEN`. Without the variable the deploy
job is skipped; fork PRs never sync.

## Server

`registry_server/` is a small FastAPI app (`app.py`: HTTP; `sources.py`: git, builds,
cache). No database; everything is under the `/data` volume:

| Path | What | Lose it and … |
|---|---|---|
| `/data/models/<model>/<sha>/meta.json` | the versions: commit, branch, PR, tag, cache key | the version list is gone (import it again: `python -m tools.sync --history`) |
| `/data/repo.git` | bare git repository, one pinned ref (`refs/snapshots/<sha>`) per synced commit | commits are fetched again when needed |
| `/data/cache/builds/v1/<key>/` | a build: `files/`, `bundle.zip`, `build.json` (status + log) | versions are rebuilt on next view |

`/data/cache` is safe to delete at any time (`docker compose exec registry rm -rf
/data/cache/builds`); nothing prunes it automatically yet.

**How a build runs** (`sources.py`): `git archive <sha>` into a temporary directory →
`/opt/toolchain/venv/bin/python -m tools.build <model>`, run with the image's own copy
of `tools/` on the snapshot's `models/` (`MODELS_DIR`) → output validated, zipped and
moved into the cache. Builds run one at a time (`REGISTRY_BUILD_WORKERS`). The cache
key is a hash of the model name, the git tree of `models/`, and the image's toolchain
(package versions and `tools/`), so commits that agree on the sources — a PR head and its squash
merge, a release tag, a docs-only commit — share one build, and an image with a new
toolchain rebuilds everything (on demand).

**Toolchain.** The image is built with the Python environment of this repository's
`uv.lock` (`uv sync --locked --no-dev` in `registry_server/Dockerfile`, into
`/opt/toolchain`, read-only for the registry's user) and with a copy of `tools/`. Only
`models/` is taken from a commit: the exporter is always the image's, so a version from
before, say, the 3D-viewer export existed still gets viewer scenes. That is the only time anything is
installed: `uv` is not in the image, and the running registry never creates, syncs or
changes an environment. It only *compares*: when a commit's own `uv.lock` pins a package
to another version than the image has, the build still runs with the image's toolchain
and the version reports the differences (`toolchain_differences` in the API, a
*toolchain differs* chip on the page). To move to a new toolchain, rebuild the image
from a checkout that has the new `uv.lock`: `git pull && docker compose up -d --build`.
This works because model code is pure build123d (AGENTS.md §2): a `model.py` imports
nothing but the standard library, build123d and the repository's own code. A failed build is cached too (with its
log); it is tried again when CI syncs the commit again, or on a request 10 minutes later.

**One repository.** The registry tracks a single repository: `REGISTRY_REPO`, or, when
that is unset, the first one synced. Syncs naming another are refused (409). The data
layout does not depend on this (every version records its `repo`), so tracking several
repositories is a possible extension.

**Trust.** Building a model means running that repository's Python. Whoever holds
`REGISTRY_TOKEN` can therefore run code inside the registry container — the same people
who can already run code in the repository's CI. The container runs it as an
unprivileged user, with a scrubbed environment (no registry token), and nothing but the
`/data` volume mounted. Set `REGISTRY_REPO` so the token cannot be used to point the
registry at a different repository; fork PRs are never synced.

Settings (`.env`, template `.env.example`):

| Variable | Default | |
|---|---|---|
| `REGISTRY_TOKEN` | — | secret for `/api/sync` and `DELETE` |
| `REGISTRY_REPO` | first synced | https clone URL of the tracked repository |
| `REGISTRY_GIT_TOKEN` | — | read token, for a private repository |
| `REGISTRY_DEFAULT_BRANCH` | `main` | branch that defines `latest` |
| `REGISTRY_PREBUILD` | off | `1`: build at sync time instead of on first view |
| `REGISTRY_IMPORT` | `1` | `0`: do not import the history when starting empty |
| `REGISTRY_BUILD_WORKERS` / `REGISTRY_BUILD_TIMEOUT` | `1` / `1800` s | parallel builds / limit per build |
| `REGISTRY_TOOLCHAIN_PYTHON` / `_LOCK` / `_TOOLS` | set by the image | the toolchain's interpreter, the `uv.lock` it was installed from, the directory holding `tools/` (unset: the registry's own Python and checkout, for local development) |

Deployment is described step by step in the README (*Host your own registry*). Two
compose files:

| File | Use |
|---|---|
| `compose.yaml` | behind an existing Traefik: joins its Docker network (`TRAEFIK_NETWORK`) and routes `REGISTRY_HOST` via labels (`TRAEFIK_ENTRYPOINT`, `TRAEFIK_CERTRESOLVER`) |
| `compose.standalone.yaml` | no proxy: HTTP on `127.0.0.1:${REGISTRY_PORT:-8000}`; put HTTPS in front (e.g. `tailscale funnel --bg 8000`) |

At run time the container needs outbound HTTPS to the git host only; the toolchain
(about 1 GB) is part of the image. To rotate the token: change `.env`, `docker compose up -d`,
`gh secret set REGISTRY_TOKEN`.

**Upgrading from the upload-based registry.** Versions that were uploaded are kept: at
start-up their uploaded files are deleted and they are rebuilt from their commit on
first view like any other version (set `REGISTRY_REPO`, or run one sync, so the registry
knows where to fetch from).

GitHub-hosted runners can only reach a **public** HTTPS URL. To keep the registry
private to a tailnet instead of using Funnel, the deploy job would have to join the
tailnet first (e.g. `tailscale/github-action`) or run on a self-hosted runner; neither
is set up here.

Local development: `uv run uvicorn registry_server.app:create_app --factory --reload`
with `REGISTRY_DATA=./.registry-data REGISTRY_TOKEN=dev` (builds then run in the
project's own environment; needs `git` on the PATH), after copying `three-cad-viewer.esm.min.js` and `.css` from the npm package into
`registry_server/static/vendor/` (the Docker build does this itself). A local clone
works as the repository: `REGISTRY_REPO=$PWD`, then
`REGISTRY_URL=http://localhost:8000 REGISTRY_TOKEN=dev python -m tools.sync --repo $PWD`.
