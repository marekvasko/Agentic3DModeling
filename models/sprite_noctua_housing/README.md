# sprite_noctua_housing

Printed housing for the Ender 3 S1 print head (Sprite). It replaces the stock black
housing, the 30 mm heatsink blower and its elbow, and carries:
- a **Noctua NF-A4x10 24V PWM** heatsink fan on the left of the head, pushing air
  through the heatsink in the stock direction;
- the **stock CR-Touch** in its stock position.

The head gets no wider: the fan's intake is flush with the CR-Touch. Requirements,
assumptions and open questions: [REQUIREMENTS.md](REQUIREMENTS.md). **Draft, not
test-printed.**

![parts](docs/preview.png)

On the simplified head (`docs/assembly.png`):

![assembly](docs/assembly.png)

## Parts and print settings
PETG, 0.4 mm nozzle, 0.2 mm layers, 4 walls (the screws cut their thread into the
walls), 30 % gyroid infill. **No supports**: horizontal holes are teardrops and roofs slope
at 55°. Brim optional. The back plate is the only part near the hotend (4.5 mm above the
silicone sock): check it after a long, hot print, and print it in ASA if it deforms.

| Part | Lay it on | Time / filament (Orca) |
|---|---|---|
| `back_plate` | its back face (the side against the board) | 56 min, 9.9 g |
| `fan_duct` | the fan seat | 46 min, 7.0 g |
| `probe_mount` | the underside of the platform | 19 min, 2.0 g |

`uv run python -m tools.build sprite_noctua_housing` writes the STL/STEP files to
`exports/`, or download them from the model registry.

## Bill of materials
| Qty | Item | Use |
|---|---|---|
| 1 | Noctua NF-A4x10 24V PWM (40 × 40 × 10 mm), with its 2-pin adaptor / OmniJoin splices | heatsink fan |
| 3 | M3 × 16 (socket or pan head) | fan → `fan_duct`, through the fan frame into Ø2.7 pilots (6 mm thread) |
| 2 | M3 × 10 | `fan_duct` → post on `back_plate`, from the left (upper: 6.2 mm thread past the spigot, lower: 7.9 mm; both tips end 0.5 mm into the open box) |
| 2 | M3 × 10 | `probe_mount` → `fan_duct`, from the front |
| 2 | stock CR-Touch screws (M3; use M3 × 10 if the stock ones are shorter than 9 mm) | CR-Touch → `probe_mount` (6.5 mm thread) |
| 2 | stock board screws (M2.5 self-tapping assumed) | board → `back_plate` |
| – | stock side-plate screw at the top-rear of the right side, stock bracket back screws | reused; the stack is as thick as stock. The bracket screws cut their thread into Ø2.2 pilots in the back plate (as, by the STEP model, into the stock housing; M2.5 assumed, the bracket's bores are Ø2.5). If yours are M3, drill the two pilots to 2.7 mm; if they pass through into the gearbox, to 3.4 mm |
| – | 2-pin pigtail matching the board's fan connector (JST ZH 1.5 mm per the 7Up-Extruder-PCB repo; check: one retailer says 1.25 mm) | fan → board |
| 4 | small zip ties | cables |

No heat-set inserts: every screw cuts its own thread. Do not overtighten, and drive each
screw in and out once before final assembly.

## Assembly
1. **Power off and let the hotend cool.** Unplug the 3010 blower from the board and
   note which connector it used: the Noctua goes there.
2. Remove the stock housing: the screw through its tab on the right (top row, rearmost),
   the board's two screws, and the screws that clamp it at the back (see the open
   questions: on the STEP model these are the bracket's two back screws, so the head
   probably comes off the carriage for this step). Unplug the CR-Touch. The stock
   housing, the blower and its elbow come off together.
3. Fit `back_plate` where the stock plate was: the grooves face the board, the tab goes
   into the notch of the bracket's side plate. Put the board back on it with its two
   screws, then refit the bracket's two back screws (they thread into the bosses of the
   plate) and the side-plate screw through the tab.
4. Fit the fan to `fan_duct` with 3 × M3 × 16 from the intake side. Point the cable
   to the top-back corner. Feed the cable through the slot above the fan into the box.
5. Push `fan_duct` onto the head from the left: the mouth goes against the heatsink's left
   end, the post on the back plate goes into the box, and the spigot round the upper
   screw hole goes into the pocket of the post. Press the duct's back against the back
   plate and fix it with 2 × M3 × 10 from the left, upper one first.
6. Fit the CR-Touch to `probe_mount` with its two screws (from below, through its
   ears) and plug its cable in through the notch. Drive the upper M3 × 10 into the
   module's front wall, leaving 2 mm under its head, hang the mount on it by the slot at
   the top of its upright, then fit the lower screw and tighten both.
7. Cables: probe cable over the platform, through the notch in the module's front wall,
   up through the box. Both cables leave at the top-left corner, run back along the
   outside of the fan plate, then up and over to the board's connectors. Tie them to the
   ribbon cable.

Later on, the fan and the probe come off without touching the head: probe mount = 2
screws from the front, fan module = 2 screws from the left. Both go back in the same
place: the module sits on its spigot and against the back plate, and the probe mount
hangs on its upper screw. Still, re-check the Z offset after refitting the probe.

## Wiring
- **Heatsink fan** → the board's heatsink-fan connector (24 V, switched on above 50 °C;
  `E0_AUTO_FAN` in Marlin, `[heater_fan]` in Klipper). Use Noctua's 2-pin adaptor;
  the PWM (blue) and tach (green) wires stay unconnected. Check the polarity with a meter
  before plugging in (it varies between board batches): Noctua's yellow wire = +24 V, black = GND.
- **CR-Touch** → its stock connector, unchanged.
- Check after fitting: the fan runs when the hotend is above 50 °C, and air leaves the
  right end of the heatsink.

## Probe offsets
The CR-Touch stays where it was: **keep the X/Y probe offsets** (Klipper stock
`x_offset: -31.8`, `y_offset: -40.5`; Marlin `M851 X-31.8 Y-40.5`). Its height can change
by a fraction of a millimetre (a new part, platform 0.08 mm above the stock face in the
model), so **re-calibrate the Z offset** (`PROBE_CALIBRATE` / `M851 Z`, then `M500`) and
re-run the bed mesh. Then check that it is held firmly: `PROBE_ACCURACY` (Klipper) or
`M48` (Marlin) should give a range like the stock housing's; remove and refit the probe
mount and the module once and check that the probe still triggers at the same spot.

## If something does not fit
Every fixing dimension is a `Params` field in `model.py`: plate stack (`plate_t`), tab
(`tab_*`), board screws (`pcb_*`), bracket screws (`bracket_screws`, `bracket_pilot_d`),
fan position (`fan_cy`, `fan_cz`), probe holes (`probe_holes`), fits (`snug_d`,
`spigot_fit`), screw-head keep-outs (`left_heads`). Change it there, run
`uv run pytest models/sprite_noctua_housing`, and re-export.
