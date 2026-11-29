# room_sensor — requirements

Issue: #10. Components: #9 (`models/electronic_components`, where the user's photos and
all part dimensions and their sources live).

A compact, tape-mounted case for a battery-powered wireless room sensor: temperature +
humidity + pressure (BME280), radar presence (HLK-LD2410S), a 1.3" display (GMT130) and a
Seeed XIAO ESP32-C3, soldered to a perfboard, with a 2500 mAh LiPo behind it.

**User request (summary of #10):** quite compact; holds all components; display visible;
double-sided-tape mountable on a surface; uses the given battery; tight layout on a
prototyping board; really flat with every component on one side; the sensor "somewhere
outside" so the other parts' heat does not affect it; battery on the back; no open space.

## Design summary (defaults)
| Item | Value |
|---|---|
| Envelope | **46.4 × 63.9 × 25.7 mm** (W × H × depth). The battery alone is 40.5 × 52.5 × 10.8 |
| Depth budget | back 1.2 + battery 10.8 (+0.2) + carrier 1.0 + solder joints 2.2 + board 1.6 + header spacers 2.54 + XIAO with USB-C 4.46 (+0.5) + cover 1.2 |
| Layout (front view) | top row: XIAO (USB-C through the top wall) and radar side by side; below: display, landscape, pins on the left; bottom: sensor bay. See `docs/layout.png` |
| Perfboard | 40 × 60 board snapped through hole rows 0 and 18 → 40 × 45.7 mm, 17 rows used. 26 header pins land on its holes (`board_layout` sketch = soldering map) |
| Parts | `base` (back tray), `carrier` (plate between battery and board), `cover` (front). No screws: the cover snaps on (two beaded lips, 0.35 mm engagement) and is located by two plain tabs |
| Sensor bay | 43 × 6.5 × 23 mm chamber at the bottom behind a 1.2 mm partition; BME280 breakout slides in edge-on on two rails, sensor facing 10 vent slots in the bottom wall; more vents in both sides and the front. Its header pins reach through a slot in the partition for the 4 wires |
| Antenna | the XIAO's FPC antenna lies on the bay floor (front half): the only all-plastic corner, away from battery and display |
| Radar | behind a 1.0 mm zone of the cover, 4.0 mm air gap, nothing else in front |
| Mount | flat 46 × 64 mm back for two strips of 19 mm foam tape |

![layout](docs/layout.png)
![sections](docs/sections.png)

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Holds every component (XIAO, radar, display, BME280, battery, perfboard, antenna) with no collision between any printed part and any component, between printed parts, or between components; all inside the outline; ≥ 0.4–0.5 mm margin where a fit depends on an estimated dimension | `test_r1_*` |
| R2 | Prototyping-board layout: every header pin of XIAO / radar / display sits on a hole of the snapped board, no hole used twice; soldering map exported as `board_layout` (DXF/SVG/PNG) | `test_r2_*` |
| R3 | Compact / tight: width ≤ battery + 6 mm, height ≤ battery + bay + 5 mm; depth = sum of the stack + ≤ 0.8 mm; cavity no bigger than battery pocket + ledges; only the 0.5 mm fit clearance beside board / modules; main cavity ≥ 60 % filled (bounding boxes) | `test_r3_*` |
| R4 | Flat, one-sided, battery on the back: all modules on the front of the board; battery behind it in a pocket sized for the datasheet maximum + swelling (≤ 10.8 mm); a plate between pouch and every solder joint; the plate rests on tray ledges, not on the battery; the display's free edge is supported | `test_r4_*` |
| R5 | Sensor outside the warm zone: BME280 in its own bay below all other parts, ≥ 35 mm from the XIAO; partition ≥ 96.5 % closed (a cover tongue fills the pin slot); rail lips clear of the header solder joints; ≥ 180 mm² of vents, bottom vents right under the sensor; breakout held by rails and a cover finger, slides in from the front; antenna has an all-plastic place with a coax notch | `test_r5_*` |
| R6 | Display: window = active area (23.4 × 23.4) + 0.5 mm per side, centred on it, flared 45° to the front; nothing covers pixels; a ring from the cover lands on the LCD glass (blocks stray light, stops the display lifting) | `test_r6_*` |
| R7 | Radar: only one uniform, parallel layer of plastic in front (1.0 mm ≤ λ/8), no other part, no snap lip; air gap ≥ 2.5 mm (A4) | `test_r7_*` |
| R8 | USB-C reachable: opening ≥ shell + 0.3 mm per side, connector face ≤ 0.6 mm behind the outside, plug path free | `test_r8_usb_c_is_reachable` |
| R9 | Tape mount: back face flat (≥ 97 % of the footprint in one plane), room for 2 × 19 mm tape | `test_r9_flat_back_for_tape` |
| R10 | Printability: each part one valid watertight solid on Z = 0, fits the Ender 3 S1; walls ≥ 1.2 (one justified local exception, A8), features ≥ 0.8; support-free (only 1.6 mm bridges over the vent slots, 45° snap groove and window flare) | `test_r10_*` |
| R11 | Assembly: board with modules drops in from the front, BME280 slides in along the same direction, carrier drops in; cover snaps (0.5 mm beads, 0.35 mm engagement), is located in ±X and ±Y by the tray (never by a component) and holds the board down; battery leads have a notch past the carrier | `test_r11_*` |
| R12 | All dimensions are `Params` / component dataclass fields; the layout re-derives from them | `test_r12_layout_follows_params` + review |
| R13 | Looks right: plain rounded slab, display window in the lower two thirds (1.6 mm left of centre: the active area is offset on the module), vents at the bottom, USB-C on top | render only: `docs/preview.png`, `docs/exploded.png` |
| R14 | Real-world fit of the bought parts (clone boards vary), snap feel, radar range and temperature offset | **print only** — cannot be verified in CAD; see open questions |

## Assumptions
- **A1 Wall-mounted, upright**: USB-C up, sensor bay down (cool air enters from below,
  the XIAO's heat leaves upward, away from the BME280). It also works lying on a desk.
- **A2 Perfboard is cut**: a stock 40 × 60 board is scored and snapped through hole rows
  0 and 18. Uncut it would make the case ≈ 10 mm taller.
- **A3 Headers stay** on the modules as in the photos; pins are flush-cut to ≤ 1.5 mm
  behind the board (`pin_stub`) after soldering.
- **A4 Radar gap**: Hi-Link's radome guide asks for a 6.2 mm air gap (λ/2) and a wall of
  ≤ λ/8 (≈ 1 mm) or ≈ 3.7 mm. The wall rule is met (1.0 mm); the gap is 4.0 mm to keep
  the case flat. Expect somewhat reduced range. `part_gap` + 2.2 mm gives the full 6.2.
- **A5 Battery leads are soldered** to the XIAO's BAT pads (no room for the JST-PH pair);
  no power switch; BOOT/RESET and the charge LED are only reachable with the cover off.
- **A6 PETG**, 0.4 mm nozzle, 0.2 mm layers.
- **A7 Component dimensions** are those of `electronic_components` — the BME280 breakout,
  the FPC antenna and several pin offsets are estimates (#9).
- **A8 Snap fit**: the lips are rigid; the 1.6 mm tray walls must flex 0.35 mm at
  mid-span. Unverifiable in CAD - if too tight/loose change `bead`. The right lip is
  shorter (nothing may sit in front of the radar); a plain tab at the top wall supports
  that corner. The V-groove locally leaves 1.05 mm of wall (rule: 1.2) over a 1.1 mm
  high band - accepted, a thicker wall would cost 0.4 mm of width.
- **A9 The pin slot and coax notch** leave ≈ 17 mm² open between bay and main cavity; a
  dab of hot glue closes it if the temperature reads high.

- **A10 "Outside" is read as a separate ventilated bay inside the outline**, not a probe
  on a cable. The sensor is 37 mm from the XIAO, but only ≈ 8 mm below the display's
  lower edge (backlight) and one 1.2 mm partition away from the battery end (warm only
  while charging). Dim / sleep the backlight, or expect a small offset to calibrate.
- **A11 The fits radar-to-display (0.43 mm) and radar pin row** follow from the 2.54 mm
  grid and cannot be widened without another hole row.
- **A12 One header type** (2.54 mm spacer) is assumed under all three board modules.
- **A13 Voltage-divider resistors** go on the front of the board under the radar
  (2.5 mm headroom: 1/8 W axial or SMD), not on the back (2.2 mm).

## Open questions
- [ ] Is a ventilated bay inside the case "outside" enough (A10), or do you want the
      BME280 on a short cable / in a separate pod?
- [ ] Wall-mounted upright (A1) or flat on a desk? (decides where the vents should face)
- [ ] OK to cut the perfboard (A2)?
- [ ] Headers stay (A3), or are you willing to desolder them (≈ 2.5 mm flatter)?
- [ ] Radar: flat (3.8 mm gap) or optimal (6.2 mm gap, +2.4 mm depth)? (A4)
- [ ] Power switch / button access / LED window wanted? (A5)
- [ ] USB-C at the top OK?
- [ ] Measured sizes of the BME280 breakout and the FPC antenna (#9).
