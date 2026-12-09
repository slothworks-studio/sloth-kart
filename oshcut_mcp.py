#!/usr/bin/env python3
"""Minimal zero-dependency client for OSH Cut's hosted MCP server."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

MCP_URL = "https://app.oshcut.com/api/mcp"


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
            "User-Agent": "sloth-kart-mcp-client/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from OSH Cut MCP: {body}") from exc

    # Parse either direct JSON or text/event-stream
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
    # Prefer structuredContent if present, otherwise parse JSON text or return raw text
    if "structuredContent" in result and result["structuredContent"] is not None:
        return result["structuredContent"]
    texts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
    combined = "\n".join(texts)
    try:
        return json.loads(combined)
    except json.JSONDecodeError:
        return combined


def main() -> None:
    parser = argparse.ArgumentParser(description="Call an OSH Cut MCP tool.")
    parser.add_argument("tool", help="MCP tool name (e.g. get_tube_designer_guide)")
    parser.add_argument("--args", default="{}", help="JSON string of tool arguments")
    parser.add_argument("--args-file", type=Path, help="Path to JSON file containing tool arguments")
    parser.add_argument("--out", type=Path, help="Write response to this file instead of stdout")
    args = parser.parse_args()

    if args.args_file:
        tool_args = json.loads(args.args_file.read_text(encoding="utf-8"))
    else:
        tool_args = json.loads(args.args)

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
