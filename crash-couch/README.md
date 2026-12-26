# SlothWorks Stealth 3-DOF Curved C-Track Crash Couch (Full Solid CAD)

True parametric **OpenCascade B-Rep 3D CAD assembly** (`build123d`) of the *Expanse*-inspired **3-DOF Curved C-Track Gimbal Motion Chair** with an angular **F-117 Stealth** faceted aesthetic across all panels, cradle structures, and the Zero-G bucket shell.

Every single one of the **19 individual components** is exported as a clean, machinable/fabricatable **`.step` file** (ready for Fusion 360, SolidWorks, Mastercam, FreeCAD, or shop prints), alongside **5 multi-pose `.step` assemblies**, **dimensioned machine-shop blueprints**, and an **offline interactive 3D WebGL Motion Simulator** (`output/motion_viewer.html`).

![4-Pose 3D CAD Motion Showcase](output/renders/crash_couch_3d_poses.png)

---

## True 3-DOF Curved-Track Kinematics

1. **Axis 1 — 360° Continuous Base Swivel (Yaw, `0° – 360°`):**
   - `48"` stealth 16-sided bolted floor ring (`01_base_floor_ring.step`) + `30"` OD external-gear crossed-roller slewing ring bearing (`02_slewing_ring_bearing.step`) driven by **Servo #1 (`08_servo1_yaw_drive.step`)**, with an `11"` hollow center bore for a 360° rotary slip ring & umbilical.
2. **Axis 2 — Single Curved C-Track I-Beam Pitch (`12°` Ingress → `50°` Zero-G → `90°` Horizontal → `115° / -25°` Negative):**
   - **Hero Part (`10_curved_c_track_ibeam.step`):** A **single** constant-radius (`R_in = 38.5"`, `R_c = 41.5"`, `R_out = 44.5"`, `157°` arc) wide-flange steel I-beam (`7.5"` wide × `6.0"` deep, `0.50"` flanges/web) with 7 stealth trapezoidal lightening/cable-routing cutouts and an outer curved gear-rack spine.
   - Glides through the stationary **Roller Cradle (`06_roller_cradle_housing.step`)** on **8 crowned 3.0" OD cam-follower steel rollers** (`07_track_rollers_and_pinion.step`), driven by **Servo #2 (`09_servo2_pitch_drive.step`)**.
   - **Virtual Pitch Center (`X = 14.0"`, `Z = 51.0"`)** sits near the occupant's CG for low pitch torque; the Roller Cradle (`242° ± 8.5°`) stays **100% engaged** and **strictly collision-free between the Head & Foot Trunnion Yokes** across the full `12° – 115°` range (`+8.0°` margin at `12°` Ingress, `+5.0°` margin at `-25°` Negative Dive) while clearing an 8 ft (`96"`) ceiling (`Head Z = 79.6"` max).
3. **Axis 3 — Belt-Driven 180° Trunnion Roll (`0° – 180°`, `90°` = Normal Seated):**
   - Machined **Foot (`11_foot_trunnion_yoke.step`)** & **Head (`12_head_trunnion_yoke.step`)** radial trunnion yokes extend inward from the C-track inner flange to establish a single `62.8"` clear **Axis-3 Trunnion Line** (`28.3"` radial clearance back to the C-track for collision-free `180°` rotation).
   - **Servo #3 (`13_servo3_roll_drive.step`)** mounts directly onto the Head Trunnion Yoke (`7.5"` C-to-C) driving a **`9.0"` PD HTD-8M timing pulley** keyed onto the **hollow `2.0"` OD × `1.25"` ID steel trunnion shaft (`14_trunnion_shafts_pulley.step`)** (`3.6:1` silent zero-backlash belt reduction + hollow internal wiring pass-through!).

![Sheet 1 — 4-Pose Kinematics & Motion Envelope](output/blueprints/sheet_01_motion_envelope.png)
![Sheet 2 — Curved C-Track I-Beam Machine-Shop Blueprint](output/blueprints/sheet_02_ctrack_machining.png)

