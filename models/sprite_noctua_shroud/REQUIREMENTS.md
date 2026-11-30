# sprite_noctua_shroud — requirements

Issue: #16. Head geometry: #15 (`models/sprite_printhead`). **Draft: concept awaiting the
user's approval and measurements; not test-printed.**

A printed duct that puts a quiet Noctua NF-A4x10 (40 × 40 × 10 mm) on the Ender 3 S1
print head in place of the noisy 30 mm heatsink blower.

![duct](docs/preview.png)

## Concept
- The fan goes on the **right** side of the head, where the end of the heatsink is open
  (user photos `references/01`, `02`; user: "attach from the right side … it's empty
  there"). It **pulls** air through the fins: in on the left, where the stock blower and
  its elbow are removed, out to the right.
- The black housing on the left stays: it carries the CR-Touch and covers the breakout
  board.
- One part. A rectangular neck reaches under the carriage bracket's side plate to the
  heatsink end; a funnel widens to the fan; a flange goes under the **two upper screws**
  of that plate (Y −11.5 and 0, 57 mm above the nozzle tip). Below the flange the body
  stands 3.7 mm off the plate, clear of the three screw heads that stay in place.
- Both mounting screws stay reachable with the fan fitted (they are above it).

| Item | Value |
|---|---|
| Size as printed | 52.5 × 40.0 × 24.4 mm, 9.4 cm³, fan plate on the bed, no supports |
| Port at the heatsink | 20.75 × 12.8 mm (heatsink end 20.75 × 14.0; the top 1.2 mm is the neck's wall under the plate) |
| Fan axis | 8 mm forward of the nozzle, 28 mm above its tip; fan spans Z 8 … 48 |
| Rightmost point with fan | **58.1 mm right of the nozzle**, 28 mm beyond the stock head (30.1) |
| Fan screws | 4 × M3 × 20 self-threading into Ø2.7 pilots (10 mm of thread) |
| Mount screws | the two existing upper screws, replaced by ones 2.5 mm longer (size to confirm, M3 assumed) |

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Fan interface: flat 40 × 40 seat, four pilots on the 32 mm pattern with material around them, Ø37.5 opening, fan body clear of the duct | `test_r1_fan_seat` |
| R2 | Heatsink interface: port = heatsink end in Y and at the bottom, at most 10 % covered at the top; closed tube all round; free air path; port and fan opening both larger than the free area between the fins | `test_r2_*` |
| R3 | Mount: flange lies on the bracket plate under the two upper screws with ≥ 2 mm of material under each head; a hex key reaches both with the fan fitted; the other three screw heads stay in place with clearance (middle one ± 1.5 mm) | `test_r3_*` |
| R4 | No collision of duct or fan with the head: simplified head always, the STEP geometry when the file is present (all 24 remaining components, stock part-cooling fan and its metal shroud included) | `test_r4_*` |
| R5 | Envelope: lowest point ≥ 8 mm above the nozzle tip; nothing behind the breakout board; nothing above the bracket plate; rightmost point documented | `test_r5_envelope` |
| R6 | Printable: one valid watertight solid on Z = 0, fits the Ender 3 S1, walls ≥ 1.0 mm (A5), every overhang ≤ 45° except the two Ø6.5 screw-head shoulders (bridges) | `test_r6_*` |
| R7 | Follows `sprite_printhead.Params` and its own `Params` (heatsink size, fan thickness) | `test_r7_*` |
| R8 | The heatsink stays cool enough (no heat creep), and it is quieter than stock | **print only** |
| R9 | Does not hit the frame at maximum X; cables clear | **measure / print only** — see open questions |

## Assumptions
- **A1** Fan: Noctua NF-A4x10 24V PWM, wired to the heatsink-fan output (24 V, on above
  50 °C); PWM and tacho wires unconnected (user choice, #16).
- **A2** Head geometry as in `sprite_printhead` (community STEP of an S1 **Pro** head).
  The user's photos agree with it on the right side: open heatsink end, the bracket
  plate, two screws just above the heatsink, three in the upper row, one between.
- **A3** The mounting screws are M3 socket-head (head Ø5.5 × 3). The flange holes
  (Ø3.6) and bores (Ø6.5) also accept M2.5.
- **A4** PETG, 0.4 mm nozzle, 0.2 mm layers. The heatsink end is the hottest thing the
  duct touches (well below PETG's limit when the fan runs).
- **A5** The neck's top wall is 1.0 mm (rule: 1.2): it has to pass between the heatsink
  fins and the screw heads 0.25 mm above the heatsink top. It carries no load.
- **A6** Air may leak in at the 0.2 mm butt joint with the heatsink; a strip of foam
  tape on the neck end closes it if needed.

## Open questions
- [ ] **Free space at maximum X:** the head becomes 28 mm wider on the right. How far is
      the right side of the head from the frame / Z upright at X = 220?
- [ ] **Screws:** size and length of the two upper screws (M3 or M2.5?), so the longer
      replacements can be named.
- [ ] **The metal part-cooling shroud** ("Caution Hot"): the model has its edge 0.9 mm
      in front of the duct's neck (Y −16.25 vs −15.35). Is there really a gap between it
      and the heatsink end on the user's head?
- [ ] **Wires behind the heatsink end** (white pair, photo 02): the neck's back wall
      passes 0.6–1 mm in front of that connector. Can the loop be pushed back?
- [ ] **Airflow:** only 112 mm² is open between the fins and the fan makes ≈ 2 mmH₂O.
      Whether that is enough is only known after a print (R8). `fan_t = 20` gives the
      NF-A4x20 version.
- [ ] **Part-cooling fan** (the second fan of #16): not started; an axial fan is a poor
      match for a nozzle duct. Decide after the heatsink fan works.
