# room_sensor

Compact free-standing / tape-mounted case (46.4 × 63.9 × 25.7 mm) for a battery room sensor: XIAO ESP32-C3,
HLK-LD2410S presence radar, GMT130 1.3" display, BME280, LiPo 104050, on a cut 40 mm
perfboard. Requirements, assumptions and open questions: [REQUIREMENTS.md](REQUIREMENTS.md).

![preview](docs/preview.png)
![exploded](docs/exploded.png)

## Printed parts (`uv run python -m tools.build room_sensor`)
PETG, 0.4 mm nozzle, 0.2 mm layers, 3 perimeters, no supports.

| Part | Orientation | Notes |
|---|---|---|
| `base` | tape face down | side vent slots and lead windows print as 4–4.5 mm bridges, the USB slot is open to the rim, back vents are plain holes in the first layers |
| `carrier` | plate down | |
| `cover` | front face down | the front gets the bed texture; the two BME280 hooks are slender 12 mm posts |

## Non-printed (BOM)
Parts from [`electronic_components`](../electronic_components/README.md); 40 × 60 mm
perfboard; thin wire; double-sided foam tape (2 strips 19 × 50 mm); optional 2 resistors
for the battery voltage divider (1/8 W or SMD, mounted on the front under the radar).

## Wiring layout
`docs/layout.png` (below) and `exports/room_sensor/sketches/board_layout.dxf|svg` (1:1)
show which holes take which module. Hole columns/rows are numbered as on the stock board.

![layout](docs/layout.png)

## Assembly
1. **Cut the board.** Score and snap the perfboard through hole rows 0 and 18 (17 full
   rows remain, 45.7 mm).
2. **Solder the modules** on the front, pins in the red holes: XIAO top left (USB-C
   towards the cut top edge), radar top right (antenna side up), display below, lying
   on its side with the pins on the left (GND at the bottom, BLK at the top: rotate the
   image 90° in firmware). Pin names are on the layout drawing. Wire everything on the back. **Flush-cut every
   pin to ≤ 1.5 mm** behind the board.
3. **BME280 leads and antenna.** Solder four ≈ 40 mm wires from the board to the BME280
   header pin tips. Plug the antenna into the U.FL socket.
4. **Antenna first** (nothing is in its way now): press it onto the inside of the sensor
   bay's end wall, long edge against the cover side, solder blob facing into the bay and
   towards the right, away from the BME280 guides. Coax through the notch at the right
   end of the partition rim.
5. **Battery** into the tray pocket with its **lead end at the sensor-bay end**. Push the
   two leads through the lower window in the partition (right-hand end), up the edge of
   the bay and back through the upper window.
6. **Carrier** onto the ledges above the battery; the leads now lie on top of its edge.
   Solder them to two free pads on the back of the board (bottom right, beside the
   display rest) and link those to the XIAO's BAT+ / BAT− pads.
7. **Board + BME280 together:** lower the board onto the carrier rails (USB-C into its
   slot) while sliding the BME280 breakout, sensor facing the end wall, between the two
   guide webs with its pins in the partition slot until its rear edge sits behind the
   heel. The display's lower edge lands on the carrier's rest. Lay the coax beside the
   display, under the radar, and up between radar and XIAO.
8. **Cover:** its two hooks go either side of the BME280 breakout and hold it; press on
   until both sides click. To open, twist a screwdriver in the notch
   at the bottom edge.
9. **Place** it standing on the sensor-bay end (USB-C up) or tape its back to something,
   display and radar facing you. Keep the side slots of the sensor bay uncovered, and
   keep tape off the vent slots in the back at that end.

![sections](docs/sections.png)

## Adapting
Everything derives from `Params` (case) and the dataclasses in `electronic_components`
(parts). Typical changes: measured BME280 size → `GyBme280`; other hole positions →
`xiao_col/row`, `radar_col/row`, `display_col/row`, `snap_*_row`; full radar gap →
`part_gap`. Then `uv run pytest models/room_sensor`, re-render and
`uv run python -m models.room_sensor.drawings`.
