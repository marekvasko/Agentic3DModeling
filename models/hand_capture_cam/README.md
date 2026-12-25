# hand_capture_cam

A compact case (91.5 × 39.8 × 66 mm) for a hand-capture camera at a door handle. The
**Raspberry Pi AI Camera** detects hands and triggers the **Basler dart daA2448-70uc**
(CS-mount, Tamron 8 mm lens). The **Raspberry Pi 5** with the **Active Cooler** sends the
image to a server. The case sits on a **1/4"-20 tripod screw**, and a power bank can be
zip-tied on top. Requirements, assumptions and open questions: [REQUIREMENTS.md](REQUIREMENTS.md) (#40).

![preview](docs/preview.png)

## Geometry that matters for the software
Both cameras look straight ahead (−Y). Their optical axes are parallel, at the same
height, **48 mm apart**: the dart on the left seen from the front, the AI Camera on the
right. `sketches()["front_elevation"]` (DXF/SVG) has both axes as hole centres.

| | X (from case centre) | Z (from bottom face) |
|---|---|---|
| dart optical axis | −27.75 | 33.0 |
| AI Camera optical axis | +20.25 | 33.0 |
| tripod thread axis (vertical, 10.35 behind the front face) | −10.0 | — |

The AI Camera's lens tip is 1 mm behind the front face. The dart's square housing sits
in a square cutout of the front wall, its front face flush with the case's; only its
collar (5.5 mm) and the lens stick out. With the 8 mm lens the dart sees about 46 × 39°; the AI Camera sees
66 × 52°, so it covers everything the dart sees. The lens must stay out of the AI
Camera's view. At 48 mm baseline that holds for a lens up to ~31 mm long (spacer not
included). For a longer lens, raise `baseline` by ~0.75 mm per extra mm; the R3 test
checks it. The dart's USB socket faces the left
wall, so its image may need a 180° rotation in software, depending on how Basler defines
"up".

## Fields of view (in the assembly)
`assembly()` shows each camera's view as a transparent pyramid (`ref_view_ai_camera`,
`ref_view_dart`) from its lens to a target surface `view_dist` in front of the case
(default **500 mm**; set it to your distance from the handle). The footprints on that
surface are exported as `sketches/view_footprints.dxf|svg|png`. That drawing is seen from
the target looking at the case: +X is on the right, the dots are the optical axes.

| at 500 mm | horizontal × vertical angle | footprint W × H |
|---|---|---|
| AI Camera (datasheet) | 66.3 × 52.3° (± 3°) | 657 × 495 mm |
| dart, IMX548 behind the 8 mm lens | 45.9 × 39.0° | 392 × 328 mm |

The AI Camera sees **everything the dart sees from 133 mm in front of the case on**
(`full_overlap_dist()`). Closer than that, the 48 mm baseline shifts the dart's view past
the edge of the AI Camera's. The AI Camera focuses from 200 mm.

![views](docs/views.png)
![footprints](docs/view_footprints.png)

## Printed parts (`uv run python -m tools.build hand_capture_cam`)
PETG, 0.4 nozzle, 0.2 mm layers, 3 perimeters, 20 % infill, **supports off**. All openings
are rounded slots (`SlotOverall`); where one lies sideways on the bed its top bridges.
That covers the 2 mm vents, the microSD slot, the USB-C hole and the dart's USB window
(up to 23 mm), and the round 1/4"-20 insert hole. Use good part cooling. The
slice check with supports off is clean in strict mode. Only its auto-support pass lists
support, which is what Orca would add under those bridges if supports were turned on.

