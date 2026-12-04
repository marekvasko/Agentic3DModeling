# sprite_noctua_shroud — requirements

Issue: #16. Head geometry: #15 (`models/sprite_printhead`). **Draft, version 2: not
test-printed.** Version 1 (pulling fan, 14.5 mm funnel, flange under the plate screws) was
printed by the user: strong back-blow at the fan, and the screws it needed were too short.

A printed duct that puts a quiet Noctua NF-A4x10 (40 × 40 × 10 mm) on the Ender 3 S1
print head in place of the noisy 30 mm heatsink blower.

![duct](docs/preview.png)
![on the head](docs/on_head.png)

## Concept (v2)
- Fan on the **right**, where the heatsink end is open; it **pushes** (label / strut side
  of the fan towards the duct). Air leaves on the left where the stock blower and its
  elbow are removed. The black housing stays (it carries the CR-Touch).
- **Long, smooth contraction** (user: "a more lenient taper for the air to accelerate"):
  26 mm instead of 14.5, cubic profile with zero slope at both ends, steepest wall 35.5°.
- **Mount on the two front screws** the user pointed at (photo 02): motor top front
  corner (Y −39.5, Z 55.5, head on the motor face) and the front tab of the metal
  part-cooling shroud (Y −39.5, Z 30.5). Each sits at the end of a tube with a **0.6 mm
  floor (3 layers)** under the head, so the **stock screws are reused**. The hex key
  goes down the tube; both screws are in front of the fan, so they stay reachable with
  the fan fitted.
- The neck butts against the flat face round the heatsink end; its floor reaches 2 mm
  under the heatsink.

| Item | Value |
|---|---|
| Size as printed | 52.0 × 56.9 × 37.9 mm, 12.7 cm³, fan plate on the bed, no supports |
| Port at the heatsink | 21.05 × 12.95 mm (273 mm²); free area between the fins 112 mm² |
| Fan axis | Y −7.5, Z 28.4 (fan spans Z 8.4 … 48.4) |
| Rightmost point with fan | **69.6 mm right of the nozzle** (v1: 58.1; stock head: 30.1) |
| Fan screws | 4 × M3 × 20, self-threading into Ø2.7 pilots |
| Mount screws | the two stock screws, 0.65 mm less thread engagement |

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Fan interface: flat seat, four pilots on the 32 mm pattern with material round them, Ø37.5 opening, fan body clear | `test_r1_fan_seat` |
| R2 | Heatsink interface: port = heatsink end + 0.15 per side, ≤ 10 % covered at the top; closed all round; floor under the heatsink; contraction ≥ 25 mm, tangential at both ends, walls ≤ 36°, area narrowing steadily; geometry follows the profile; openings larger than the fins' free area | `test_r2_*` |
| R3 | Mount: the two front screws, in front of the fan; floor 0.6 mm (≤ 3 layers) of solid material under each head, clearance hole, room for the head; hex key reaches both with the fan on; every other screw head clear by ≥ 0.4 mm (photo-only position: 1.5) | `test_r3_*` |
| R4 | No collision with the head (simplified always; STEP when present). Floors land on their seat faces; the neck's front wall lies within 0.25 mm of the flat face round the heatsink end | `test_r4_*` |
| R5 | Envelope: lowest point ≥ 8 mm above the nozzle tip; nothing behind the breakout board; nothing above the bracket plate; rightmost point documented | `test_r5_envelope` |
| R6 | Printable: one valid watertight solid on Z = 0, fits the bed, walls ≥ 1.0 (A5); the only overhangs are the two screw floors (1.55 mm ring bridges) | `test_r6_*` |
| R7 | Follows `sprite_printhead.Params` and its own `Params` (heatsink, contraction length, fan thickness) | `test_r7_*` |
| R8 | Heatsink stays cool enough (no heat creep), quieter than stock | **print only** |
| R9 | No hit on the frame at maximum X; cables clear | **measure / print only** |

## Assumptions
- **A1** Noctua NF-A4x10 24V PWM on the heatsink-fan output (24 V, on above 50 °C); PWM
  and tacho wires unconnected (user, #16).
- **A2** Head geometry from `sprite_printhead` (community STEP of an S1 **Pro** head); the
  right side matches the user's photos (nine screws in the same pattern).
- **A3** M3 socket-head screws (head Ø5.5 × 3).
- **A4** PETG, 0.4 mm nozzle, **0.2 mm layers** (the 0.6 mm floor = 3 layers).
- **A5** The neck's top wall is 1.0 mm (rule: 1.2): it passes 0.45 mm under the two
  screw heads above the heatsink. It carries no load.
- **A6** Small leaks remain: a wedge of < 1 mm² where the face in front of the heatsink
  is chamfered (Z < 27). The 1 mm slot behind the heatsink is a parallel channel to the
  left side, not a leak.

## Open questions
- [ ] **Free space at maximum X:** the head now reaches 69.6 mm right of the nozzle. How
      far is the frame / right Z upright?
- [ ] **Airflow:** estimated operating point is close to the fan's maximum pressure (see
      #16); the smoother contraction lowers duct losses but cannot add pressure. If the
      heatsink still runs hot: two NF-A4x10 stacked in series (+10 mm), or a 24 V blower.
- [ ] **Part-cooling fan** (second fan of #16): not started.
