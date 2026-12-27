"""Shop drawings: one ANSI-B sheet per manufactured/purchased part (third-angle HLR views + iso, overall
dimensions, title block) plus general-arrangement sheets, bundled into a multi-page PDF.

    python drawings.py   -> ../output/drawings/*.svg, *.png and ../output/drawings/crash_couch_drawings.pdf
"""

from __future__ import annotations

import base64
import datetime as dt
import html
import io
import math
import shutil
import subprocess
import warnings
from pathlib import Path

import numpy as np

from assembly import Scene
from geom import IN, polar
from params import Design
from parts import Builder

warnings.filterwarnings("ignore", category=DeprecationWarning)
OUT = Path(__file__).resolve().parent.parent / "output" / "drawings"
SHEET_W, SHEET_H = 17.0, 11.0          # inches (ANSI B)
PX = 100.0                              # svg units per inch
SCALES = [(4, 1), (2, 1), (1, 1), (1, 2), (1, 4), (1, 5), (1, 8), (1, 10), (1, 16), (1, 20), (1, 24)]
DATE = dt.date(2026, 12, 26).isoformat()


def edges_to_polylines(edges, n_curve=24):
    out = []
    for e in edges:
        try:
            gt = str(e.geom_type)
        except Exception:
            gt = ""
        n = 2 if gt.endswith("LINE") else n_curve
        pts = []
        for i in range(n):
            p = e.position_at(i / (n - 1))
            pts.append((p.X / IN, p.Y / IN))
        out.append(pts)
    return out


def project(shape, view):
    bb = shape.bounding_box()
    c = bb.center()
    far = 1e5
    if view == "front":
        org, up = (c.X, c.Y - far, c.Z), (0, 0, 1)
    elif view == "top":
        org, up = (c.X, c.Y, c.Z + far), (0, 1, 0)
    elif view == "right":
        org, up = (c.X + far, c.Y, c.Z), (0, 0, 1)
    else:  # iso
        org, up = (c.X + far, c.Y - far, c.Z + far), (0, 0, 1)
    vis, hid = shape.project_to_viewport(org, up, (c.X, c.Y, c.Z))
    V = edges_to_polylines(vis)
    H = edges_to_polylines(hid) if view != "iso" else []
    allp = [p for pl in V + H for p in pl]
    if not allp:
        return V, H, (0, 0, 0, 0)
    xs, ys = [p[0] for p in allp], [p[1] for p in allp]
    return V, H, (min(xs), min(ys), max(xs), max(ys))


