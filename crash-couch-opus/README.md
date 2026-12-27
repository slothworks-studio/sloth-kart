# Crash Couch — single C-track, 3-DOF (Opus clean-room design)

This is an independent second design of the *Expanse*-style motion crash couch. It was built from the written requirements alone, in its own folder, without reusing files or code from `../crash-couch/`. Everything here is solid parametric CAD (OpenCascade via `build123d`), with no OSH Cut tooling.

![Ingress pose](output/renders/viewer_ingress_p15.png)

| | |
|---|---|
| ![Banked roll](output/renders/viewer_bank_p60_r150.png) | ![Head-down dive](output/renders/viewer_dive_p112_r60.png) |

## How it moves

| Axis | What moves | Range | Drive |
|---|---|---|---|
| **Yaw** | Turntable on a ~26" external-gear slewing ring | continuous 360° (pancake slip ring) | 2 kW servo + 20:1 planetary, pinion on the stationary ring gear |
| **Pitch** | The **single curved C-track I-beam** slides through a roller carriage at the rear of the turntable. The chair swings about the arc centre **C**, which sits near the rider's centre of gravity. | **15°** (walk-in, near-vertical) → 49° zero-G → 90° flat → **115° (25° head-down)** | 2 kW servo + 30:1 planetary, #80 sprocket on a #80 chain laid along the outer flange as a curved rack |
| **Roll** | The seat cradle turns on the **head–foot trunnion axis**. The track's ends become yokes that carry the two trunnion bearings. | **0–180°, 90° = seated** | 750 W servo on the seat cradle, belt-driven around a fixed 72T pulley (4:1 × 10:1) |

Pitch is the angle of the trunnion axis from vertical. At 15° the rider stands in a perched, almost-upright posture, with the footrest about 13" off the floor and two-tier steps on each side.

### Key geometry (all parametric in `cad/params.py`)
- **Track:** one fabricated curved I-beam. Centreline R37.0", inner race R34.0", outer race R40.0", 143° arc, 5" × 5/8" rolled flat-bar flanges on a 1/2" waterjet web. The flange faces are the roller races.
- **Pitch centre C:** on the yaw axis, 45.8" above the floor. The roll axis runs 12" in front of C.
- **Trunnion span:** 81" (±40.5"). This fits a 6'0" rider in zero-G, with ±1" of seat slide for different heights and pitch balance.
- **Yokes:** the track ends bolt to transverse spreaders. Arm plates at |y| = 17.5" sit outside the seat's roll-swept radius and carry a crossbar and bearing housing on the axis. Bearings are a 7211 DB pair at the head (locating) and a 6211 at the foot (floating). The stub shafts are hollow, with a 1.375" bore for the seat wiring.
- **Envelope:** maximum height 91.5" (fits under an 8 ft ceiling with 4.5" to spare). Swing radius 49.1", so keep a 9 ft circle clear.

## Verification (`cad/verify.py`)
The script samples ~30 k points on every part surface and sweeps pitch 15–115° (2.5° steps) × roll 0–180° (10° steps) using KD-tree clearance checks. The reference occupant and controls are included in the sweep.

- **Every pitch allows the full 0–180° roll** with at least 0.25" clearance. Contacts that happen by design are excluded: rollers on the races, the sprocket on the chain, the belt on the pulley, and shafts in their bearings.
- The tightest gaps are 0.32" (fairing to guide roller) and 0.30" (roll belt to head yoke).
- **Masses (est.):** 711 lb moving at pitch (including a 250 lb rider), about 1,500 lb for the whole machine. The 3/4" steel floor plate alone is about 300 lb, which helps it act as ballast.
- **Servo check** (static load plus 2 rad/s² of cue acceleration): pitch needs 37 N·m at the sprocket (1.3 N·m at the motor), roll 0.9 N·m, yaw 3.2 N·m. The specified servos have about 2–5× margin. **All three must have spring-applied holding brakes.**

