# 3-DOF Expanse-Inspired Motion Crash Couch

Parametric CNC-bent steel tube & laser-cut sheet-metal **3-DOF Gimbal Motion Chair** inspired by *The Expanse* Rocinante crash couch, designed natively for **OSH Cut Tube Designer** and **OSH Cut Sheet Metal Laser Cutting**.

- **Live OSH Cut 3D Tube Designer:** https://app.oshcut.com/tube-designer/?design=5d2da8b5-54e0-4f7f-bf10-61445a8d71c8
- **Tube Assembly DFM Status:** `0 errors, 0 warnings, 0 info` (`185.5 lb` total across 4 bolt-together weldments, 97 tubes, 43 flanges, 4 stealth sheet-metal covers)
- **Laser-Cut Adapter Plates (`build/plates/*.dxf`):** All 4 plates verified `0 errors` via OSH Cut Sheet-Metal DFM (`check_manufacturability`)

![3-DOF Expanse Crash Couch Blueprint](build/crash_couch_3dof_blueprint.png)

## Key Engineering Features

1. **Nearly-Vertical Walk-In Ingress (14° Tilt):**
   - Extended `76"` C-arm backbone sweeps the upper gimbal crown forward so the Axis-3 gimbal spine sits at a comfortable **`14°` from vertical** during entry right off the twin front ingress steps (`6.5"` height, topped with `0.120"` laser-cut steel tread covers).
2. **Three Dedicated Large-Servo Drives & Hollow Wiring Routing:**
   - **Servo #1 (Axis 1 — Yaw Base):** Centered `0.250"` `1/2"`-bolt drive flange inside the `48"` octagonal floor base with open central pass-through for a hollow-bore slip ring.
   - **Servo #2 (Axis 2 — Extended C-Arm Pitch):** Heavy `0.250"` `1/2"`-bolt pitch gearbox flange on the lower C-arm knee crossbeam, with a continuous internal cable raceway running between the twin `1.5" × 0.120"` 1020 DOM C-rails.
   - **Servo #3 (Axis 3 — Roll / Rotation):** Heavy `0.250"` `3/8"`-bolt coaxial flange at the upper C-arm crown driving the `1.5" × 0.095"` hollow central roll spine (`1.31"` ID wiring bore!).
3. **Quick-Swap Multi-Sim & Vehicle Seat Interface (`12.0" × 13.0"`, `4 × 3/8"` Flanges):**
   - Standardized 4-bolt universal seat carriage lets you quickly swap between a reclined flight/space crash couch shell, a racing bucket, a **motorcycle straddle saddle** (for moto-lean roll sim!), or transfer the exact same seat directly into the **`stealth-ev`** electric vehicle!
4. **Ergonomic UHK60 + HOTAS + Direct-Drive Force-Feedback Wheel Mounts:**
   - Cantilevered left & right armrest booms topped with flat horizontal `5/16"` flanges for the included laser-cut **`uhk60_hotas_left_plate.dxf`** (UHK60 Left Half M4 + Warthog/X56 Throttle) and **`uhk60_hotas_right_plate.dxf`** (UHK60 Right Half M4 + Warthog/X56/T.16000M Joystick).
   - **Weldment 4 (`Removable FFB Wheel Bridge`):** Bolts onto 2 armrest boom flange pairs (`4` bolts per side) with a centered `3/8"` flange for **`ffb_wheel_deck_plate.dxf`** (Fanatec / Moza / Simucube / Logitech G Pro). Unbolts cleanly for ingress, flight, or motorcycle mode.
   - **Pedal / Rudder / Moto-Peg Boom:** Twin horizontal forward flanges for racing pedals, flight rudder pedals, or motorcycle footpegs.
5. **Angular Stealth Sheet-Metal Cladding + External Fiberglass Body Mount Points:**
   - Includes native OSH Cut `0.075"` faceted stealth sheet-metal shrouds on the C-arm spine, plus **6 perimeter `5/16"` body-shell mounting flanges** (2 on C-arm cheeks, 2 on lower armrest elbows, 2 on upper headrest boom) for mounting a custom fiberglass pod shell or additional folded stealth sheet-metal cowling.

## Laser-Cut OSH Cut Adapter Plates (`build/plates/`)

| File | OSH Cut Material | Purpose | DFM Status |
| --- | --- | --- | --- |
| `uhk60_hotas_left_plate.dxf` | `0.120"` A36 HRPO (`sheetId: 4`) | UHK60 Left Half (M4) + Warthog/X56 Throttle | `0 errors` |
| `uhk60_hotas_right_plate.dxf` | `0.120"` A36 HRPO (`sheetId: 4`) | UHK60 Right Half (M4) + Warthog/X56/T.16000M Stick | `0 errors` |
| `ffb_wheel_deck_plate.dxf` | `0.188"` A36 HRPO (`sheetId: 41`) | Fanatec / Moza / Simucube / G Pro DD Wheelbase | `0 errors` |
| `servo_130mm_adapter_plate.dxf` | `0.250"` A36 HRPO (`sheetId: 6`) | Industrial 130mm AC Servo / Gearbox Adapter (110mm spigot) | `0 errors` |

## Usage

```bash
# Regenerate JSON, 4-view blueprint, DXF plates, and run live OSH Cut DFM checks
python3 crash-couch/oshcut_workflow.py --check-plates

# Customize ingress angle or C-arm height and publish a new variant
python3 crash-couch/oshcut_workflow.py --c-arm-height 78 --ingress-angle 12 --publish
```
