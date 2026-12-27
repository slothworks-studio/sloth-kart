# SlothWorks Studio — Open-Source Stealth Hardware Suite

Parametric hardware designs sharing an angular **F-117 Nighthawk / Stealth Fighter** faceted design language across every project, combining **OpenCascade B-Rep 3D Solid CAD (`build123d`)** with **OSH Cut CNC Tube Bending, Laser Tube Cutting & Sheet Metal** tooling.

All projects share common utilities in [`shared/`](shared/) and are released under the permissive [MIT License](LICENSE) (credit **SlothWorks Studio**, modify, machine, and build freely).

## Projects

| Folder | Project | Architecture & Deliverables | Links |
| --- | --- | --- | --- |
| [`crash-couch/`](crash-couch/) | **3-DOF Curved C-Track Expanse Crash Couch** | Full **OpenCascade 3D Solid CAD** (19 machinable `.step` parts + 5 multi-pose `.step` assemblies), single curved I-beam C-track (`12°` Ingress → `50°` Zero-G → `90°` Horizontal → `-25°` Negative), `360°` yaw slewing base, belt-driven `180°` hollow-shaft trunnion roll, 6'0" stealth Zero-G bucket + adjustable neck support, UHK60 + HOTAS armrests, removable FFB steering arch, machine-shop blueprints & offline interactive 3D WebGL Motion Simulator | [CAD Docs & Renders](crash-couch/README.md) · [Interactive 3D Motion Viewer](crash-couch/output/motion_viewer.html) |
| [`crash-couch-opus/`](crash-couch-opus/) | **Crash Couch — independent clean-room design (Opus)** | Second, independent take built from the requirements only. Single fabricated curved I-beam C-track (pitch 15° walk-in → 115° / 25° head-down), roll-axis yokes with hollow trunnions, belt-driven 0–180° roll, slewing-ring 360° yaw. 30 STEP parts + 5 posed assemblies, DXF flats, 32-sheet drawing PDF, BOM, clearance-verified motion envelope, offline WebGL viewer | [Docs](crash-couch-opus/README.md) · [Motion Viewer](crash-couch-opus/output/motion_viewer.html) · [Drawings PDF](crash-couch-opus/output/drawings/crash_couch_drawings.pdf) |
| [`sloth-kart/`](sloth-kart/) | **Modular Stealth Go-Kart Frame** | Parametric (`wheelbase_length` × `wheelbase_width`) 4130 chromoly dirt/asphalt chassis designed for angular stealth bodywork, removable 6-pt roll cage, bolt-on gas/EV motor bay, zero-G to upright seating, dual battery sidepods (`0 errors, 0 warnings`) | [Docs](sloth-kart/README.md) · [OSH Cut 3D Tube Designer](https://app.oshcut.com/tube-designer/?design=0e8f3f3a-c4a1-40a8-8cec-5fdeef938d66) |
| [`stealth-ev/`](stealth-ev/) | **Full-Canopy Stealth EV (Paved & Dirt)** | Low-slung F-117 / Tesla Roadster faceted single-seat electric vehicle with full hinged fighter-jet canopy, 9 native OSH Cut stealth sheet-metal body covers, integrated front/rear coilover shock towers & independent suspension, and direct Crash-Couch quick-swap seat compatibility (`0 errors, 0 warnings`) | [Docs](stealth-ev/README.md) · [Paved OSH Cut](https://app.oshcut.com/tube-designer/?design=888da9a2-a622-433a-8e4f-42796b8e4690) · [Dirt OSH Cut](https://app.oshcut.com/tube-designer/?design=f6c33f13-0378-4caa-ac53-652abd5c5b3f) |

## Shared Utilities (`shared/`)

- [`shared/oshcut_mcp.py`](shared/oshcut_mcp.py) — Zero-dependency Python client for `https://app.oshcut.com/api/mcp`.
- [`shared/design_builder.py`](shared/design_builder.py) — Parametric OSH Cut Tube Assembly Designer graph builder with verified steel profiles, auto-tab solver, and stealth sheet-metal `cover()` support.
- [`shared/blueprint.py`](shared/blueprint.py) — 4-view orthographic + isometric SVG/PNG blueprint renderer.
- [`shared/sheet_metal.py`](shared/sheet_metal.py) — Zero-dependency R12 ASCII DXF writer for laser-cut steel/aluminum adapter plates.

## License

Released under the [MIT License](LICENSE) — Copyright (c) 2026 SlothWorks Studio (`slothworks-studio`). Feel free to use, modify, fabricate, and share with attribution.
