# sprite_printhead — requirements

Issue: #15. Reference model of the Creality Ender 3 S1 print head (Sprite extruder), for
parts that bolt onto it. First user: the Noctua fan shroud (#16). **Nothing here is
printed** — `build()` returns `{}`.

![interface](docs/interface.png)

**Frame:** origin = nozzle tip, X = right (seen from the front of the printer), Y = back,
Z = up, mm.

## Source of the geometry
| Source | What it gives | Trust |
|---|---|---|
| `references/Sprite_extruder_assembly.step`, supplied by the user in `ender-3-s1-pro-sprite-extruder-head-1.snapshot.2.zip` (a FreeCAD export dated 2025-07-25; 25 components, 113 solids) | every envelope, the heatsink fins, the screw axes | community model, **not callipered**. The archive name says **S1 Pro**; the user's printer is a stock S1 (see open questions) |
| Klipper [`printer-creality-ender3-s1-2021.cfg`](https://github.com/Klipper3d/klipper/blob/master/config/printer-creality-ender3-s1-2021.cfg): probe offset x −31.8, y −40.5 | independent check of the frame and of the probe position | the STEP gives −32.4, −41.8: agrees within 1.3 mm |

The STEP file is third-party with an unconfirmed licence and is 18 MB, so it is
**git-ignored**. `model.py` holds the dimensions read from it; `step_parts()` loads the
real geometry when the file is present locally, and the tests marked "STEP" are skipped
in CI.

## What the STEP file shows
- **Heatsink:** a finned block 42.0 × 20.75 × 14.0 mm directly under the extruder
  gearbox, 22–36 mm above the nozzle tip. The fins run left–right; air has to pass
  through it along X. Fins 0.75 mm, gaps 1.5 mm; only **112 mm² of the 290 mm² face is
  open**.
- **Heatsink fan (stock):** a 30 × 30 × 10 mm radial blower standing on the left side of
  the gearbox, *above* the heatsink. It blows down into a printed elbow that turns the
  air 90° into the left end of the fins. Blower and elbow sit inside the left wing of the
  stock front cover (the grille on the left side of the head).
- **Part-cooling fan (stock):** a 40 × 40 × 10 mm radial blower under the motor at the
  front, tilted 30°, feeding a duct that ends 0.65 mm above the nozzle tip.
- **CR-Touch:** front left, and the leftmost point of the head (X = −41.4).
- **Left side:** three Ø2.5 holes run through the gearbox from left to right.

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Reference only: `build()` is empty, `assembly()` holds only valid `ref_*` solids | `test_r1_*` |
| R2 | Frame: origin at the nozzle tip, nothing below Z = 0 | `test_r2_*` |
| R3 | Envelopes equal the STEP components' bounding boxes within 0.05 mm (heatsink, motor, heater sleeve, nozzle, probe, part-cooling fan and duct, heatsink blower) | `test_r3_*` (STEP) |
| R4 | Probe position agrees with the Klipper stock offsets within 1.5 mm | `test_r4_*` |
| R5 | Every listed screw axis is an open hole with a wall around it at its entry in the STEP file; the blower holes are on the 3010 pattern (24 mm), centred on the blower | `test_r5_*` (first one STEP) |
| R6 | Heatsink inlet face and free flow area equal the STEP section | `test_r6_*` (STEP) |
| R7 | `left_extent` is the leftmost point of the whole STEP assembly (the probe) | `test_r7_*` (STEP) |
| R8 | All dimensions are fields of frozen dataclasses; geometry follows them | `test_r8_*` + review |
| R9 | The model matches the user's real head | **measure only** — see open questions |

Bed-fit / watertight / min-wall rules do not apply: nothing is printed.

## Assumptions
- **A1** Stock Ender 3 S1 head, CR-Touch in the factory position, stock part-cooling duct
  (user, #15).
- **A2** The outer geometry of the S1 Pro head in the STEP file equals the S1 head. The
  two differ in the hotend (all-metal on the Pro); cover, fans and heatsink are assumed
  equal until measured.
- **A3** Simplified bodies: axis-aligned boxes (one tilted box). The front cover, the
  X-carriage bracket, belt clamps and cable clip are thin shells that a box cannot
  describe; they exist only in `step_parts()`. `gearbox` is modelled from the top of the
  heatsink upwards.
- **A4** Hole diameters are as modelled in the STEP file. What screws sit in them on the
  real head, and from which side, is not known.

## Open questions
- [ ] **Source and licence of the STEP file** (URL, author). Decides whether it may be
      committed, and how it must be credited.
- [ ] **S1 vs S1 Pro:** is the user's head the same as this model? Calliper checks, each
      one `Params` field: heatsink 42.0 × 20.75 × 14.0; heatsink underside 22.0 mm above
      the nozzle tip; blower 30 × 30 × 10 with its lower edge level with the heatsink top.
- [ ] **Left side with the blower removed:** which screw heads are there, and their size?
      The model has three Ø2.5 through holes at (Y, Z) = (−11.5, 39), (2, 39), (0, 57).
      The stock elbow also has head recesses at about (−19.5, 30.5), (−19, 55.5),
      (−12, 57), (0, 57).
- [ ] **How the stock elbow / blower plate is fixed** (screws, clips, or only trapped by
      the cover), and how the front cover is fixed (the STEP shows two Ø3 holes in a tab
      on the left, towards the carriage).
- [ ] **Clearance at X home:** gap between the left side of the head and the X limit
      switch / left frame when homed. Not in the STEP file.
