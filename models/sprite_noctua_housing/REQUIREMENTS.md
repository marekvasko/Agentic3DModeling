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
- **Duct:** a straight converging loft, 12.6 mm long, from the fan (32.6 × 36 mm inlet,
  87 % of the fan's Ø38 opening) to the heatsink inlet face (20.55 × 14 mm, 99 % of the
  face). Walls converge at ≤ 43.2°. There is no turn; the mouth stops 0.3 mm short of
  the heatsink.
- **Three parts**, so the fan and the probe come off without taking the head off the
  carriage:

| Part | Holds | Attached by | Prints on | Size as printed | Slice (Orca, PETG 0.2 mm) |
|---|---|---|---|---|---|
| `back_plate` | the board (2 stock screws); covers its front | stock places: tab under the side-plate screw (Y 0, Z 57); same 2.8 mm stack between gearbox and board (bracket back screws pass through) | back face | 57.1 × 50.5 × 14.5 mm, 7.8 cm³ | 52.7 min, 9.6 g, no support |
| `fan_duct` | Noctua fan (3 screws), duct, cable box | 2 × M3 × 8 from the left into a post on the back plate | fan face | 57.0 × 40.0 × 12.6 mm, 5.4 cm³ | 39.1 min, 6.3 g, no support |
| `probe_mount` | CR-Touch (2 stock screws) | 2 × M3 × 10 from the front into the fan module | platform underside | 16.9 × 27.6 × 22.7 mm, 1.7 cm³ | 18.6 min, 2.0 g, no support |

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Covers and protects the breakout board like the stock housing: plate over ≥ 80 % of the board's front face (stock openings kept), its left edge covered, the pins of the top connectors in closed V-grooves | `test_r1_*` |
| R2 | Fixed where the stock housing is: same plate (Y 8.2…11.0, 2.8 mm), board pilots at the stock screws, clearance at the bracket's back screws, stock tab with clearance and seat under the side-plate screw; the stock solid in the STEP file has the same holes there | `test_r2_*` (second one STEP) |
| R3 | Removable without taking the extruder apart: module screws reachable from the left, probe-mount screws from the front, with all parts fitted; the probe mount (with the probe) slides off forward and the module (with the fan) to the left without touching the head | `test_r3_*` |
| R4 | Noctua NF-A4x10 interface: intake flush with the CR-Touch (no extra width), flat seat under ≥ 60 % of the frame, 3 pilots on the 32 mm pattern with ≥ 6 mm thread and material around them, ≥ 80 % of the fan opening into the duct | `test_r4_*` |
| R5 | Duct sealed to the heatsink end, short, no sharp turn: port = heatsink inlet face (≥ 95 %), closed rim at the mouth, gap ≤ 0.5 mm; air path free and never narrower than the port (only converging); straight, ≤ 15 mm, walls ≤ 44°; port > 2 × the free area between the fins | `test_r5_*` |
| R6 | CR-Touch in the stock position: pilots at the STEP holes (18 mm apart), platform on the probe's top face, ≥ 6 mm thread, connector on top reachable; Klipper offsets unchanged | `test_r6_*` |
| R7 | Cable routes from the probe and the fan to the top of the board: through notches and the module box, out at the top-left corner, back outside the fan plate | `test_r7_*` (3 mm lanes clear of all parts and the head) |
| R8 | No collision with anything that stays on the head, including the parts and the fan with each other: simplified head plus STEP-derived keep-outs always, the real STEP geometry when present. The keep-outs contain what they stand for in the STEP file | `test_r8_*` (two STEP) |
| R9 | Envelope: not left of the CR-Touch (X −41.41), not right of the bracket's side plate (26.92), not lower than the probe (Z 1.53), not above the stock housing (72.7), not behind the bracket's back plate (Y 16.5); clear of nozzle and heater block | `test_r9_envelope` |
| R10 | Printable: each part one valid watertight solid on Z = 0, fits the Ender 3 S1, no overhang > 45° (teardrop holes, 55° roofs), walls ≥ 1.2 mm | `test_r10_*` + slice check (table above) |
| R11 | Parametric: follows `sprite_printhead.Params`; `cut_overshoot` / `fuse_overlap` do not change the solids | `test_r11_*` |
| R12 | Keeps the heatsink cool enough (no heat creep on a long PLA print) and is quieter than stock | **print only**: airflow through 112 mm² of fins at ~2 mmH₂O can only be judged on the printer |
| R13 | Fits the user's real head (S1, not S1 Pro): screw sizes, board-screw thread, the notch for the tab, the connector on the CR-Touch, cable lengths | **measure / print only** (open questions) |
| R14 | Hardware listed in a BOM; every screw has 5 mm of thread or more and its length fits the pilot | `test_r14_screw_lengths_fit` + README |