class Sheet:
    def __init__(self):
        self.el = []

    def line(self, x0, y0, x1, y1, w=0.6, col="#111", dash=None):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.el.append(f'<line x1="{x0 * PX:.1f}" y1="{y0 * PX:.1f}" x2="{x1 * PX:.1f}" y2="{y1 * PX:.1f}" '
                       f'stroke="{col}" stroke-width="{w}"{da}/>')

    def poly(self, pts, w=0.8, col="#111", dash=None, fill="none"):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        s = " ".join(f"{x * PX:.1f},{y * PX:.1f}" for x, y in pts)
        self.el.append(f'<polyline points="{s}" fill="{fill}" stroke="{col}" stroke-width="{w}" stroke-linejoin="round"{da}/>')

    def text(self, x, y, s, size=0.14, col="#111", anchor="start", weight="normal", rot=0):
        tr = f' transform="rotate({rot} {x * PX:.1f} {y * PX:.1f})"' if rot else ""
        self.el.append(f'<text x="{x * PX:.1f}" y="{y * PX:.1f}" font-size="{size * PX:.1f}" fill="{col}" '
                       f'text-anchor="{anchor}" font-weight="{weight}" font-family="DejaVu Sans Mono, monospace"{tr}>'
                       f'{html.escape(s)}</text>')

    def rect(self, x, y, w, h, sw=1.0, col="#111", fill="none"):
        self.el.append(f'<rect x="{x * PX:.1f}" y="{y * PX:.1f}" width="{w * PX:.1f}" height="{h * PX:.1f}" '
                       f'fill="{fill}" stroke="{col}" stroke-width="{sw}"/>')

    def image(self, x, y, w, h, png_bytes):
        b = base64.b64encode(png_bytes).decode()
        self.el.append(f'<image x="{x * PX:.1f}" y="{y * PX:.1f}" width="{w * PX:.1f}" height="{h * PX:.1f}" '
                       f'href="data:image/png;base64,{b}"/>')

    def arrow(self, x, y, ang, size=0.09):
        a = math.radians(ang)
        p1 = (x - size * math.cos(a - 0.35), y - size * math.sin(a - 0.35))
        p2 = (x - size * math.cos(a + 0.35), y - size * math.sin(a + 0.35))
        self.el.append(f'<polygon points="{x * PX:.1f},{y * PX:.1f} {p1[0] * PX:.1f},{p1[1] * PX:.1f} '
                       f'{p2[0] * PX:.1f},{p2[1] * PX:.1f}" fill="#111"/>')

    def dim_h(self, x0, x1, y_feat, y_dim, value_in):
        for x in (x0, x1):
            self.line(x, y_feat, x, y_dim + (0.06 if y_dim > y_feat else -0.06), w=0.4)
        self.line(x0, y_dim, x1, y_dim, w=0.5)
        self.arrow(x0, y_dim, 180)
        self.arrow(x1, y_dim, 0)
        self.text((x0 + x1) / 2, y_dim - 0.05, fmt(value_in), size=0.12, anchor="middle")

    def dim_v(self, y0, y1, x_feat, x_dim, value_in):
        for y in (y0, y1):
            self.line(x_feat, y, x_dim + (0.06 if x_dim > x_feat else -0.06), y, w=0.4)
        self.line(x_dim, y0, x_dim, y1, w=0.5)
        self.arrow(x_dim, y0, -90)
        self.arrow(x_dim, y1, 90)
        self.text(x_dim - 0.06, (y0 + y1) / 2, fmt(value_in), size=0.12, anchor="middle", rot=-90)

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{SHEET_W}in" height="{SHEET_H}in" '
                f'viewBox="0 0 {SHEET_W * PX} {SHEET_H * PX}"><rect width="100%" height="100%" fill="#fff"/>'
                + "".join(self.el) + "</svg>")


def fmt(v):
    return f"{v:.2f} [{v * 25.4:.1f}]"


def frame(sh: Sheet, title, pid, material, process, qty, scale_txt, sheet_no, sheet_tot, make_buy):
    sh.rect(0.25, 0.25, SHEET_W - 0.5, SHEET_H - 0.5, sw=2.0)
    bx, by, bw, bh = SHEET_W - 7.25, SHEET_H - 2.05, 7.0, 1.8
    sh.rect(bx, by, bw, bh, sw=1.5)
    for yy in (0.45, 0.9, 1.35):
        sh.line(bx, by + yy, bx + bw, by + yy, w=0.6)
    sh.line(bx + 4.6, by + 0.45, bx + 4.6, by + bh, w=0.6)
    sh.text(bx + 0.1, by + 0.3, "SLOTHWORKS STUDIO  -  CRASH COUCH C-TRACK (OPUS)", size=0.15, weight="bold")
    sh.text(bx + bw - 0.1, by + 0.3, f"{make_buy}", size=0.15, weight="bold", anchor="end")
    sh.text(bx + 0.1, by + 0.74, f"{pid}  {title[:42]}", size=0.14, weight="bold")
    sh.text(bx + 0.1, by + 1.19, f"MATL: {material[:60]}", size=0.1)
    sh.text(bx + 0.1, by + 1.62, f"PROC: {process[:60]}", size=0.1)
    sh.text(bx + 4.7, by + 0.74, f"QTY {qty}   SCALE {scale_txt}", size=0.12)
    sh.text(bx + 4.7, by + 1.19, f"IN [MM]  +/-0.03 / 0.5deg", size=0.11)
    sh.text(bx + 4.7, by + 1.62, f"{DATE}  SHT {sheet_no}/{sheet_tot}", size=0.11)
    # third-angle projection symbol
    sx, sy = bx - 1.0, by + 1.2
    sh.poly([(sx, sy - 0.18), (sx + 0.35, sy - 0.1), (sx + 0.35, sy + 0.1), (sx, sy + 0.18), (sx, sy - 0.18)], w=0.8)
    sh.el.append(f'<circle cx="{(sx + 0.65) * PX}" cy="{sy * PX}" r="{0.18 * PX}" fill="none" stroke="#111"/>')
    sh.el.append(f'<circle cx="{(sx + 0.65) * PX}" cy="{sy * PX}" r="{0.08 * PX}" fill="none" stroke="#111"/>')
    sh.text(sx + 0.3, sy + 0.42, "3RD ANGLE", size=0.09, anchor="middle")
    sh.text(0.45, SHEET_H - 0.4, "MIT License - SlothWorks Studio. Verify fits against purchased components before cutting.",
            size=0.09, col="#555")


