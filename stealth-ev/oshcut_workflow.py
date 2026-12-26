#!/usr/bin/env python3
"""Review, render blueprints, and publish Stealth EV (Paved & Dirt) designs via OSH Cut MCP."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from generate_ev import StealthEVConfig, build_stealth_ev
from shared.blueprint import render_blueprint
from shared.oshcut_mcp import print_review_summary, publish_tube_design, review_tube_design


def ev_color(tid: str, t: dict[str, Any]) -> tuple[str, float]:
    w = t.get("weldment", "")
    if w == "Full Fighter-Jet Canopy":
        return "#f97316", 2.8
    if tid.startswith(("ftower_", "rtower_", "fshock_", "rshock_", "faarm_", "raarm_")):
        return "#a855f7", 2.4
    if tid.startswith("spod_"):
        return "#10b981", 2.4
    if tid.startswith(("qseat_", "evmot_", "steer_", "ev_rack_")):
        return "#eab308", 2.2
    if tid.startswith(("lo_", "up_", "nose_", "tail_", "hood_", "fskid_", "rdeck_", "cowl_")):
        return "#38bdf8", 2.8
    return "#94a3b8", 1.8


def make_tire_ghosts(wb: float, tw: float, gc: float, tire_od: float, tire_w: float):
    tire_r = tire_od / 2.0
    cz = tire_r - gc
    centers = [
        (0.0, tw / 2.0, cz),
        (0.0, -tw / 2.0, cz),
        (wb, tw / 2.0, cz),
        (wb, -tw / 2.0, cz),
    ]
    extra_pts = []
    for cx, cy, czz in centers:
        for dx in (-tire_r, tire_r):
            for dy in (-tire_w / 2, tire_w / 2):
                for dz in (-tire_r, tire_r):
                    extra_pts.append([cx + dx, cy + dy, czz + dz])

    def ghost_fn(vidx: int, map_pt, scale: float) -> list[str]:
        out: list[str] = []
        if vidx == 0:
            for ax in (0.0, wb):
                tx, ty = map_pt([ax, 0.0, cz])
                out.append(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="{tire_r * scale:.1f}" fill="none" stroke="#64748b" stroke-dasharray="5,4" stroke-width="1.4"/>')
            gx0, gy0 = map_pt([-18, 0, -gc])
            gx1, gy1 = map_pt([wb + 20, 0, -gc])
            out.append(f'<line x1="{gx0:.1f}" y1="{gy0:.1f}" x2="{gx1:.1f}" y2="{gy1:.1f}" stroke="#475569" stroke-dasharray="4,3"/>')
        elif vidx == 1:
            for cx, cy, _ in centers:
                x0, y0 = map_pt([cx - tire_r, cy + tire_w / 2.0, 0])
                x1, y1 = map_pt([cx + tire_r, cy - tire_w / 2.0, 0])
                out.append(
                    f'<rect x="{min(x0, x1):.1f}" y="{min(y0, y1):.1f}" '
                    f'width="{abs(x1 - x0):.1f}" height="{abs(y1 - y0):.1f}" rx="4" '
                    f'fill="#334155" fill-opacity="0.25" stroke="#64748b" stroke-dasharray="5,4" stroke-width="1.2"/>'
                )
        elif vidx == 2:
            for cy in (tw / 2.0, -tw / 2.0):
                x0, y0 = map_pt([0, cy + tire_w / 2.0, 2 * tire_r - gc])
                x1, y1 = map_pt([0, cy - tire_w / 2.0, -gc])
                out.append(
                    f'<rect x="{min(x0, x1):.1f}" y="{min(y0, y1):.1f}" '
                    f'width="{abs(x1 - x0):.1f}" height="{abs(y1 - y0):.1f}" rx="4" '
                    f'fill="#334155" fill-opacity="0.25" stroke="#64748b" stroke-dasharray="5,4" stroke-width="1.2"/>'
                )
        return out

    return ghost_fn, extra_pts


def run_variant(variant: str, args: argparse.Namespace) -> None:
    cfg = StealthEVConfig(
        variant=variant,
        wheelbase_length=args.wheelbase_length,
        track_width=args.track_width,
        include_canopy=not args.no_canopy,
        include_stealth_body=not args.no_body,
    )
    design, meta = build_stealth_ev(cfg)
    rp = meta["resolved_params"]
    args.out_dir.mkdir(parents=True, exist_ok=True)
    design_path = args.out_dir / f"stealth_ev_{variant}.json"
    design_path.write_text(json.dumps(design, indent=2), encoding="utf-8")

    ghost_fn, extra_pts = make_tire_ghosts(
        rp["wheelbase_length"], rp["track_width"], rp["ground_clearance"], rp["tire_od"], rp["tire_width"]
    )
    render_blueprint(
        design,
        args.out_dir / f"stealth_ev_{variant}_blueprint.svg",
        subtitle=f"{variant.upper()} (WB {rp['wheelbase_length']:g}\", Track {rp['track_width']:g}\", GC {rp['ground_clearance']:g}\", {rp['tire_od']:g}\" Tires)",
        color_fn=ev_color,
        ghost_fn=ghost_fn,
        extra_bounds_pts=extra_pts,
        legend=[
            ("#38bdf8", "1.25\" 4130 Stealth Spine & Faceted Covers"),
            ("#f97316", "Full Hinged/Bolted Fighter-Jet Canopy"),
            ("#a855f7", "Integrated Full Suspension & Shock Towers"),
            ("#10b981", "Faceted EV Battery Sidepod Wings"),
            ("#eab308", "Quick-Swap Crash-Couch Seat / Motor / Steer"),
            ("#64748b", f"{rp['tire_od']:g}\"x{rp['tire_width']:g}\" {variant.title()} Tire Ghosts"),
        ],
    )

    print(f"\nRunning OSH Cut review_tube_design for {design['name']}...")
    review = review_tube_design(design)
    (args.out_dir / f"review_stealth_ev_{variant}.json").write_text(json.dumps(review, indent=2), encoding="utf-8")
    print_review_summary(review)

    update_id = args.update_id if args.variant != "both" else ""
    if variant == "paved" and args.update_paved_id:
        update_id = args.update_paved_id
    elif variant == "dirt" and args.update_dirt_id:
        update_id = args.update_dirt_id

    if args.publish or update_id:
        if not review.get("ok"):
            print(f"Refusing to publish {variant}: review has errors!", file=sys.stderr)
            sys.exit(2)
        saved = publish_tube_design(design, update_id=update_id)
        (args.out_dir / f"published_stealth_ev_{variant}.json").write_text(json.dumps(saved, indent=2), encoding="utf-8")
        print(f"Published Stealth EV ({variant}) to OSH Cut Tube Designer!")
        print(f"  ID:         {saved.get('id')}")
        print(f"  Revision:   {saved.get('revision')}")
        print(f"  Editor URL: {saved.get('editorUrl')}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Review/publish Stealth EV variants via OSH Cut MCP.")
    parser.add_argument("--variant", choices=["paved", "dirt", "both"], default="both")
    parser.add_argument("--wheelbase-length", type=float, default=None)
    parser.add_argument("--track-width", type=float, default=None)
    parser.add_argument("--no-canopy", action="store_true")
    parser.add_argument("--no-body", action="store_true")
    parser.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parent / "build")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--update-id", default="")
    parser.add_argument("--update-paved-id", default="")
    parser.add_argument("--update-dirt-id", default="")
    args = parser.parse_args()

    variants = ["paved", "dirt"] if args.variant == "both" else [args.variant]
    for v in variants:
        run_variant(v, args)


if __name__ == "__main__":
    main()
