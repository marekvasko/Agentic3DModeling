"""Reference model of the Creality Ender 3 S1 print head (Sprite extruder). Not printed.

Models that bolt onto the head (first user: the Noctua fan shroud) import this
(``load_model("sprite_printhead")``) so that every mating face, screw axis and keep-out
comes from one description of the head.

Two levels of detail:

* ``bodies()`` / ``assembly()`` - simplified envelopes (boxes, one tilted box) built only
  from ``Params``. Always available, used in CI.
* ``step_parts()`` - the real geometry from a community STEP file, re-framed into the
  printer frame. The file is third-party and not committed (see REQUIREMENTS.md); when
  it is absent this returns ``None`` and the tests that need it are skipped.

Printer frame (all coordinates here): origin = nozzle tip, X = right (seen from the
front of the printer), Y = back (towards the gantry), Z = up. Units: mm.
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from functools import lru_cache
from pathlib import Path

from build123d import Align, Compound, Cylinder, Part, Pos, Rot
from build123d import Box as _Box

STEP_PATH = Path(__file__).parent / "references" / "Sprite_extruder_assembly.step"


# ------------------------------------------------------------------ building blocks
@dataclass(frozen=True)
class Box:
    """Axis-aligned envelope of one component, printer frame, mm."""

    x0: float
    x1: float
    y0: float
    y1: float
    z0: float
    z1: float

    @property
    def size(self) -> tuple[float, float, float]:
        return self.x1 - self.x0, self.y1 - self.y0, self.z1 - self.z0

    @property
    def centre(self) -> tuple[float, float, float]:
        return (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2, (self.z0 + self.z1) / 2

    def solid(self) -> Part:
        return Pos(*self.centre) * _Box(*self.size)


@dataclass(frozen=True)
class TiltedBox:
    """A box rotated about the X axis (the stock part-cooling fan)."""

    cx: float
    cy: float
    cz: float
    sx: float          # size along X, mm
    sy: float          # size in the fan plane, mm
    sz: float          # thickness along the fan axis, mm
    tilt_x: float      # rotation about X, degrees (0 = fan axis vertical)

    def solid(self) -> Part:
        return Pos(self.cx, self.cy, self.cz) * Rot(self.tilt_x, 0, 0) * _Box(self.sx, self.sy, self.sz)


@dataclass(frozen=True)
class Hole:
    """A screw axis on the head. ``u, v`` are the centre in the two other axes, in
    X-Y-Z order (axis "x": u = Y, v = Z; axis "y": u = X, v = Z)."""

    axis: str          # "x" or "y"
    d: float           # modelled hole diameter, mm
    u: float
    v: float
    lo: float          # extent along the axis, mm
    hi: float
    part: str          # STEP component the hole is in
    use: str

    def solid(self, d: float | None = None, extra: float = 0.0) -> Part:
        """Cylinder along the hole, optionally with another diameter / longer."""
        cyl = Cylinder((d or self.d) / 2, self.hi - self.lo + 2 * extra,
                       align=(Align.CENTER, Align.CENTER, Align.MIN))
        if self.axis == "x":
            return Pos(self.lo - extra, self.u, self.v) * Rot(0, 90, 0) * cyl
        return Pos(self.u, self.lo - extra, self.v) * Rot(-90, 0, 0) * cyl


@dataclass(frozen=True)
class Screw:
    """A socket-head screw on the right side of the head (axis along X, head towards +X)."""

    name: str
    y: float           # axis Y, mm
    z: float           # axis Z, mm
    seat_x: float      # X of the face the head sits on, mm
    on: str            # what the head sits on
    checked: bool = True   # seat and hole confirmed in the STEP file (tests); False = photo only

    def head(self, d: float, h: float, clear: float = 0.0) -> Part:
        """Head as a cylinder, grown by ``clear`` all round."""
        cyl = Cylinder(d / 2 + clear, h + clear, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return Pos(self.seat_x, self.y, self.z) * Rot(0, 90, 0) * cyl


# ------------------------------------------------------------------------ parameters
@dataclass(frozen=True)
class Params:
    # --- envelopes read from the STEP file (bounding boxes of its components) --------
    heatsink: Box = Box(-18.5, 23.5, -13.75, 7.0, 22.0, 36.0)      # finned aluminium block
    gearbox: Box = Box(-18.5, 23.5, -16.0, 7.0, 36.0, 68.0)        # extruder body above it
    motor: Box = Box(-18.6, 23.6, -42.0, -9.5, 21.9, 64.1)         # pancake stepper, in front
    heater_sleeve: Box = Box(-11.7, 11.7, -6.2, 13.2, 1.8, 19.7)   # silicone sock
    nozzle: Box = Box(-3.46, 3.46, -3.0, 3.0, 0.0, 13.0)
    probe: Box = Box(-41.41, -23.41, -55.26, -28.26, 1.53, 41.03)  # CR-Touch, front left
    pcb: Box = Box(-30.28, 23.45, 11.0, 12.6, 22.5, 72.74)         # breakout board, vertical
    # stock parts a fan mod replaces
    stock_blower: Box = Box(-30.5, -20.5, -23.0, 7.0, 36.0, 66.0)  # 3010 heatsink blower
    stock_blower_duct: Box = Box(-30.5, -15.0, -23.0, 7.0, 21.5, 36.0)   # elbow into the fins
    stock_blower_plate: Box = Box(-20.5, -15.0, -23.0, 7.0, 36.0, 66.0)  # plate the blower sits on
    stock_part_fan: TiltedBox = TiltedBox(2.5, -41.0, 17.27, 40.0, 40.0, 10.0, -30.0)  # 4010
    stock_part_duct: Box = Box(-17.75, 22.75, -27.71, -10.97, 0.65, 16.70)   # nozzle of that fan

    # --- heatsink air path (flow along X, inlet = left face) --------------------------
    fin_t: float = 0.75              # fin thickness, mm
    fin_gap: float = 1.5             # gap between fins, mm
    heatsink_free_area: float = 112.3   # open cross-section between the fins, mm2 (of 290.5)
    free_area_x: float = -5.0        # X where that section is taken (clear of the throat bore)

    # --- screw axes reachable from the left side or the front ------------------------
    gearbox_screws: tuple[Hole, ...] = (
        Hole("x", 2.5, -11.5, 39.0, -18.5, 23.5, "Extruer_gearbox_mainframe", "gearbox through bolt"),
        Hole("x", 2.5, 2.0, 39.0, -18.5, 23.5, "Extruer_gearbox_cover", "gearbox through bolt"),
        Hole("x", 2.5, 0.0, 57.0, -18.5, 23.5, "Extruer_gearbox_cover", "gearbox through bolt"),
        Hole("x", 2.5, -11.5, 57.0, 20.0, 23.5, "Extruer_gearbox_mainframe", "right-side screw"),
    )
    heatsink_screws: tuple[Hole, ...] = (
        Hole("y", 3.0, -13.0, 27.5, -13.75, -11.88, "Extruder_throat_heatsink", "heatsink front hole"),
        Hole("y", 3.0, 18.0, 27.5, -13.75, -11.88, "Extruder_throat_heatsink", "heatsink front hole"),
    )
    blower_hole_pitch: float = 24.0     # 3010 fan: two holes on the diagonal of a 24 mm square
    blower_holes: tuple[tuple[float, float], ...] = ((-20.0, 39.0), (4.0, 63.0))   # (Y, Z)

    # --- right side: the carriage bracket's plate lies on the gearbox, screws through it ---
    right_plate: Box = Box(23.5, 26.92, -22.5, 17.0, 36.0, 60.5)   # bracket plate; heatsink end is below it
    # Nine socket-head screws on the right face, as in the user's photo 02. Position and
    # seat from the STEP file (holes, seat faces: ray-cast, see test_r10); the user's photo
    # shows the same nine in the same pattern.
    right_screws: tuple[Screw, ...] = (
        Screw("motor_top_front", -39.5, 55.5, 23.6, "motor side face"),
        Screw("motor_top_back", -19.5, 55.5, 26.92, "bracket plate (through-bolt into the motor)"),
        Screw("plate_top_front", -11.5, 57.0, 26.92, "bracket plate"),
        Screw("plate_top_back", 0.0, 57.0, 26.92, "bracket plate / housing (head seat not resolved)", False),
        Screw("plate_mid", -6.0, 50.0, 26.92, "bracket plate (position from the photo, +-1.5)", False),
        Screw("plate_low_front", -11.5, 39.0, 26.92, "bracket plate"),
        Screw("plate_low_back", 2.0, 39.0, 26.92, "bracket plate"),
        Screw("sheet_front", -39.5, 30.5, 24.25, "tab of the metal part-cooling shroud"),
        Screw("sheet_back", -19.5, 30.5, 24.25, "tab of the metal part-cooling shroud"),
    )
    screw_head_d: float = 5.5           # socket head, M3 assumed (photo), mm
    screw_head_h: float = 3.0           # head height above its seat, mm
    sheet_tab_top: float = 33.75        # top edge of the metal shroud's screw tabs, mm

    # --- STEP file -> printer frame ---------------------------------------------------
    step_nozzle_tip: tuple[float, float, float] = (2.5, -43.0, 42.0)   # tip in STEP coordinates
    step_rot_x: float = 90.0            # STEP -Y (nozzle direction) -> printer -Z
    step_rot_z: float = 180.0           # then STEP +Z (gantry side) -> printer +Y

    @property
    def inlet_x(self) -> float:
        """X of the heatsink face the cooling air enters (left end of the fins)."""
        return self.heatsink.x0

    @property
    def inlet_yz(self) -> tuple[float, float, float, float]:
        h = self.heatsink
        return h.y0, h.y1, h.z0, h.z1

    @property
    def left_extent(self) -> float:
        """Leftmost X of the stock head (CR-Touch). Anything further left costs X travel."""
        return min(b.x0 for b in self.boxes().values())

    def boxes(self) -> dict[str, Box]:
        return {f.name: getattr(self, f.name) for f in fields(self) if isinstance(getattr(self, f.name), Box)}

    def holes(self) -> tuple[Hole, ...]:
        return self.gearbox_screws + self.heatsink_screws

    def screw(self, name: str) -> Screw:
        return next(s for s in self.right_screws if s.name == name)


#: Params field -> labels of the STEP components whose joint bounding box it describes
STEP_COMPONENTS: dict[str, tuple[str, ...]] = {
    "heatsink": ("Extruder_throat_heatsink",),
    "motor": ("Nema_17_42-26_extruder",),
    "heater_sleeve": ("Extruder_heat_block_sleeve",),
    "nozzle": ("Nozzle",),
    "probe": ("Creality_Z_probe",),
    "stock_part_fan": ("CHA4024BM-10B",),
    "stock_part_duct": ("40mm_Fan_nozzle",),
}
#: STEP components removed when both stock fans are replaced
STOCK_FAN_PARTS = ("30mm_fan_ASM", "CHA4024BM-10B", "40mm_Fan_nozzle", "Part_cooling_fan_shroud")


# -------------------------------------------------------------------------- geometry
def bodies(p: Params | None = None) -> dict[str, Part]:
    """Simplified envelope of every component, printer frame."""
    p = p or Params()
    out = {name: b.solid() for name, b in p.boxes().items()}
    out["stock_part_fan"] = p.stock_part_fan.solid()
    for h in p.holes():
        for name in ("heatsink", "gearbox"):
            out[name] = out[name] - h.solid()
    return out


@lru_cache(maxsize=1)
def _step_parts(path: Path, tip: tuple[float, float, float], rx: float, rz: float):
    from build123d import import_step

    frame = Rot(0, 0, rz) * Rot(rx, 0, 0) * Pos(-tip[0], -tip[1], -tip[2])
    asm = import_step(path)
    return {c.label.removesuffix("_001"): frame * Compound(c.solids()) for c in asm.children}


def step_parts(p: Params | None = None) -> dict[str, Compound] | None:
    """The STEP assembly's components in the printer frame, or None if the file is absent."""
    p = p or Params()
    if not STEP_PATH.exists():
        return None
    return _step_parts(STEP_PATH, p.step_nozzle_tip, p.step_rot_x, p.step_rot_z)