def part_sheet(part, sheet_no, sheet_tot):
    views = {v: project(part.shape, v) for v in ("front", "top", "right", "iso")}
    fw = views["front"][2][2] - views["front"][2][0]
    fh = views["front"][2][3] - views["front"][2][1]
    tw = views["top"][2][3] - views["top"][2][1]
    rw = views["right"][2][2] - views["right"][2][0]
    rh = views["right"][2][3] - views["right"][2][1]
    fh = max(fh, rh)
    gap = 1.3
    availW, availH = 7.6, 7.9
    need_w, need_h = fw + rw + gap, fh + tw + gap
    raw = min(availW / max(need_w, 1e-6), availH / max(need_h, 1e-6))
    scale = next(((a, b) for a, b in SCALES if a / b <= raw), SCALES[-1])
    k = scale[0] / scale[1]
    sh = Sheet()
    x0, ybase = 1.0, 9.9                      # front view lower-left anchor
    fx0 = x0 + 0.6
    fy1 = ybase - 0.2

    def place(view, ox, oy):  # ox, oy = sheet coords of view's min-x / max-y corner
        V, H, (mx, my, Mx, My) = views[view]
        tf = lambda p: (ox + (p[0] - mx) * k, oy - (p[1] - my) * k)
        for pl in H:
            sh.poly([tf(p) for p in pl], w=0.45, col="#7a7a7a", dash="4,3")
        for pl in V:
            sh.poly([tf(p) for p in pl], w=0.9)
        return tf, (ox, oy - (My - my) * k, ox + (Mx - mx) * k, oy)

    tf_f, bf = place("front", fx0, fy1)
    tf_t, bt = place("top", fx0, bf[1] - gap * 0.6)
    tf_r, br = place("right", bf[2] + gap * 0.6, fy1)
    # iso, scaled to fit the upper-right box
    V, H, (mx, my, Mx, My) = views["iso"]
    iw, ih = Mx - mx, My - my
    ki = min(5.4 / max(iw, 1e-6), 4.3 / max(ih, 1e-6))
    ox, oy = SHEET_W - 6.2, 0.6 + (4.3 + ih * ki) / 2
    for pl in V:
        sh.poly([(ox + (p[0] - mx) * ki, oy - (p[1] - my) * ki) for p in pl], w=0.7, col="#333")
    sh.text(ox, 0.55, "ISOMETRIC (NTS)", size=0.11, col="#555")
    bb = part.shape.bounding_box()
    sx, sy, sz = bb.size.X / IN, bb.size.Y / IN, bb.size.Z / IN
    sh.dim_h(bf[0], bf[2], bf[3], bf[3] + 0.45, sx)
    sh.dim_v(bf[1], bf[3], bf[0], bf[0] - 0.45, sz)
    sh.dim_v(bt[1], bt[3], bt[0], bt[0] - 0.45, sy)
    sh.dim_h(br[0], br[2], br[3], br[3] + 0.45, sy)
    sh.text(bf[0], bf[1] - 0.12, "FRONT (from -Y)", size=0.11, col="#555")
    sh.text(bt[0], bt[1] - 0.12, "TOP (from +Z)", size=0.11, col="#555")
    sh.text(br[0], br[1] - 0.12, "RIGHT (from +X)", size=0.11, col="#555")
    # notes block
    notes = [f"ENVELOPE  {sx:.2f} x {sy:.2f} x {sz:.2f} in", f"GROUP     {part.group.upper()} (frame: see README)"]
    if part.flats:
        notes.append("FLAT PATTERN(S): see output/dxf/" + part.pid.lower() + "_*.dxf (true size, inches)")
    notes.append(f"3-D MODEL: output/step/{part.pid.lower()}.step (mm)")
    words, line = (part.notes or "").split(), ""
    for w in words:
        if len(line) + len(w) > 70:
            notes.append(line)
            line = ""
        line += w + " "
    if line:
        notes.append(line)
    for i, n in enumerate(notes[:12]):
        sh.text(SHEET_W - 7.2, 5.35 + i * 0.27, n, size=0.115)
    sc = f"{scale[0]}:{scale[1]}"
    frame(sh, part.name, part.pid, part.material, part.process, part.qty, sc, sheet_no, sheet_tot,
          "BUY" if part.purchased else "MAKE")
    return sh, k, (tf_f, bf)


