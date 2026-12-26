#!/usr/bin/env python3
"""Generate Machine-Shop Dimensioned Blueprints (SVG + PNG) for the 3-DOF Curved C-Track Crash Couch.

Produces 3 crisp engineering sheets in crash-couch/output/blueprints/:
  1. sheet_01_motion_envelope.png   — 4-Pose Kinematics Sheet (12 deg Ingress, 50 deg Zero-G, 90 deg Horizontal, 115 deg Negative)
  2. sheet_02_ctrack_machining.png  — Single Curved C-Track I-Beam & Roller Cradle Machine-Shop Drawing (inch + mm)
  3. sheet_03_trunnion_ergonomics.png — Belt-Driven 180-deg Trunnion Roll, Quick-Swap Cradle, 6'0" Zero-G Bucket & UHK60/HOTAS/FFB Layout
"""

from __future__ import annotations

import html
import math
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kinematics import CouchKinematics, IN


def to_png(svg_path: Path) -> Path | None:
    if shutil.which("rsvg-convert"):
        png_path = svg_path.with_suffix(".png")
        subprocess.run(["rsvg-convert", "-w", "1800", str(svg_path), "-o", str(png_path)], check=True)
        return png_path
    return None


def arc_svg_path(cx: float, cy: float, r: float, a0_deg: float, a1_deg: float, scale: float, flip_y: bool = True) -> str:
    pts = []
    steps = 48
    for i in range(steps + 1):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * (i / steps))
        x = cx + r * math.cos(a) * scale
        y = cy + (-r * math.sin(a) if flip_y else r * math.sin(a)) * scale
        pts.append(f"{'M' if i == 0 else 'L'} {x:.1f} {y:.1f}")
    return " ".join(pts)


