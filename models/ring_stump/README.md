# ring_stump

Tree-stump ring holder for the sink side. Rings go in the funnel-shaped bowl; water that comes with
them drains through the pith hole and the cracks in the floor, into a sump and out
through channels hidden between the roots.

![preview](docs/preview.png)
![underside](docs/underside.png)
![cutaway](docs/cutaway.png)

## Print

- Two alternatives, print **one**: `stump` (centre hole plus three cracks in the bowl
  floor) or `stump_no_cracks` (centre hole only). Printed as they stand, no support
  (slice check: 0 mm³).
- PETG, 0.4 mm nozzle, 0.2 mm layers; about 3.6 h and 41 g with the repo's Ender 3 S1 profile.
- 3 perimeters or more, so the rim wall and the bark ridges are solid.
- Rinse it now and then: the sump and the channels are open from below.

## Changing it

Everything is in `Params` (`model.py`): `base_d`, `top_d`, `height`, `flare` (how low
the roots spread), `root_count` (tested 3–7; 8 fails at the bowl fillet), `bowl_depth`, `floor_slope` (how steep the funnel is),
`wall`, the drain sizes. `Params` refuses sets whose drains cannot work (bowl too deep for
the sump, flat floor). Requirements and
assumptions: `REQUIREMENTS.md`.
