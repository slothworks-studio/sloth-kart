# Sloth-Kart Modular CNC-Bent Tube Go-Kart Frame

Parametric 3D tube-frame generator designed natively for **OSH Cut's CNC Tube Bending + Laser Tube Cutting** platform (`https://app.oshcut.com/tube-designer/` and `https://app.oshcut.com/api/mcp`).

- **Live OSH Cut 3D Tube Designer (Revision 4, 64" × 50" 4130 Chromoly):** https://app.oshcut.com/tube-designer/?design=0e8f3f3a-c4a1-40a8-8cec-5fdeef938d66
- **DFM Status:** `0 errors, 0 warnings, 0 info` (`125.5 lb` total: `101.4 lb` Main Chassis + `24.1 lb` Removable Roll Cage)

![Sloth-Kart 4-View Parametric Blueprint](build/sloth_kart_64x50_blueprint.png)

Every tube joint is laser-coped (fishmouthed) with self-fixturing tabs-and-slots where perpendicular, all bent rails use OSH Cut's verified rotary-draw bend tooling, and every subsystem bolts onto welded laser-cut steel flanges so the chassis stays consistent across gas, electric, asphalt, and dirt-track configurations.

## Core Parameters

| Parameter | CLI Flag | Default | Supported Range | Behavior |
| --- | --- | --- | --- | --- |
| `wheelbase_length` | `--wheelbase-length` | `64.0"` | `54.0"` – `80.0"` | Scales cockpit & sidepod length while preserving rear motor bay & front suspension bulkhead geometry |
| `wheelbase_width` | `--wheelbase-width` | `50.0"` | `40.0"` – `64.0"` | Scales front bulkhead width & sidepod battery-bay outreach while preserving dirt-tire steering/bump clearance |
| `material` | `--material` | `4130` | `4130`, `1020_dom`, `a513` | Selects OSH Cut bendable round tube catalog profiles & matching die radii |
| `include_roll_cage` | `--no-roll-cage` | `True` | toggle | Includes or omits the separate bolt-on 6-point roll cage weldment (chassis retains all 6 base flanges) |
| `include_sidepods` | `--no-sidepods` | `True` | toggle | Includes or omits dual CNC-bent side battery pods / closed-wheel nerf rails |
| `include_belly_pan` | `--with-belly-pan` | `False` | toggle | Optional laser-cut 0.120" steel floor skid plate cover |

## Coordinate System (OSH Cut Standard — Inches, Z-Up)

- **`+X` Forward**: `X = 0.0"` is the rear axle centerline; `X = wheelbase_length` is the front axle centerline.
- **`+Y` Left / `-Y` Right**: `Y = 0.0"` is chassis centerline.
- **`+Z` Up**: `Z = 0.0"` is the bottom outer surface of the lower main rails (`z_low = 0.625"` centerline for `1.25"` OD primary tube).

## Modular Bolt-On Interfaces

All bolt-on interfaces use welded laser-cut A36 HRPO steel flanges (`0.188"` structural / `0.120"` light) with self-fixturing tabs:

1. **Rear Motor Bay (Electric or Gas)** — `4 × 3/8"` coplanar upward-facing flanges at `Z = 3.375"`, `Y = ±6.5"`, `X = -4.1"` and `+3.8"` (`18.75"` clear inner bay width × `19.5"` length). Bolt on any custom laser-cut motor adapter plate.
2. **Independent Suspension (All 4 Corners, Adjustable)** — `8 × 5/16"` outboard-facing flanges (upper & lower at both front and rear axle bulkheads) for bolting multi-hole adjustable A-arm clevis and coilover rocker brackets (swap between low asphalt and high-travel wide-tire dirt setups).
3. **Modular Steering (Drive-by-Wire or Mechanical)** — `1 × 5/16"` centered dash-hoop flange (`Y = 0`) for either a mechanical steering column bearing block or DBW torque-feedback helm unit, plus `2 × 5/16"` lower front crossmember flanges (`Y = ±3.5"`) for either a mechanical rack-and-pinion or steer-by-wire linear actuator, with a clear center shaft tunnel.
4. **Configurable F1 Zero-G to Upright Seating** — `4 × 5/16"` coplanar upward-facing flanges (`0.188"` A36 HRPO) on twin longitudinal seat sub-rails (`Y = ±6.0"`, `Z = 3.375"`) plus a rearward-sloped firewall diagonal and upper harness bar, accommodating reclined zero-G or upright custom-molded single-driver seats and adjustable driver heights (`61"` firewall-to-nose legroom on `64"` wheelbase).
5. **Removable 6-Point Dirt-Track Roll Cage** — Separate `"Removable Roll Cage"` weldment mated to `"Main Chassis"` via `6 × 4-bolt (5/16")` flange pairs (2 A-pillar, 2 main hoop, 2 rear tail downbars).
6. **Closed-Wheel Side Battery Pods** — CNC-bent upper & lower `1.0"` sidepod crash rails cradling symmetric left/right battery bays (`~6.9" × 26.5" × 9"` each on `64" × 50"`) directly beside the driver for low-CG 50/50 weight distribution and closed-wheel bodywork mounting, staying strictly inside the dirt-tire swing envelopes.

## Usage

```bash
# Generate JSON only (no network)
python3 generate_frame.py --wheelbase-length 64 --wheelbase-width 50

# Review DFM live against OSH Cut's OpenCascade solver (no saved design)
python3 oshcut_workflow.py --wheelbase-length 64 --wheelbase-width 50 --material 4130

# Publish a variant to OSH Cut Tube Designer (returns clickable editorUrl for instant quoting)
# and download full assembly STEP + individual manufacturing part STEPs
python3 oshcut_workflow.py --wheelbase-length 64 --wheelbase-width 50 --publish --download-step

# Try other variants
python3 oshcut_workflow.py --wheelbase-length 58 --wheelbase-width 44 --material 4130
python3 oshcut_workflow.py --wheelbase-length 72 --wheelbase-width 58 --material 1020_dom
python3 oshcut_workflow.py --wheelbase-length 64 --wheelbase-width 50 --no-roll-cage
```

## Project Files

- `generate_frame.py` — Parametric chassis generator outputting OSH Cut Tube Designer shorthand JSON.
- `oshcut_mcp.py` — Zero-dependency Python client for `https://app.oshcut.com/api/mcp`.
- `oshcut_workflow.py` — End-to-end review, publish, and STEP export workflow.
- `build/` — Generated design JSONs, OSH Cut DFM reviews, published design receipts, and downloaded STEP files.
