# filament_dry_box

Minimal-plastic dry box for one filament spool (default Prusament). See `REQUIREMENTS.md`.

![preview](docs/preview.png)
![sections](docs/sections.png)
![catch](docs/catch.png)
![cartridge](docs/cartridge.png)
![cartridge renders](docs/cartridge_renders.png)
![lid](docs/lid.png)

For another spool width change `Params.spool_w` (overall spool width in mm) and rebuild:
the box depth, rollers, axles, port height and cartridge length follow.

## Desiccant bead size
Set `Params.bead_min` to the smallest bead you have (default 2.0 mm) and rebuild: every
vent slot in the cartridge body and the ring slots in its lid become `bead_min - 0.4` mm
wide (1.6 mm by default). Tested from 1.2 to 4 mm beads. Other knobs: `cart_slots` (number
of slots round the body, default 24) and `cart_slot_margin` (solid band at the ends and
between the two tiers; a smaller value gives taller slots).

## Print
| Part | Qty | Orientation | Notes |
|---|---|---|---|
| `tub` | 1 | back face down | 211 × 213 mm: centre it, skirt only (no brim room). No supports |
| `cover` | 1 | outer face down | 214.4 × 214.4 mm, ribs up |
| `roller` | 2 | upright | 3 perimeters |
| `clip` | 6 | on its side (as exported) | 100 % infill |
| `cartridge` | 1 | open end up | slots bridge 1.6 mm |
| `cartridge_lid` | 1 | disc down | |

PETG, 0.4 nozzle, 0.2 mm layers. Tub and cover: 4 perimeters (walls are solid), 5 bottom
layers so the faces are airtight. Print the tub's axles slowly (they are 8 mm wide and 70 mm tall).

## BOM (non-printed)
- 4 × 608 bearing (8 × 22 × 7)
- 0.75 m **closed-cell** silicone sponge cord, 3 mm round (solid cord is too stiff for the
  clips; open-cell foam is not airtight)
- 1 × M6 heat-set insert (8.0 mm hole, ≤ 9.5 mm long) + 1 × PC4-M6 push-fit, 4 mm PTFE tube
- ~54 g silica gel beads (≥ 2 mm)

## Assembly
1. Melt the M6 insert into the port boss from outside, screw in the PC4-M6 fitting.
2. Press a bearing into each end of both rollers, up to the stop. Slide the rollers onto
   the axles (the end with the bearing flush goes first, towards the back face).
3. Press the cord into the cover groove, butt the ends at the top.
4. Fill the cartridge, drop the lid in (lugs into the three entry slots) and turn it
   clockwise about 23° until it clicks. Lower the cartridge onto the mount ring in the
   middle of the back face (foot lugs into the entry slots) and turn it clockwise until it
   clicks. It can also be taken out and put back with the spool in place.
5. Slide the spool over the cartridge onto the rollers, feed the filament through the port.
6. Press the cover on (the two sockets find the axle tips) and fit the six clips: hook the
   lower jaw under the catch, then push the upper jaw over the cover edge until its nub clicks into the notch. To release,
   pull the tab at the bottom of the clip outwards.
