# hand_capture_cam — requirements

Issue: #40. A compact case for a hand-capture camera mounted near a door handle. The
**Raspberry Pi AI Camera** runs hand detection and triggers a capture by the **Basler
dart daA2448-70uc (CS-mount)**. The **Raspberry Pi 5** (with the official **Active
Cooler**) sends the image to a server. The case mounts on a standard **1/4"-20 tripod
thread** with a CNC Kitchen heat-set insert. A power bank can optionally be zip-tied on.

**References** (user, 2026-12-03): the description above; the Basler product page; the
lens on the dart is a **Tamron M117FM08-RG** (8 mm, F2.4, 1/1.7", Ø 30.5). No photos or
drawings were supplied. Dimensions of the bought parts come from the vendors' drawings,
cited in [`electronic_components/REQUIREMENTS.md`](../electronic_components/REQUIREMENTS.md)
(R12 there). The CNC Kitchen insert numbers come from their *Dimensions & Design
Guidelines* poster: 1/4"-20 × 12.7, hole 8.1, wall ≥ 3.3, blind hole ≥ L + 1.

## Generic requirements (AGENTS.md §5)
- **Function:** hold the Pi 5 + Active Cooler, the AI Camera and the dart with its lens;
  both cameras look the same way from a known position; cool the Pi; mount on a tripod;
  optionally carry a power bank.
- **Envelope:** 91.5 × 39.8 × 66 mm (+ 4.5 mm zip-tie tunnels on top; the dart's collar
  and lens stick out of the front).
- **Interfaces:** see the BOM in [README.md](README.md).
- **Printer:** Ender 3 S1, 0.4 nozzle, PETG, 0.2 mm layers.
- **Split:** `body` (prints front face down) + `lid` (prints outer face down) + `dart_mount` (prints flat).

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Holds the Pi 5 + cooler, AI Camera and dart (with its mated USB plug) without collisions; body and lid do not overlap; the Pi is clamped between front and lid standoffs | `test_r1_*` |
| R2 | Optical axes are parallel (−Y), at the same height and `baseline` (48 mm) apart. The dart is held from behind: a printed mount on its back PCB with 4 M2 inserts (M2 × 16 from the dart's front through its unthreaded corner holes), screwed onto 4 standoffs of the front wall; dart + mount slide in from the open back; the dart's square housing sits in a square cutout of the front wall, front faces flush, so only the collar sticks out and any lens (the user's is Ø 30.5) seats on it | `test_r2_*` |
| R3 | Unobstructed views: nothing of the case is inside the AI Camera's widest field of view (66.3° + 3° tolerance + 1°), as a pyramid from the lens aperture; neither are the dart's lens and the power bank; the AI lens is recessed 1 mm; nothing is in front of the dart's lens | `test_r3_*` |
| R4 | Pi cooling: ≥ 4 mm intake gap over the cooler; the lid grille covers the blower and has ≥ the fan's area open; exhaust slots in the +X wall beside the cooler fins; camera bay vented top and bottom | `test_r4_*`; airflow / temperature under load: **print-only** (run `stress` + `vcgencmd measure_temp`) |
| R5 | Tripod: CNC Kitchen 1/4"-20 insert in a blind round Ø 8.1 hole ≥ 13.7 deep from the bottom face, wall ≥ 3.3 all round, axis vertical, between the cameras | `test_r5_*` |
| R6 | Reachable: USB / Ethernet ports through per-port slots and the dart's USB plug through a closed window in the left (−X) wall, USB-C power through a closed plug-sized hole in the floor (plug envelope tested), the microSD card through a card-sized slot in the otherwise closed right wall (the Pi goes in without the card, the card is pushed in afterwards and ends recessed); the AI Camera ribbon has a clear path (slabs: down from the camera, under the Pi's edge, up its back past the micro-HDMI sockets) | `test_r6_*` |
| R7 | Power bank: two zip-tie tunnels (≥ 5 × 2 mm) on the top face, 40 mm apart; the bank rests on them, clear of the top vents | `test_r7_*` |
| R8 | Printability: each part one valid watertight solid, fits the bed, flat face on the bed; walls ≥ 1.2 (incl. standoff walls), insert wall ≥ 3.3, all openings are rounded slots, bridged where they lie sideways (≤ 10 mm except the microSD slot, the USB-C hole and the dart USB window, up to 23 mm: see A9); front elevation has no feature < 1.2 mm | `test_r8_*`; supports / overhangs: slice check (supports-off pass clean in strict mode; `slice.json` allows the ≈ 2.2 cm³ Orca *would* add under the bridges with supports on) |
| R9 | Screws into heat-set inserts sized to the CNC Kitchen sheet: Pi + lid M2.5 × 25 into M2.5 × 4 inserts in the front standoffs (hole 4.0, blind 5, engages 4.4, does not bottom out); AI Camera M2 × 5 into M2 × 3 inserts (hole 3.2, blind 4.5, wall 1.3, front face intact); dart mount M2.5 into M2.5 × 4 (hole 4.0, blind 5, wall 1.6); every standoff touching a PCB stays inside its datasheet pad (Pi 5.8, AI Camera 4.75, dart 4.2) with 1 mm clear round it; the standoffs clear the sensor housing (1.2), the Pi's modelled parts and the tripod hole | `test_r9_*`, `test_r1_*` |
| R10 | Modelling hygiene: overshoot / overlap do not change the solids; the layout follows the bought parts' dimensions | `test_r10_*` |
| R11 | 2D deliverables: `front_elevation` (both optical axes = hole centres) and `bottom_tripod` (tripod axis) | `test_r11_*` |
| R13 | Fields of view shown in the assembly: a cone per camera from its lens to the target surface `view_dist` (AI Camera from the datasheet; dart from the IMX548 sensor and the 8 mm lens); footprints exported as a sketch; the AI Camera covers the dart's whole view at `view_dist` and the distance from which it does is computed; the case blocks neither | `test_r13_*` |
| R14 | The lid also snaps on: 4 arms (12 × 1.6 × 7 mm) on its top and bottom edges with a diamond tab (0.7 mm, 45° flanks) clicking into diamond grooves inside the top and bottom walls; the tabs engage ≥ 0.4 mm; the arms flex without touching a bought part, at ≤ 4 % strain; the screws stay | `test_r14_*` |
| R15 | Assembly is documented with illustrations: where each heat-set insert goes (type, hole, screw), the steps, the ribbon route (`drawings.py` → `docs/inserts.png`, `assembly.png`, `ribbon.png`) | `test_r15_*` (the insert table matches the model); figures: by eye |
| R12 | Compact: no wider / taller than the Pi plus walls and the cable gaps | `test_r12_envelope` |

## Assumptions (defaults until answered; each is a `Params` field)
- **A1 Orientation:** both cameras look the same way, lenses at the same height, 48 mm
  apart (`baseline`). Closer than ~45 mm, the dart's lens (Ø 30.5, ~38 mm in front of the
  case with the spacer) shows in the AI Camera's left image edge. The case width does
  not change. The AI Camera covers 66 × 52°. The 8 mm lens on the dart covers about
  46 × 39° (IMX548, 6.77 × 5.66 mm sensor). So the AI Camera sees everything the dart
  sees.
- **A2 Pi orientation:** the Pi stands upright behind the cameras with its underside
  towards them. Its USB / Ethernet ports face −X (the same side as the dart's USB
  socket), USB-C points down (power from below), and the Active Cooler faces the back
  lid (the intake).
- **A3 Dart retention (user, 2026-12-03):** the dart is held from behind by a printed
  mount on its back PCB: 4 posts on the 4 pads in the PCB's corners (Ø 2.08 holes on the
  22.4 mm square of the front holes, pads Ø 4.2; Basler's drawing) and a window for the
  I/O socket. The dart's holes are **not threaded** (user checked), so the mount carries
  4 CNC Kitchen M2 × 3 inserts, pressed in from its flat back (4 mm plate). 4 × M2 × 16
  go from the dart's front face through its corner holes into them. **This assumes the
  corner holes run right through the dart, front to back; to confirm on the camera.**
  The mount screws onto 4 standoffs on the inside of the front wall (M2.5 × 8 into
  M2.5 × 4 inserts). The housing sits in a square cutout of the front wall (0.2 mm
  play), its front face flush with the case's (user, 2026-12-03).
- **A4 dart USB:** the plug goes in through the −X wall. A short USB 3 Micro-B → A cable
  (ideally with an angled Micro-B) loops outside to the Pi's USB 3 port on the same side.
- **A5 Lens:** the Tamron M117FM series is, as far as known, **C-mount**. On the CS-mount
  dart it then needs a **5 mm C→CS spacer ring** (`lens_spacer`). No data sheet was found;
  `lens_len` (30) is an estimate and is used only in the render and the clearance test.
- **A6 Estimated part heights:** Pi PCB 1.6, USB stack 16, cooler top 12.5 above the PCB,
  microSD position. See `electronic_components`.
- **A7 Power bank:** an example 100 × 68 × 22 bank lies on top, strapped through two
  tunnels 40 mm apart. The back is the fan intake and must stay free.
- **A9 Closed side windows (user, 2026-12-03):** the dart's USB plug goes in after
  assembly through a closed window sized to its overmold. Its top is a **23 mm bridge**
  when printed front face down, which is more than the §6 10 mm default. The user
  accepted bridging (their printer bridges these easily) and asked for rounded slots
  (`SlotOverall`) for every opening, no pointed tops. The plug openings are sized so the
  rectangular overmold fits inside the rounded ends (length = plug width + thickness). The Pi's port slots still run to the lid: the ports stick 3 mm into
  the wall and must pass when the Pi goes in, and the USB stacks end 0.5 mm below the
  lid anyway. The microSD card goes in through its own slot after assembly.
- **A10 Target surface:** the hand / handle is about `view_dist` = 500 mm in front of the
  case (sets where the view cones end and the footprint drawing).
- **A11 Snap fit (user, 2026-12-03):** the lid clips on with diamond tabs into diamond
  grooves and keeps its 4 screws. The arms sit at X 0 and 25, top and bottom, clear of
  the lid's screw posts, the Pi's USB stack and its GPIO header. They are 12 mm wide and
  bend ~2.2 % (PETG yields at ~4 %).
- **A12 Inserts (user, 2026-12-03):** every screw into the case goes into a CNC Kitchen
  heat-set insert (M2.5 × 4 and M2 × 3), so nothing is self-tapped. The insert standoffs
  are wider than the PCBs' bare pads (Pi 5 pad Ø 5.8, measured from the ring on the
  official drawing; AI Camera Ø 4.75, product brief). So their last 1 mm is a collar
  0.1 mm per side inside the pad: only the pad touches, with 1 mm of room round it for
  parts. In that collar the plastic round the insert is 0.8 mm (Pi) / 0.7 mm (AI
  Camera); below it, 1.2 / 1.3 mm.
- **A8 Insert:** the long 1/4"-20 × 12.7 insert. The short 6.4 version fits the same hole.

## Open questions
- [ ] Lens: confirm the mount type (C → needs the 5 mm spacer), length and weight. A
      longer lens may need a larger `baseline` (R3 test).
- [ ] Do the dart's 4 corner holes run right through it (A3)? The M2 × 16 screws need
      that.
- [ ] dart USB cable routed outside (A4), or inside (+ ~30 mm width)?
- [ ] Which 1/4"-20 insert (12.7 or 6.4)?
- [ ] Power bank size?
- [ ] Is micro-HDMI / GPIO access needed? Not provided now.
