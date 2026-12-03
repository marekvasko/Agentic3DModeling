"""Assembly illustrations for hand_capture_cam -> ``docs/inserts.png``, ``docs/assembly.png``.

    uv run python -m models.hand_capture_cam.drawings

``inserts.png``   where every heat-set insert goes (seen from the open back, and from
                  below), colour-coded by type, with hole / depth / screw per type.
``assembly.png``  the assembly in six exploded steps.

Not model code (it is not imported by ``model.py``), so it may use matplotlib / trimesh.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from build123d import Align, Cylinder, Plane, Pos, Rot
from matplotlib.patches import Circle, PathPatch
from matplotlib.path import Path as MplPath
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from tools.mesh import to_trimesh
from tools.registry import load_model
from tools.sketch import section_2d

M = load_model("hand_capture_cam")
DOCS = Path(__file__).parent / "docs"
CASE = "#b9c0cc"
INS = {"m25": "#e07b00", "m2": "#1f77b4", "tripod": "#c0392b"}
NEW = "#e9a23b"
DONE = "#8fae8f"
UP = (Align.CENTER, Align.CENTER, Align.MIN)


# ------------------------------------------------------------------ 2D section helpers
def _wire_pts(w) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for e in w.order_edges():
        n = 2 if e.geom_type.name == "LINE" else 16
        seg = [(v.X, v.Y) for v in (e.position_at(i / (n - 1)) for i in range(n))]
        if pts and (seg[-1][0] - pts[-1][0]) ** 2 + (seg[-1][1] - pts[-1][1]) ** 2 < \
                (seg[0][0] - pts[-1][0]) ** 2 + (seg[0][1] - pts[-1][1]) ** 2:
            seg.reverse()
        pts.extend(seg)
    return pts


def _draw_section(ax, part, plane, fc=CASE):
    for f in section_2d(part, plane).faces():
        verts, codes = [], []
        for w in [f.outer_wire(), *f.inner_wires()]:
            xy = _wire_pts(w)
            verts += [*xy, xy[0]]
            codes += [MplPath.MOVETO] + [MplPath.LINETO] * (len(xy) - 1) + [MplPath.CLOSEPOLY]
        ax.add_patch(PathPatch(MplPath(verts, codes), fc=fc, ec="black", lw=0.4))


# ----------------------------------------------------------------------- inserts.png
def insert_table(p) -> list[dict]:
    """Every insert: type, where (X, Z or X, Y), what screws into it."""
    L = M.layout(p)
    rows = [
        {"key": "m25", "name": "M2.5 x 4", "where": "dart mount standoffs",
             "pts": [(x, z) for x, z in M.mount_screws(p, L)],
             "hole": f"{p.mount_insert_d} x {p.mount_insert_l + p.insert_extra:.0f} deep",
             "screw": f"M2.5 x {p.mount_screw_len:.0f} (dart mount)"},
        {"key": "m25", "name": "M2.5 x 4", "where": "Pi standoffs (tall)",
             "pts": [(x, z) for x, _, z in M.pi_holes(p, L)],
             "hole": f"{p.pi_insert_d} x {p.pi_insert_depth:.0f} deep",
             "screw": f"M2.5 x {p.screw_len:.0f} (lid + Pi)"},
        {"key": "m2", "name": "M2 x 3", "where": "AI Camera standoffs (short)",
             "pts": [(x, z) for x, _, z in M.ai_holes(p, L)],
             "hole": f"{p.ai_insert_d} x {p.ai_insert_depth} deep",
             "screw": f"M2 x {p.ai_screw_len:.0f} (AI Camera)"},
        {"key": "m2", "name": "M2 x 3", "where": "dart_mount, from its back (dashed)",
             "pts": list(M.dart_screws(p, L)),
             "hole": f"{p.dart_insert_d} x {p.dart_insert_l + p.insert_extra:.0f} deep",
             "screw": f"M2 x {p.dart_screw_len:.0f} (from the dart's front)"},
    ]
    return rows


def draw_inserts(p, out: Path) -> Path:
    L = M.layout(p)
    body = M.body(p)
    fig, (ax, axb) = plt.subplots(1, 2, figsize=(14, 6.4), dpi=150,
                                  gridspec_kw={"width_ratios": [1.45, 1]})
    # section across the case 6 mm behind the front face: cuts every standoff
    y_cut = p.front_t + 3.0
    _draw_section(ax, body, Plane.XZ.offset(-y_cut))
    ax.invert_xaxis()                     # seen from the open back (+Y), as you press them
    # the dart mount (its own inserts), dashed outline at its mid-plate
    mount = M.dart_mount(p)
    for f in section_2d(mount, Plane.XZ.offset(-(L.mount_y + p.mount_t / 2))).faces():
        xy = _wire_pts(f.outer_wire())
        ax.plot([q[0] for q in [*xy, xy[0]]], [q[1] for q in [*xy, xy[0]]], ls="--",
                color="#8a5a2b", lw=0.9, zorder=4)
    rows = insert_table(p)
    n = 0
    for r in rows:
        for x, z in r["pts"]:
            n += 1
            ax.add_patch(Circle((x, z), 2.6 if r["key"] == "m25" else 2.1, fc=INS[r["key"]],
                                ec="black", lw=0.6, zorder=5))
            ax.text(x, z, str(n), ha="center", va="center", fontsize=6.5, color="white",
                    weight="bold", zorder=6)
    ax.text(L.dart_x, L.lens_z, "dart_mount\n(behind the dart)", ha="center", va="center",
            fontsize=7, color="#8a5a2b")
    ax.text(L.ai_x, L.lens_z, "AI Camera\nwindow", ha="center", va="center", fontsize=7,
            color="#444")
    ax.set_aspect("equal")
    ax.set_xlim(L.W / 2 + 3, -L.W / 2 - 3)
    ax.set_ylim(-3, L.H + 8)
    ax.set_title(f"Inserts from the open back (section {y_cut:.0f} mm behind the front face; "
                 "left = case's right side)", fontsize=9)
    ax.set_xlabel("X (mm)", fontsize=7)
    ax.tick_params(labelsize=6)
    # bottom: the tripod insert
    _draw_section(axb, body, Plane.XY.offset(p.wall / 2))
    tx, ty = M.tripod_axis(p)
    axb.add_patch(Circle((tx, ty), p.insert_d / 2 + 0.8, fc=INS["tripod"], ec="black", lw=0.6,
                         zorder=5))
    axb.text(tx, ty, "1/4\"", ha="center", va="center", fontsize=6, color="white",
             weight="bold", zorder=6)
    axb.annotate("front face", (0, 0), (0, -6), ha="center", fontsize=7,
                 arrowprops={"arrowstyle": "->", "lw": 0.6})
    axb.set_aspect("equal")
    axb.set_xlim(-L.W / 2 - 3, L.W / 2 + 3)
    axb.set_ylim(L.D + 3, -10)            # front face down the page, seen from below
    axb.set_title("Tripod insert from the bottom face (seen from below)", fontsize=9)
    axb.tick_params(labelsize=6)
    # legend table
    lines = []
    k = 0
    for r in rows:
        ids = f"{k + 1}-{k + len(r['pts'])}"
        k += len(r["pts"])
        lines.append([r["name"], ids, r["where"], r["hole"], r["screw"]])
    lines.append(["1/4\"-20 x 12.7", "1/4\"", "bottom face (tripod)",
                  f"{p.insert_hole_d} x {p.insert_len + p.insert_extra:.1f} deep",
                  "tripod screw"])
    tab = fig.add_axes([0.08, -0.2, 0.84, 0.16])
    tab.axis("off")
    t = tab.table(cellText=lines, colLabels=["insert (CNC Kitchen)", "nos.", "where",
                                             "hole (mm)", "screw into it"],
                  loc="center", cellLoc="left")
    t.auto_set_font_size(False)
    t.set_fontsize(8)
    t.scale(1, 1.4)
    colours = [INS[r["key"]] for r in rows] + [INS["tripod"]]
    for i, c in enumerate(colours, start=1):
        t[(i, 0)].set_facecolor(c)
        t[(i, 0)].get_text().set_color("white")
    fig.suptitle("hand_capture_cam - heat-set inserts (press them in before anything else)",
                 fontsize=11)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


# ---------------------------------------------------------------------- assembly.png
def _shade(m, base, alpha):
    light = np.array([0.3, 0.8, 0.6])
    light /= np.linalg.norm(light)
    inten = 0.35 + 0.65 * np.clip(np.abs(m.face_normals @ light), 0, 1)
    rgb = np.array(matplotlib.colors.to_rgb(base))[None, :] * inten[:, None]
    return np.hstack([np.clip(rgb, 0, 1), np.full((len(rgb), 1), alpha)])


def _render(ax, items, view=(22, 125), lim=None):
    """items: [(shape, colour, alpha)], one depth-sorted collection."""
    meshes = [(to_trimesh(s, 0.15, 0.4), c, a) for s, c, a in items]
    tris = np.vstack([m.vertices[m.faces] for m, _, _ in meshes])
    pc = Poly3DCollection(tris, linewidths=0)
    pc.set_facecolor(np.vstack([_shade(m, c, a) for m, c, a in meshes]))
    ax.add_collection3d(pc)
    lo, hi = lim
    ctr, span = (lo + hi) / 2, (hi - lo).max() / 2
    for k, f in enumerate((ax.set_xlim, ax.set_ylim, ax.set_zlim)):
        f(ctr[k] - span, ctr[k] + span)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(*view)
    ax.set_proj_type("ortho")
    ax.set_axis_off()


def _inserts(p, L):
    """Insert bodies (for the illustration), sitting in their holes."""
    along_y = Rot(-90, 0, 0)
    m25 = along_y * Cylinder(4.6 / 2, p.mount_insert_l, align=UP)
    m2 = along_y * Cylinder(3.6 / 2, p.ai_insert_l, align=UP)
    out = [(Pos(x, L.mount_y - p.mount_insert_l, z) * m25, INS["m25"])
           for x, z in M.mount_screws(p, L)]
    out += [(Pos(x, y - p.pi_insert_l, z) * m25, INS["m25"]) for x, y, z in M.pi_holes(p, L)]
    top = L.ai_back_y - p.parts.ai_camera.t
    out += [(Pos(x, top - p.ai_insert_l, z) * m2, INS["m2"]) for x, _, z in M.ai_holes(p, L)]
    tx, ty = M.tripod_axis(p)
    out.append((Pos(tx, ty, 0) * Cylinder(p.insert_d / 2, p.insert_len, align=UP),
                INS["tripod"]))
    return out


def draw_assembly(p, out: Path) -> Path:
    L = M.layout(p)
    c = M.components(p, plug=False)
    body, lid, mount = M.body(p), M.lid(p), M.dart_mount(p)
    ins = _inserts(p, L)
    pi = [c["pi5"], c["cooler"]]
    up = 26.0                                     # explode distance, out of the open back
    lim = (np.array([-48.0, -2.0, -16.0]), np.array([48.0, 68.0, 74.0]))
    lim6 = (np.array([-48.0, -58.0, -4.0]), np.array([48.0, 42.0, 74.0]))
    steps = [
        ("1  Heat-set inserts (see inserts.png)",
         [(body, CASE, 1.0)] + [(Pos(0, up / 2, 0) * s, col, 1.0) for s, col in ins[:-1]]
         + [(Pos(0, 0, -14) * ins[-1][0], ins[-1][1], 1.0)]),
        ("2  AI Camera: 4 x M2 x 5",
         [(body, CASE, 1.0), (Pos(0, up, 0) * c["ai_camera"], NEW, 1.0)]),
        ("3  dart on its mount (4 x M2 x 16), slid in: 4 x M2.5 x 8",
         [(body, CASE, 1.0), (c["ai_camera"], DONE, 1.0),
          (Pos(0, up, 0) * c["dart"], NEW, 1.0), (Pos(0, up, 0) * mount, "#c96f2d", 1.0)]),
        ("4  Pi (ribbon first, see ribbon.png)",
         [(body, CASE, 1.0), (c["ai_camera"], DONE, 1.0), (c["dart"], DONE, 1.0),
          (mount, DONE, 1.0)] + [(Pos(0, up, 0) * s, NEW, 1.0) for s in pi]),
        ("5  Lid: click on, 4 x M2.5 x 25",
         [(body, CASE, 1.0), (c["dart"], DONE, 1.0), (mount, DONE, 1.0)]
         + [(s, DONE, 1.0) for s in pi] + [(Pos(0, up, 0) * lid, NEW, 1.0)]),
        ("6  Lens, cables, microSD, tripod",
         [(body, CASE, 1.0), (lid, CASE, 1.0), (c["dart"], DONE, 1.0),
          (Pos(0, -12, 0) * c["lens"], NEW, 1.0)]),
    ]
    fig = plt.figure(figsize=(15, 10), dpi=140)
    for i, (title, items) in enumerate(steps):
        ax = fig.add_subplot(2, 3, i + 1, projection="3d")
        last = i == len(steps) - 1
        _render(ax, items, (18, -55) if last else (22, 125), lim6 if last else lim)
        ax.set_title(title, fontsize=11, y=0.95)
    fig.suptitle("hand_capture_cam - assembly (the case's open back faces you in steps 1-5)",
                 fontsize=12)
    fig.subplots_adjust(wspace=0.0, hspace=0.05, left=0, right=1, top=0.93, bottom=0)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


# ------------------------------------------------------------------------ ribbon.png
def draw_ribbon(p, out: Path) -> Path:
    """Side section (YZ) with the AI Camera ribbon's route drawn in."""
    L = M.layout(p)
    c = M.components(p, plug=False)
    ai, pi = p.parts.ai_camera, p.parts.pi5
    cam_x = M.pi_pt(L, pi.block("cam0").cx, 0)[0]
    fig, ax = plt.subplots(figsize=(8, 7), dpi=150)
    # Plane.YZ: local x = case Y, local y = case Z
    _draw_section(ax, M.body(p), Plane.YZ.offset(L.ai_x))
    _draw_section(ax, M.lid(p), Plane.YZ.offset(L.ai_x), fc="#d0d6de")
    _draw_section(ax, c["ai_camera"], Plane.YZ.offset(L.ai_x), fc="#7fa77f")
    for k in ("pi5", "cooler"):
        _draw_section(ax, c[k], Plane.YZ.offset(cam_x), fc="#e9c46a" if k == "pi5" else "#c9c9c9")
    y_conn = L.ai_back_y + ai.back_h / 2
    cam_bot = L.lens_z - ai.lens_xy()[1] - ai.l / 2
    floor = L.z0 + 0.6
    cam = pi.block("cam0")
    sock_top = L.pi_y + cam.z1                      # the socket's mouth (faces the lid)
    y_up = sock_top + 3.0                           # ribbon rises behind it ...
    z_conn = L.pi_z + cam.cy                        # ... and turns into the mouth
    ys = [y_conn, y_conn, y_up, y_up, sock_top]
    zs = [cam_bot, floor, floor, z_conn, z_conn]
    ax.plot(ys, zs, color="#d62728", lw=2.2, solid_capstyle="round")
    ax.annotate("AI Camera ribbon\n(15-pin end at the camera)", (y_conn, cam_bot - 4),
                (4.0, L.lens_z + 22), fontsize=7, color="#d62728",
                arrowprops={"arrowstyle": "->", "color": "#d62728", "lw": 0.8})
    ax.annotate("under the Pi's lower edge", ((y_conn + y_up) / 2, floor), (6, floor + 8),
                fontsize=7, color="#d62728",
                arrowprops={"arrowstyle": "->", "color": "#d62728", "lw": 0.8})
    ax.annotate("22-pin end into CAM/DISP\n(the one nearer micro-HDMI),\ncontacts to the board",
                (sock_top, z_conn), (L.pi_y + 2, z_conn + 22), fontsize=7,
                color="#d62728", arrowprops={"arrowstyle": "->", "color": "#d62728", "lw": 0.8})
    ax.text(L.pi_y + pi.t / 2, L.pi_z + 18, "Pi 5", rotation=90, fontsize=8, ha="center")
    ax.text(L.D - 2, L.pi_z, "lid", rotation=90, fontsize=8, ha="center")
    ax.set_aspect("equal")
    ax.set_xlim(-4, L.D + p.lid_t + 4)
    ax.set_ylim(-3, L.H + 6)
    ax.set_xlabel("depth Y (mm), front face at 0", fontsize=7)
    ax.set_ylabel("Z (mm)", fontsize=7)
    ax.tick_params(labelsize=6)
    ax.set_title("AI Camera ribbon route (side section; the ribbon also shifts sideways "
                 "under the Pi to the CAM/DISP socket)", fontsize=8)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> None:
    p = M.Params()
    DOCS.mkdir(exist_ok=True)
    print(draw_inserts(p, DOCS / "inserts.png"))
    print(draw_assembly(p, DOCS / "assembly.png"))
    print(draw_ribbon(p, DOCS / "ribbon.png"))


if __name__ == "__main__":
    main()
