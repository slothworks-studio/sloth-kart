#!/usr/bin/env python3
"""Generate OSH Cut laser-cut steel adapter plates (DXF, inches) for the 3-DOF Crash Couch.

Generates:
1. uhk60_hotas_left_plate.dxf   — Left armrest combo plate: UHK60 Left Half (M4) + Warthog/X56 Throttle
2. uhk60_hotas_right_plate.dxf  — Right armrest combo plate: UHK60 Right Half (M4) + Warthog/X56/T16000M Stick
3. ffb_wheel_deck_plate.dxf     — Direct-Drive FFB steering wheelbase adapter plate (Fanatec/Moza/Simucube/G Pro)
4. servo_130mm_adapter_plate.dxf — Heavy 0.250" industrial AC servo / gearbox mount plate with cable pass-through
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.sheet_metal import SimpleDXF


def build_all_plates(out_dir: Path) -> list[tuple[Path, int, str]]:
    """Build all Crash Couch laser-cut DXF adapter plates and return [(path, sheet_id, desc), ...]."""
    out_dir.mkdir(parents=True, exist_ok=True)
    results: list[tuple[Path, int, str]] = []

    # Common 1.0" tube 5/16" OSH Cut armrest flange bolt circle (~2.875" BC, 4x 0.344" holes)
    ARM_BC = 2.875
    ARM_BOLT = 0.344
    M4_CLR = 0.177    # 4.5 mm clearance for M4 screws (UHK60 & Warthog)
    M6_CLR = 0.260    # 6.6 mm clearance for M6 / 1/4" screws (X56, T16000M, DD wheelbases)

    # 1. Left Armrest Combo Plate: UHK60 Left Half + HOTAS Throttle (0.120" A36 HRPO, sheetId=4)
    dxf_l = SimpleDXF()
    # Stealth chamfered polygon: 7.5" wide x 12.5" long (forward = +Y)
    dxf_l.add_chamfered_rect(0.0, 0.0, 7.5, 12.5, chamfer=0.9)
    # Center 4-bolt attachment to armrest tube flange
    dxf_l.add_bolt_circle(0.0, 0.0, ARM_BC, 4, ARM_BOLT, start_angle_deg=45.0)
    # Forward zone (cy = +3.1"): UHK60 Left Half (5.31" W x 5.20" D -> 4x M4 mounting inserts inset ~0.6")
    dxf_l.add_rect_holes(0.0, 3.1, 4.10, 4.00, M4_CLR)
    # Full-span HOTAS Throttle patterns (Thrustmaster Warthog 4.33"x10.16" M4 + Logitech X56 6.46"x8.03" M6)
    dxf_l.add_rect_holes(0.0, -0.4, 4.33, 10.16, M4_CLR)
    dxf_l.add_rect_holes(0.0, -0.4, 6.46, 8.03, M6_CLR)
    # Rear cable pass-through slot/hole for UHK60 TRRS/USB + throttle cable
    dxf_l.add_circle(0.0, -4.6, 0.75)
    p_l = dxf_l.save(out_dir / "uhk60_hotas_left_plate.dxf")
    results.append((p_l, 4, "Left Armrest UHK60 + Throttle Combo Plate (0.120\" A36)"))

    # 2. Right Armrest Combo Plate: UHK60 Right Half + HOTAS Joystick (0.120" A36 HRPO, sheetId=4)
    dxf_r = SimpleDXF()
    dxf_r.add_chamfered_rect(0.0, 0.0, 8.25, 13.5, chamfer=0.9)
    dxf_r.add_bolt_circle(0.0, 0.0, ARM_BC, 4, ARM_BOLT, start_angle_deg=45.0)
    # UHK60 Right Half (6.06" W x 5.20" D -> 4x M4 inserts cleanly in forward zone cy = +3.6")
    dxf_r.add_rect_holes(0.0, 3.6, 4.85, 4.00, M4_CLR)
    # Thrustmaster Warthog Joystick (2.37"x2.37" M4 square, cleanly aft of center flange at cy = -3.1")
    dxf_r.add_rect_holes(0.0, -3.1, 2.37, 2.37, M4_CLR)
    # Thrustmaster T.16000M Joystick (2x M6 holes spanning 6.17" along Y, centered at cy = -2.8")
    dxf_r.add_circle(0.0, -2.8 - 3.085, M6_CLR)
    dxf_r.add_circle(0.0, -2.8 + 3.085, M6_CLR)
    # Logitech X56 Joystick (6.46"x8.03" M6)
    dxf_r.add_rect_holes(0.0, -0.8, 6.46, 8.03, M6_CLR)
    # Cable pass-through hole
    dxf_r.add_circle(0.0, -5.2, 0.75)
    p_r = dxf_r.save(out_dir / "uhk60_hotas_right_plate.dxf")
    results.append((p_r, 4, "Right Armrest UHK60 + Joystick Combo Plate (0.120\" A36)"))

    # 3. Direct-Drive Force-Feedback Wheelbase Deck Plate (0.188" A36 HRPO, sheetId=41)
    dxf_w = SimpleDXF()
    dxf_w.add_chamfered_rect(0.0, 0.0, 8.5, 8.5, chamfer=0.8)
    # Center 4-bolt attachment to FFB bridge 3/8" flange (~3.375" BC -> holes at +/-1.193, +/-1.193)
    dxf_w.add_bolt_circle(0.0, 0.0, 3.375, 4, 0.406, start_angle_deg=45.0)
    # Universal Fanatec / Moza / Logitech G Pro bottom-mount 4-hole rect (M6, offset +0.85" Y for wide web clearance!)
    dxf_w.add_rect_holes(0.0, 0.85, 3.09, 2.60, M6_CLR)
    # Front-mount 145mm M8 Simucube / MiGE flange pattern
    dxf_w.add_rect_holes(0.0, 0.0, 5.75, 5.75, 0.344)
    # Center shaft / cable clearance hole
    dxf_w.add_circle(0.0, 0.0, 1.50)
    p_w = dxf_w.save(out_dir / "ffb_wheel_deck_plate.dxf")
    results.append((p_w, 41, "Direct-Drive FFB Steering Wheelbase Deck (0.188\" A36)"))

    # 4. Heavy Industrial 130mm AC Servo / Planetary Gearbox Mount Plate (0.250" A36 HRPO, sheetId=6)
    dxf_s = SimpleDXF()
    dxf_s.add_chamfered_rect(0.0, 0.0, 8.0, 8.0, chamfer=1.0)
    # Center pilot bore for 110mm servo spigot (4.331" dia)
    dxf_s.add_circle(0.0, 0.0, 4.335)
    # 130mm industrial AC servo bolt circle (145mm = 5.709" BC, 4x M8 / 0.354")
    dxf_s.add_bolt_circle(0.0, 0.0, 5.709, 4, 0.354, start_angle_deg=45.0)
    # Outer chassis attachment holes (4x 1/2" bolts on 6.75" square -> clears servo body!)
    dxf_s.add_rect_holes(0.0, 0.0, 6.25, 6.25, 0.531)
    p_s = dxf_s.save(out_dir / "servo_130mm_adapter_plate.dxf")
    results.append((p_s, 6, "130mm AC Servo / Gearbox Adapter Plate (0.250\" A36)"))

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate OSH Cut laser-cut DXF adapter plates for Crash Couch.")
    parser.add_argument("--out-dir", type=Path, default=Path("build/plates"))
    args = parser.parse_args()
    for p, sid, desc in build_all_plates(args.out_dir):
        print(f"Wrote {p} (OSH Cut sheetId={sid}): {desc}")


if __name__ == "__main__":
    main()