def build_sheet_01_motion_envelope(k: CouchKinematics, out_dir: Path) -> Path:
    """4-panel side-elevation kinematics sheet showing fluid curved-track motion from Vertical -> Negative!"""
    W, H = 1400, 920
    poses = [
        ("POSE 1: WALK-IN INGRESS (Pitch = 12 deg)", 12.0, "Nearly vertical walk-in right off twin steps · Head Z=79.6\" (< 8ft ceiling)"),
        ("POSE 2: ZERO-G FLIGHT / SIM (Pitch = 50 deg)", 50.0, "Balanced CG near Virtual Pitch Center · Full 0-180 deg Trunnion Roll"),
        ("POSE 3: FLAT HORIZONTAL (Pitch = 90 deg)", 90.0, "Trunnion axis dead level at Z=40.8\" · Roller cradle dead center on C-track"),
        ("POSE 4: NEGATIVE HEAD-DOWN (Pitch = 115 deg / -25 deg)", 115.0, "Inverted dive -25 deg below horizontal · Head Z=28.5\" clear of floor"),
    ]
    panels = [(35, 65, 650, 390), (715, 65, 650, 390), (35, 480, 650, 390), (715, 480, 650, 390)]

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        '<rect width="100%" height="100%" fill="#0b1120"/>',
        "<style>"
        "text { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; fill: #e2e8f0; }"
        ".hdr { font-size: 18px; font-weight: 700; fill: #38bdf8; }"
        ".sub { font-size: 12px; fill: #94a3b8; }"
        ".pttl { font-size: 13px; font-weight: 700; fill: #f8fafc; }"
        ".pnote { font-size: 10.5px; fill: #94a3b8; }"
        ".dim { font-size: 10px; fill: #facc15; }"
        "</style>",
        '<text x="35" y="30" class="hdr">SHEET 1 — 3-DOF CURVED C-TRACK KINEMATICS &amp; MOTION ENVELOPE (SIDE ELEVATION X-Z)</text>',
        f'<text x="35" y="49" class="sub">Single Circular-Arc I-Beam (R_in={k.r_inner_in}", R_out={k.r_outer_in}", 157 deg Arc) · Virtual Pitch Center (X={k.vc_x_in}", Z={k.vc_z_in}") · Trunnion Span={k.trunnion_span_in:.1f}" (6ft Fit)</text>',
    ]

    for (ptitle, pitch, pnote), (px, py, pw, ph) in zip(poses, panels):
        lines.append(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="6" fill="#1e293b" stroke="#334155"/>')
        lines.append(f'<text x="{px + 14}" y="{py + 22}" class="pttl">{html.escape(ptitle)}</text>')
        lines.append(f'<text x="{px + 14}" y="{py + 38}" class="pnote">{html.escape(pnote)}</text>')

        # Scale: X in [-50..+60] (110"), Z in [-5..+98] (103")
        scale = min((pw - 40) / 112.0, (ph - 62) / 104.0)
        ox = px + pw * 0.48
        oz = py + ph - 26.0  # Z = 0 floor line

        def mp(x_in: float, z_in: float) -> tuple[float, float]:
            return (ox + x_in * scale, oz - z_in * scale)

        # Floor line (Z=0) and 8ft ceiling reference line (Z=96")
        fx0, fy0 = mp(-50, 0)
        fx1, fy1 = mp(56, 0)
        lines.append(f'<line x1="{fx0:.1f}" y1="{fy0:.1f}" x2="{fx1:.1f}" y2="{fy1:.1f}" stroke="#64748b" stroke-width="1.5"/>')
        cx0, cy0 = mp(-50, 96)
        cx1, cy1 = mp(56, 96)
        lines.append(f'<line x1="{cx0:.1f}" y1="{cy0:.1f}" x2="{cx1:.1f}" y2="{cy1:.1f}" stroke="#334155" stroke-dasharray="6,4"/>')
        lines.append(f'<text x="{cx1 - 95:.1f}" y="{cy1 + 12:.1f}" class="pnote">8ft Ceiling (96")</text>')

        # Draw Stationary Base Ring + Slewing Bearing + Turntable Deck + Ingress Steps + Roller Cradle
        bx0, by0 = mp(-24, 1.25)
        bx1, by1 = mp(24, 0)
        lines.append(f'<rect x="{bx0:.1f}" y="{by0:.1f}" width="{bx1-bx0:.1f}" height="{by1-by0:.1f}" fill="#334155" stroke="#94a3b8"/>')
        sx0, sy0 = mp(-15, 3.75)
        sx1, sy1 = mp(15, 1.25)
        lines.append(f'<rect x="{sx0:.1f}" y="{sy0:.1f}" width="{sx1-sx0:.1f}" height="{sy1-sy0:.1f}" fill="#475569" stroke="#94a3b8"/>')
        dx0, dy0 = mp(-20, 4.75)
        dx1, dy1 = mp(21, 3.75)
        lines.append(f'<rect x="{dx0:.1f}" y="{dy0:.1f}" width="{dx1-dx0:.1f}" height="{dy1-dy0:.1f}" fill="#64748b" stroke="#cbd5e1"/>')
        # Ingress Step Ghost
        stx0, sty0 = mp(4.0, 10.25)
        stx1, sty1 = mp(18.5, 4.75)
        lines.append(f'<rect x="{stx0:.1f}" y="{sty0:.1f}" width="{stx1-stx0:.1f}" height="{sty1-sty0:.1f}" fill="#475569" fill-opacity="0.4" stroke="#94a3b8" stroke-dasharray="3,2"/>')

        # Virtual Pitch Center crosshair
        vcx_s, vcz_s = mp(k.vc_x_in, k.vc_z_in)
        lines.append(f'<circle cx="{vcx_s:.1f}" cy="{vcz_s:.1f}" r="4" fill="none" stroke="#facc15" stroke-width="1.2"/>')
        lines.append(f'<line x1="{vcx_s-9:.1f}" y1="{vcz_s:.1f}" x2="{vcx_s+9:.1f}" y2="{vcz_s:.1f}" stroke="#facc15" stroke-width="0.9"/>')
        lines.append(f'<line x1="{vcx_s:.1f}" y1="{vcz_s-9:.1f}" x2="{vcx_s:.1f}" y2="{vcz_s+9:.1f}" stroke="#facc15" stroke-width="0.9"/>')
        lines.append(f'<text x="{vcx_s+7:.1f}" y="{vcz_s-5:.1f}" class="dim">VC</text>')

        # Draw Curved C-Track I-Beam at current pitch angle!
        mid_a = 180.0 + pitch
        a_h = mid_a + k.beta_head_end_deg
        a_f = mid_a + k.beta_foot_end_deg
        p_out = arc_svg_path(vcx_s, vcz_s, k.r_outer_in, a_h, a_f, scale)
        p_in = arc_svg_path(vcx_s, vcz_s, k.r_inner_in, a_f, a_h, scale).replace("M", "L", 1)
        lines.append(f'<path d="{p_out} {p_in} Z" fill="#0ea5e9" fill-opacity="0.35" stroke="#38bdf8" stroke-width="2"/>')

        # Draw Base Roller Cradle rollers (stationary at 262 +/- 10.5 deg!)
        for r_rol in (k.r_inner_in - 1.5, k.r_outer_in + 1.5):
            for da in (-k.cradle_half_span_deg, k.cradle_half_span_deg):
                rx, rz = k.arc_point_in(k.cradle_alpha_deg + da, r_rol)
                rsx, rsz = mp(rx, rz)
                lines.append(f'<circle cx="{rsx:.1f}" cy="{rsz:.1f}" r="{1.5*scale:.1f}" fill="#f59e0b" stroke="#0f172a" stroke-width="1"/>')

        # Draw Foot & Head Trunnion Yokes + Axis-3 Trunnion Line + Zero-G Bucket Silhouette!
        hx, hz = k.arc_point_in(mid_a + k.beta_head_trun_deg, k.trunnion_r_in)
        fx, fz = k.arc_point_in(mid_a + k.beta_foot_trun_deg, k.trunnion_r_in)
        h_arc_x, h_arc_z = k.arc_point_in(mid_a + k.beta_head_trun_deg, k.r_inner_in)
        f_arc_x, f_arc_z = k.arc_point_in(mid_a + k.beta_foot_trun_deg, k.r_inner_in)

        for (x0, z0, x1, z1) in [(h_arc_x, h_arc_z, hx, hz), (f_arc_x, f_arc_z, fx, fz)]:
            sx_a, sz_a = mp(x0, z0)
            sx_b, sz_b = mp(x1, z1)
            lines.append(f'<line x1="{sx_a:.1f}" y1="{sz_a:.1f}" x2="{sx_b:.1f}" y2="{sz_b:.1f}" stroke="#38bdf8" stroke-width="4.5" stroke-linecap="round"/>')

        hsx, hsz = mp(hx, hz)
        fsx, fsz = mp(fx, fz)
        # Axis-3 Roll Trunnion Line (dashed emerald)
        lines.append(f'<line x1="{fsx:.1f}" y1="{fsz:.1f}" x2="{hsx:.1f}" y2="{hsz:.1f}" stroke="#10b981" stroke-width="2" stroke-dasharray="5,3"/>')
        lines.append(f'<circle cx="{hsx:.1f}" cy="{hsz:.1f}" r="4.5" fill="#f59e0b" stroke="#0f172a"/>')
        lines.append(f'<circle cx="{fsx:.1f}" cy="{fsz:.1f}" r="4.5" fill="#f59e0b" stroke="#0f172a"/>')

        # Transform Zero-G Bucket profile from trunnion_roll local (X, Z) into world (X, Z) at pitch!
        # In ctrack_pitch local, trunnion origin is (x_trun_local, 0), then rotate by -pitch around +Y:
        # x_w = vc_x + (x_l + x_trun)*cos(-p) + z_l*sin(-p)  ... wait: rotY(-p): x' = x*cos(p) - z*sin(p), z' = x*sin(p) + z*cos(p)
        x_trun_l = -k.trunnion_r_in * math.cos(math.radians(abs(k.beta_foot_trun_deg)))
        pr = math.radians(pitch)
        seat_local = [
            (9.5, -25.0), (4.5, -25.0), (9.0, -13.5), (1.5, -4.5), (1.0, 3.0), (2.0, 21.5),
            (6.0, 22.8), (6.0, 25.0), (1.2, 24.5), (0.0, 22.0), (-0.8, 3.0), (-0.4, -5.5),
            (7.5, -14.5), (3.5, -26.0), (9.5, -26.0),
        ]
        seat_pts = []
        for lx, lz in seat_local:
            cx_l = lx + x_trun_l
            xw = k.vc_x_in + cx_l * math.cos(pr) - lz * math.sin(pr)
            zw = k.vc_z_in + cx_l * math.sin(pr) + lz * math.cos(pr)
            sx, sz = mp(xw, zw)
            seat_pts.append(f"{sx:.1f},{sz:.1f}")
        lines.append(f'<polygon points="{" ".join(seat_pts)}" fill="#94a3b8" fill-opacity="0.35" stroke="#e2e8f0" stroke-width="1.8"/>')

        # FFB Wheel Bridge marker
        lx_w, lz_w = 17.5 + x_trun_l, 10.5
        wx = k.vc_x_in + lx_w * math.cos(pr) - lz_w * math.sin(pr)
        wz = k.vc_z_in + lx_w * math.sin(pr) + lz_w * math.cos(pr)
        wsx, wsz = mp(wx, wz)
        lines.append(f'<circle cx="{wsx:.1f}" cy="{wsz:.1f}" r="4.5" fill="#f97316"/>')

        # Dimension callouts for Head Z & Foot Z
        lines.append(f'<text x="{hsx + 8:.1f}" y="{hsz - 4:.1f}" class="dim">Head Z={hz:.1f}"</text>')
        lines.append(f'<text x="{fsx + 8:.1f}" y="{fsz + 12:.1f}" class="dim">Foot Z={fz:.1f}"</text>')

    lines.append("</svg>")
    out_svg = out_dir / "sheet_01_motion_envelope.svg"
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    out_svg.write_text("\n".join(lines), encoding="utf-8")
    to_png(out_svg)
    return out_svg


def build_sheet_02_ctrack_machining(k: CouchKinematics, out_dir: Path) -> Path:
    """Machine-shop dimensioned blueprint for the Single Curved C-Track I-Beam, Section A-A, & Trunnion Yokes."""
    W, H = 1400, 920
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        '<rect width="100%" height="100%" fill="#0b1120"/>',
        "<style>"
        "text { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; fill: #e2e8f0; }"
        ".hdr { font-size: 18px; font-weight: 700; fill: #38bdf8; }"
        ".sub { font-size: 12px; fill: #94a3b8; }"
        ".pttl { font-size: 13px; font-weight: 700; fill: #f8fafc; }"
        ".dim { font-size: 11px; fill: #facc15; }"
        ".spec { font-size: 11.5px; fill: #cbd5e1; }"
        "</style>",
        '<text x="35" y="30" class="hdr">SHEET 2 — HERO PART MACHINING BLUEPRINT: SINGLE CURVED C-TRACK I-BEAM &amp; TRUNNION YOKES</text>',
        '<text x="35" y="49" class="sub">Parts: 10_curved_c_track_ibeam.step · 06_roller_cradle_housing.step · 11_foot_trunnion_yoke.step · 12_head_trunnion_yoke.step</text>',
        '<rect x="35" y="65" width="760" height="820" rx="6" fill="#1e293b" stroke="#334155"/>',
        '<text x="50" y="90" class="pttl">CURVED C-TRACK I-BEAM PROFILE (SIDE VIEW X-Z, PITCH=0 LOCAL FRAME)</text>',
        '<rect x="820" y="65" width="545" height="390" rx="6" fill="#1e293b" stroke="#334155"/>',
        '<text x="835" y="90" class="pttl">SECTION A-A: I-BEAM &amp; ROLLER CRADLE CAPTURE</text>',
        '<rect x="820" y="475" width="545" height="410" rx="6" fill="#1e293b" stroke="#334155"/>',
        '<text x="835" y="500" class="pttl">MACHINE-SHOP MANUFACTURING &amp; BOM SPECIFICATIONS</text>',
    ]

    # Left Panel: Full Curved C-Track I-Beam at scale
    sc = 7.6
    cx, cy = 620.0, 475.0
    a0, a1 = 180.0 + k.beta_head_end_deg, 180.0 + k.beta_foot_end_deg  # 96 .. 274 deg
    p_out = arc_svg_path(cx, cy, k.r_outer_in, a0, a1, sc)
    p_in = arc_svg_path(cx, cy, k.r_inner_in, a1, a0, sc).replace("M", "L", 1)
    lines.append(f'<path d="{p_out} {p_in} Z" fill="#0ea5e9" fill-opacity="0.28" stroke="#38bdf8" stroke-width="2.2"/>')
    # Centerline arc
    lines.append(f'<path d="{arc_svg_path(cx, cy, k.r_center_in, a0, a1, sc)}" fill="none" stroke="#facc15" stroke-dasharray="8,5" stroke-width="1.2"/>')
    # Lightening / wiring web cutouts (7 windows strictly between Head & Foot yoke pads)
    for idx in range(7):
        ac = 126.0 + idx * 18.0
        po = arc_svg_path(cx, cy, k.r_outer_in - 1.6, ac - 5.2, ac + 5.2, sc)
        pi = arc_svg_path(cx, cy, k.r_inner_in + 1.6, ac + 5.2, ac - 5.2, sc).replace("M", "L", 1)
        lines.append(f'<path d="{po} {pi} Z" fill="#0f172a" stroke="#38bdf8" stroke-width="1"/>')

    # Virtual Pitch Center + Radius arrows
    lines.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="#facc15"/>')
    lines.append(f'<text x="{cx + 10:.1f}" y="{cy + 4:.1f}" class="dim">VC (0, 0)</text>')
    for lbl, r_v, ang in [
        (f'R_in = {k.r_inner_in:.1f}" ({k.r_inner_in*IN:.1f} mm)', k.r_inner_in, 155),
        (f'R_c = {k.r_center_in:.1f}" ({k.r_center_in*IN:.1f} mm)', k.r_center_in, 180),
        (f'R_out = {k.r_outer_in:.1f}" ({k.r_outer_in*IN:.1f} mm)', k.r_outer_in, 205),
    ]:
        ar = math.radians(ang)
        ex, ey = cx + r_v * sc * math.cos(ar), cy - r_v * sc * math.sin(ar)
        lines.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="#facc15" stroke-width="1.1"/>')
        lines.append(f'<text x="{(cx+ex)/2 - 75:.1f}" y="{(cy+ey)/2 - 6:.1f}" class="dim">{lbl}</text>')

    # Trunnion Yokes & Axis-3 Vertical Chord
    x_tr = cx - k.trunnion_r_in * math.cos(math.radians(72.0)) * sc
    z_tr = k.trunnion_r_in * math.sin(math.radians(72.0)) * sc
    lines.append(f'<line x1="{x_tr:.1f}" y1="{cy - z_tr:.1f}" x2="{x_tr:.1f}" y2="{cy + z_tr:.1f}" stroke="#10b981" stroke-width="2.2" stroke-dasharray="6,4"/>')
    for sgn, tag in [(-1, "HEAD TRUNNION (+31.39\") + SERVO #3 BELT MOUNT"), (1, "FOOT TRUNNION (-31.39\")")]:
        ty = cy + sgn * z_tr
        ang_t = math.radians(180 + sgn * 72.0)
        ax_i = cx + k.r_inner_in * sc * math.cos(ang_t)
        ay_i = cy - k.r_inner_in * sc * math.sin(ang_t)
        lines.append(f'<line x1="{ax_i:.1f}" y1="{ay_i:.1f}" x2="{x_tr:.1f}" y2="{ty:.1f}" stroke="#38bdf8" stroke-width="6"/>')
        lines.append(f'<circle cx="{x_tr:.1f}" cy="{ty:.1f}" r="7" fill="#f59e0b" stroke="#0f172a" stroke-width="1.5"/>')
        lines.append(f'<text x="{x_tr - 140:.1f}" y="{ty + sgn * 20:.1f}" class="dim">{tag}</text>')
    lines.append(f'<text x="{x_tr + 10:.1f}" y="{cy - 90:.1f}" class="dim">TRUNNION SPAN = {k.trunnion_span_in:.2f}"</text>')
    lines.append(f'<text x="{x_tr + 10:.1f}" y="{cy - 74:.1f}" class="dim">({k.trunnion_span_in*IN:.1f} mm)</text>')
    lines.append(f'<text x="{cx - 210:.1f}" y="{cy + 25:.1f}" class="dim">BACK CLEARANCE = {k.back_clearance_in:.2f}"</text>')

    # Top-Right Panel: Cross Section A-A of Single Wide-Flange Curved I-Beam + 4 Rollers + Cradle Cheeks
    sx, sy = 1092.0, 265.0
    ssc = 24.0  # 24 px per inch
    bw, bh, ft, wt = k.beam_width_in * ssc, (k.r_outer_in - k.r_inner_in) * ssc, k.flange_t_in * ssc, k.web_t_in * ssc
    # Outer & Inner Flanges + Web
    lines.append(f'<rect x="{sx - bw/2:.1f}" y="{sy - bh/2:.1f}" width="{bw:.1f}" height="{ft:.1f}" fill="#38bdf8" fill-opacity="0.45" stroke="#38bdf8" stroke-width="2"/>')
    lines.append(f'<rect x="{sx - bw/2:.1f}" y="{sy + bh/2 - ft:.1f}" width="{bw:.1f}" height="{ft:.1f}" fill="#38bdf8" fill-opacity="0.45" stroke="#38bdf8" stroke-width="2"/>')
    lines.append(f'<rect x="{sx - wt/2:.1f}" y="{sy - bh/2 + ft:.1f}" width="{wt:.1f}" height="{bh - 2*ft:.1f}" fill="#38bdf8" fill-opacity="0.45" stroke="#38bdf8" stroke-width="2"/>')
    # Outer Curved Gear Rack Spine (bottom)
    lines.append(f'<rect x="{sx - 0.875*ssc:.1f}" y="{sy + bh/2:.1f}" width="{1.75*ssc:.1f}" height="{0.45*ssc:.1f}" fill="#ef4444" fill-opacity="0.6" stroke="#f87171"/>')
    # 4 Cam-Follower Steel Rollers riding on inner & outer flanges
    for ry in (sy - bh/2 - 1.5*ssc, sy + bh/2 + 1.5*ssc):
        for rx in (sx - 2.5*ssc, sx + 2.5*ssc):
            lines.append(f'<rect x="{rx - 1.2*ssc:.1f}" y="{ry - 1.5*ssc:.1f}" width="{2.4*ssc:.1f}" height="{3.0*ssc:.1f}" rx="4" fill="#f59e0b" fill-opacity="0.55" stroke="#facc15" stroke-width="1.5"/>')
    # Cradle Cheeks left & right
    for cx_c in (sx - 5.25*ssc, sx + 5.25*ssc):
        lines.append(f'<rect x="{cx_c - 0.5*ssc:.1f}" y="{sy - bh/2 - 2.6*ssc:.1f}" width="{1.0*ssc:.1f}" height="{bh + 5.2*ssc:.1f}" fill="#475569" fill-opacity="0.5" stroke="#94a3b8" stroke-width="1.5"/>')
    lines.append(f'<text x="{sx - 230:.1f}" y="{sy - bh/2 - 74:.1f}" class="dim">WIDTH = {k.beam_width_in:.1f}" ({k.beam_width_in*IN:.1f} mm) · FLANGE = {k.flange_t_in:.2f}" · WEB = {k.web_t_in:.2f}"</text>')
    lines.append(f'<text x="{sx - 235:.1f}" y="{sy + bh/2 + 88:.1f}" class="dim">DEPTH = 6.00" (152.4 mm) · 3.0" OD CROWNED ROLLERS + OUTER RACK</text>')

    # Bottom-Right Panel: Machine Shop Fabrication & Machining Notes
    specs = [
        "1. SINGLE CURVED C-TRACK I-BEAM (10_curved_c_track_ibeam.step):",
        f"   - True circular arc: R_in={k.r_inner_in}\", R_c={k.r_center_in}\", R_out={k.r_outer_in}\" (157 deg span)",
        f"   - Section: {k.beam_width_in}\" wide x 6.0\" deep, {k.flange_t_in}\" flanges, {k.web_t_in}\" web",
        "   - Shop method: CNC plasma/waterjet curved web plate (1 piece or 2",
        "     tab-welded halves) + roll-formed 7.5\"x0.5\" steel flange strips,",
        "     TIG/MIG stitch welded, then skim-milled on large CNC / rotary table.",
        "   - Pitch drive: Bolt curved Mod-3/Mod-4 gear rack (or #60 roller chain",
        "     in channel) along outer radius R_out=44.5\" driven by Servo #2.",
        "",
        "2. BASE ROLLER CRADLE (06_roller_cradle_housing.step):",
        "   - Twin 1.0\" machined steel cheeks spaced 10.5\" C-to-C on turntable.",
        "   - 8x 3.0\" OD crowned cam-follower rollers (4 inner + 4 outer) on",
        "     1.25\" hardened steel shafts + eccentric bushings for zero backlash.",
        "",
        "3. BELT-DRIVEN 180-DEG TRUNNION ROLL (11/12/13/14_*.step):",
        "   - Axis-3 bearing bores: 3.50\" OD angular-contact / spherical rollers.",
        "   - Hollow 2.0\" OD x 1.25\" ID 4140 steel shafts -> internal wiring bore.",
        "   - Head Yoke mounts Servo #3 at 7.5\" C-to-C driving 9.0\" HTD-8M pulley",
        "     (3.6:1 belt reduction + planetary gearbox = silent zero-backlash).",
        "",
        "4. QUICK-SWAP UNIVERSAL SEAT INTERFACE (15_quick_swap_cradle_spine.step):",
        "   - 12.0\" W x 13.0\" L (4x 3/8\" quick-pins) matches Stealth EV & moto/flight.",
    ]
    for i, s in enumerate(specs):
        lines.append(f'<text x="838" y="{526 + i * 16.5:.1f}" class="spec">{html.escape(s)}</text>')

    lines.append("</svg>")
    out_svg = out_dir / "sheet_02_ctrack_machining.svg"
    out_svg.write_text("\n".join(lines), encoding="utf-8")
    to_png(out_svg)
    return out_svg


def main() -> None:
    k = CouchKinematics()
    out_dir = Path(__file__).resolve().parent.parent / "output" / "blueprints"
    out_dir.mkdir(parents=True, exist_ok=True)
    p1 = build_sheet_01_motion_envelope(k, out_dir)
    p2 = build_sheet_02_ctrack_machining(k, out_dir)
    print(f"Generated shop blueprints:\n  - {p1}\n  - {p2}")


if __name__ == "__main__":
    main()