| Part | Orientation | Time / filament (Orca, Ender 3 S1) | Notes |
|---|---|---|---|
| `body` | front face down | ≈ 5 h 30 min, 52 g | camera holes and all standoffs (with the dart mount's insert holes) are perpendicular to the bed; the 1/4"-20 hole and rounded slots lying sideways are bridged |
| `lid` | outer face down | ≈ 1 h 47 min, 19 g | intake grille over the cooler; 4 snap arms |
| `dart_mount` | back face down, posts up | ≈ 30 min, 4.3 g | plate behind the dart with 4 M2 inserts (from its back); it screws onto the front-wall standoffs |

## Shopping list (BOM)
**Electronics:** Raspberry Pi 5 + official Active Cooler; Raspberry Pi AI Camera with its
Pi 5 ribbon (15-pin → 22-pin; the 200 mm one fits, 100 mm is tidier); Basler dart
daA2448-70uc CS + Tamron M117FM08-RG (+ **5 mm C→CS spacer ring** if the lens is
C-mount); a short USB 3.0 Micro-B → USB-A cable (0.15–0.3 m, ideally an angled Micro-B
plug); USB-C power (5 V / 5 A recommended; on 3 A the Pi limits USB to 600 mA, still
enough for the dart's ≈ 2 W); optional power bank + 2 zip ties ≤ 5 mm wide.

**Heat-set inserts (CNC Kitchen)**

| Insert | Qty | Goes into | Hole in the print |
|---|---|---|---|
| M2.5 × 4 | 8 | 4 dart-mount standoffs + 4 Pi standoffs | Ø 4.0 × 5 deep |
| M2 × 3 | 8 | 4 AI Camera standoffs + 4 in the `dart_mount` (from its back) | Ø 3.2 × 4.5 / × 4 deep |
| 1/4"-20 × 12.7 (or × 6.4) | 1 | tripod boss, from the bottom face | Ø 8.1 × 13.7 deep |

**Screws**

| Screw | Qty | Holds |
|---|---|---|
| M2.5 × 25 | 4 | lid → Pi → inserts in the Pi standoffs (4.4 mm into the insert) |
| M2.5 × 8 | 4 | dart mount → the case's inserts |
| M2 × 5 | 4 | AI Camera → its inserts |
| M2 × 16 | 4 | dart → mount: from the dart's front face through its corner holes (not threaded) into the mount's inserts |

## Where the heat-set inserts go
Press them in first, with the case empty, from the open back (and the tripod insert
from below); the 4 M2 inserts of the `dart_mount` (13–16, dashed outline) go into the
mount from its flat back. Numbers and colours match the table in the figure: orange =
M2.5 × 4, blue = M2 × 3, red = 1/4"-20.

![inserts](docs/inserts.png)

## Assembly
![assembly](docs/assembly.png)

1. **Inserts** - as above.
2. **AI Camera.** Set its focus for your working distance first (rotate the lens). Plug
   the 15-pin end of the ribbon into it (contacts towards the board). Screw it onto the 4
   short standoffs with 4 × M2 × 5: lens in the small front hole, ribbon socket at the
   bottom.
3. **dart.** Put the `dart_mount` on the dart's back (posts on the 4 corner pads, the
   I/O socket in its window) and screw them together with 4 × M2 × 16 from the dart's
   front face, through its corner holes, into the mount's inserts. Slide dart + mount in
   from the open back until the housing sits in the front wall's square cutout (front
   faces flush), USB socket towards the left wall. Screw the mount to its 4 standoffs
   with 4 × M2.5 × 8.
4. **Pi.** Route the ribbon as in the figure below: down from the camera, along the
   floor, under the Pi's lower edge, up its back, into the CAM/DISP socket nearer the
   micro-HDMI ports (22-pin end, contacts towards the board). Do this before the Pi
   sits down; fold any excess flat. Then lay the Pi (no microSD yet) on the 4 tall
   standoffs: cooler to the back, USB / Ethernet to the left, USB-C down.
5. **Lid.** Push it on until the 4 arms click into the grooves in the top and bottom
   walls (45° diamond tabs, so it can be pried off again). Drive 4 × M2.5 × 25 through
   the lid and the Pi into the inserts; they clamp the Pi.
6. **Finish.** Screw the lens on (with the spacer) from the front. Run the dart's USB
   along the left side to a blue USB 3 port. Plug USB-C power in from below. Push the
   microSD card (contacts towards the Pi's board) through the slot in the right wall; it
   ends recessed in the wall, so use tweezers to take it out. Screw it onto the tripod,
   optionally strap a power bank on top through the two tunnels, and keep the back
   (fan intake) uncovered.

![ribbon](docs/ribbon.png)

The left wall has a slot per Pi port, running to the lid (the ports sit flush with the
wall), and a closed window for the dart's USB plug. The USB-C plug's nearest edge is
about 30 mm from the tripod axis, which clears a typical 38–50 mm quick-release plate.

Other figures: `docs/dart_mount.png` (dart on its mount), `docs/snap_section.png` (snap
fit), `docs/body.png`, `docs/front_elevation.png`, `docs/views.png`,
`docs/view_footprints.png`. Regenerate the assembly figures with
`uv run python -m models.hand_capture_cam.drawings`.
