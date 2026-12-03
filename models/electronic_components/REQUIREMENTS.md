# electronic_components — requirements

Issue: #9. Reference models of the bought electronics used by enclosure models (first
user: `room_sensor`, #10). **Nothing here is printed** — `build()` returns `{}`.

**References:** nine photos from the user in `references/` (breadboard prototype, each
module, the battery on a cutting mat). The parts were identified from the silkscreen in
those photos. Photos are never used as geometry (AGENTS.md §5a); dimensions come from the
sources below. Dimensioned drawings generated from the model are in `docs/`.

## Components and sources
| Component | Identified by | Source of dimensions | Trust |
|---|---|---|---|
| `xiao_esp32c3` — Seeed Studio XIAO ESP32-C3 | silk "Model: XIAO-ESP32-C3" (photo 02) | Seeed [KiCad v1.3](https://files.seeedstudio.com/wiki/XIAO_WiFi/Resources/XIAO_ESP32C3_v1.3_KiCad_260116.zip), [dimension DXF v1.2](https://files.seeedstudio.com/wiki/Seeed-Studio-XIAO-ESP32/XIAO_ESP32C3_v1.2_Dimensioning.zip), Seeed [shield drawing](https://forum.seeedstudio.com/t/xiao-esp32c3-step-file/268505) | outline, pads, USB plan, U.FL, buttons: drawing. PCB thickness (1.2), USB height (3.26), shield position: estimated |
| `ld2410s` — Hi-Link HLK-LD2410S 24 GHz radar | silk "HLK-LD2410S" (photo 05) | Hi-Link [user manual V1.2](https://www.elemon.com.ar/images/industry_news/11-HLK-LD2410S-User-manual-V1.2.pdf) fig. 7-1; Hi-Link [radome design guide](https://files.waveshare.com/wiki/HMMD-mmWave-Sensor/HMMD-mmWave-Sensor%20Radome%20Design%20Guide%20.pdf) | outline, thickness, pin pitch and position along the edge: drawing. Pin row inset (1.3), part heights, position and size of the SoC and passives blocks (`chip_cx/cy`, `passives_w/cx/cy`): estimated |
| `gmt130` — GMT130-V1.0 1.3" IPS 240×240, 7 pin | silk "GMT130-V1.0 IPS 240*240" (photo 06) | LCDwiki [1.3" IPS module drawing](http://www.lcdwiki.com/1.3inch_IPS_Module), [TFT1301 panel spec](https://www.lcdwiki.com/res/MSP1308/TFT1301-SPEC.pdf) | outline, holes, glass, active area: drawing (generic 7-pin module, not a GMT130-branded sheet). PCB thickness, pin row inset (2.0), back parts: estimated |
| `gy_bme280` — purple "BME/BMP280" 4-pin breakout | silk "BME/BMP280", VIN GND SCL SDA (photo 03) | **no drawing exists**; scaled from the user's close-up `09_bme280_closeup_on_breadboard.jpg` against the 2.54 mm breadboard pitch: 10.5 × 13.0, hole and sensor side by side 2.7 mm from the far edge; sensor can from the [Bosch datasheet](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf) | ± 0.3 mm (photo scaling; consistent with seller listings of ≈ 13 × 10.5) |
| `lipo_104050` — GEB 104050, 3.7 V 2500 mAh | print on the cell (photo 07); cutting mat shows ≈ 40 × 52 mm | [GEB datasheet](https://www.laskakit.cz/user/related_files/geb_104050_3-7v_2500mah_-_datasheet.pdf): pack ≤ 10.0 × 40.5 × 52.5, ≤ 10.8 thick after cycle life | datasheet maxima. Protection PCB outline (`pcm_l`, `pcm_inset`, `pcm_t_frac`): estimated, render only |
| `perfboard_40x60` — 4 × 6 cm double-sided perfboard | user: "some sort of prototyping board" (not in the photos) | [Adafruit 4785](https://www.adafruit.com/product/4785): 14 × 20 holes, 4 × Ø2 holes | grid count: vendor. Grid assumed centred (3.49 / 5.87 mm margins); clones vary ± 0.3 |
| `fpc_antenna` — Seeed FPC antenna "V1.2" on the XIAO's U.FL | photos 01, 08 | scaled from the user's photo with a ruler (08): 42 × 20 mm, coax soldered ≈ 4 mm off-centre | ± 1 mm; pigtail 70 mm (user measured); feed blob height (2.0) estimated |
| `jst_ph_s2b` — JST PH 2-pin side-entry board header (S2B-PH-K-S) | user: the battery lead ends in a JST-PH 2.0 mm plug and needs its mate on the board (#17); GEB datasheet lists JST-PH-2P | [JST PH series datasheet](https://cdn.sparkfun.com/assets/0/e/f/7/2/ePH.pdf): 5.9 × 7.6 × 4.8 mm, 2.0 mm pitch | body: datasheet. Pin position in the body and the mated plug's outline: estimated (`pin_embed` is a modelling aid: pin length inside the body) |
| `raspberry_pi_5` — Raspberry Pi 5 | `hand_capture_cam` (#40), user's parts list | Raspberry Pi [mechanical drawing RP-008347](https://datasheets.raspberrypi.com/rpi5/raspberry-pi-5-mechanical-drawing.pdf) | outline, holes, USB-C / micro-HDMI / USB / Ethernet positions: drawing; bare pad round each hole Ø 5.8 (the ring on the drawing, measured at 1200 dpi). Port extents not dimensioned (scaled from the 1:1 drawing, ± 0.3), PCB thickness 1.6, part heights (USB 16, Ethernet 13.5, CAM/DISP 5), microSD socket, PoE header (scaled), power button: estimated |
| `pi5_active_cooler` — Raspberry Pi Active Cooler | #40 | [mechanical drawing RP-008187](https://datasheets.raspberrypi.com/cooling/raspberry-pi-active-cooler-mechanical-drawing.pdf) (63.5 × 42.5, fan 30 × 30, 13.70 overall) | footprint: drawing; centred on the hole pattern because its push pins sit in the Pi's two cooler holes (6 mm inside two diagonal mounting holes). Stand on the SoC (2.3), fan position and the notch over the CAM connectors: scaled / estimated |
| `rpi_ai_camera` — Raspberry Pi AI Camera (IMX500) | #40 | [product brief RP-008147](https://datasheets.raspberrypi.com/camera/ai-camera-product-brief.pdf), physical specification page | outline, holes (pads Ø 4.75), lens position, 6.98 lens height, 11.9 overall, FoV 66.3 × 52.3 ± 3°: brief. Focus ring diameter: estimated |
| `basler_dart_cs` — Basler dart daA2448-70uc, CS-mount | #40 | Basler [docs](https://docs.baslerweb.com/daa2448-70uc), CS-mount dimension drawing and connector drawing | housing 29 × 29, collar Ø 28.3 × 5.5, 4 × M2 (max. 3.2 deep) on 22.4 × 22.4, 14.4 / 17.4 / 19.4 depths: drawing. I/O socket position, USB receptacle and mated-plug sizes: estimated |

Also visible in the photos: two resistors on the breadboard (presumably the battery
voltage divider to an ADC pin). They are wiring, not modelled.

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Reference only: `build()` is empty, `assembly()` contains only `ref_*` parts, one per component | `test_r1_nothing_is_printed_everything_is_reference` |
| R2 | Outline dimensions equal the cited drawings / datasheets | `test_r2_outlines_match_the_cited_drawings` |
| R3 | Header pins: 2.54 mm pitch, on the PCB, counts 14 / 5 / 7 / 4, positions per the drawings (XIAO rows 15.24 apart, first pad 2.86 from the USB edge; LD2410S OT2 1.62 from the edge; GMT130 first pin 6.27 from the side) | `test_r3_*` |
| R4 | Display: glass 5.0 mm from both short edges, active area 23.4 × 23.4 inside the glass with its centre 18.03 mm from the header edge, holes 2.5 mm from the edges | `test_r4_display_window_geometry` |
| R5 | XIAO: USB-C overhangs the PCB edge by 1.51 mm and is the tallest part | `test_r5_usb_overhangs_the_xiao_edge` |
| R6 | Perfboard: 14 × 20 centred grid + 4 mounting holes; can be modelled snapped through two hole rows | `test_r6_perfboard_grid` |
| R7 | Every 3D body is one valid solid whose bounding box follows from its dataclass (with and without header); antenna and BME280 breakout follow the user's ruler photos | `test_r7_*` |
| R8 | 2D outlines (PCB, mounting holes, pin holes) exported for every component | `test_r8_outline_sketches` |
| R9 | Every component records its source and has a dimensioned drawing in `docs/` | `test_r9_every_component_is_sourced_and_drawn` |
| R10 | All dimensions are fields of frozen dataclasses | `test_r10_*` + review |
| R11 | The models look like the parts in the photos (pin row side, connector ends) | render / drawings only: `docs/*.png` compared by eye with `references/` |
| R12 | Raspberry Pi 5, Active Cooler, AI Camera and Basler dart follow their cited drawings; the cooler is centred on the hole pattern and clears the board, including the CAM/DISP connectors | `test_r12_*` |

Bed-fit / watertight / min-wall rules do not apply: nothing is printed.

## Assumptions
- **A1** Modules keep their pin headers as soldered in the photos (2.54 mm plastic spacer
  under the PCB, pins pointing away from the parts side). `module(c, header=False)` gives
  the bare board.
- **A2** The BME280 breakout is 10.5 × 13 mm (scaled from photo 09, not callipered).
- **A3** The perfboard is the generic 40 × 60 mm, 14 × 20 hole board, 1.6 mm thick.
- **A4** Simplified bodies: boxes for connectors, shield, LCD; no passives.

## Open questions (calliper checks — each is one dataclass field)
- [ ] XIAO: PCB thickness (1.2 or 1.6?) and height of the USB-C shell above the PCB.
- [ ] LD2410S: distance of the pin row from the board edge (`pin_row_from_edge`, 1.3?).
- [ ] LD2410S: position / size of the radar SoC and of the passives area (`chip_cx`,
      `chip_cy`, `passives_w`, `passives_cx`, `passives_cy`; estimated, reference only).
- [ ] Battery: protection PCB width and height (`pcm_inset` 2.0 per side, `pcm_t_frac`
      0.5 of the cell thickness; estimated, reference only - the envelope is `*_max`).
- [ ] Header pin hole in the module outlines (`PinHeader.pcb_hole_d`, 1.0 assumed).
- [ ] GMT130: distance of the pin row from the board edge (2.0?), tallest part on the back.
- [x] Perfboard: any size, the user cuts it (#10). The 40 × 60 / 14 × 20 board stays the
      modelled stock; check its edge-to-first-hole distance (3.49 assumed) before cutting.
- [x] BME280 breakout size: answered by photo 09 (10.5 × 13, ± 0.3).
- [x] FPC antenna size: answered by photo 08 (42 × 20, ± 1).
- [x] FPC antenna pigtail length: 70 mm (user).
- [ ] FPC antenna: height of the solder blob at the feed (2.0 assumed).
