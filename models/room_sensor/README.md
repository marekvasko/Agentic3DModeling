# room_sensor

Compact free-standing / tape-mounted case (46.8 × 66.6 × 25.7 mm) for a battery room sensor: XIAO ESP32-C3,
HLK-LD2410S presence radar, GMT130 1.3" display, BME280, LiPo 104050, on a cut 40 mm
perfboard. Requirements, assumptions and open questions: [REQUIREMENTS.md](REQUIREMENTS.md).

![preview](docs/preview.png)
![exploded](docs/exploded.png)

## Printed parts (`uv run python -m tools.build room_sensor`)
PETG, 0.4 mm nozzle, 0.2 mm layers, 3 perimeters, no supports.

| Part | Orientation | Notes |
|---|---|---|
| `base` | tape face down | end vents and side vents print as 1.6–4.5 mm bridges, the USB slot is open to the rim, back vents are plain holes in the first layers |
| `carrier` | plate down | |
| `cover` | front face down | the front gets the bed texture |

## Non-printed (BOM)
Parts from [`electronic_components`](../electronic_components/README.md); 40 × 60 mm
perfboard; JST-PH 2-pin side-entry header (S2B-PH-K-S); thin wire; double-sided foam tape (2 strips 19 × 50 mm); optional 2 resistors
for the battery voltage divider (1/8 W or SMD, mounted on the front under the radar).

## Wiring layout
`docs/layout.png` (below) and `exports/room_sensor/sketches/board_layout.dxf|svg` (1:1)
show which holes take which module. Hole columns/rows are numbered as on the stock board.

![layout](docs/layout.png)

## Assembly
1. **Cut the board.** Snap the perfboard through hole row 0 at one end and saw it 2.5 mm
   beyond the last hole row at the other (19 full rows remain, 50.8 mm).
2. **Solder the battery header first** (JST-PH side entry, S2B-PH): in the two red holes
   of the empty strip, mouth pointing right. Its pins are 2.0 mm apart, the holes 2.54:
   bend them to fit, keeping the body centred between where the XIAO and the display
   will sit. Then the modules, pins in the red holes: XIAO top left (USB-C towards the
   snapped edge), radar top right (antenna side up), display below the strip, lying on
   its side with the pins on the left (GND at the bottom, BLK at the top: rotate the
   image 90° in firmware). The header has only 0.1 mm to XIAO and display: seat them
   against it. Wire everything on the back, including header → XIAO BAT+ / BAT−.
   **Flush-cut every pin to ≤ 1.5 mm** behind the board.
3. **BME280 leads.** Solder four ≈ 40 mm wires from the board to the BME280 header pin
   tips.
4. **Antenna first**, into the empty tray: stick it flat on the inside of the right-hand
   side wall (right when you look at the display with USB-C up), its upper end 6.5 mm
   below the USB-end wall, its long edge just under the rim groove. Solder blob facing
   into the case and in the upper half (away from the tape face); the coax then leaves
   towards the sensor end.
5. **Battery** into the pocket, pushed towards the sensor end, **lead end at the USB
   end**. The leads lie in the space behind the block there and come up in the right
   corner.
6. **Carrier** onto the ledges above the battery. Its top right corner notch is open to
   the edge: slip the battery leads in sideways. Its right edge has a second notch for
   the antenna's solder blob.
7. **Board + BME280 together:** lower the board onto the carrier rails (USB-C into its
   slot) while sliding the BME280 breakout, sensor facing the vented end wall, into the
   bay rails with its pins in the partition slot. Lead the coax from the blob a few mm
   towards the sensor end, up onto the board under the display's corner, out into the
   strip and along it to the U.FL socket.
8. **Plug in the battery:** lay the two leads under the radar's corner into the strip
   and slide the plug into the header from the right.
9. **Cover:** press on until both sides click. To open, twist a screwdriver in the notch
   at the sensor-bay end.
10. **Place** it on a long side or tape its back to something, display and radar facing
   you. Keep the sensor bay's slots free: do not stand it on the sensor end, and keep
   tape off the slots in the back at that end.

![sections](docs/sections.png)

## Adapting
Everything derives from `Params` (case) and the dataclasses in `electronic_components`
(parts). Typical changes: measured BME280 size → `GyBme280`; other hole positions →
`xiao_col/row`, `radar_col/row`, `display_col/row`, `snap_*_row`; full radar gap →
`part_gap`. Then `uv run pytest models/room_sensor`, re-render and
`uv run python -m models.room_sensor.drawings`.
