#!/usr/bin/env python3
"""Review, publish, and export Sloth-Kart frame designs via OSH Cut MCP."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from generate_frame import FrameConfig, MATERIAL_PRESETS, build_frame
from shared.oshcut_mcp import call_tool

API_BASE = "https://app.oshcut.com"


def print_review_summary(rev: dict) -> None:
    print("=" * 72)
    print(f"Design:   {rev.get('name')}")
    print(f"OK:       {rev.get('ok')}   Counts: {rev.get('counts')}")
    bounds = rev.get("bounds", {})
    if bounds:
        sz = bounds.get("size", [])
        print(f"Bounds:   X={sz[0]:.2f}\"  Y={sz[1]:.2f}\"  Z={sz[2]:.2f}\"")
    print(f"Weight:   {rev.get('totalWeight', 0):.1f} lb   Stock length: {rev.get('totalStockLength', 0):.1f}\" ({rev.get('totalStockLength', 0)/12:.1f} ft)")
    p_cnt = rev.get("partCount", len(rev.get("parts", [])))
    f_cnt = rev.get("flangeCount", len(rev.get("flanges", [])))
    c_cnt = rev.get("coverCount", len(rev.get("covers", [])))
    b_cnt = rev.get("bomCount", len(rev.get("bom", [])))
    print(f"Parts:    {p_cnt} tube parts, {f_cnt} flanges, {c_cnt} covers, {b_cnt} unique BOM lines")
    print(f"Weldments ({len(rev.get('weldments', []))}):")
    for w in rev.get("weldments", []):
        wsz = w.get("size", [0, 0, 0])
        k_cnt = w.get("kitCount", len(w.get("kit", [])))
        print(f"  - {w['name']} (x{w['count']}): {w['weight']:.1f} lb, {wsz[0]:.1f}\"x{wsz[1]:.1f}\"x{wsz[2]:.1f}\", {k_cnt} kit items")
    print(f"Bolted joints: {len(rev.get('bolted', []))}")
    for bj in rev.get("bolted", []):
        sides = " <-> ".join(f"{s['weldment']}:{s['flange']}" for s in bj.get("sides", []))
        print(f"  - {bj.get('jointId')}: {sides} ({bj.get('holes')} bolts)")

    issues = rev.get("issues", [])
    if issues:
        print(f"\nIssues ({len(issues)}):")
        for iss in issues:
            sev = iss.get("severity", "?").upper()
            code = iss.get("code", "")
            msg = iss.get("message", "")
            jids = iss.get("jointIds", [])
            tids = iss.get("tubeIds", [])
            print(f"  [{sev}] {code}: {msg} | joints={jids} tubes={tids}")
    else:
        print("\nIssues: NONE (0 errors, 0 warnings, 0 info!)")
    print("=" * 72)


def download_file(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "sloth-kart-mcp-client/1.0"})
    with urllib.request.urlopen(req, timeout=240) as resp:
        data = resp.read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    print(f"Downloaded {dest} ({len(data):,} bytes)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Review or publish Sloth-Kart frame to OSH Cut.")
    parser.add_argument("--wheelbase-length", type=float, default=64.0)
    parser.add_argument("--wheelbase-width", type=float, default=50.0)
    parser.add_argument("--material", choices=list(MATERIAL_PRESETS), default="4130")
    parser.add_argument("--no-roll-cage", action="store_true")
    parser.add_argument("--no-sidepods", action="store_true")
    parser.add_argument("--with-belly-pan", action="store_true")
    parser.add_argument("--name", default="")
    parser.add_argument("--out-dir", type=Path, default=Path("build"))
    parser.add_argument("--publish", action="store_true", help="Save to OSH Cut Tube Designer and print editorUrl")
    parser.add_argument("--update-id", default="", help="Update an existing saved OSH Cut design id")
    parser.add_argument("--download-step", action="store_true", help="Download assembly STEP and parts.zip after publishing")
    args = parser.parse_args()

    cfg = FrameConfig(
        wheelbase_length=args.wheelbase_length,
        wheelbase_width=args.wheelbase_width,
        material=args.material,
        include_roll_cage=not args.no_roll_cage,
        include_sidepods=not args.no_sidepods,
        include_belly_pan=args.with_belly_pan,
        name=args.name,
    )
    design, meta = build_frame(cfg)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    tag = f"wb{cfg.wheelbase_length:g}x{cfg.wheelbase_width:g}_{cfg.material}"
    if not cfg.include_roll_cage:
        tag += "_nocage"
    design_path = args.out_dir / f"sloth_kart_{tag}.json"
    design_path.write_text(json.dumps(design, indent=2), encoding="utf-8")

    print(f"Running OSH Cut review_tube_design for {design['name']}...")
    jmes = (
        "{name: name, ok: ok, counts: counts, bounds: bounds, "
        "totalWeight: totalWeight, totalStockLength: totalStockLength, "
        "issues: issues, "
        "weldments: weldments[].{name: name, count: count, weight: weight, size: size, kitCount: length(kit)}, "
        "bolted: bolted, "
        "partCount: length(parts), flangeCount: length(flanges), coverCount: length(covers), bomCount: length(bom)}"
    )
    review = call_tool("review_tube_design", {"design": design, "jmespath": jmes})
    review_path = args.out_dir / f"review_{tag}.json"
    review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
    print_review_summary(review)

    if args.publish or args.update_id:
        if not review.get("ok"):
            print("Refusing to publish: review has errors!", file=sys.stderr)
            sys.exit(2)
        if args.update_id:
            existing = call_tool("get_tube_design", {"id": args.update_id, "jmespath": "{id: id, revision: revision}"})
            base_rev = existing["revision"]
            saved = call_tool("update_tube_design", {"id": args.update_id, "baseRevision": base_rev, "design": design})
        else:
            saved = call_tool("create_tube_design", {"design": design})
        saved_path = args.out_dir / f"published_{tag}.json"
        saved_path.write_text(json.dumps(saved, indent=2), encoding="utf-8")
        print(f"\nPublished to OSH Cut Tube Designer!")
        print(f"  ID:         {saved.get('id')}")
        print(f"  Revision:   {saved.get('revision')}")
        print(f"  Editor URL: {saved.get('editorUrl')}")

        if args.download_step and saved.get("id"):
            did = saved["id"]
            download_file(f"{API_BASE}/api/tube-designer/designs/{did}/step", args.out_dir / f"sloth_kart_{tag}_assembly.step")
            download_file(f"{API_BASE}/api/tube-designer/designs/{did}/parts.zip", args.out_dir / f"sloth_kart_{tag}_parts.zip")


if __name__ == "__main__":
    main()
