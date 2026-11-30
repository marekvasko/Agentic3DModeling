# room_sensor — requirements

Issues: #10 (original), #17 (more vents at the sensor, lip-free BME280 mount, battery-lead route). Components: #9 (`models/electronic_components`, where the user's photos and
all part dimensions and their sources live).

A compact, tape-mounted case for a battery-powered wireless room sensor: temperature +
humidity + pressure (BME280), radar presence (HLK-LD2410S), a 1.3" display (GMT130) and a
Seeed XIAO ESP32-C3, soldered to a perfboard, with a 2500 mAh LiPo behind it.

**User request (summary of #10):** quite compact; holds all components; display visible;
double-sided-tape mountable on a surface; uses the given battery; tight layout on a
prototyping board; really flat with every component on one side; the sensor "somewhere
outside" so the other parts' heat does not affect it; battery on the back; no open space.

## User decisions (#10, second message)
1. **Not wall-mounted**: it stands on a surface or is taped by its back to something
   (monitor, shelf side). Display and radar face the same way, towards the person.
2. **Cutting the perfboard is fine**; use whatever size packs tightest.
3. A **ventilated pod/bay is acceptable**. The one hard rule: the BME280 must not share a
   bay with the battery, the other sensor (radar) or the display.
4. Antenna (photo 08, with ruler) and BME280 breakout (photo 09) sizes supplied: 42 × 20
   and 10.5 × 13 mm.
5. Pin headers stay on the modules. No power switch, no access to the XIAO's buttons.

## Design summary (defaults)
| Item | Value |
|---|---|
| Envelope | **46.4 × 63.9 × 25.7 mm** (W × H × depth). The battery alone is 40.5 × 52.5 × 10.8 |
| Depth budget | back 1.2 + battery 10.8 (+0.2) + carrier 1.0 + solder joints 2.2 + board 1.6 + header spacers 2.54 + XIAO with USB-C 4.46 (+0.5) + cover 1.2 |
| Layout (seen from above, USB end = "top") | top row: XIAO (USB-C through the top wall) and radar side by side; below: display, landscape, pins on the left; bottom: sensor bay. See `docs/layout.png` |
| Perfboard | 40 × 60 board snapped through hole rows 0 and 18 → 40 × 45.7 mm, 17 rows used. 26 header pins land on its holes (`board_layout` sketch = soldering map) |
| Parts | `base` (back tray), `carrier` (plate between battery and board), `cover` (front). No screws: the cover snaps on (two beaded lips, 0.35 mm engagement) and is located by two plain tabs |
| Sensor bay | 43 × 6.5 × 23 mm chamber at the end opposite the USB-C, behind a 1.2 mm partition. It holds only the BME280 breakout and the passive antenna. The breakout slides in edge-on between two plain guide webs; a heel on the back wall and two hooks on the cover hold it (no lips under it, #17). Vents on three faces: a 4.5 × 15.8 mm slot in each side wall, 10 slots through the back (print side) of which two open straight into the gap in front of the sensor can, and 8 slots in the cover. The header pins reach through a slot in the partition for the 4 wires |
| Antenna | the 42 × 20 mm FPC antenna is stuck to the inside of the bay's end wall (43 × 23 mm, kept closed): the only all-plastic face big enough, ≥ 5 mm from battery, board and display. Coax: notch at the right end of the partition → beside the display → under the radar → up between radar and XIAO |
| Radar | behind a 1.0 mm zone of the cover, 4.0 mm air gap, nothing else in front |
| Mount | flat 46 × 64 mm back for two strips of 19 mm foam tape, or standing on the closed end wall of the sensor bay |

![layout](docs/layout.png)
![sections](docs/sections.png)

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Holds every component (XIAO, radar, display, BME280, battery, perfboard, antenna) with no collision between any printed part and any component, between printed parts, or between components; all inside the outline; ≥ 0.4–0.5 mm margin where a fit depends on an estimated dimension | `test_r1_*` |
| R2 | Prototyping-board layout: every header pin of XIAO / radar / display sits on a hole of the snapped board, no hole used twice; soldering map exported as `board_layout` (DXF/SVG/PNG) | `test_r2_*` |
| R3 | Compact / tight: width ≤ battery + 6 mm, height ≤ battery + bay + 5 mm; depth = sum of the stack + ≤ 0.8 mm; cavity no bigger than battery pocket + ledges; only the 0.5 mm fit clearance beside board / modules; main cavity ≥ 60 % filled (bounding boxes) | `test_r3_*` |
| R4 | Flat, one-sided, battery on the back: all modules on the front of the board; battery behind it in a pocket sized for the datasheet maximum + swelling (≤ 10.8 mm); a plate between pouch and every solder joint; the plate rests on tray ledges, not on the battery; the display's free edge is supported | `test_r4_*` |
| R5 | Sensor outside the warm zone: BME280 in its own bay below all other parts, ≥ 35 mm from the XIAO; partition ≥ 93 % closed; vented through both sides (≥ 100 mm²), the back (≥ 75 mm², ≥ 2 slots at the sensor can) and the cover (≥ 50 mm²); breakout held by guides, heel, cover hooks and finger, none touching sensor, hole or solder pads; slides in from the front; antenna has a closed all-plastic wall ≥ 5 mm from every conductive part, **nothing of the tray over it** so it can be pressed on, its feed clear of the guides, and a probed coax route | `test_r5_*` |
| R6 | Display: window = active area (23.4 × 23.4) + 0.5 mm per side, centred on it, flared 45° to the front; nothing covers pixels; a ring from the cover lands on the LCD glass (blocks stray light, stops the display lifting) | `test_r6_*` |
| R7 | Radar: only one uniform, parallel layer of plastic in front (1.0 mm ≤ λ/8), no other part, no snap lip; air gap ≥ 2.5 mm (A4) | `test_r7_*` |
| R8 | USB-C reachable: opening ≥ shell + 0.3 mm per side, connector face ≤ 0.6 mm behind the outside, plug path free | `test_r8_usb_c_is_reachable` |
| R9 | Tape mount: back face flat (≥ 97 % of the footprint in one plane), room for 2 × 19 mm tape | `test_r9_flat_back_for_tape` |
| R10 | Printability: each part one valid watertight solid on Z = 0, fits the Ender 3 S1; walls ≥ 1.2 (one justified local exception, A8), features ≥ 0.8; support-free (4.5 mm bridges over the two side vent slots, 4 mm over the two lead windows, 1 mm hook feet; 45° snap groove and window flare) | `test_r10_*` |
| R11 | Assembly: board with modules drops in from the front, BME280 slides in along the same direction, carrier drops in; cover snaps (0.5 mm beads, 0.35 mm engagement), is located in ±X and ±Y by the tray (never by a component) and holds the board down; **battery leads have a probed route**: out of the pocket through a window in the partition at the end away from the BME280, up the edge of the bay, back through a second window above the carrier, under the board | `test_r11_*` |
| R12 | All dimensions are `Params` / component dataclass fields; the layout re-derives from them | `test_r12_layout_follows_params` + review |
| R13 | Looks right: plain rounded slab, display window in the lower two thirds (1.6 mm left of centre: the active area is offset on the module), vents at the bottom, USB-C on top | render only: `docs/preview.png`, `docs/exploded.png` |
| R14 | Real-world fit of the bought parts (clone boards vary), snap feel, radar range and temperature offset | **print only** — cannot be verified in CAD; see open questions |

## Assumptions
- **A1 Stands on a surface or is taped by its back to something** (user). Display and
  radar both face out of the front. Standing, it rests on the closed end wall of the
  sensor bay (46 × 26 mm foot, USB-C on top, battery low): the side slots stay free and
  the XIAO's heat rises away from the BME280. It is 64 mm tall on a 26 mm deep foot, so
  a strip of tape under the foot or on the back is advisable.
- **A2 Perfboard is cut** (user: fine) to 40 × 45.7 mm, 14 × 17 holes, from a stock
  40 × 60 board snapped through hole rows 0 and 18. A narrower or shorter board would
  **not** shrink the case: width (battery 40.5 + play + two 1 mm carrier ledges = 43.0)
  and length (battery 52.5 + play) are set by the battery; the modules need 43.2 × 50.4.
- **A3 Headers stay** on the modules (user, for handling and soldering); pins are flush-cut to ≤ 1.5 mm
  behind the board (`pin_stub`) after soldering.
- **A4 Radar gap**: Hi-Link's radome guide asks for a 6.2 mm air gap (λ/2) and a wall of
  ≤ λ/8 (≈ 1 mm) or ≈ 3.7 mm. The wall rule is met (1.0 mm); the gap is 4.0 mm to keep
  the case flat. Expect somewhat reduced range. `part_gap` + 2.2 mm gives the full 6.2.
- **A5 Battery leads are soldered** to the XIAO's BAT pads (no room for the JST-PH pair).
  No power switch and no access to BOOT/RESET or the charge LED (user).
- **A6 PETG**, 0.4 mm nozzle, 0.2 mm layers.
- **A7 Component dimensions** are those of `electronic_components`. BME280 breakout and
  antenna are scaled from the user's ruler photos (± 0.3 / ± 1 mm); several pin offsets
  and heights are still estimates (#9). The antenna has 0.6 mm of play in the 43.2 mm
  bay: if it is longer than 42.5 mm, trim the bare FPC margin or widen `step_w`.
- **A8 Snap fit**: the lips are rigid; the 1.6 mm tray walls must flex 0.35 mm at
  mid-span. Unverifiable in CAD - if too tight/loose change `bead`. The right lip is
  shorter (nothing may sit in front of the radar); a plain tab at the top wall supports
  that corner. The V-groove locally leaves 1.05 mm of wall (rule: 1.2) over a 1.1 mm
  high band - accepted, a thicker wall would cost 0.4 mm of width.
- **A9 Openings in the partition**: pin slot, coax notch and the two battery-lead
  windows (4 × 5.5 and 4 × 2.8 mm, mostly filled by the leads) leave ≤ 52 mm² of the
  1000 mm² partition open. The windows are 25 mm from the BME280, at the other end of the
  bay. A dab of hot glue closes them if the temperature reads high.
- **A10 Sensor bay** (user: acceptable). The BME280 shares it with the passive antenna
  and the passing battery leads. The sensor is 37 mm from the XIAO; the display's lower
  edge (backlight) is ≈ 8 mm away behind the partition; the battery's lead end is behind
  the same partition (warm only while charging). The sensor can faces the antenna on the
  end wall across a 1.4 mm gap; the side slots and two back slots open into that gap.
  **Vents in the end wall itself are not possible**: the antenna covers it (user chose
  to keep the antenna there, #17).
- **A14 Back vents are in the tape face.** Keep tape off the last 8 mm at the sensor end;
  1 mm foam tape elsewhere leaves a gap for air. Flat against a surface without tape
  they are closed and only the side and cover vents work.
- **A15 BME280 mount without lips** (user, #17): the breakout is only fully held once
  the cover is on (its two hooks). The hook feet are 1 mm cantilevers at the top of the
  cover print; the posts are 1.2 × 2.9 × 12 mm - slender, handle the cover with care.
- **A16 Battery turned round**: protection PCB and leads at the sensor-bay end. The leads
  are meant to be soldered to two perfboard pads from the solder side and linked to the
  XIAO's BAT pads there.
- **A11 The fits radar-to-display (0.43 mm) and radar pin row** follow from the 2.54 mm
  grid and cannot be widened without another hole row.
- **A12 One header type** (2.54 mm spacer) is assumed under all three board modules.
- **A13 Voltage-divider resistors** go on the front of the board under the radar
  (2.5 mm headroom: 1/8 W axial or SMD), not on the back (2.2 mm).

## Open questions
- [x] Orientation → on a surface or taped to something, not wall-mounted; radar faces
      the same way as the display (A1).
- [x] Cutting the perfboard → yes (A2).
- [x] Bay vs. separate pod → bay accepted (A10).
- [x] BME280 breakout and antenna sizes → photos 08 / 09 (A7).
- [x] Headers stay (A3).
- [x] No power switch, no button access (A5).
- [ ] Radar: air gap between the radar's antenna face and the cover in front of it -
      flat (4.0 mm, default) or Hi-Link's 6.2 mm (+2.2 mm case depth)? (A4)