## Deliverables (`output/`)
| Path | What |
|---|---|
| `motion_viewer.html` | Offline WebGL2 viewer. Open it in any browser to drive yaw, pitch and roll, use pose presets or the demo, explode the assembly and inspect parts. It enforces the verified roll limits. |
| `step/cc-*.step` | **One STEP per part** (mm), modelled in its joint frame. Use these for CAM or your own drawings. |
| `assemblies/assembly_*.step` | Full assembly posed at ingress, zero-G, flat, head-down and banked. |
| `stl/cc-*.stl` | Meshes for printing fit-check parts or rendering. |
| `dxf/cc-*_N.dxf` | True-size flat patterns (inches): track web (exact arcs), carriage cheeks, yoke arms and crossbars, deck, floor plate, cradle end plates. |
| `drawings/crash_couch_drawings.pdf` | 32-sheet ANSI-B set: 2 general-arrangement sheets plus one sheet per part (third-angle HLR views, isometric, overall dimensions, title block). |
| `bom.csv` | Part, qty, make/buy, material, process, estimated mass, envelope, file links. |
| `manifest.json` | Joint definitions and frames. Use it to rebuild the motion in Fusion 360 or SolidWorks. |
| `verification.json` | The full clearance sweep, roll-limit table, mass properties and load curve. |

### Recreating the joints in your CAD
1. **Yaw:** revolute about world Z through the origin.
2. **Pitch:** revolute about world Y through C = (0, 0, 45.8") in the yaw frame.
3. **Roll:** revolute about the pitch-frame Z' axis through x' = 12".

The STEP parts for each group are already modelled in that group's frame, so placing them at the origin of their frame assembles the machine at yaw 0, pitch 0, roll 90.

## Seat, controls and bodywork
- **Universal seat interface:** 4 × 3/8" quick-release receivers on a 12.0" × 13.0" pattern on the seat cradle crossbars. The faceted zero-G bucket (`CC-430`) is optional. Any sourced seat with a matching adapter drops in, including a racing bucket or a motorcycle saddle for lean simulation.
- **Adjustable neck support (`CC-440`):** hangs from the cradle, not the seat, so it works with any seat. It has 5" of height travel, 1.5" fore-aft, and side wings to hold the head during roll.
- **Armrests (`CC-450/451`):** forearm pads ending in UHK60 half decks at the hands. The throttle shelf is outboard on the left and the joystick shelf is outboard on the right. The patterns are slotted, so drill an adapter to suit your devices.
- **Removable direct-drive wheel arch (`CC-460`):** pins off for ingress or for flight/moto use.
- **Body mounts:** M8 points at every deck facet corner, fairing tabs along both track flanges, and the cradle rails as anchors for a fibreglass or sheet-metal shell. The stealth-faceted track fairings (`CC-303`) are flat trapezoids with one bend each.

## Manufacturing notes
- **Track:** waterjet the web in one piece (fits a 5×10 sheet). Roll the flanges the "easy way" to R34/R40, weld, stress-relieve, then skim the flange faces true to ±0.010". The carriage's inner roller axles use eccentric bushings to preload the track.
- **Yokes:** waterjet 6061 plates, bolted and dowelled (no aluminium welding). Bore the two housings coaxial (within 0.005") with the yokes mounted on the track.
- **Carriage:** line-bore the four axle holes and the sprocket bore after welding.
- **Safety (not optional):** add hard stops on all three axes, holding brakes, a seat-belt interlock, a hand E-stop, and soft limits in the motion controller matching `verification.json`. This is a powered machine that holds a person upside-down.

## Rebuild
```bash
# from the repo root (Python 3.12 venv)
uv venv .venv --python 3.12 && uv pip install --python .venv/bin/python -r crash-couch-opus/requirements.txt
cd crash-couch-opus/cad
../../.venv/bin/python run_all.py          # params -> verify -> STEP/STL/DXF/BOM -> viewer -> drawings
```
Change any number in `params.py` (occupant size, track radius, pitch range, yoke width, and so on) and rerun. The clearance sweep tells you whether the change still works.
