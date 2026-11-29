# room_sensor

Compact desk-top / tape-mounted case (46.4 × 63.9 × 25.7 mm) for a battery room sensor: XIAO ESP32-C3,
HLK-LD2410S presence radar, GMT130 1.3" display, BME280, LiPo 104050, on a cut 40 mm
perfboard. Requirements, assumptions and open questions: [REQUIREMENTS.md](REQUIREMENTS.md).

![preview](docs/preview.png)
![exploded](docs/exploded.png)

## Printed parts (`uv run python -m tools.build room_sensor`)
PETG, 0.4 mm nozzle, 0.2 mm layers, 3 perimeters, no supports.

| Part | Orientation | Notes |
|---|---|---|
| `base` | tape face down | the two side vent slots print as 3.5 mm bridges, the USB slot is open to the rim |
| `carrier` | plate down | |
| `cover` | front face down | the front gets the bed texture |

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
3. **Battery and BME280 leads.** Solder the battery leads to the XIAO's BAT pads (lead
   them out under the XIAO at its antenna end) and four ≈ 40 mm wires from the board to
   the BME280 header pin tips. Plug the antenna into the U.FL socket.
4. **Battery** into the tray pocket, leads at the top right corner.
5. **Antenna** onto the inside of the sensor bay's end wall, long edge against the
   cover side, solder blob facing into the bay and towards the right (away from the
   BME280 rails). Coax through the notch at the right end of the partition, up beside
   the display, under the radar, and up between radar and XIAO to the U.FL socket.
6. **Carrier** onto the ledges above the battery. Battery, antenna and BME280 are already
   wired to the board at this point: the carrier's corner notch is open to the edge, so
   slip the battery leads in sideways.
7. **Board + BME280 together:** lower the board onto the carrier rails (USB-C into its
   slot) while sliding the BME280 breakout, sensor facing down, into the bay rails with
   its pins in the partition slot. The display's lower edge lands on the carrier's rest.
8. **Cover:** press on until both sides click. To open, twist a screwdriver in the notch
   at the bottom edge.
9. **Place** it on the desk, display up; two strips of foam tape on the back keep it
   there. Leave the side slots of the sensor bay uncovered. Note the radar then looks
   straight up.

![sections](docs/sections.png)

## Adapting
Everything derives from `Params` (case) and the dataclasses in `electronic_components`
(parts). Typical changes: measured BME280 size → `GyBme280`; other hole positions →
`xiao_col/row`, `radar_col/row`, `display_col/row`, `snap_*_row`; full radar gap →
`part_gap`. Then `uv run pytest models/room_sensor`, re-render and
`uv run python -m models.room_sensor.drawings`.