## Assumptions
- **A1 Head geometry** = the community STEP file of an S1 **Pro** head
  (`sprite_printhead`, A2 there). The user's photos of the right side agree with it.
- **A2 Stock housing fixing, from the STEP only** (no photos of the head without it):
  - the 2.8 mm back plate is clamped between gearbox and board by the bracket's two back
    screws at (X, Z) = (−6.8, 49.5) and (7.2, 49.5); the replacement has Ø3.4 clearance holes
    there (the STEP housing has none);
  - the tab under the side-plate screw at (Y 0, Z 57);
  - the board hangs on the plate with two screws at (−27.4, 69.7) and (20.6, 69.7). Their
    Ø2.25 pilots suggest M2.5 self-tapping screws; replacement pilots Ø2.2, 3.8 mm deep
    (stock 4.3, because the bosses must stay clear of the gearbox).
  - The two unexplained clearance holes of the stock plate, Ø3.75 at (−12.3, 27.6) and
    Ø7 at (18.1, 27.7), and the notch under the throat are kept as they are.
- **A3 Screw heads on the left of the gearbox:** the stock elbow had recesses at
  (Y, Z) = (−12, 57), (0, 57) and (−19, 55.5). They are kept free (Ø6 × 3 mm keep-outs).
  The holes at (−11.5, 39) and (2, 39) are assumed flush on the left.
- **A4 CR-Touch connector** on the top of the probe, at its centre: the platform has a
  notch (10 × 11.5 mm) there, open to the left. The platform rests 0.08 mm above the stock
  platform face (on the probe's top face as the STEP gives it), so the **Z offset must
  be checked** after fitting.
- **A5 The fan's rear-top corner** (Y +8.4, Z 45) would need a boss inside the back
  plate, so the fan is held by 3 screws (front-bottom, front-top, rear-bottom). The rear
  10 % of the fan face rests on nothing; the frame is stiff enough.
- **A6 Material PETG, no heat-set inserts** (user): every screw cuts its own thread in a
  Ø2.7 pilot (M3). The module and probe-mount screws are removed rarely.
- **A7 The duct mouth stops 0.3 mm from the heatsink inlet** without a gasket. The fan
  pushes, so the plenum is above ambient pressure and the gap leaks outwards; a strip of
  foam tape on the rim closes it if needed.
- **A8 The back plate's grooves for the connector pins** follow the STEP pin rows
  (Z 67.2 and 69.2, 1.4 mm proud of the board).
- **A9 Fan cable:** rotate the fan so its cable leaves at the top. It enters the module
  box through the slot above the fan.

## Open questions
- [ ] **Photos with the stock housing removed** (back, left, top, the housing's inside):
      do the bracket's back screws pass through the housing (A2)? Which screw heads are on
      the left of the gearbox (A3)?
- [ ] **Screw sizes and lengths:** side-plate screw at (Y 0, Z 57), bracket back screws,
      board screws (M2.5?), CR-Touch screws.
- [ ] **Clearance at X home:** the fan's intake faces the left frame / X endstop. It is
      no further left than the CR-Touch, but its face is 40 × 40 mm where the stock head
      had the blower grille at X −36.9.
- [ ] **CR-Touch cable exit and length** (A4); **which board connector is the heatsink
      fan's**, and its pitch (JST ZH 1.5 or 1.25) and polarity.
- [ ] **Part cooling** (user: replace with a Noctua axial, on/off only): separate follow-up
      model. Its fan cable can use the same route (front notch, box, exit).
