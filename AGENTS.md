# AGENTS.md — rules for modeling in this repository

This file is **binding** for every agent (and human) creating or changing models here.
`CLAUDE.md` is a symlink to this file. "MUST" = non-negotiable; deviating requires an
explicit note in the PR explaining why.

## 1. Purpose

Produce 3D-printable parts as **code**. Every model is parametric, tested against its
requirements, visually verified by render, reviewed via PR, and exported by CI to
**STL + STEP**.

## 2. Toolchain (fixed)

| Concern | Tool |
|---|---|
| CAD kernel / modeling | **build123d** (Python, OpenCascade/OCCT B-rep). Do not introduce CadQuery/OpenSCAD/FreeCAD models. |
| Mesh checks | `trimesh`, `manifold3d` |
| Renders | `tools/render.py` (matplotlib, headless, no GPU) |
| Tests | `pytest` |
| Env / deps | `uv` (`uv sync`, `uv run ...`) |
| Lint | `ruff` |
| Slice check (optional, local) | OrcaSlicer in Docker: `slicer/` + `tools/slice_check.py` (`docs/slicer.md`) |

Agents MUST NOT add dependencies for a model. A new dependency is only ever for the
shared tooling (`tools/`, `registry_server/`), needs the user's explicit approval first,
and MUST be open source, added to `pyproject.toml` via `uv add`, and justified in the PR.

**Model code is pure build123d.** A `model.py` MUST import nothing but the Python
standard library, `build123d`, and this repository's own code (`tools.*`, other models
via `tools.registry.load_model`) — no numpy, trimesh, CadQuery or any other package,
whether or not it happens to be installed (`tools/test_models_pure.py` enforces it).
Need something the helpers do not offer? Write it with build123d / the standard library,
or propose a helper in `tools/` to the user. The model registry builds every commit with
the one toolchain baked into its image and never installs anything at run time, so a
model that needs another package cannot be built there. `test_model.py` may use the
check tooling.

## 3. Repository layout

```
models/<model_name>/          # snake_case, one directory per model (= one issue)
    model.py                  # Params dataclass + build() (+ optional assembly())
    test_model.py             # requirement-traced tests
    REQUIREMENTS.md           # requirements table, assumptions, open questions
    references/               # user-provided photos, DXF/SVG drawings, notes (optional)
    README.md                 # print settings, assembly/BOM, hardware (optional but encouraged)
tools/                        # shared build/render/check helpers (+ sync.py, viewer.py)
registry_server/              # hosted model registry: builds from git, web viewer (docs/registry.md)
compose.yaml                  # deploys the registry behind Traefik
exports/  renders/            # generated, git-ignored; the registry builds them per commit
```

`model.py` contract:
- A frozen `@dataclass Params` holding **every** dimension with units (mm) in comments.
  No magic numbers inside geometry code — derive from `Params`.
- `build(p: Params | None = None) -> dict[str, Part]` — one entry per **separately
  printable part**, each already oriented **as it should lie on the print bed**
  (flat face on Z=0, minimal supports).
- Optional `assembly(p=None) -> dict[str, Part]` — parts positioned as assembled
  (used for renders). Non-printed items (glass, screws, the furniture it mounts to)
  may appear here as reference geometry, prefixed `ref_`.
- Optional `sketches(p=None) -> dict[str, Sketch]` — **2D deliverables** (laser/CNC
  cutting outlines, drill/marking templates, sheet-material cut lists such as acrylic
  panels, front elevations). Exported by CI to `exports/<model>/sketches/<name>.dxf|.svg|.png`.
  A model may be *sketch-only*: `build()` returns `{}` and everything is in `sketches()`.
- Coordinate convention for assemblies: X = width, Y = depth (+Y away from viewer),
  Z = up. Units: millimetres.

## 4. Workflow — from user references to merged model

The user supplies references: descriptions, dimensions, wish-lists, photos, sketches.

1. **Intake → Issue.** Open a GitHub issue using the *New model* template
   (`gh issue create --template new_model.md`). Fill in the generic requirements
   (§5) from the references. Copy photos/notes into `models/<name>/references/`.
2. **Clarify.** Any requirement that is ambiguous or missing and that materially
   changes geometry MUST be listed under *Open questions* in the issue.
   - Interactive session: ask the user before modeling.
   - Autonomous/background agent: do **not** stall. Pick a sensible default, record it
     as an *Assumption* (with rationale) in the issue and in `REQUIREMENTS.md`, keep
     the PR as **draft**, and make the assumption a `Params` field so it is cheap to change.
   - Never pretend to have seen a reference you were not given.
3. **Branch.** `model/<name>` for a new model, `model/<name>-<change>` for updates.
4. **Commit-driven development.** Small, buildable commits
   (`<model>: <what>`), e.g. `kallax_door: add rose window tracery`. Every commit
   should pass `uv run pytest models/<name>`. Push early.
5. **Requirements → tests first.** Write `REQUIREMENTS.md` (table `ID | Requirement |
   Verified by`) and the matching tests before/alongside geometry. **Every requirement
   gets a test, or a written reason why it can only be verified by render/print.**
