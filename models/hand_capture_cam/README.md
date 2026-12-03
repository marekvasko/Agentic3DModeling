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
| `dart_mount` | back face down, posts up | ≈ 23 min, 3.5 g | plate behind the dart: its back screws go through it, it screws onto the front-wall standoffs |

## Non-printed parts (BOM)
- Raspberry Pi 5 + official Active Cooler
- Raspberry Pi AI Camera with its Pi 5 ribbon (15-pin → 22-pin; the 200 mm one fits,
  a 100 mm one is tidier)
- Basler dart daA2448-70uc CS + Tamron M117FM08-RG. If the lens is C-mount: **5 mm C→CS
  spacer ring**
- USB 3.0 Micro-B → USB-A cable, as short as possible (0.15–0.3 m), ideally with an
  angled Micro-B plug
- Heat-set inserts (CNC Kitchen): **8 × M2.5 × 4** (4 for the Pi + lid, 4 for the dart
  mount) and **4 × M2 × 3** (AI Camera)
- 4 × M2.5 × 25 screws (lid → Pi → inserts in the front standoffs; 4.4 mm into the insert)
- 4 × M2 × 5 screws (AI Camera → inserts)
- 4 longer screws for the dart's back PCB: the same thread as the dart's own 4 back
  screws (probably M2; check), **about 5 mm longer** than them (the mount adds 4.8 mm:
  plate 2.5 + post 2.3)
- 4 × M2.5 × 6 screws (dart mount → its inserts)
- 1 × CNC Kitchen 1/4"-20 × 12.7 heat-set insert (the 6.4 short one also fits)
- 2 zip ties ≤ 5 mm wide (power bank)
- Power: USB-C from below. 5 V / 5 A recommended. On a 3 A supply the Pi limits USB to
  600 mA, which is still enough for the dart (≈ 2 W).

## Assembly
1. **Inserts.** Press the 1/4"-20 insert into the boss from the bottom face. From the
   open back, press M2.5 × 4 inserts into the tops of the 4 standoffs round the dart's
   place and of the 4 tall Pi standoffs, and M2 × 3 inserts into the 4 short AI Camera
   standoffs.
2. **AI Camera.** Set its focus for your working distance first (rotate the lens).
   Screw it onto its 4 standoffs (M2 × 5 into the inserts) with the lens in the small
   front hole and the ribbon connector at the bottom. Plug in the 15-pin end of the ribbon.
3. **dart.** Take out the dart's 4 back screws, put the mount on its back (posts on the
   corner pads, the I/O socket in the window) and screw it on with the 4 longer screws.
   Slide the dart + mount in from the open back until the housing sits in the front
   wall's square cutout (front faces flush), USB socket towards the left wall, and screw
   the mount onto the 4 standoffs with 4 × M2.5 × 6. Screw on the lens (with the spacer) from the front.
4. **Pi.** Route the ribbon down from the AI Camera, along the floor under the Pi's lower
   edge and up its back. Plug it into the CAM/DISP connector nearer the micro-HDMI ports.
   Fold any excess ribbon flat. Lay the Pi on the 4 front standoffs: cooler towards the
   back, USB / Ethernet to the left, USB-C down.
5. **Lid.** Push the lid on until it clicks: 4 arms on its top and bottom edges have a
   diamond tab that snaps into a diamond groove inside the top and bottom walls (45°
   flanks, so it can also be pried off). Then drive the 4 M2.5 × 25 screws through the
   lid and the Pi into the inserts in the front standoffs; they clamp the Pi.
6. **Cables.** Run the dart's USB along the left side to a blue USB 3 port. Plug USB-C
   power in from below (a closed hole in the floor; plug it in after assembly).
7. **microSD.** Push the card (contacts towards the Pi's board) through the card slot in
   the right wall into its socket. It ends recessed in the wall, so it can't snag or be
   pulled out by accident; take it out with tweezers. Put the Pi in *without* the card.

The left wall has a slot per Pi port, running to the lid (the ports sit flush with the
wall), and a closed window for the dart's USB plug. The USB-C plug's nearest edge is about 30 mm from the tripod axis,
which clears a typical 38–50 mm quick-release plate.
8. **Mount.** Screw it onto the tripod. Optionally strap a power bank on top with two
   zip ties through the tunnels. Keep the back (fan intake) uncovered.
