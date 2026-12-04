# sprite_noctua_housing — requirements

Issue: #43 (refs #15 head reference, #16 first shroud). Head geometry:
`models/sprite_printhead`. **Draft: designed without photos of the head with the stock
housing removed. Every fixing detail that only a photo can confirm is an assumption
below and a `Params` field. Not test-printed.**

A printed replacement for the stock black housing of the Ender 3 S1 print head
(Sprite). The stock housing, the 3010 heatsink blower and its elbow duct come off. The
replacement covers the breakout board, carries a quiet Noctua NF-A4x10 heatsink fan with
its duct, and holds the stock CR-Touch.

![parts](docs/preview.png)

Frame: origin = nozzle tip, X right, Y back (towards the gantry), Z up, mm.

## Concept
- **Fan on the left, pushing (+X) through the fins**, the stock flow direction. The
  exhaust leaves the open right end of the heatsink as it does now. The fan's intake
  face is flush with the CR-Touch at **X −41.41**, so the head is **no wider on either
  side** (user choice). The fan sits where the stock blower stood, in front of the
  board's left edge.
- **Duct:** a straight converging loft, 12.6 mm long, from the fan (32.4 × 36 mm inlet,
  87 % of the fan's Ø38 opening) to the heatsink inlet face (20.55 × 14 mm, 99 % of the
  face). Walls converge at ≤ 43.2° and are 1.2 mm thick measured normal to the wall.
  There is no turn; the mouth stops 0.3 mm short of the heatsink. The rest of the fan's
  opening is closed by the seat: the fan plate reaches back to the board, so no air
  bypasses the duct except a 4 mm² sliver at the board's edge.
- **Three parts**, so the fan and the probe come off without taking the head off the
  carriage:

| Part | Holds | Attached and located by | Prints on | Size as printed | Slice (Orca, PETG 0.2 mm) |
|---|---|---|---|---|---|
| `back_plate` | the board (2 stock screws); covers its front | stock places: the same 2.8 mm stack between gearbox and board, the bracket's 2 back screws threading into it (A2), the tab under the side-plate screw (Y 0, Z 57) | back face | 57.1 × 50.5 × 14.5 mm, 8.0 cm³ | 55.5 min, 9.9 g, no support |
| `fan_duct` | Noctua fan (3 screws), duct, cable box | 2 × M3 × 10 from the left into a post on the back plate; a spigot at the upper screw in a pocket of the post, a snug hole at the lower one; the duct's back bears on the back plate | fan face | 57.0 × 40.0 × 12.6 mm, 5.8 cm³ | 45.8 min, 7.0 g, no support |
| `probe_mount` | CR-Touch (2 stock screws) | 2 × M3 × 10 from the front into the module: it hangs by an open slot on the upper screw, a snug hole at the lower one, its upright against the module's front wall | platform underside | 16.9 × 27.6 × 22.7 mm, 1.7 cm³ | 18.5 min, 2.0 g, no support |

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Covers the breakout board's **front face** as the stock housing does: ≥ 80 % of it (stock openings kept), to its left edge (the fan plate where the back plate is notched for it); the pins of the top connectors sit in closed V-grooves. The board's left **edge** is covered by the fan frame up to Z 49 and open above, where the stock housing wrapped it (deviation, open question) | `test_r1_*` |
| R2 | Fixed where the stock housing is: same plate (Y 8.2…11.0, 2.8 mm); board pilots at the stock screws; **pilots with bosses at the bracket's back screws** (A2); the stock tab with a snug hole and a seat under the side-plate screw. In the STEP file the stock solid has the same holes, its plate is solid on the bracket screws' axes and the gearbox has no hole there | `test_r2_*` (two STEP) |
| R3 | Removable without taking the extruder apart: module screws reachable from the left, probe-mount screws from the front, with all parts fitted; the probe mount (with the probe) slides off forward and the module (with the fan) to the left without touching the head | `test_r3_*` |
| R4 | Noctua NF-A4x10 interface: intake flush with the CR-Touch (no extra width), flat seat under ≥ 60 % of the frame, 3 pilots on the 32 mm pattern with ≥ 6 mm thread and material around them, ≥ 80 % of the fan opening into the duct, the rest closed (< 5 mm² bypass) | `test_r4_*` |
| R5 | Duct sealed to the heatsink end, short, no sharp turn: port = heatsink inlet face (≥ 95 %), closed rim at the mouth, gap ≤ 0.5 mm; air path free and never narrower than the port (only converging); straight, ≤ 15 mm, walls ≤ 44°; walls ≥ 1.2 mm normal to the wall (measured); port > 2 × the free area between the fins | `test_r5_*` |
| R6 | CR-Touch in the stock position: pilots at the STEP holes (18 mm apart), platform on the probe's top face, ≥ 6 mm thread, connector on top reachable. The Klipper / Marlin XY offsets stay; the Z offset is re-calibrated | `test_r6_*` + R2 STEP check of the holes |
| R7 | Cable routes from the probe and the fan to the top of the board: through notches and the module box, out at the top-left corner, back outside the fan plate, clear of the module screws' heads | `test_r7_*` (3 mm lanes clear of all parts, heads and the head) |
| R8 | No collision with anything that stays on the head, including the parts and the fan with each other: simplified head plus STEP-derived keep-outs always, the real STEP geometry when present. The keep-outs contain what they stand for in the STEP file | `test_r8_*` (two STEP) |
| R9 | Envelope: not left of the CR-Touch (X −41.41), not right of the bracket's side plate (26.92), not lower than the probe (Z 1.53), not above the stock housing (72.7), not behind the bracket's back plate (Y 16.5); **≥ 4.5 mm above the silicone sock** (PETG, A10) | `test_r9_envelope` |
| R10 | Printable: each part one valid watertight solid on Z = 0, fits the Ender 3 S1, no overhang > 45° except the ≤ 0.6 mm flat tops of the teardrop holes; walls ≥ 1.2 mm, features ≥ 0.8 mm | `test_r10_*` + slice check (table above) |
| R11 | Parametric: follows `sprite_printhead.Params`; `cut_overshoot` / `fuse_overlap` do not change the solids | `test_r11_*` |
| R12 | Keeps the heatsink cool enough (no heat creep on a long PLA print) and is quieter than stock | **print only**: airflow through 112 mm² of fins at ~2 mmH₂O can only be judged on the printer |
| R13 | Fits the user's real head (S1, not S1 Pro): screw sizes, board-screw thread, the notch for the tab, the connector on the CR-Touch, cable lengths, the extruder lever's travel | **measure / print only** (open questions) |
| R14 | Hardware listed in a BOM; every screw has ≥ 5 mm of thread and its length fits the pilot (module screws: tip ≤ 1 mm into the open box) | `test_r14_screw_lengths_fit` + README |
| R15 | Module and probe located **by form**, not by screw friction alone: module = side plate on the post (X), spigot in a pocket at the upper screw and a snug hole at the lower one (Y, Z), duct back bearing on the back plate (≥ 150 mm²), its weight turning it onto that stop; probe mount = hung by a slot on the upper screw, snug hole at the lower one, upright against the module | `test_r15_*`; repeatability **print only**: `PROBE_ACCURACY` range and the probe's XY after removing and refitting both parts |

## Assumptions
- **A1 Head geometry** = the community STEP file of an S1 **Pro** head
  (`sprite_printhead`, A2 there). The user's photos of the right side agree with it.
