# ring_stump

Tree-stump ring holder for the sink side. Rings go in the funnel-shaped bowl; water that comes with
them drains through the centre hole (and, in one variant, cracks) in the floor straight
into channels under it that come out hidden between the roots.

![preview](docs/preview.png)
![underside](docs/underside.png)
![cutaway](docs/cutaway.png)

## Print

- Two alternatives, print **one**: `stump` (centre hole plus three cracks in the bowl
  floor) or `stump_no_cracks` (centre hole only). Printed as they stand, **supports off**: the
  channel roofs are flat bridges 3.2 mm wide, and the floor above them is 1.6 mm thick.
  (The slice check passes without supports; its auto-support pass would fill the
  channels with about 0.8 cm³ - do not enable it.)
- PETG, 0.4 mm nozzle, 0.2 mm layers; about 3.5 h and 40 g with the repo's Ender 3 S1 profile.
- 3 perimeters or more, so the rim wall and the bark ridges are solid.
- Rinse it now and then: the channels are open from below.

## Changing it

Everything is in `Params` (`model.py`): `base_d`, `top_d`, `height`, `flare` (how low
the roots spread), `root_count` (tested 3–7; 8 fails at the bowl fillet), `floor_slope` (how steep the funnel is), `wall`, `floor_thickness` and `channel_h` (together
they set how deep the bowl goes), the drain sizes. `Params` refuses sets that cannot work
(flat floor, channels wider than a bridge). Requirements and
assumptions: `REQUIREMENTS.md`.
