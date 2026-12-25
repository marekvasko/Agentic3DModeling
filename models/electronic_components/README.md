# electronic_components

Reference models of bought electronics modules, used by enclosure models so that every
pocket and window is derived from one description of the real part. Nothing is printed.
Sources and trust levels: [REQUIREMENTS.md](REQUIREMENTS.md).

![catalogue](docs/preview.png)

| Component | Drawing |
|---|---|
| Seeed XIAO ESP32-C3 | ![xiao](docs/xiao_esp32c3.png) |
| HLK-LD2410S radar | ![radar](docs/ld2410s.png) |
| GMT130 1.3" IPS display | ![display](docs/gmt130.png) |
| GY-BME280 breakout (estimated!) | ![bme](docs/gy_bme280.png) |
| LiPo 104050 | ![battery](docs/lipo_104050.png) |
| Perfboard 40 × 60 | ![board](docs/perfboard_40x60.png) |
| Raspberry Pi 5 + Active Cooler, Pi AI Camera, Basler dart daA2448-70uc CS | 3D only (catalogue render); sources in REQUIREMENTS.md |

## Use in another model
```python
from tools.registry import load_model
C = load_model("electronic_components")
cp = C.Params()                      # or dataclasses.replace(...) with measured values
xiao = C.module(cp.xiao)             # Part, origin = PCB centre, Z = 0 on the PCB bottom
pins = cp.xiao.pins()                # [(x, y), ...] in the same frame
board = C.perfboard(cp.board, snap_rows=(0, 18))
```
Module frame: X = PCB width, Y = PCB length, parts on +Z, header on −Z. Connector /
pin-row ends point to +Y (see each class docstring).

## Changing a dimension
Edit the dataclass default in `model.py`, then regenerate the drawings:
`uv run python -m models.electronic_components.drawings`.

CI note: `tools/changed.py` only tests the model whose directory changed, so after
editing this model also run the tests of the models that use it (`room_sensor`,
`hand_capture_cam`).