@lru_cache(maxsize=1)
def _step_meshes(path: Path, tip, rx, rz):
    from tools.mesh import to_trimesh

    parts = _step_parts(path, tip, rx, rz)
    return {k: to_trimesh(v, tolerance=0.05, angular_tolerance=0.2) for k, v in parts.items()}


def surface_x(points, p: Params | None = None, skip: tuple[str, ...] = ("30mm_fan_ASM",)):
    """For each (Y, Z): X where a ray from +X first meets the STEP head (-99 = no hit).

    Plain numpy (no spatial index): fine for a few hundred points."""
    import numpy as np

    p = p or Params()
    if not STEP_PATH.exists():
        return None
    g = np.asarray(points, float)
    out = np.full(len(g), -99.0)
    for name, m in _step_meshes(STEP_PATH, p.step_nozzle_tip, p.step_rot_x, p.step_rot_z).items():
        if name in skip:
            continue
        tri = m.triangles
        for k in range(0, len(tri), 4000):
            t = tri[k:k + 4000]
            a, v0, v1 = t[:, 0, 1:], t[:, 1, 1:] - t[:, 0, 1:], t[:, 2, 1:] - t[:, 0, 1:]
            den = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]
            ok = np.abs(den) > 1e-12
            t, a, v0, v1, den = t[ok], a[ok], v0[ok], v1[ok], den[ok]
            w = g[:, None, :] - a[None]
            u = (w[..., 0] * v1[None, :, 1] - w[..., 1] * v1[None, :, 0]) / den
            v = (v0[None, :, 0] * w[..., 1] - v0[None, :, 1] * w[..., 0]) / den
            hit = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
            x = t[None, :, 0, 0] + u * (t[None, :, 1, 0] - t[None, :, 0, 0]) + v * (t[None, :, 2, 0] - t[None, :, 0, 0])
            out = np.maximum(out, np.where(hit, x, -99.0).max(axis=1))
    return out


def build(p: Params | None = None) -> dict[str, Part]:
    return {}  # reference only, nothing is printed


def assembly(p: Params | None = None) -> dict[str, Part]:
    return {f"ref_{k}": v for k, v in bodies(p).items()}
