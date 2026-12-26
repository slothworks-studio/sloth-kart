#!/usr/bin/env python3
"""Minimal zero-dependency client for OSH Cut's hosted MCP server (Tube Designer + Sheet Metal)."""

from __future__ import annotations

import argparse
import base64
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

MCP_URL = "https://app.oshcut.com/api/mcp"
API_BASE = "https://app.oshcut.com"

REVIEW_SUMMARY_JMES = (
    "{name: name, ok: ok, counts: counts, bounds: bounds, "
    "totalWeight: totalWeight, totalStockLength: totalStockLength, "
    "issues: issues, "
    "weldments: weldments[].{name: name, count: count, weight: weight, size: size, kitCount: length(kit)}, "
    "bolted: bolted, "
    "covers: covers[].{name: name, area: area, size: size, weight: weight, materialCode: materialCode, thickness: thickness}, "
    "partCount: length(parts), flangeCount: length(flanges), coverCount: length(covers), bomCount: length(bom)}"
)


def mcp_request(method: str, params: dict[str, Any] | None = None, req_id: int = 1) -> dict[str, Any]:
    payload = {
        "jsonrpc": "2.0",
        "id": req_id,
        "method": method,
        "params": params or {},
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        MCP_URL,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": "slothworks-oshcut-client/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from OSH Cut MCP: {body}") from exc

    raw_stripped = raw.strip()
    if raw_stripped.startswith("{"):
        msg = json.loads(raw_stripped)
    else:
        msg = None
        for line in raw.splitlines():
            if line.startswith("data: "):
                msg = json.loads(line[6:])
        if msg is None:
            raise RuntimeError(f"Unexpected MCP response format:\n{raw[:1000]}")

    if "error" in msg:
        raise RuntimeError(f"MCP error: {json.dumps(msg['error'], indent=2)}")
    return msg["result"]


def call_tool(name: str, arguments: dict[str, Any] | None = None) -> Any:
    result = mcp_request("tools/call", {"name": name, "arguments": arguments or {}})
    if result.get("isError"):
        texts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
        raise RuntimeError(f"OSH Cut tool '{name}' returned error:\n" + "\n".join(texts))
    if "structuredContent" in result and result["structuredContent"] is not None:
        return result["structuredContent"]
    texts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
    combined = "\n".join(texts)
    try:
        return json.loads(combined)
    except json.JSONDecodeError:
        return combined


def review_tube_design(design: dict[str, Any]) -> dict[str, Any]:
    return call_tool("review_tube_design", {"design": design, "jmespath": REVIEW_SUMMARY_JMES})


def publish_tube_design(design: dict[str, Any], update_id: str = "") -> dict[str, Any]:
    if update_id:
        existing = call_tool("get_tube_design", {"id": update_id, "jmespath": "{id: id, revision: revision}"})
        return call_tool(
            "update_tube_design",
            {"id": update_id, "baseRevision": existing["revision"], "design": design},
        )
    return call_tool("create_tube_design", {"design": design})


def check_sheet_dxf(path: Path, material_sheet_id: int) -> dict[str, Any]:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return call_tool(
        "check_manufacturability",
        {
            "materialId": material_sheet_id,
            "summary": True,
            "units": "in",
            "file": {"filename": path.name, "content_base64": b64},
        },
    )


def print_review_summary(rev: dict[str, Any]) -> None:
    print("=" * 74)
    print(f"Design:   {rev.get('name')}")
    print(f"OK:       {rev.get('ok')}   Counts: {rev.get('counts')}")
    bounds = rev.get("bounds", {})
    if bounds and bounds.get("size"):
        sz = bounds["size"]
        print(f"Bounds:   X={sz[0]:.2f}\"  Y={sz[1]:.2f}\"  Z={sz[2]:.2f}\"")
    stock = rev.get("totalStockLength", 0) or 0
    print(f"Weight:   {rev.get('totalWeight', 0):.1f} lb   Stock length: {stock:.1f}\" ({stock / 12:.1f} ft)")
    p_cnt = rev.get("partCount", 0)
    f_cnt = rev.get("flangeCount", 0)
    c_cnt = rev.get("coverCount", 0)
    b_cnt = rev.get("bomCount", 0)
    print(f"Parts:    {p_cnt} tubes, {f_cnt} flanges, {c_cnt} stealth sheet covers, {b_cnt} unique BOM lines")
    print(f"Weldments ({len(rev.get('weldments', []))}):")
    for w in rev.get("weldments", []):
        wsz = w.get("size", [0, 0, 0])
        print(f"  - {w['name']} (x{w['count']}): {w['weight']:.1f} lb, {wsz[0]:.1f}\"x{wsz[1]:.1f}\"x{wsz[2]:.1f}\", {w.get('kitCount', 0)} kit items")
    if rev.get("covers"):
        print(f"Sheet Metal Covers ({len(rev['covers'])}):")
        for c in rev["covers"]:
            csz = c.get("size", [0, 0])
            print(f"  - {c['name']}: {c.get('materialCode')} t={c.get('thickness')}\" ({csz[0]:.1f}\"x{csz[1]:.1f}\", {c.get('weight', 0):.1f} lb)")
    print(f"Bolted joints: {len(rev.get('bolted', []))}")
    for bj in rev.get("bolted", []):
        sides = " <-> ".join(f"{s['weldment']}:{s['flange']}" for s in bj.get("sides", []))
        print(f"  - {bj.get('jointId')}: {sides} ({bj.get('holes')} bolts)")
    issues = rev.get("issues", [])
    if issues:
        print(f"\nIssues ({len(issues)}):")
        for iss in issues:
            print(f"  [{iss.get('severity', '?').upper()}] {iss.get('code')}: {iss.get('message')} | joints={iss.get('jointIds')} tubes={iss.get('tubeIds')}")
    else:
        print("\nIssues: NONE (0 errors, 0 warnings, 0 info!)")
    print("=" * 74)


def main() -> None:
    parser = argparse.ArgumentParser(description="Call an OSH Cut MCP tool.")
    parser.add_argument("tool", help="MCP tool name")
    parser.add_argument("--args", default="{}", help="JSON arguments string")
    parser.add_argument("--args-file", type=Path, help="JSON arguments file")
    parser.add_argument("--out", type=Path, help="Optional output file")
    args = parser.parse_args()
    tool_args = json.loads(args.args_file.read_text(encoding="utf-8")) if args.args_file else json.loads(args.args)
    res = call_tool(args.tool, tool_args)
    rendered = res if isinstance(res, str) else json.dumps(res, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
        print(f"Wrote {len(rendered)} chars to {args.out}")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
