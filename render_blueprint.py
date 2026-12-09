#!/usr/bin/env python3
"""Render a 4-view engineering blueprint SVG (Top, Side, Front, Isometric) from a Sloth-Kart JSON design."""

from __future__ import annotations

import argparse
import html
import json
import math
from pathlib import Path
from typing import Any


def resolve_joint_positions(design: dict[str, Any]) -> dict[str, list[float]]:
    joints = design["joints"]
    tubes = design["tubes"]
    pos: dict[str, list[float]] = {}
    for jid, j in joints.items():
        if "position" in j:
            pos[jid] = [float(v) for v in j["position"]]
        elif "cope" in j and "point" in j["cope"]:
            pos[jid] = [float(v) for v in j["cope"]["point"]]
    # Fallback resolve any u/distance copes
    for _ in range(3):
        for jid, j in joints.items():
            if jid in pos:
                continue
            if "cope" in j:
                ht = tubes.get(j["cope"]["hostTubeId"])
                if ht and ht["start"] in pos and ht["end"] in pos:
                    p0, p1 = pos[ht["start"]], pos[ht["end"]]
                    u = float(j["cope"].get("u", 0.5))
                    pos[jid] = [p0[i] + u * (p1[i] - p0[i]) for i in range(3)]
    return pos


def tube_color(tid: str, t: dict[str, Any]) -> tuple[str, float]:
    w = t.get("weldment", "")
    if w == "Removable Roll Cage":
        return "#f97316", 2.8  # Vivid orange for bolt-on roll cage
    if tid.startswith("pod_"):
        return "#10b981", 2.3  # Emerald for side battery pods / closed-wheel nerf rails
    if tid.startswith(("mot_", "seat_", "steer_", "fsusp_", "rsusp_", "cage_")):
        return "#eab308", 2.2  # Amber/gold for modular bolt-on mount stubs & sub-rails
    if tid.startswith(("main_", "dash_", "nose_", "tail_")):
        return "#38bdf8", 3.0  # Cyan/blue for primary 1.25" CNC-bent spine & bulkheads
    return "#94a3b8", 1.8      # Slate for structural triangulation & crossmembers


def proj_iso(p: list[float]) -> tuple[float, float]:
    # Classic 3/4 front-left isometric projection (X forward-right, Y left-up, Z up)
    x, y, z = p
    az = math.radians(-35.0)
    el = math.radians(24.0)
    xr = x * math.cos(az) - y * math.sin(az)
    yr = x * math.sin(az) + y * math.cos(az)
    sx = xr
    sy = -(z * math.cos(el) - yr * math.sin(el))
    return sx, sy