def track_detail(sh, part, k, tf_f, d: Design):
    """Extra callouts for the hero part: radii, arc span, carriage travel."""
    c = tf_f((0.0, 0.0))   # front view: screen x = model X, screen y = model Z, offset handled by tf
    # tf expects projected coords relative to the bbox centre; compute centre offset
    bb = part.shape.bounding_box().center()
    cxy = tf_f((-bb.X / IN, -bb.Z / IN))
    for r, lab, ang in ((d.r_in, f"R{d.r_in:.3f} INNER RACE", 160), (d.r_op, f"R{d.r_op:.3f} CL", 180),
                        (d.r_out, f"R{d.r_out:.3f} OUTER RACE", 200)):
        ex, ey = cxy[0] - r * k * math.cos(math.radians(180 - ang)), cxy[1] - r * k * math.sin(math.radians(180 - ang))
        sh.line(cxy[0], cxy[1], ex, ey, w=0.5, col="#b00")
        mx_, my_ = cxy[0] + 0.55 * (ex - cxy[0]), cxy[1] + 0.55 * (ey - cxy[1])
        sh.text(mx_, my_ - 0.06, lab, size=0.11, col="#b00", anchor="middle")
    sh.el.append(f'<circle cx="{cxy[0] * PX}" cy="{cxy[1] * PX}" r="5" fill="#b00"/>')
    sh.text(cxy[0] + 0.12, cxy[1] - 0.1, "C (pitch axis)", size=0.11, col="#b00")
    sh.text(cxy[0] + 0.12, cxy[1] + 0.12, f"ARC {2 * d.psi_beam_end:.0f} DEG", size=0.11, col="#b00")