6. **Render-validate every geometric change.** Run
   `uv run python -m tools.render <name>` and **open the PNGs and look at them**
   (contact sheet `renders/<name>/<name>.png`). Check silhouette, proportions,
   missing/floating features, wrong orientation, boolean failures. If it looks wrong,
   it is wrong, even if tests pass — then add a test that would have caught it.
   **Slice-check it** where Docker is available (optional, not run by CI):
   `uv run python -m tools.build <name> && uv run python -m tools.slice_check <name>`.
   Fix what it fails (floating cantilever/regions, off the bed) or record why it is
   acceptable; for support it warns about, find the feature at the reported Z range and
   make it self-supporting or declare it in `models/<name>/slice.json`. Put the summary
   lines (time, filament, support) in the PR. How to read it: `docs/slicer.md`.
7. **Pull request.** `gh pr create --draft` linking the issue (`Closes #N`). Fill in the
   PR template; attach the contact-sheet render (commit a copy to
   `models/<name>/docs/preview.png` and reference it in the PR body).
8. **Review.** A *separate* review pass is required before merge — a second agent /
   fresh session given only the diff + REQUIREMENTS.md (or `/code-review`), or the user.
   Self-approval is not a review. Reviewer checks: requirement traceability,
   printability (§6), render plausibility, parameter hygiene.
9. **Merge.** Only when CI is green, open questions are answered or explicitly
   accepted as assumptions by the user, and review comments are resolved.
10. **Updates.** If the PR is still open → push more commits to it. If merged → new
    issue + new branch + new PR (`Refs #<original>`). Never commit model changes
    directly to `main`.

## 5. Generic requirements checklist (fill for every model)

- **Function / use** — what it does, where it goes, loads it takes.
- **Envelope** — overall dimensions & tolerances; mating dimensions of the thing it fits
  (look these up; cite the source).
- **Interfaces** — screws/inserts/magnets/hinges/glass/other parts; their sizes & clearances.
- **Aesthetics** — style, references, surface detail level, visible faces.
- **Printer** — the user's printer is a **Creality Ender 3 S1: 220 × 220 × 270 mm**
  (X × Y × Z). Every part must fit it in print orientation; keep ~5 mm margin (≤ 215 mm)
  for brim/skirt. Use `tools.checks.BED` / `assert_fits_bed`. Nozzle (default 0.4 mm), material (default PETG for functional, PLA for
  decorative), layer height.
- **Split strategy** — if larger than the bed: segmentation, joints (dovetail, pins,
  pegs), alignment, glue/screw.
- **Quantity / BOM** — non-printed parts (glass/plexi sheets, screws, hinges, magnets).
- **Acceptance** — what the user will check to call it done.

## 5a. 2D sketches — as input and as output

Sketches are planar regions on XY, **Y up, millimetres**. Tooling: `tools/sketch.py`.

**Sketch as a requirement (input).**
- Vector drawings go to `models/<name>/references/`. **DXF is preferred** (it carries
  units). SVG is accepted only if drawn in mm user units; otherwise ask the user for the
  scale or a known dimension and record it as a `Params` field.
- Import with `import_reference(path)`: closed outlines become faces, nested outlines
  become holes, the origin is kept. Check every import with
  `uv run python -m tools.sketch show <file>` and **look at the PNG** before relying on it.
- Turn the drawing into requirements: list its critical dimensions in REQUIREMENTS.md,
  and add a test comparing the model against it: `section_2d(part, plane)` for profiles,
  `sketches()[...]` for 2D outputs, then `assert_iou_at_least(actual, ref, 0.98)`
  plus exact dimension asserts for dimensions that matter (an overall IoU can hide a
  wrong hole size).
- **Raster references** (photos, hand sketches, screenshots) are never imported as
  geometry or tested against directly. Trace the intent into a `concept` sketch in
  code, render it, attach the PNG to the issue and treat it as the requirement **once
  the user approves it**.

**Sketch-first phase (output for approval).** When a model is defined mainly by one
2D view (a front elevation, a panel, a tracery pattern), first implement that view in
`sketches()` (e.g. `"front_elevation"`), commit it, and post its PNG in the issue/PR for
user approval before extruding to 3D. The 3D model must then reuse the same sketch
function, so the approved 2D layout and the 3D part can't drift apart.

**2D checks** (`tools/checks.py`): `bbox2d`, `assert_iou_at_least`,
`assert_min_feature_width(sketch, w)` (finds every region narrower than `w`, including
sharp tips, via erode/dilate). Run the minimum-width check on every sketch that will be
printed or cut.

## 6. Printability rules (defaults; override per model with justification)

