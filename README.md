# SlothWorks Studio — Open-Source OSH Cut Hardware Suite

Parametric CNC-bent tubing, laser-coped self-fixturing spaceframes, and faceted sheet-metal hardware engineered natively for **OSH Cut's Tube Assembly Designer** (`https://app.oshcut.com/tube-designer/`) and **OSH Cut's hosted MCP server** (`https://app.oshcut.com/api/mcp`).

All projects share common zero-dependency Python CAD/DFM/blueprint tooling in [`shared/`](shared/) and are released under the permissive [MIT License](LICENSE) (credit **SlothWorks Studio**, modify and build freely).

## Projects

| Folder | Project | Summary | Live OSH Cut 3D Tube Designer |
| --- | --- | --- | --- |
| [`sloth-kart/`](sloth-kart/) | **Modular Go-Kart Frame** | Parametric (`wheelbase_length` × `wheelbase_width`) 4130 chromoly dirt/asphalt chassis, removable 6-pt roll cage, modular gas/EV motor bay, zero-G to upright seating, dual battery sidepods (`0 errors, 0 warnings`) | [Open 64"×50" Frame](https://app.oshcut.com/tube-designer/?design=0e8f3f3a-c4a1-40a8-8cec-5fdeef938d66) |
| [`crash-couch/`](crash-couch/) | **3-DOF Expanse Motion Crash Couch** | 4-weldment 3-DOF yaw/pitch/roll gimbal chair (`14°` nearly-vertical walk-in ingress), 3 large servo mounts + hollow wiring spine, UHK60 + HOTAS armrests, removable DD FFB wheel bridge, quick-swap multi-sim seat, stealth covers + verified DXF adapter plates (`0 errors, 0 warnings`) | [Open 3-DOF Crash Couch](https://app.oshcut.com/tube-designer/?design=5d2da8b5-54e0-4f7f-bf10-61445a8d71c8) |
| [`stealth-ev/`](stealth-ev/) | **Full-Canopy Stealth EV (Paved & Dirt)** | Low-slung F-117 / Roadster faceted single-seat electric vehicle with full hinged canopy, 9 native OSH Cut stealth sheet-metal body covers, integrated front/rear shock towers & independent suspension, and direct Crash-Couch quick-swap seat compatibility (`0 errors, 0 warnings`) | [Open Paved Variant](https://app.oshcut.com/tube-designer/?design=888da9a2-a622-433a-8e4f-42796b8e4690) · [Open Dirt Variant](https://app.oshcut.com/tube-designer/?design=f6c33f13-0378-4caa-ac53-652abd5c5b3f) |

## Shared Utilities (`shared/`)

- [`shared/oshcut_mcp.py`](shared/oshcut_mcp.py) — Zero-dependency Python client for `https://app.oshcut.com/api/mcp` (`review_tube_design`, `create_tube_design`, `update_tube_design`, `check_manufacturability`).
- [`shared/design_builder.py`](shared/design_builder.py) — Parametric OSH Cut Tube Assembly Designer graph builder with verified bendable steel profiles, sheet stock constants, auto-tab angle solver, and planar sheet-metal `cover()` support.
- [`shared/blueprint.py`](shared/blueprint.py) — 4-view orthographic + isometric SVG/PNG blueprint renderer with shaded sheet-metal cover polygons and clearance ghosts.
- [`shared/sheet_metal.py`](shared/sheet_metal.py) — Zero-dependency R12 ASCII DXF writer for OSH Cut laser-cut adapter plates.

## License

Released under the [MIT License](LICENSE) — Copyright (c) 2026 SlothWorks Studio (`slothworks-studio`). Feel free to use, modify, fabricate, and share with attribution.
