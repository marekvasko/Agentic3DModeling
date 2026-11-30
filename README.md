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

Browse and download every model at the **model registry**:
<https://models-3d-registry.spis-ai.com> — 3D view, STL / STEP / DXF / SVG per part, a
zip per version, and a version switcher (one version per model per commit). The registry
builds a version from its git commit the first time it is opened or downloaded, and keeps
the result. `…/files/<model>/latest/<part>.stl` always points at the newest `main` commit.

[![Model page: 3D viewer with scene tabs](docs/registry-viewer.png)](https://models-3d-registry.spis-ai.com)

| Parts, downloads and renders open in a drawer |
|---|
| ![Drawer with part table, downloads and slicer buttons](docs/registry-drawer.png) |

The STEP files are also in every PR's [Actions run](../../actions) (`step-…` artifact)
and attached to each [Release](../../releases) (created by pushing a `v*` tag). See
AGENTS.md §9 for slicer-CLI and printer integration.

## How CI and the registry work together

`.github/workflows/ci.yml` has two jobs:

1. **build** — lint, test and build the models that changed. Its only artifact is their
   STEP files (`step-<sha>`).
2. **deploy** — run `python -m tools.sync`, which tells the registry the repository URL,
   branch, commit and the models that commit affects. Nothing is uploaded: the registry
   fetches the commit with git, gives each affected model a new version, and builds it
   (export only, no tests) when somebody first opens or downloads it. The job records a
   GitHub deployment, so the PR / commit shows a **View deployment** link to the model.

`deploy` runs only if the repository variable `REGISTRY_URL` is set and the commit
affects a model; it never runs for PRs from forks. Without a registry everything else
still works.

## Host your own registry

You need a machine with **Docker** that stays on, and a way for GitHub to reach it over
HTTPS. Fork this repository, then:

**1. Start the registry** (on your machine, in a clone of your fork)

```bash
cp .env.example .env
sed -i "s/^REGISTRY_TOKEN=.*/REGISTRY_TOKEN=$(openssl rand -hex 32)/" .env   # the secret CI presents
```

Set `REGISTRY_REPO` in `.env` to the https URL of your fork: the registry builds models
from that repository and no other.

Then pick one:

- **You have nothing yet — Tailscale Funnel** (no domain, no router setup). Install
  [Tailscale](https://tailscale.com/download), enable
  [Funnel](https://tailscale.com/kb/1223/funnel) for your tailnet, and run:

  ```bash
  docker compose -f compose.standalone.yaml up -d --build   # registry on 127.0.0.1:8000
  sudo tailscale funnel --bg 8000                           # prints your public https://<machine>.<tailnet>.ts.net
  ```

- **You already run [Traefik](https://traefik.io) with Docker labels** (this project's
  own setup). Point a DNS name at the machine, put it in `.env` as `REGISTRY_HOST`
  together with your Traefik network / entrypoint / certificate-resolver names, and run:

  ```bash
  docker compose up -d --build
  ```

- **Anything else that gives you HTTPS** (Caddy, nginx, Cloudflare Tunnel): start
  `compose.standalone.yaml` and forward your HTTPS endpoint to `127.0.0.1:8000`.

Open the URL: you should see an empty registry.

**2. Tell your fork where it is** (needs the [GitHub CLI](https://cli.github.com); or use
Settings → Secrets and variables → Actions)

```bash
gh variable set REGISTRY_URL --body "https://<your registry URL>"
grep '^REGISTRY_TOKEN=' .env | cut -d= -f2 | gh secret set REGISTRY_TOKEN
```

**3. Fill it.** With `REGISTRY_REPO` set, a new registry imports every model version
from the repository's git history when it starts (or on demand:
`python -m tools.sync --history`). From then on every PR and every push to `main` that
changes a model gives that model a new version.

To try it without CI: `REGISTRY_URL=… REGISTRY_TOKEN=… python -m tools.sync example_bracket`
(the current commit must be pushed).

Good to know: downloads are public for anyone who has the URL; the token lets its holder
make the registry build (= run) code from your repository, so treat it like CI access.
The image contains the whole build toolchain (installed from `uv.lock` when the image is
built, about 2 GB); the running registry only needs to reach the git host and never
installs anything. After a dependency change, rebuild the image. All data lives in the Docker volume `models-3d-registry_registry-data`;
all of it can be recreated from git. Update with `git pull` and the
same `docker compose … up -d --build` command you started it with. API, URL scheme and
internals: [docs/registry.md](docs/registry.md).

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