def render_svg(design: dict[str, Any], wb: float, tw: float, out_path: Path) -> None:
    pos = resolve_joint_positions(design)
    tubes = design["tubes"]
    joints = design["joints"]

    views = [
        ("SIDE VIEW (X-Z Elevation)", lambda p: (p[0], -p[2]), (40, 40, 680, 340)),
        ("TOP VIEW (X-Y Planform)", lambda p: (p[0], -p[1]), (40, 410, 680, 390)),
        ("FRONT VIEW (Y-Z Section)", lambda p: (-p[1], -p[2]), (760, 40, 420, 340)),
        ("ISOMETRIC 3D VIEW", proj_iso, (760, 410, 420, 390)),
    ]

    W, H = 1220, 860
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        '<rect width="100%" height="100%" fill="#0f172a"/>',
        '<style>'
        'text { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; fill: #e2e8f0; }'
        '.title { font-size: 16px; font-weight: 700; }'
        '.vtitle { font-size: 12px; font-weight: 700; fill: #94a3b8; }'
        '.note { font-size: 11px; fill: #cbd5e1; }'
        '</style>',
        f'<text x="40" y="26" class="title">{design.get("name", "Sloth-Kart Frame")} — Parametric Blueprint (WB={wb:g}", Track={tw:g}")</text>',
    ]

    # Reference dirt-track tire ghosts (19" OD x 9" wide) to verify closed-wheel clearance!
    tire_r = 9.5
    tire_w = 9.0
    tire_centers = [
        (0.0, tw / 2.0, tire_r - 2.0),
        (0.0, -tw / 2.0, tire_r - 2.0),
        (wb, tw / 2.0, tire_r - 2.0),
        (wb, -tw / 2.0, tire_r - 2.0),
    ]

    for vidx, (vtitle, fn, (vx, vy, vw, vh)) in enumerate(views):
        lines.append(f'<rect x="{vx}" y="{vy}" width="{vw}" height="{vh}" rx="6" fill="#1e293b" stroke="#334155" stroke-width="1"/>')
        lines.append(f'<text x="{vx + 12}" y="{vy + 20}" class="vtitle">{vtitle}</text>')

        # Collect bounds including tire ghost references for Side/Top/Front
        pts2d = [fn(p) for p in pos.values()]
        if vidx in (0, 1, 2):
            for cx, cy, cz in tire_centers:
                for dx in (-tire_r, tire_r):
                    for dy in (-tire_w / 2, tire_w / 2):
                        for dz in (-tire_r, tire_r):
                            pts2d.append(fn([cx + dx, cy + dy, cz + dz]))

        minx = min(p[0] for p in pts2d)
        maxx = max(p[0] for p in pts2d)
        miny = min(p[1] for p in pts2d)
        maxy = max(p[1] for p in pts2d)
        span_x = max(1e-3, maxx - minx)
        span_y = max(1e-3, maxy - miny)
        pad = 28.0
        scale = min((vw - 2 * pad) / span_x, (vh - 2 * pad - 16) / span_y)
        cx_box = vx + vw / 2.0
        cy_box = vy + (vh + 16) / 2.0
        mx = (minx + maxx) / 2.0
        my = (miny + maxy) / 2.0

        def map_pt(p: list[float]) -> tuple[float, float]:
            px, py = fn(p)
            return (cx_box + (px - mx) * scale, cy_box + (py - my) * scale)

        # Draw dirt-track tire clearance ghosts (dashed outline)
        if vidx == 0:  # Side view: circles at rear (0) and front (wb) axles
            for ax in (0.0, wb):
                tx, ty = map_pt([ax, 0.0, tire_r - 2.0])
                lines.append(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="{tire_r * scale:.1f}" fill="none" stroke="#475569" stroke-dasharray="5,4" stroke-width="1.4"/>')
            # Ground plane line (approx 2.5" ground clearance below frame)
            gx0, gy0 = map_pt([-16, 0, -2.0])
            gx1, gy1 = map_pt([wb + 16, 0, -2.0])
            lines.append(f'<line x1="{gx0:.1f}" y1="{gy0:.1f}" x2="{gx1:.1f}" y2="{gy1:.1f}" stroke="#334155" stroke-dasharray="3,3"/>')
        elif vidx == 1:  # Top view: 4 tire footprint rectangles
            for tx_c, ty_c, _ in tire_centers:
                x0, y0 = map_pt([tx_c - tire_r, ty_c + tire_w / 2.0, 0])
                x1, y1 = map_pt([tx_c + tire_r, ty_c - tire_w / 2.0, 0])
                lines.append(
                    f'<rect x="{min(x0, x1):.1f}" y="{min(y0, y1):.1f}" '
                    f'width="{abs(x1 - x0):.1f}" height="{abs(y1 - y0):.1f}" rx="4" '
                    f'fill="#334155" fill-opacity="0.25" stroke="#64748b" stroke-dasharray="5,4" stroke-width="1.2"/>'
                )
        elif vidx == 2:  # Front view: L/R tire envelopes
            for ty_c in (tw / 2.0, -tw / 2.0):
                x0, y0 = map_pt([0, ty_c + tire_w / 2.0, 2 * tire_r - 2.0])
                x1, y1 = map_pt([0, ty_c - tire_w / 2.0, -2.0])
                lines.append(
                    f'<rect x="{min(x0, x1):.1f}" y="{min(y0, y1):.1f}" '
                    f'width="{abs(x1 - x0):.1f}" height="{abs(y1 - y0):.1f}" rx="4" '
                    f'fill="#334155" fill-opacity="0.25" stroke="#64748b" stroke-dasharray="5,4" stroke-width="1.2"/>'
                )

        # Draw tubes
        for tid, t in tubes.items():
            p0 = pos.get(t["start"])
            p1 = pos.get(t["end"])
            if not p0 or not p1:
                continue
            x0, y0 = map_pt(p0)
            x1, y1 = map_pt(p1)
            col, sw = tube_color(tid, t)
            lines.append(
                f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" '
                f'stroke="{col}" stroke-width="{sw}" stroke-linecap="round"/>'
            )

        # Highlight bolt-on flanges as crisp diamond/circle markers
        for jid, j in joints.items():
            if "flange" not in j or jid not in pos:
                continue
            fx, fy = map_pt(pos[jid])
            lines.append(f'<circle cx="{fx:.1f}" cy="{fy:.1f}" r="3.4" fill="#facc15" stroke="#0f172a" stroke-width="1"/>')

    # Legend bar at bottom (2 tidy rows so nothing clips)
    legend = [
        ("#38bdf8", "Primary 1.25\" CNC-Bent Spine & Hoops"),
        ("#10b981", "Side Battery Pods / Closed-Wheel Nerf Rails"),
        ("#f97316", "Bolt-On Removable 6-Pt Roll Cage"),
        ("#eab308", "Modular Bolt-On Mounts & Flanges (Motor / Susp / Steer / Seat)"),
        ("#64748b", "19\"x9\" Dirt Tire Clearance Ghosts"),
    ]
    for idx, (col, lbl) in enumerate(legend):
        row = idx // 3
        col_i = idx % 3
        lx = 40 + col_i * (390 if row == 0 else 500)
        ly = 825 + row * 20
        lines.append(f'<rect x="{lx}" y="{ly - 9}" width="12" height="10" rx="2" fill="{col}"/>')
        lines.append(f'<text x="{lx + 17}" y="{ly}" class="note">{html.escape(lbl)}</text>')

    lines.append("</svg>")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote blueprint {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("design_json", type=Path)
    parser.add_argument("--wheelbase-length", type=float, default=64.0)
    parser.add_argument("--wheelbase-width", type=float, default=50.0)
    parser.add_argument("--out", type=Path, default=Path("build/sloth_kart_blueprint.svg"))
    args = parser.parse_args()
    design = json.loads(args.design_json.read_text(encoding="utf-8"))
    render_svg(design, args.wheelbase_length, args.wheelbase_width, args.out)


if __name__ == "__main__":
    main()
