# room_sensor — requirements

Issues: #10 (original), #17 (more vents at the sensor, BME280 rail mount, battery-lead route). Components: #9 (`models/electronic_components`, where the user's photos and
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
| Envelope | **46.8 × 69.1 × 25.7 mm** (W × H × depth). The battery alone is 40.5 × 52.5 × 10.8. Length is set by the module stack (XIAO 21 + connector strip 8.7 + display 27.8), no longer by the battery |
| Depth budget | back 1.2 + battery 10.8 (+0.2) + carrier 1.0 + solder joints 2.2 + board 1.6 + header spacers 2.54 + XIAO with USB-C 4.46 (+0.5) + cover 1.2 |
| Layout (seen from above, USB end = "top") | top row: XIAO (USB-C through the top wall) and radar side by side; then an 8.7 mm **connector strip** (three empty hole rows, #17) with the battery's JST-PH header at its left end; then the display, landscape, pins on the left; at the far end the sensor bay. See `docs/layout.png` |
| Perfboard | 40 × 60 board cut to 40 × 53.3 mm: sawn 2.54 mm outside the first and the last hole row, so all 20 rows are used. 26 header pins land on its holes, plus the 2 pins of the battery header (`board_layout` sketch = soldering map) |
| Parts | `base` (back tray), `carrier` (plate between battery and board), `cover` (front). No screws: the cover snaps on (two beaded lips, 0.35 mm engagement) and is located by two plain tabs |
| Sensor bay | 43 × 6.5 × 23 mm chamber at the end opposite the USB-C, behind a 1.2 mm partition. It holds only the BME280 breakout, edge-on in two rails, sensor can facing the end wall. Vented on four faces (#17): 10 slots in the **end wall right in front of the sensor** (250 mm²), a 4.5 × 15.8 mm slot in each side wall, 11 slots through the back (print side), 8 slots in the cover. The header pins reach through a slot in the partition for the 4 wires; nothing else passes through the partition |
| Antenna | (#17) the 42 × 20 mm FPC antenna is stuck flat on the inside of the **right-hand side wall**, at the USB / XIAO end, from just above the pocket floor to just under the cover's snap lip. The carrier ledge on that wall is cut back to a post at each end. Its solder blob sits above the battery in a notch of the carrier rail; the feed is level with the connector strip, so the coax runs ≈ 55 mm of its 70 mm: a few mm down the notch, onto the board, along the strip, up to the U.FL; the spare 15 mm stows in the strip |
| Radar | behind a 1.0 mm zone of the cover, 4.0 mm air gap, nothing else in front |
| Battery connection | (#17) JST-PH 2-pin side-entry header (S2B-PH) on the board in the connector strip, mouth to the right. The battery leads come up through the carrier's top right corner notch from a 5 mm lead space behind the battery's lead end, run under the radar's corner into the strip, and the plug slides into the header sideways — with everything assembled except the cover |
| Mount | flat 46.8 × 69.1 mm back for two strips of 19 mm foam tape (keep the sensor end free), or lying on a long side. Standing on the sensor-bay end blocks the end-wall vents |

![layout](docs/layout.png)
![sections](docs/sections.png)

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Holds every component (XIAO, radar, display, BME280, battery, perfboard, antenna) with no collision between any printed part and any component, between printed parts, or between components; all inside the outline; ≥ 0.4–0.5 mm margin where a fit depends on an estimated dimension | `test_r1_*` |
| R2 | Prototyping-board layout: every header pin of XIAO / radar / display sits on a hole of the cut board, no hole used twice; the battery header's two 2.0 mm-pitch pins reach two free holes with ≤ 0.3 mm of bending; soldering map exported as `board_layout` (DXF/SVG/PNG) | `test_r2_*` |
| R3 | Compact / tight: width ≤ battery + 6 mm, height ≤ battery + bay + 5 mm + the three strip rows; cavity length = module stack; the strip is the connector's width + 2–3 mm; depth = sum of the stack + ≤ 0.8 mm; cavity no bigger than battery pocket + ledges; only the 0.5 mm fit clearance beside board / modules; main cavity ≥ 60 % filled (bounding boxes) | `test_r3_*` |
| R4 | Flat, one-sided, battery on the back: all modules on the front of the board; battery behind it in a pocket sized for the datasheet maximum + swelling (≤ 10.8 mm); a plate between pouch and every solder joint; the plate rests on tray ledges, not on the battery; the display's free edge is supported | `test_r4_*` |
| R5 | Sensor outside the warm zone: BME280 in its own bay below all other parts, ≥ 35 mm from the XIAO; partition ≥ 96.5 % closed; vented through the end wall in front of the sensor (≥ 200 mm², a slot within 2 mm of the can), both sides (≥ 100 mm²), the back (≥ 65 mm², ≥ 2 slots at the can) and the cover (≥ 50 mm²); breakout held by rail lips, a rib behind it and the cover finger, none on the solder joints or the sensor can; slides in from the front. Antenna: flat closed wall behind it, nothing of tray or carrier on the film, blob in its notch, ≥ 0.4 mm to every module edge; coax route probed, ≥ 8 mm shorter than the 70 mm pigtail, spare length stowable in the strip | `test_r5_*` |
| R6 | Display: window = active area (23.4 × 23.4) + 0.5 mm per side, centred on it, flared 45° to the front; nothing covers pixels; a ring from the cover lands on the LCD glass (blocks stray light, stops the display lifting) | `test_r6_*` |
| R7 | Radar: only one uniform, parallel layer of plastic in front (1.0 mm ≤ λ/8), no other part, no snap lip; air gap ≥ 2.5 mm (A4) | `test_r7_*` |
| R8 | USB-C reachable: opening ≥ shell + 0.3 mm per side, connector face ≤ 0.6 mm behind the outside, plug path free | `test_r8_usb_c_is_reachable` |
| R9 | Tape mount: back face flat (≥ 97 % of the footprint in one plane), room for 2 × 19 mm tape | `test_r9_flat_back_for_tape` |
| R10 | Printability: each part one valid watertight solid on Z = 0, fits the Ender 3 S1; walls ≥ 1.2 (one justified local exception, A8), features ≥ 0.8; support-free (4.5 mm bridges over the two side vent slots, 1.6 mm over the end vents; 45° snap groove and window flare) | `test_r10_*` |
| R11 | Assembly: board with modules drops in from the front, BME280 slides in along the same direction, carrier drops in; cover snaps (0.5 mm beads, 0.35 mm engagement), is located in ±X and ±Y by the tray (never by a component) and holds the board down; **battery leads**: probed route from the lead space through the carrier's corner notch, under the radar, along the strip; **battery plug** can be pushed into its header with only the cover off (path and access from the front both free) and fits under the cover | `test_r11_*` |
| R12 | All dimensions are `Params` / component dataclass fields; the layout re-derives from them | `test_r12_layout_follows_params` + review |
| R13 | Looks right: plain rounded slab, display window in the lower two thirds (1.6 mm left of centre: the active area is offset on the module), vents at the bottom, USB-C on top | render only: `docs/preview.png`, `docs/exploded.png` |
| R14 | Real-world fit of the bought parts (clone boards vary), snap feel, radar range and temperature offset | **print only** — cannot be verified in CAD; see open questions |

## Assumptions
- **A1 Stands on a surface or is taped by its back to something** (user). Display and
  radar both face out of the front. Since #17 the sensor bay's end wall is vented, so do
  not stand it on that end: lay it on a long side (sensor bay to the left or right) or
  tape it. With the bay at the right, the antenna wall is on top.
- **A2 Perfboard is cut** (user: fine) to 40 × 53.3 mm from a stock 40 × 60 board: sawn
  2.54 mm outside the first and the last hole row; all 14 × 20 holes remain. A narrower or shorter board would
  **not** shrink the case: the width (battery 40.5 + play + two 1 mm carrier ledges = 43.0)
  is set by the battery and the length by the module stack (see *Envelope*).
- **A3 Headers stay** on the modules (user, for handling and soldering); pins are flush-cut to ≤ 1.5 mm
  behind the board (`pin_stub`) after soldering.
- **A4 Radar gap**: Hi-Link's radome guide asks for a 6.2 mm air gap (λ/2) and a wall of
  ≤ λ/8 (≈ 1 mm) or ≈ 3.7 mm. The wall rule is met (1.0 mm); the gap is 4.0 mm to keep
  the case flat. Expect somewhat reduced range. `part_gap` + 2.2 mm gives the full 6.2.
- **A5 Battery plugs into a JST-PH header on the board** (#17); wire that header to the
  XIAO's BAT+ / BAT− pads on the back of the board. No power switch and no access to BOOT/RESET or the charge LED (user).
- **A6 PETG**, 0.4 mm nozzle, 0.2 mm layers.
- **A7 Component dimensions** are those of `electronic_components`. BME280 breakout and
  antenna are scaled from the user's ruler photos (± 0.3 / ± 1 mm); several pin offsets
  and heights are still estimates (#9). The antenna lies in a 43.0 mm zone between the two
  ledge posts on the side wall (`antenna_fit` each end): if it is longer, trim the bare
  FPC margin or raise `antenna_fit`.
- **A8 Snap fit**: the lips are rigid; the 1.6 mm tray walls must flex 0.35 mm at
  mid-span. Unverifiable in CAD - if too tight/loose change `bead`. The right lip is
  shorter (nothing may sit in front of the radar); a plain tab at the top wall supports
  that corner. The V-groove locally leaves 1.05 mm of wall (rule: 1.2) over a 1.1 mm
  high band - accepted, a thicker wall would cost 0.4 mm of width.
- **A9 Opening in the partition**: only the slot the BME280 header pins sit in
  (≤ 15 mm² of 1000 mm²).
- **A10 Sensor bay** (user: acceptable). The BME280 has it to itself. The sensor is 42 mm from the XIAO; the display's lower edge (backlight)
  is ≈ 8 mm away behind the partition; the battery's lead end is behind the same
  partition (warm only while charging).
- **A14 Back vents are in the tape face.** Keep tape off the last 8 mm at the sensor end.
- **A15 Antenna beside the battery** (user decision, #17). The film is 1.2 mm from the
  battery pouch over its lower half and 0.4–2 mm from the board, display and radar edges
  over its upper half: a poor place for a 2.4 GHz antenna, it will be detuned. The user
  needs only 5–10 m, typically 5 m line of sight to the router; that is a small fraction
  of the antenna's free-air range, so the loss is accepted. Not verifiable in CAD -
  check the Wi-Fi RSSI on the first build.
- **A16 Connector strip** (user, #17): three empty hole rows, 8.7 mm. The 5.9 mm header
  sits on rows 8 / 9 with 0.5 mm to the XIAO's lower edge and 2.2 mm to the display;
  each pin is bent 0.27 mm (2.0 mm pitch into 2.54 mm holes). The case is 5.2 mm longer
  than the battery alone would need; that length is the battery leads' space.
- **A17 Coax**: 70 mm from solder joint to U.FL plug (user measured); the route needs
  ≈ 55 mm.
- **A18 JST-PH details**: body 5.9 × 7.6 × 4.8 mm from the JST datasheet; the pin
  position in the body and the mated plug's outline (3 mm out of the mouth, 7 mm of
  travel to insert) are estimates.
- **A19 The antenna goes in after the carrier** (user, tried on a printed case): the
  film is pushed down between the carrier edge and the side wall and stays there without
  glue. In CAD the rigid carrier plate cannot pass the antenna's solder blob (the blob
  notch is cut only above the plate) and the seated plate is 0.05 mm from the blob, so
  the reverse order - antenna first, carrier dropped in - does not work. The blob position
  is scaled from a photo (± 1 mm); if a blob sits lower than modelled, cut the notch
  through the plate (`feed_notch`). Verified by print, not by a test.
- **A11 The fits radar-to-display (0.43 mm) and radar pin row** follow from the 2.54 mm
  grid and cannot be widened without another hole row.
- **A12 One header type** (2.54 mm spacer) is assumed under all three board modules.
- **A13 Voltage-divider resistors** go on the front of the board under the radar
  (2.5 mm headroom: 1/8 W axial or SMD), not on the back (2.2 mm).

## Open questions
- [x] Coax length: 70 mm, route needs ≈ 55 mm (A17).
- [x] Wi-Fi range: 5–10 m is enough; detuning beside the battery accepted (A15). Confirm
      the RSSI on the first build.
- [x] Orientation → on a surface or taped to something, not wall-mounted; radar faces
      the same way as the display (A1).
- [x] Cutting the perfboard → yes (A2).
- [x] Bay vs. separate pod → bay accepted (A10).
- [x] BME280 breakout and antenna sizes → photos 08 / 09 (A7).
- [x] Headers stay (A3).
- [x] No power switch, no button access (A5).
- [x] Radar gap: stays flat, 4.0 mm (A4).
- [x] Vents in front of the sensor, antenna moved to the side wall (#17).
- [x] Battery: original corner notch kept, no opening into the sensor bay; JST-PH header
      on the board in a strip above the display; three hole rows, case +5.2 mm (#17).
