# Slice check (OrcaSlicer in Docker)

`tools/slice_check.py` slices every exported part with **OrcaSlicer 2.5.3** and the
committed **Creality Ender 3 S1** profiles, and reports printability problems that only a
slicer sees. The slicer runs only in a Docker image built from `slicer/`. Nothing is
installed on the host, in the uv environment or in the model registry.

```bash
uv run python -m tools.build example_bracket        # exports/<model>/*.stl first
uv run python -m tools.slice_check example_bracket  # builds the image on first use
uv run python -m tools.slice_check --all --json     # every exported model, as JSON
```

Example output:

```
PASS  example_bracket/bracket  52.2 min, 8.1 g, 209 layers; support 39.4 mm3, overhang wall 0.4 mm3, bridge 1.9 mm3
    warning: needs 39.4 mm3 of support at Z 0.2-0.2, Z 24.2-28.05
FAIL  filament_dry_box/cartridge_lid  21.4 min, 3.3 g, 39 layers; support 72.3 mm3, ...
    error: [slicing_warning_non_critical] It seems object cartridge_lid.stl has a floating cantilever. ...
FAIL  kallax_gothic_door/front_bl
    error: slicing failed (-102): Found G-code in unprintable area ...; off the 220 x 220 bed: Skirt reaches X 9.5..210.5, Y -2.6..222.6
```

## What it checks

Each part is sliced twice, as `build()` lays it on the bed (arranged to the bed centre,
never auto-oriented or rotated):

| Pass | Settings | Reports | Fails the part when |
|---|---|---|---|
| 1 | supports **off**, `--strict` | Orca's own warnings: *floating cantilever*, *floating regions*, object outside the print volume, empty or failed slices; for "G-code in unprintable area", which feature leaves the bed (e.g. skirt/brim) | any warning or error (skipped for parts declared `"supports": true`) |
| 2 | auto supports at **45°** (AGENTS.md §6), `--export-statistics` | print time, filament (g), layers; support, overhang-wall and bridge volume (mm³); the **Z ranges** where support and overhang walls are generated, to trace them to a feature | support volume above the part's `max_support_mm3` |

Support needed by a part that is not declared to use it is a **warning**: small amounts
(the top of a horizontal hole, a chamfer) are often fine. Find the feature at the Z range
given, then make it self-supporting (teardrop hole, 45° chamfer) or accept it.

Outputs: `exports/<model>/slice/<part>/{no_support,support}/` (G-code, `result.json`,
`plate_1.statistics.json` with per-layer and per-feature totals) and
`exports/<model>/slice/report.json`.

## Per-model settings: `models/<name>/slice.json` (optional)

```json
{
  "filament": "pla",
  "parts": {
    "medal": {"supports": true, "max_support_mm3": 200}
  }
}
```

- `filament`: `petg` (default) or `pla`.
- `parts.<part>.supports`: the part is meant to print on supports; pass 1 is skipped.
- `parts.<part>.max_support_mm3`: fail above this support volume, e.g. `0` for a part
  that must print support-free.

## The image (`slicer/`)

- `Dockerfile`: Ubuntu 24.04 plus the official OrcaSlicer AppImage (version and sha256
  pinned), extracted because containers have no FUSE. The CLI slices without a display;
  only the GTK/WebKit libraries the binary links against are installed. The image is
  large (~1.9 GB), most of it the AppImage itself. Build by hand:
  `docker build -t agentic3d/orca-slicer:2.5.3 slicer/`.
- The release ships its printer profiles compiled (`.opc`), and the CLI resolves a
  profile's `inherits` only for printers installed through the GUI. So the image also
  holds the same tag's **JSON** profiles (Creality + Orca filament library), and
  `orca_cli.py` (the entry point) flattens each `--load-settings` / `--load-filaments`
  file over its `inherits` chain before calling Orca. Committed profiles therefore only
  list what differs from a stock preset.
- `profiles/`: machine (Ender-3 S1 0.4 nozzle; `printer_structure` overridden so arrange
  does not turn parts to run along Y, which would hide a wrong orientation), two
  process profiles (0.20 mm Standard with supports off / auto at 45°) and filaments
  (Generic PETG / PLA). To use your own Orca settings, export the presets from the GUI
  and put the changed keys into these files.
- Upgrading Orca: change `ORCA_VERSION` and `ORCA_SHA256` in the Dockerfile,
  `ORCA_VERSION` in `tools/slice_check.py` (a test checks these agree) and the image tag
  in this file; rebuild and re-run
  `uv run pytest tools/test_slice_check.py`.

Use the image directly for anything else the Orca CLI does (it is Orca's CLI with the
profile flattening in front):

```bash
docker run --rm -v "$PWD:/work" -v "$PWD/slicer/profiles:/profiles:ro" agentic3d/orca-slicer:2.5.3 \
  --load-settings "/profiles/machine_ender3s1.json;/profiles/process_no_support.json" \
  --load-filaments /profiles/filament_petg.json --arrange 1 --slice 0 \
  --export-3mf part.3mf --outputdir out exports/<model>/<part>.stl
```

With rootful Docker add `--user "$(id -u):$(id -g)"` so outputs are not owned by root
(`tools/slice_check.py` does this itself).

## Not in CI

The slice check is a local, optional tool for agents and people (AGENTS.md §4 step 6):
building the image and slicing every part would slow CI down a lot. CI never builds
the image; the Docker tests in `tools/test_slice_check.py` skip where it is missing.

## Workflow for an agent

1. `uv run python -m tools.build <name>`, then `uv run python -m tools.slice_check <name>`
   (add `--json` for machine-readable output; the image builds itself on first use,
   which takes a few minutes and ~2 GB).
2. **FAIL** lines are Orca's own verdicts. Fix the geometry (re-orient in `build()`,
   add a chamfer or fillet under an overhang, shrink a part that fills the bed), or, for a
   part that really is printed on supports, declare it in `models/<name>/slice.json`.
3. **Support warnings**: take the Z range, find the feature at that height in the
   model, and decide: make it self-supporting (45° chamfer, teardrop hole) or accept it
   (say why in REQUIREMENTS.md / the PR). `exports/<model>/slice/<part>/support/plate_1.statistics.json`
   has per-layer detail if a range is unclear.
4. Copy the PASS/FAIL summary lines into the PR description.
