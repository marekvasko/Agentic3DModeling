# Agentic 3D Modeling

Code-first, test-driven, **parametric** models for 3D printing, developed with AI agents
under a normal software lifecycle: **issue → branch → commits → tests + renders → PR →
review → CI exports**.

- Modeling: [build123d](https://github.com/gumyr/build123d) (OpenCascade, Python)
- Every model: `models/<name>/` with `model.py`, `test_model.py`, `REQUIREMENTS.md`
- CI exports **STL + STEP** (3D) and **DXF + SVG** (2D sketches: cutting outlines,
  templates) plus preview renders for every model on every push
- 2D drawings (DXF/SVG) can be given as requirements: models are tested against them
- Rules for agents (and humans): **[AGENTS.md](AGENTS.md)**

## Quick start

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh   # if you don't have uv
uv sync
uv run pytest
uv run python -m tools.build          # -> exports/<model>/*.stl|*.step, renders/<model>/*.png
```

## Getting printable files

Every PR's [Actions run](../../actions) has an `exports-…` artifact with the models that
PR changed. Complete sets of all models are attached to each [Release](../../releases)
(created by pushing a `v*` tag). Load the STL (or STEP) in your slicer.
See AGENTS.md §9 for slicer-CLI and OctoPrint / Moonraker / PrusaLink integration.

## Requesting a model

Open an issue with the **New model** template: describe it, give dimensions, a wish-list,
photos, or a DXF/SVG drawing. The agent fills the generic requirements, asks about anything unclear, and
opens a PR with renders for review.

## Models

| Model | Description |
|---|---|
| [`example_bracket`](models/example_bracket) | Reference L-bracket demonstrating repo conventions |
| [`kallax_gothic_door`](models/kallax_gothic_door) | Gothic tracery lift-off cover (pointed arch, rose window, moulded bars, opal acrylic) for an IKEA KALLAX cell; 2 mm gap all round, hidden-ledge + magnet holders, 5 glued pieces |

## License

MIT — see [LICENSE](LICENSE).
