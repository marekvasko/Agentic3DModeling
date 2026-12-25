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

**Model code uses build123d's algebra mode**: shapes are made, placed and combined with
expressions (`Box(...)`, `Pos(...) * shape`, `a + b`, `a - b`, `extrude(sketch, h)`,
`fillet(edges, r)`), split into functions that return shapes. Do not use builder mode
(`with BuildPart() as bp:` / `BuildSketch` / `BuildLine`). The registry's build tree
(`docs/registry.md`) is captured from the calls `build()` makes; in builder mode shapes
are passed on inside the builder, so the steps of a part cannot be linked and its tree
is nearly empty. The same capture gives the registry's step view (what each step
removed and added, in 3D); it needs nothing from a model beyond this style.

## 3. Repository layout

```
models/<model_name>/          # snake_case, one directory per model (= one issue)
    model.py                  # Params dataclass + build() (+ optional assembly()); style: §3a
    test_model.py             # requirement-traced tests
    REQUIREMENTS.md           # requirements table, assumptions, open questions
    references/               # user-provided photos, DXF/SVG drawings, notes (optional)
    README.md                 # print settings, assembly/BOM, hardware (optional but encouraged)
tools/                        # shared build/render/check helpers (+ sync.py, viewer.py)
registry_server/              # hosted model registry: builds from git, web viewer (docs/registry.md)
compose.yaml                  # deploys the registry behind Traefik
exports/  renders/            # generated, git-ignored, written in the worktree you run from (§4.3);
                              # the registry builds them per commit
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

## 3a. Modeling idioms (how geometry is written)

These rules are about *how* a shape is constructed, not what it looks like: two models
with the same solid can differ in all of them. `models/example_bracket` shows them.
Deviate only with a comment at the spot saying why.

**1. A repeated feature = one shape × one set of locations × one boolean.** Build the
feature once at the origin, place it with a location pattern, combine it in a single
operation. No `for` loop with a boolean per instance, no hand-written centring
(`(i - (n - 1) / 2) * pitch`) or `cos`/`sin` placement.

```python
slot = Box(p.vent_w, p.wall + 2 * p.cut_overshoot, p.vent_h)        # at the origin
part -= Pos(cx, cy, cz) * GridLocations(p.vent_pitch, 0, p.vent_count, 1) * slot
```

| Case | Use |
|---|---|
| row / grid at constant pitch | `GridLocations(x_pitch, y_pitch, nx, ny)` — centred on its origin |
| around a centre | `PolarLocations(radius, count, start_angle)` — turns each instance; `rotate=False` keeps its orientation |
| honeycomb | `HexLocations(apothem, nx, ny)` |
| irregular positions (computed, or shared with tests) | `Locations(*points) * shape` |
| left/right or top/bottom twins | `shape + mirror(shape, Plane.YZ)`, or a 2 × 1 / 2 × 2 `GridLocations` |

- Move or turn a whole pattern by multiplying from the left:
  `Pos(...) * Rot(...) * GridLocations(...) * shape`. A moved pattern is a plain
  `list[Location]` and `locations * shape` a plain list of shapes: that list *is* the
  pattern. A *layout function* returns the pattern or such a list.
- Derived layout coordinates (`row_x = p.length / 2 - p.inset - p.peg_d / 2`) are fine;
  what is banned is arithmetic per instance.
- A function that returns positions for the tests (`pins()`, `vent_xs()`) is fine, and
  so is computing a *count* (`n = int(span // pitch) + 1`). The geometry then uses
  `Locations(*points)` / `GridLocations(pitch, 0, n, 1)`, not a loop over the points.
- Use the same layout function for the 3D feature and for its 2D sketch (drill template,
  layout), so the two cannot drift apart.
- A loop is right only when the instances differ in **shape**, not just in position.
  Then collect the shapes in a list and combine them once (rule 2).

**2. One boolean for many operands.** `part - [a, b, c]`, `part + shapes`,
`Sketch() + shapes`, `part.cut(*cutters)`. Do not fold a list one element at a time
(`out = out + s` in a loop): it is several times slower and gives the same result.
A pattern times a shape is already such a list, and `locs_a * s1 + locs_b * s2` joins
two of them (list concatenation, no boolean yet): the operand list for one cut or fuse.

**3. Build at the origin, then place.** Size a primitive by its dimensions, choose its
reference point with `align=`, position it with `Pos` / `Rot` / a pattern. Helpers that
take absolute corner coordinates (`_box(x0, x1, y0, y1, z0, z1)`) are acceptable for a
one-off feature bounded by layout coordinates, never for a repeated one. Write the
placement as `Pos(...) * pattern * shape`; a shape moved *before* it is patterned
(`pattern * (Pos(...) * shape)`) is only the same thing for a shift along the pattern's
axis (lifting a hole to the top face) - with `PolarLocations` any other shift ends up
somewhere else.

**4. Chamfers and fillets are operations on edges.** `chamfer(edges, length)` /
`fillet(edges, radius)` with the edges picked by selectors
(`part.edges().filter_by(Axis.X).group_by(Axis.Z)[-1]`, `sort_by`). Pick the narrowest
set: "every edge at this height" also catches the rims of holes and slots, so take one
face's outline (`part.faces().sort_by(Axis.Z)[-1].outer_wire().edges()`) or chamfer the
outline before the holes are cut. Do not cut a chamfer with a rotated box. If OCCT cannot fillet a particular edge set, say so in a comment at
the fallback.

**5. Draft and flare with `extrude(sketch, h, taper=angle)`**, not a `loft` between two
hand-sized copies of the same outline.

**6. Overshoot and overlap are parameters.** A cutter that must stick out of the face
it cuts uses one `Params` field (`cut_overshoot`, around 1 mm), not bare lengths
(`0.01`, `0.1`, `1.0`) added to its size. An added feature that must sink into its
parent so the two fuse into one body uses a second field (`fuse_overlap`, around
0.01 mm): it is small because, unlike a cutter, it must not come out of the other side
of a thin wall. Neither may change the solid: a test that varies them and compares the
volumes shows that. (A count such as `n + 1` is not an overshoot.) The ready-made hole
objects bring their own overshoot on the mouth side; give them
`depth = thickness + cut_overshoot`.

**7. Use the ready-made objects when the feature is one of them**: `CounterBoreHole` /
`CounterSinkHole` for screw heads, `SlotOverall` / `SlotCenterToCenter` for rounded
slots, `RectangleRounded`, `RegularPolygon`; true arcs (`RadiusArc`, `CenterArc` →
`make_face`) instead of arcs sampled into polygon points, unless the construction needs
the segments (comment why). When a sketch reused for the 3D part already holds the
through hole, still cut the complete `CounterSinkHole` / `CounterBoreHole` at the same
layout function with the same `Params` diameter: cutting the bore twice is intended,
hand-building the cone to avoid it is not.

**8. Model in the as-used frame, re-orient once in `build()`.** Build each part where it
sits in the assembly (§3 coordinate convention), so `assembly()` returns the parts as
modelled; `build()` only turns each part onto the bed (`Pos(...) * Rot(...) * part`).
Do not model in print coordinates and transform back for the assembly.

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
3. **Branch — in a worktree of your own.** `model/<name>` for a new model,
   `model/<name>-<change>` for updates. Several sessions share this repository, so:
   - **The main checkout is left untouched.** Do not switch its branch, commit in it,
     or edit, create or delete files in it. The only git commands to run there are the
     ones that leave its files and branch alone: `git fetch`, a fast-forward `git pull`
     of the branch that is checked out, and `git worktree add|remove|list|prune`.
   - **Every branch gets its own git worktree**, created before the first edit, in the
     sibling directory `../<repo>-worktrees/<name>` (e.g.
     `../Agentic3DModeling-worktrees/quiz_medal`):
     `git worktree add ../<repo>-worktrees/<name> -b model/<name> origin/main`
     (an existing branch: `git worktree add ../<repo>-worktrees/<name> model/<name>`).
   - Run **everything** from the worktree: `uv sync` (each worktree has its own
     `.venv/`), tests, renders, builds, commits, pushes. The tools write `exports/` and
     `renders/` into the checkout whose code runs, so running them from the worktree
     keeps the output there. If your shell's working directory does not persist between
     commands, `cd <worktree> &&` in every command or use absolute paths. Never fall
     back to the main checkout.
   - When the PR is merged or closed: `git worktree remove <path>` and
     `git branch -d <branch>`.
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
   printability (§6), render plausibility, parameter hygiene, modeling idioms (§3a:
   read `model.py` for loops with a boolean per instance and hand-computed placement).
9. **Merge.** Only when CI is green, open questions are answered or explicitly
   accepted as assumptions by the user, and review comments are resolved.
10. **Updates.** If the PR is still open → push more commits to it. If merged → new
    issue + new branch in a new worktree (step 3) + new PR (`Refs #<original>`).
    Never commit model changes directly to `main`.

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
# in the main checkout (§4.3: only fetch/pull and worktree commands there)
git fetch origin
git worktree add ../<repo>-worktrees/<name> -b model/<name> origin/main  # new branch, own worktree
git worktree add ../<repo>-worktrees/<name> model/<name>                 # existing branch
git worktree remove ../<repo>-worktrees/<name> && git branch -d model/<name>  # PR merged/closed
# everything below: from the worktree (cd ../<repo>-worktrees/<name>)
uv sync                                   # install (once per worktree)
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
files from the PR's Actions run or a Release — never commit STL/STEP to git. To release: bump `version` in `pyproject.toml` (`uv lock`), then `git tag vX.Y.Z && git push origin vX.Y.Z`.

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

- Don't work in the main checkout: no branch switch, commit, edit or new file there —
  only `git fetch`, fast-forward `git pull` and `git worktree …`. Work in a worktree of
  your own (§4.3).
- Don't commit generated STL/STEP/G-code.
- Don't hard-code dimensions outside `Params`.
- Don't write models in builder mode (`with BuildPart()`); use algebra mode (§2).
- Don't place repeated features with a loop of booleans or hand-computed positions; use
  a location pattern and one boolean (§3a).
- Don't import external packages in `model.py` (build123d + stdlib + repo helpers only)
  and don't add dependencies for a model.
- Don't merge without a looked-at render and green CI.
- Don't claim a requirement is met without a test or an explicit render/print-only note.
