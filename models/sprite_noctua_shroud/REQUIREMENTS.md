# sprite_noctua_shroud — requirements

Issue: #16. Head geometry: #15 (`models/sprite_printhead`). **Draft, version 3: not
test-printed.** Version 2 was printed: the top screw did not line up (the tube sat in
front of the motor's hole; forcing it in tilted the duct about the lower screw and
dropped it ~5 mm), the fan could only be taped on, and the taper started right at the
fan. Version 1 (pulling fan, 14.5 mm funnel, flange under the plate screws) was
printed by the user: strong back-blow at the fan, and the screws it needed were too short.

A printed duct that puts a quiet Noctua NF-A4x10 (40 × 40 × 10 mm) on the Ender 3 S1
print head in place of the noisy 30 mm heatsink blower.

![duct](docs/preview.png)
![on the head](docs/on_head.png)
![section: duct, fan, intake](docs/section.png)

## Concept (v3)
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
- **Top screw in a slot** (v3): 7.5 mm long along Y, from 1 mm in front of the STEP
  position to 6.5 mm behind it. The duct was dropping 5 mm when forced: a turn about the
  lower screw, which moves the neck 36/25 times as far as the top tube, so the top hole
  is about 3.5 mm further back than in the STEP. The lower hole stays round and, with the
  heatsink, locates the duct.
- **Fan screwed with Noctua's own self-tapping screws** (v3), put in from the hot-end
  side through a **thin flat plate (2 mm)**: a Ø3.8 free hole (the fan frame hole is
  about Ø3.4, so the thread only cuts into the fan) with a **90° countersink** (Ø6.4 at
  the surface) for the screw's tapered head. The plate's corners are open on the hot-end
  side; the straight section is a round tube beside them. Fit the fan before mounting
  the duct.
- **8 mm straight round section** (v3) between the fan and the taper, so the air leaving
  the fan has room before it is narrowed.
- **Intake** (v3, second part): the fan sits in a sleeve on its intake side, held by eight
  crush ribs (0.05 mm interference per side, no screws). A ring rests on the fan's intake
  face, then a 4 mm straight round inlet (Ø38) to straighten the incoming air, then a
  parabolic bell-mouth that widens the opening to Ø44 (lip 3 mm, steepest wall 40°, so
  it prints standing on its rim). The top wall has a 9.5 mm notch for the fan cable, open
  at the rim, beside the fan screw nearest the gantry (user: ~1 cm, no more). It stops
  0.2 mm short of the duct.
- **Clearance to the bed** (user): nothing below the nozzle tip; every new part stays
  ≥ 5 mm above it (intake rim 5.2, duct and fan 8.4).
- The neck butts against the flat face round the heatsink end; its floor reaches 2 mm
  under the heatsink.

| Item | Value |
|---|---|
| Size as printed | duct 52.0 × 57.9 × 44.9 mm, 14.0 cm³, fan face on the bed; intake 46.4 × 46.4 × 22.6 mm, rim on the bed; no supports |
| Port at the heatsink | 21.05 × 12.95 mm (273 mm²); free area between the fins 112 mm² |
| Fan axis | Y −7.5, Z 28.4 (fan spans Z 8.4 … 48.4); opening Ø36 |
| Rightmost point with fan | **89.4 mm right of the nozzle with the intake**, 76.6 without (v2: 69.6, v1: 58.1; stock head: 30.1) |
| Fan screws | the 4 self-tapping screws supplied with the Noctua, from the hot-end side |
| Mount screws | the two stock screws, 0.65 mm less thread engagement |

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Fan interface: flat seat, Ø36 opening, fan body clear; Noctua's self-tapping screws from the hot-end side: plate ≤ 2 mm, free hole ≥ frame hole + 0.3, 90° countersink (not through the plate), solid plate below it, screwdriver access, ≥ 1 mm from the countersink to the bore | `test_r1_*` |
| R2 | Straight round section ≥ 8 mm between fan and taper (user); heatsink interface: port = heatsink end + 0.15 per side, ≤ 10 % covered at the top; closed all round; floor under the heatsink; contraction ≥ 25 mm, tangential at both ends, walls ≤ 36°, area narrowing steadily; geometry follows the profile; openings larger than the fins' free area | `test_r2_*` |
| R3 | Mount: the two front screws, in front of the fan; the top one in a slot covering the STEP position and 3.5 ± 2.5 mm back, the lower one round (locates); floor 0.6 mm (≤ 3 layers) of solid material under each head, clearance hole, room for the head; at every slot position; hex key reaches both, anywhere in the slot, with the fan on; every other screw head clear by ≥ 0.4 mm (photo-only position: 1.5) | `test_r3_*` |
| R4 | No collision with the head (simplified always; STEP when present). Floors land on their seat faces; the neck's front wall lies within 0.25 mm of the flat face round the heatsink end | `test_r4_*` |
| R5 | Envelope: nothing below the nozzle tip, every new part ≥ 5 mm above it (user); nothing behind the breakout board; nothing above the bracket plate; rightmost point documented | `test_r5_*` |
| R6 | Printable: one valid watertight solid on Z = 0, fits the bed, walls ≥ 1.0 (A5); the only overhangs are the two screw floors (1.55 mm ring bridges) | `test_r6_*` |
| R7 | Follows `sprite_printhead.Params` and its own `Params` (heatsink, contraction length, fan thickness) | `test_r7_*` |
| R8 | Heatsink stays cool enough (no heat creep), quieter than stock | **print only** |
| R9 | No hit on the frame at maximum X; cables clear | **measure / print only** |
| R10 | Intake: holds the fan by crush ribs only, covers it, no contact with the duct; ring on the intake face; ≤ 1 cm notch for the fan cable at the top, by the back screw (user); straight inlet ≥ 4 mm, bell tangential at the throat, ≤ 40°, lip ≥ 3; printable support-free; ≥ 5 mm above the nozzle tip, not behind Y 17 | `test_r10_*` |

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
- [ ] **Fan screw head:** countersink assumes a 90° head ≤ Ø6.0 (`fan_screw_head_d`, `fan_screw_cs_d`, `fan_screw_cs_angle`), and screws long enough for 2 mm of plate + a grip in the fan.
- [ ] **Free space at maximum X:** the head now reaches 89.4 mm right of the nozzle with the intake.
- [ ] **Intake fit:** crush ribs assume a 40.0 mm fan frame; if it is loose or too tight, change `intake_rib_h` (0.35).
- [ ] **Cable exit:** notch at the top, beside the fan screw nearest the gantry; mirror it if the cable leaves at the other top corner. How
      far is the frame / right Z upright?
- [ ] **Airflow:** estimated operating point is close to the fan's maximum pressure (see
      #16); the smoother contraction lowers duct losses but cannot add pressure. If the
      heatsink still runs hot: two NF-A4x10 stacked in series (+10 mm), or a 24 V blower.
- [ ] **Part-cooling fan** (second fan of #16): not started.
