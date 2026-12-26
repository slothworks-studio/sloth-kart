"""Shared 4-view SVG + PNG engineering blueprint renderer for OSH Cut tube assemblies."""

from __future__ import annotations

import html
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable


def resolve_joint_positions(design: dict[str, Any]) -> dict[str, list[float]]:
    joints = design["joints"]
    tubes = design["tubes"]
    pos: dict[str, list[float]] = {}
    for jid, j in joints.items():
        if "position" in j:
            pos[jid] = [float(v) for v in j["position"]]
        elif "cope" in j and "point" in j["cope"]:
            pos[jid] = [float(v) for v in j["cope"]["point"]]
    for _ in range(4):
        for jid, j in joints.items():
            if jid in pos:
                continue
            if "cope" in j:
                ht = tubes.get(j["cope"]["hostTubeId"])
                if ht and ht["start"] in pos and ht["end"] in pos:
                    p0, p1 = pos[ht["start"]], pos[ht["end"]]
                    if "u" in j["cope"]:
                        u = float(j["cope"]["u"])
                    elif "distance" in j["cope"]:
                        d = math.dist(p0, p1)
                        u = float(j["cope"]["distance"]) / max(d, 1e-6)
                    else:
                        u = 0.5
                    pos[jid] = [p0[i] + u * (p1[i] - p0[i]) for i in range(3)]
    return pos


def proj_iso(p: list[float], az_deg: float = -35.0, el_deg: float = 24.0) -> tuple[float, float]:
    x, y, z = p
    az = math.radians(az_deg)
    el = math.radians(el_deg)
    xr = x * math.cos(az) - y * math.sin(az)
    yr = x * math.sin(az) + y * math.cos(az)
    sx = xr
    sy = -(z * math.cos(el) - yr * math.sin(el))
    return sx, sy


def render_blueprint(
    design: dict[str, Any],
    out_svg: Path,
    *,
    subtitle: str = "",
    color_fn: Callable[[str, dict[str, Any]], tuple[str, float]] | None = None,
    legend: list[tuple[str, str]] | None = None,
    ghost_fn: Callable[[int, Callable[[list[float]], tuple[float, float]], float], list[str]] | None = None,
    extra_bounds_pts: list[list[float]] | None = None,
    render_png: bool = True,
) -> tuple[Path, Path | None]:
    pos = resolve_joint_positions(design)
    tubes = design["tubes"]
    joints = design["joints"]
    covers = design.get("covers", {})

    if color_fn is None:
        palette = ["#38bdf8", "#f97316", "#10b981", "#a855f7", "#eab308"]
        wmap: dict[str, str] = {}

        def _default_color(tid: str, t: dict[str, Any]) -> tuple[str, float]:
            w = t.get("weldment", "Main")
            if w not in wmap:
                wmap[w] = palette[len(wmap) % len(palette)]
            return wmap[w], 2.5

        color_fn = _default_color

    views = [
        ("SIDE VIEW (X-Z Elevation)", lambda p: (p[0], -p[2]), (40, 40, 680, 340)),
        ("TOP VIEW (X-Y Planform)", lambda p: (p[0], -p[1]), (40, 410, 680, 390)),
        ("FRONT VIEW (Y-Z Section)", lambda p: (-p[1], -p[2]), (760, 40, 420, 340)),
        ("ISOMETRIC 3D VIEW", proj_iso, (760, 410, 420, 390)),
    ]

    W, H = 1220, 870
    header = design.get("name", "Hardware Assembly")
    if subtitle:
        header = f"{header} — {subtitle}"

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        '<rect width="100%" height="100%" fill="#0f172a"/>',
        "<style>"
        "text { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; fill: #e2e8f0; }"
        ".title { font-size: 16px; font-weight: 700; }"
        ".vtitle { font-size: 12px; font-weight: 700; fill: #94a3b8; }"
        ".note { font-size: 11px; fill: #cbd5e1; }"
        "</style>",
        f'<text x="40" y="26" class="title">{html.escape(header)}</text>',
    ]

    for vidx, (vtitle, fn, (vx, vy, vw, vh)) in enumerate(views):
        lines.append(f'<rect x="{vx}" y="{vy}" width="{vw}" height="{vh}" rx="6" fill="#1e293b" stroke="#334155" stroke-width="1"/>')
        lines.append(f'<text x="{vx + 12}" y="{vy + 20}" class="vtitle">{html.escape(vtitle)}</text>')

        pts2d = [fn(p) for p in pos.values()]
        if extra_bounds_pts and vidx in (0, 1, 2):
            pts2d.extend(fn(p) for p in extra_bounds_pts)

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

        # Draw stealth sheet metal cover polygons lightly shaded underneath tubes
        for cid, cov in covers.items():
            # Order polygon vertices around the cover loop
            c_tids = cov.get("tubeIds", [])
            edges = []
            for tid in c_tids:
                t = tubes.get(tid)
                if t and t["start"] in pos and t["end"] in pos:
                    edges.append((t["start"], t["end"]))
            if len(edges) >= 3:
                chain = [edges[0][0], edges[0][1]]
                used = {0}
                for _ in range(len(edges)):
                    last = chain[-1]
                    found = False
                    for ei, (a, b) in enumerate(edges):
                        if ei in used:
                            continue
                        if a == last:
                            chain.append(b)
                            used.add(ei)
                            found = True
                            break
                        if b == last:
                            chain.append(a)
                            used.add(ei)
                            found = True
                            break
                    if not found:
                        break
                poly_pts = " ".join(f"{map_pt(pos[j])[0]:.1f},{map_pt(pos[j])[1]:.1f}" for j in chain if j in pos)
                lines.append(
                    f'<polygon points="{poly_pts}" fill="#64748b" fill-opacity="0.22" '
                    f'stroke="#94a3b8" stroke-opacity="0.45" stroke-width="0.9"/>'
                )

        if ghost_fn:
            lines.extend(ghost_fn(vidx, map_pt, scale))

        for tid, t in tubes.items():
            p0 = pos.get(t["start"])
            p1 = pos.get(t["end"])
            if not p0 or not p1:
                continue
            x0, y0 = map_pt(p0)
            x1, y1 = map_pt(p1)
            col, sw = color_fn(tid, t)
            lines.append(
                f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" '
                f'stroke="{col}" stroke-width="{sw}" stroke-linecap="round"/>'
            )

        for jid, j in joints.items():
            if "flange" not in j or jid not in pos:
                continue
            fx, fy = map_pt(pos[jid])
            lines.append(f'<circle cx="{fx:.1f}" cy="{fy:.1f}" r="3.4" fill="#facc15" stroke="#0f172a" stroke-width="1"/>')

    if legend:
        for idx, (col, lbl) in enumerate(legend):
            row = idx // 3
            col_i = idx % 3
            lx = 40 + col_i * 395
            ly = 830 + row * 22
            lines.append(f'<rect x="{lx}" y="{ly - 9}" width="12" height="10" rx="2" fill="{col}"/>')
            lines.append(f'<text x="{lx + 17}" y="{ly}" class="note">{html.escape(lbl)}</text>')

    lines.append("</svg>")
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    out_svg.write_text("\n".join(lines), encoding="utf-8")

    out_png: Path | None = None
    if render_png and shutil.which("rsvg-convert"):
        out_png = out_svg.with_suffix(".png")
        subprocess.run(
            ["rsvg-convert", "-w", "1600", str(out_svg), "-o", str(out_png)],
            check=True,
        )
    return out_svg, out_png