- **A2 Stock housing fixing, from the STEP only** (no photos of the head without it):
  - **the bracket's two back screws** at (X, Z) = (−6.8, 49.5) and (7.2, 49.5) come from
    behind through the bracket's bosses and the board. In the STEP file the stock plate is
    solid on both axes and the gearbox cover and frame have no hole there, so the screws
    can only cut their thread into the housing. The bosses' bores are Ø2.5, too small for
    an M3 to pass, so the screws are assumed **M2.5 self-tapping**: the replacement has
    **Ø2.2 pilots with 3.8 mm of thread** in bosses (`bracket_pilot_d`), which can be
    drilled to 2.7 (M3) or 3.4 (passing through) once the screws are known;
  - the tab under the side-plate screw at (Y 0, Z 57) is clamped by that screw;
  - the board hangs on the plate with two screws at (−27.4, 69.7) and (20.6, 69.7). Their
    Ø2.25 pilots suggest M2.5 self-tapping screws; replacement pilots Ø2.2, 3.8 mm deep
    (stock 4.3: the bosses must stay clear of the gearbox).
  - The two unexplained clearance holes of the stock plate, Ø3.75 at (−12.3, 27.6) and
    Ø7 at (18.1, 27.7), and the notch under the throat are kept as they are.
- **A3 Screw heads on the left of the gearbox:** the stock elbow had recesses at
  (Y, Z) = (−12, 57), (0, 57) and (−19, 55.5). They are kept free (Ø6 × 3 mm keep-outs).
  The holes at (−11.5, 39) and (2, 39) are assumed flush on the left.
- **A4 CR-Touch connector** on the top of the probe, at its centre: the platform has a
  notch (10 × 11.5 mm) there, open to the left. The platform rests 0.08 mm above the stock
  platform face (on the probe's top face as the STEP gives it), so the **Z offset must
  be re-calibrated** after fitting.
- **A5 The fan's rear-top corner** (Y +8.4, Z 45) would need a boss inside the back
  plate, so the fan is held by 3 screws (front-bottom, front-top, rear-bottom).
- **A6 Material PETG, no heat-set inserts** (user): every screw cuts its own thread in a
  Ø2.7 pilot (M3). The module and probe-mount screws are removed rarely.
- **A7 The duct mouth stops 0.3 mm from the heatsink inlet** without a gasket. The fan
  pushes, so the plenum is above ambient pressure and the gap leaks outwards; a strip of
  foam tape on the rim closes it if needed.
- **A8 The back plate's grooves for the connector pins** follow the STEP pin rows
  (Z 67.2 and 69.2, 1.4 mm proud of the board).
- **A9 Fan cable:** rotate the fan so its cable leaves at the top. It enters the module
  box through the slot above the fan.
- **A10 PETG near the heater:** the back plate is the only part near the hotend. Its
  lower edge is 2.5 mm above the silicone sock on the stock housing; here it is notched to
  **4.5 mm** above the sock over the sock's width (the board's lower edge, FR4, is exposed
  there). PETG softens at about 80 °C. **Check the plate after a long print at high
  temperature**; print it in ASA if it deforms. The duct (hottest contact: the
  heatsink's inlet end, cooled by the fan) is far from the heater.
- **A11 Location:** the module and probe mount are located by form (R15); fits are
  0.1 mm per side (spigot) and 0.1 mm (snug holes for M3). Holding force is screw clamping
  into self-tapped PETG.

## Open questions
- [ ] **Photos with the stock housing removed** (back, left, top, the housing's inside):
      do the bracket's back screws thread into the housing (A2: the STEP says so)? Which
      screw heads are on the left of the gearbox (A3)?
- [ ] **Screw sizes and lengths:** side-plate screw at (Y 0, Z 57), **bracket back screws
      (size, and do they come from behind and thread into the housing? A2)**, board screws
      (M2.5?), CR-Touch screws.
- [ ] **Clearance at X home:** the fan's intake faces the left frame / X endstop. It is
      no further left than the CR-Touch, but its face is 40 × 40 mm where the stock head
      had the blower grille at X −36.9.
- [ ] **CR-Touch cable exit and length** (A4); **which board connector is the heatsink
      fan's**, and its pitch (JST ZH 1.5 or 1.25) and polarity.
- [ ] **The board's left edge** above the fan is open (R1): acceptable, or add a clip-on
      cover?
- [ ] **The extruder lever's travel** when it is pressed: only its rest position is a
      keep-out (Z ≥ 71.6; the module's top is at Z 66).
- [ ] **Part cooling** (user: replace with a Noctua axial, on/off only): separate follow-up
      model. Its fan cable can use the same route (front notch, box, exit).