| Rule | Default |
|---|---|
| Minimum wall | ≥ 1.2 mm (3 × 0.4 nozzle); structural ≥ 2.0 mm |
| Minimum feature (ribs, tracery) | ≥ 0.8 mm wide, ≥ 0.6 mm tall relief |
| Overhangs | ≤ 45° from vertical without support; prefer support-free |
| Bridges | ≤ 10 mm unsupported |
| Holes / clearances | +0.2–0.3 mm on diameters; sliding fit 0.3 mm/side; press fit 0.1 mm |
| Bed fit | every part fits the bed (Ender 3 S1, 220 × 220 × 270) in its print orientation, ≤ 215 mm recommended |
| Topology | each part is one valid, watertight solid (`tools/checks.py`) |
| Sheet materials | slots +0.3–0.5 mm over nominal sheet thickness (sheet tolerance is large) |

Use `tools/checks.py` (`assert_valid_solid`, `assert_watertight`, `assert_single_body`,
`assert_fits_bed`) in every model's tests.

## 7. Commands

```bash
uv sync                                   # install
uv run pytest                             # all tests
uv run pytest models/<name> -x            # one model
uv run python -m tools.render <name>      # renders -> renders/<name>/
uv run python -m tools.build [<name>...]  # STL+STEP+sketches(DXF/SVG/PNG)+manifest -> exports/<name>/
uv run python -m tools.sketch show <f.dxf|f.svg>  # import a reference drawing, render PNG
uv run python -m tools.slice_check <name>  # slice exports/<name>/ in the OrcaSlicer Docker image (docs/slicer.md)
python -m tools.sync [<name>...]          # tell the registry to snapshot HEAD (REGISTRY_URL, REGISTRY_TOKEN)
python -m tools.sync --history            # import every version from the git history into the registry
uv run ruff check .
```

## 8. CI (`.github/workflows/ci.yml`)

CI builds **only what changed** (`tools/changed.py`), to keep runs small:

| Trigger | Tests | Build + registry version |
|---|---|---|
| PR / push touching `models/<name>/` | that model + `tools/` | that model only |
| PR / push touching shared code (`tools/`, `pyproject.toml`, `uv.lock`, workflow) | **all** models | changed models only |
| Docs-only change | `tools/` only | none |
| Tag `v*` (release) | all | **all** models; their STEP files are attached to the GitHub Release |
| Manual run (`workflow_dispatch`, input `models`) | chosen models | chosen models (`all` = every model) |

CI's build runs `tools.build` (the command the registry runs) as a check; the only
artifact it keeps is `step-<sha>`: the STEP files of the built models (14 days).
A second job (`deploy`) then sends the **model registry**
(<https://models-3d-registry.spis-ai.com>, `docs/registry.md`) a sync event — repository
URL, branch, commit, affected models — and records it as a GitHub deployment
(`model-registry` environment), so the PR / commit gets a *View deployment* link. The
registry fetches that commit itself, gives each affected model a new version (other
models are left as they are) and builds it from source, without tests, when it is first
viewed or downloaded, with the toolchain baked into its image (§2: model code is pure
build123d); builds are cached on its disk.
Users download printable files from the registry (STL, STEP, sketches, renders), or STEP
files from the PR's Actions run or a Release — never commit STL/STEP to git. To release: `git tag v0.X.0 && git push origin v0.X.0`.

## 9. Printer integration (how to go from export to print)

Exports are slicer-agnostic. Integration options, in increasing automation:

1. **Manual** — download from the registry, open STL (or STEP for exact geometry,
   supported by PrusaSlicer ≥2.6 / OrcaSlicer / Bambu Studio), slice, print.
2. **Slicer CLI** — `tools/slice_check.py` slices every exported part with OrcaSlicer
   in a Docker image (`slicer/`, nothing installed on the host) and the committed
   Ender 3 S1 profiles (`slicer/profiles/`). It reports Orca's printability warnings
   (floating cantilevers / regions, off the bed), support / overhang / bridge volume
   with the Z ranges where they occur, print time and filament. Run it after
   `tools.build` and fix or explain what it reports; a part
   meant to print on supports says so in `models/<name>/slice.json`. Local and optional
   (§4 step 6); CI does not run it. Details: `docs/slicer.md`.
3. **Network upload** — send sliced G-code to the printer:
   - OctoPrint: `POST /api/files/local` (header `X-Api-Key`), `print=true` to start.
   - Klipper/Moonraker (Mainsail/Fluidd): `POST /server/files/upload`, then
     `POST /printer/print/start?filename=...`.
   - PrusaLink: `PUT /api/v1/files/usb/<name>` (header `X-Api-Key`, `Print-After-Upload: 1`).
   - Bambu Lab: FTPS upload + MQTT print command (LAN mode), or via Bambu Studio.
   Credentials MUST come from local env vars / secrets, never from the repo. Automated
   printing must never be triggered by CI on `main` without explicit user opt-in.

## 10. Don'ts

- Don't commit generated STL/STEP/G-code.
- Don't hard-code dimensions outside `Params`.
- Don't import external packages in `model.py` (build123d + stdlib + repo helpers only)
  and don't add dependencies for a model.
- Don't merge without a looked-at render and green CI.
- Don't claim a requirement is met without a test or an explicit render/print-only note.