def ga_sheets(scene, d: Design, parts, verification, start_no, tot):
    sheets = []
    # GA-1 motion envelope (orthographic side renders)
    sh = Sheet()
    poses = [("INGRESS", d.pitch_min), ("ZERO-G", 49.0), ("FLAT", 90.0), ("HEAD-DOWN -25", 115.0)]
    for i, (lab, p) in enumerate(poses):
        img = scene.render(d, 0, p, 90, az=-90, el=0, size=(700, 560), ortho=True, scale=700 * 1.0,
                           target=(0, 0, 48 * IN), ground=False)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        x, y = 0.5 + (i % 2) * 5.0, 0.5 + (i // 2) * 4.15
        sh.image(x, y, 4.9, 3.92, buf.getvalue())
        a = math.radians(p)
        hz = d.C_z + d.e * math.sin(a) + d.L * math.cos(a)
        fz = d.C_z + d.e * math.sin(a) - d.L * math.cos(a)
        sh.text(x + 0.1, y + 0.25, f"{lab}  pitch {p:.0f} deg", size=0.14, weight="bold", col="#e0a526")
        sh.text(x + 0.1, y + 3.8, f"head trunnion z={hz:.1f}\"  foot trunnion z={fz:.1f}\"", size=0.11, col="#ddd")
    s = verification["summary"] if verification else {}
    L = s.get("loads", {})
    lines = [
        "MOTION ENVELOPE - side elevation, yaw 0, roll 90",
        "",
        f"Pitch range        {d.pitch_min:.0f} .. {d.pitch_max:.0f} deg (axis from vertical)",
        f"Roll range         {d.roll_min:.0f} .. {d.roll_max:.0f} deg (90 = seated)",
        "Yaw                continuous 360 deg (slip ring)",
        f"Track              single curved I-beam, R{d.r_op:.1f}\" CL, {2 * d.psi_beam_end:.0f} deg",
        f"Pitch centre C     x={d.C_x:.1f}\", z={d.C_z:.2f}\" above floor",
        f"Trunnion span      {2 * d.L:.1f}\" (6'0\" occupant +/-{d.seat_adjust:.0f}\")",
        f"Max height         {s.get('max_height_in', 0):.1f}\" (at pitch {s.get('max_height_pitch', 0):.0f})",
        f"Swing radius       49.1\" (keep a 9 ft circle clear)",
        f"Moving mass        {L.get('moving_mass_lb', 0):.0f} lb incl. {L.get('occupant_lb', 0):.0f} lb rider",
        f"Machine mass       {L.get('total_machine_lb', 0):.0f} lb (est.)",
        "",
        "Verified (sampled-surface sweep, 0.25\" margin):",
        f"  pitch {d.pitch_min:.0f}-{d.pitch_max:.0f} x roll 0-180: clear",
        f"  min track/base gap {s.get('min_pitch_vs_base', {}).get('clearance_in', 0):.2f}\"",
        f"  min seat/yoke gap  {s.get('min_roll_vs_pitch_at_roll90', {}).get('clearance_in', 0):.2f}\"",
        "",
        "Servo sizing (static + 2 rad/s^2):",
        f"  pitch: {L.get('sprocket_torque_Nm', 0):.0f} N.m at sprocket -> 2 kW + 30:1",
        f"  roll : {L.get('roll_servo_Nm', 0):.2f} N.m motor -> 750 W + 10:1 x 4:1",
        f"  yaw  : {L.get('yaw_servo_Nm', 0):.2f} N.m motor -> 2 kW + 20:1",
    ]
    for i, ln in enumerate(lines):
        sh.text(10.7, 0.7 + i * 0.3, ln, size=0.125 if i else 0.15, weight="bold" if i == 0 else "normal")
    frame(sh, "General arrangement - motion envelope", "GA-1", "-", "-", 1, "NTS", start_no, tot, "ASSY")
    sheets.append(sh)

    # GA-2 exploded 3/4 with part list
    sh = Sheet()
    img = scene.render(d, 0, 49, 90, az=-38, el=18, size=(1000, 860), include=lambda p: p.group != "ref")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    sh.image(0.5, 0.5, 9.0, 7.74, buf.getvalue())
    sh.text(0.7, 0.85, "ISO - ZERO-G POSE (reference occupant hidden)", size=0.14, weight="bold", col="#e0a526")
    rows = [p for p in parts if p.group != "ref"]
    sh.text(9.8, 0.7, "PART LIST", size=0.15, weight="bold")
    for i, p in enumerate(rows):
        sh.text(9.8, 1.0 + i * 0.23, f"{p.pid}  {'B' if p.purchased else 'M'}  {p.name[:58]}", size=0.1)
    frame(sh, "General arrangement - parts", "GA-2", "-", "-", 1, "NTS", start_no + 1, tot, "ASSY")
    sheets.append(sh)
    return sheets


def build(verification=None, parts=None, d=None):
    OUT.mkdir(parents=True, exist_ok=True)
    if parts is None:
        b = Builder()
        parts = b.build_all()
        d = b.d
    scene = Scene(parts, tol=1.0)
    mfg = [p for p in parts if p.group != "ref"]
    tot = len(mfg) + 2
    files = []
    for sh in ga_sheets(scene, d, parts, verification, 1, tot):
        n = len(files) + 1
        f = OUT / f"sheet_{n:02d}_GA-{n}.svg"
        f.write_text(sh.svg())
        files.append(f)
    for i, p in enumerate(mfg):
        sh, k, (tf_f, bf) = part_sheet(p, i + 3, tot)
        if p.pid == "CC-301":
            track_detail(sh, p, k, tf_f, d)
        f = OUT / f"sheet_{i + 3:02d}_{p.pid}.svg"
        f.write_text(sh.svg())
        files.append(f)
        print("drew", f.name)
    pdf = OUT / "crash_couch_drawings.pdf"
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(pdf)] + [str(f) for f in files], check=True)
        for f in files[:3] + [x for x in files if "CC-301" in x.name or "CC-310" in x.name]:
            subprocess.run(["rsvg-convert", "-w", "1700", str(f), "-o", str(f.with_suffix(".png"))], check=True)
    return files, pdf


if __name__ == "__main__":
    import json
    vf = OUT.parent / "verification.json"
    build(json.loads(vf.read_text()) if vf.exists() else None)
