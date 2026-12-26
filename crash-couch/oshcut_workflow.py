#!/usr/bin/env python3
"""Review, DFM-check DXF plates, render blueprints, and publish the 3-DOF Crash Couch via OSH Cut MCP."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from generate_couch import CouchConfig, build_crash_couch
from generate_plates import build_all_plates
from shared.blueprint import render_blueprint
from shared.oshcut_mcp import check_sheet_dxf, print_review_summary, publish_tube_design, review_tube_design


def couch_color(tid: str, t: dict[str, Any]) -> tuple[str, float]:
    w = t.get("weldment", "")
    if w == "Yaw Turntable Base":
        return "#94a3b8", 2.4
    if w == "Extended C-Arm Pitch Spine":
        return "#38bdf8", 3.0
    if w == "Roll Gimbal & Seat Carriage":
        return "#10b981", 2.4
    if w == "Removable FFB Wheel Bridge":
        return "#f97316", 2.6
    return "#eab308", 2.0


def main() -> None:
    parser = argparse.ArgumentParser(description="Review/publish 3-DOF Crash Couch via OSH Cut MCP.")
    parser.add_argument("--base-radius", type=float, default=24.0)
    parser.add_argument("--c-arm-height", type=float, default=76.0)
    parser.add_argument("--ingress-angle", type=float, default=14.0)
    parser.add_argument("--no-wheel-bridge", action="store_true")
    parser.add_argument("--no-covers", action="store_true")
    parser.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parent / "build")
    parser.add_argument("--check-plates", action="store_true", help="Also run OSH Cut sheet-metal DFM on DXF plates")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--update-id", default="")
    args = parser.parse_args()

    cfg = CouchConfig(
        base_radius=args.base_radius,
        c_arm_height=args.c_arm_height,
        ingress_angle_deg=args.ingress_angle,
        include_wheel_bridge=not args.no_wheel_bridge,
        include_stealth_covers=not args.no_covers,
    )
    design, meta = build_crash_couch(cfg)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    design_path = args.out_dir / "crash_couch_3dof.json"
    design_path.write_text(json.dumps(design, indent=2), encoding="utf-8")

    # Render 4-view blueprint locally
    render_blueprint(
        design,
        args.out_dir / "crash_couch_3dof_blueprint.svg",
        subtitle=f"3-DOF Gimbal (Base 48\" OD, C-Arm {cfg.c_arm_height:g}\" H, Ingress {cfg.ingress_angle_deg:g} deg)",
        color_fn=couch_color,
        legend=[
            ("#94a3b8", "W1: Yaw Base & Ingress Steps"),
            ("#38bdf8", "W2: Extended C-Arm & Stealth Covers"),
            ("#10b981", "W3: Roll Gimbal, Seat & UHK60/HOTAS"),
            ("#f97316", "W4: Removable FFB Wheel Bridge"),
            ("#facc15", "Servo / Seat / Body-Shell Flanges"),
        ],
    )

    # Generate DXF laser-cut plates
    plates = build_all_plates(args.out_dir / "plates")

    print(f"Running OSH Cut review_tube_design for {design['name']}...")
    review = review_tube_design(design)
    (args.out_dir / "review_crash_couch_3dof.json").write_text(json.dumps(review, indent=2), encoding="utf-8")
    print_review_summary(review)

    if args.check_plates:
        print("\nChecking OSH Cut Sheet-Metal DFM on laser-cut adapter plates...")
        plate_reports = {}
        for p_path, sid, desc in plates:
            res = check_sheet_dxf(p_path, sid)
            plate_reports[p_path.name] = res
            errs = [f for f in res.get("findings", []) if f.get("severity") == "error"] if isinstance(res, dict) else []
            print(f"  - {p_path.name} (sheet {sid}): {len(errs)} errors | {desc}")
        (args.out_dir / "plates_dfm_review.json").write_text(json.dumps(plate_reports, indent=2), encoding="utf-8")

    if args.publish or args.update_id:
        if not review.get("ok"):
            print("Refusing to publish: review has errors!", file=sys.stderr)
            sys.exit(2)
        saved = publish_tube_design(design, update_id=args.update_id)
        (args.out_dir / "published_crash_couch_3dof.json").write_text(json.dumps(saved, indent=2), encoding="utf-8")
        print("\nPublished 3-DOF Crash Couch to OSH Cut Tube Designer!")
        print(f"  ID:         {saved.get('id')}")
        print(f"  Revision:   {saved.get('revision')}")
        print(f"  Editor URL: {saved.get('editorUrl')}")


if __name__ == "__main__":
    main()