---

## Quick-Swap 6'0" Zero-G Bucket, Adjustable Neck Support & Control Mounts

- **Quick-Swap Universal Seat Cradle (`15_quick_swap_cradle_spine.step`):** Spans the Foot & Head trunnion shafts with standardized **`12.0" W × 13.0" L` (`4 × 3/8"` quick-pins)** mounting bosses — pull 4 pins to swap between the Zero-G bucket, a **motorcycle straddle saddle** (for MotoGP roll-lean simulation), a sourced racing/flight bucket, or bolt directly into the **`stealth-ev/`** vehicle.
- **Stealth F-117 Zero-G Bucket Shell (`16_stealth_zerog_bucket.step`):** Contoured Zero-G posture sized for a **6'0" (72") occupant** (21" shoulder width, raised thigh ramp, calf trough, angled footrest, stealth faceted outer bolsters + twin exterior grab handles). Usable as a folded stealth sheet-metal shell, fiberglass mold buck, or mounting reference for a sourced seat.
- **Adjustable Neck & Headrest Support (`17_adjustable_neck_support.step`):** Vertical sliding rail (`4.5"` travel + twin locking knobs) milled into the upper backrest carrying a sculpted winged stealth headrest (fits `5'6"` to `6'4"+`).
- **UHK60 + HOTAS Armrest Control Pods (`18_armrest_control_pods.step`):** Left & right stealth cantilevered armrest decks positioned at natural seated hand position with **UHK60 Split Keyboard** (Left `5.31"×5.20"` / Right `6.06"×5.20"`, 4 × M4) and **HOTAS Throttle (Left) + Joystick (Right)** mounting patterns.
- **Removable Force-Feedback Steering Wheel Bridge (`19_ffb_wheel_bridge.step`):** Quick-release stealth arch spanning both armrest pods with a heavy Direct-Drive wheelbase deck (Fanatec / Moza / Simucube / Logitech G Pro).

---

## Interactive 3D Motion Simulator & STEP Files

- **Interactive 3D Viewer (Offline WebGL):** Open [`output/motion_viewer.html`](output/motion_viewer.html) directly in any browser — drag/orbit the real 3D CAD solids, test live sliders for **Yaw (`0°–360°`)**, **C-Track Pitch (`12°–115°`)**, **Trunnion Roll (`0°–180°`)**, **Exploded View**, individual part visibility, or click **Play 3-DOF Motion Demo**.
- **Individual Machinable Part `.step` Files (`output/step/01_*.step` – `19_*.step`):** Every single component exported in its own clean CAD frame for CNC machining / CAM / shop drawings.
- **Multi-Pose Assembled `.step` Files:**
  - `output/step/assembly_ingress_12deg.step`
  - `output/step/assembly_zerog_50deg.step`
  - `output/step/assembly_horizontal_90deg.step`
  - `output/step/assembly_negative_115deg.step`
  - `output/step/assembly_banked_roll_135deg.step`
- **Laser-Cut Adapter Plate DXFs (`build/plates/*.dxf`):** OSH Cut Sheet-Metal DFM verified (`0 errors`) flat plates for UHK60 + HOTAS (L/R), Direct-Drive FFB wheelbase deck, and 130mm AC servo mount.

## Regenerating the CAD Model

```bash
# Verify 3-DOF kinematics & zero-collision assertions across 12..115 deg
.venv/bin/python crash-couch/cad/kinematics.py

# Rebuild all 19 STEP/STL parts + 5 multi-pose STEP assemblies
.venv/bin/python crash-couch/cad/build_parts.py

# Rebuild interactive 3D motion viewer, machine-shop blueprints & 4-pose renders
.venv/bin/python crash-couch/cad/build_motion_viewer.py
.venv/bin/python crash-couch/cad/build_blueprints.py
.venv/bin/python crash-couch/cad/render_3d_poses.py
```
