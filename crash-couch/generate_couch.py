#!/usr/bin/env python3
"""Parametric 3-DOF Expanse-Inspired Motion Crash Couch Generator for OSH Cut Tube Designer.

Features:
- 4 cleanly separated bolt-together weldments:
    1. Yaw Turntable Base & Twin Ingress Steps (Servo #1 Yaw mount + hollow wiring hub)
    2. Extended C-Arm Pitch Support (Servo #2 Pitch mount + stealth sheet-metal cladding + fiberglass mount points)
    3. Roll Gimbal Spine & Quick-Swap Seat Carriage (Servo #3 Roll mount, 13.6 deg nearly-vertical ingress angle,
       universal 4-bolt quick-swap seat interface matching Stealth EV / flight / racing / moto sim,
       cantilevered L/R armrest pods for UHK60 split keyboard + HOTAS throttle/stick, pedal deck mounts,
       and perimeter fiberglass / stealth body-shell mount flanges)
    4. Removable Force-Feedback Steering Wheel Bridge (bolts across L/R armrest booms for DD wheelbases)
- Angular F-117 stealth faceted steel sheet metal covers generated natively by OSH Cut Tube Designer!

Coordinate Convention (OSH Cut standard — inches, Z-up):
  +X : Forward (direction occupant faces; X = 0 is turntable yaw centerline)
  +Y : Occupant's Left (Y = 0 is centerline)
  +Z : Up (Z = 0 is floor contact plane of base anchor flanges)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.design_builder import DesignBuilder, SHEET_STOCK, TUBE_PROFILES, pt, r3


@dataclass
class CouchConfig:
    base_radius: float = 24.0          # Heavy turntable floor ring radius (48" OD footprint)
    c_arm_height: float = 76.0         # Extended upper gimbal apex height for nearly-vertical walk-in ingress
    ingress_angle_deg: float = 14.0    # Slight angle from vertical at walk-in ingress (10..20 deg)
    include_wheel_bridge: bool = True  # Removable front Force-Feedback steering wheel bridge
    include_stealth_covers: bool = True  # Native OSH Cut faceted stealth sheet-metal body & step covers
    name: str = ""

    def validate(self) -> None:
        if not (20.0 <= self.base_radius <= 32.0):
            raise ValueError("base_radius must be 20..32 in")
        if not (68.0 <= self.c_arm_height <= 86.0):
            raise ValueError("c_arm_height must be 68..86 in")
        if not (10.0 <= self.ingress_angle_deg <= 24.0):
            raise ValueError("ingress_angle_deg must be 10..24 deg")


def build_crash_couch(cfg: CouchConfig) -> tuple[dict[str, Any], dict[str, Any]]:
    cfg.validate()

    # Heavy industrial DOM tubing for dynamic 3-DOF motion loads + hollow internal wiring routing
    HEAVY = TUBE_PROFILES["1.5x0.120_1020"]   # tubeId 222, CLR 4.5", minStraight 4.5"
    SPINE = TUBE_PROFILES["1.5x0.095_1020"]   # tubeId 221, CLR 4.5", minStraight 3.25"
    SEC   = TUBE_PROFILES["1.0x0.095_1020"]   # tubeId 228, CLR 3.0", minStraight 2.25"

    H_ID, H_CLR = HEAVY["id"], HEAVY["clr"]
    SP_ID, SP_CLR = SPINE["id"], SPINE["clr"]
    S_ID, S_CLR = SEC["id"], SEC["clr"]

    F_HVY  = SHEET_STOCK["0.250_a36"]["id"]   # 0.250" A36 for large servo & yaw/pitch structural flanges
    F_STR  = SHEET_STOCK["0.188_a36"]["id"]   # 0.188" A36 for seat, armrest, FFB wheel, shell mount flanges
    C_STEP = SHEET_STOCK["0.120_a36"]["id"]   # 0.120" A36 for ingress step tread plates
    C_SKIN = SHEET_STOCK["0.075_a36"]["id"]   # 0.075" A36 for F-117 stealth faceted C-arm cladding

    title = cfg.name or f"SlothWorks 3-DOF Expanse Crash Couch (H={cfg.c_arm_height:g}in, Ingress={cfg.ingress_angle_deg:g}deg)"
    b = DesignBuilder(title)

    W_BASE = "Yaw Turntable Base"
    W_CARM = "Extended C-Arm Pitch Spine"
    W_GIMB = "Roll Gimbal & Seat Carriage"
    W_WHL  = "Removable FFB Wheel Bridge"

    R = cfg.base_radius
    z_ring = 3.0            # Floor base octagon rail centerline (3" floor anchor stubs drop cleanly to Z = 0!)
    z_yaw_plane = 10.5      # Horizontal bolted interface plane between Yaw Base & C-Arm
    y_carm = 7.5            # Twin parallel C-arm rails (+/-7.5" = 15" center-to-center, wiring channel inside!)

    # =========================================================================
    # 1. WELDMENT 1: YAW TURNTABLE BASE, SERVO #1 HUB & TWIN INGRESS STEPS
    # =========================================================================
    # Regular 8-sided faceted steel base ring (48" across flats, mitered cleanly at 45 deg per corner)
    oct_jids: list[str] = []
    oct_tids: list[str] = []
    for i in range(8):
        ang = math.radians(22.5 + i * 45.0)
        jid = b.joint(f"base_oct_{i}", pt(R * math.cos(ang), R * math.sin(ang), z_ring))
        oct_jids.append(jid)
    for i in range(8):
        tid = b.tube(f"base_ring_{i}", oct_jids[i], oct_jids[(i + 1) % 8], H_ID, name=f"Base Ring Seg {i+1}", weldment=W_BASE)
        oct_tids.append(tid)

    # 8 Floor anchor feet dropping straight down from ring midpoints to Z = 0.0" (0.250" floor bolt flanges)
    for i in range(8):
        ang_mid = math.radians(45.0 + i * 45.0)
        r_mid = R * math.cos(math.radians(22.5))
        xm, ym = r_mid * math.cos(ang_mid), r_mid * math.sin(ang_mid)
        jf_top = b.cope(f"foot_top_{i}", oct_tids[i], point=pt(xm, ym, z_ring))
        jf_bot = b.joint(
            f"foot_bot_{i}",
            pt(xm, ym, 0.0),
            flange={"name": f"Floor Anchor Foot {i+1}", "sheet": F_HVY, "bolt": "3/8"},
            tabs=True,
        )
        b.tube(f"foot_stub_{i}", jf_top, jf_bot, S_ID, name=f"Base Anchor Foot Stub {i+1}", weldment=W_BASE)

    # Central heavy X/H turntable subframe spanning inside the octagonal ring
    # Left/right longitudinal base beams at Y = +/- y_carm (7.5")
    x_ring_at_y = math.sqrt(max(1.0, (R * math.cos(math.radians(22.5))) ** 2 - y_carm ** 2))
    # Ring seg 7 is front (+X), seg 3 is rear (-X) — both run purely in Y at X = +/- R*cos(22.5) = +/- 22.173"!
    x_front_ring = r3(R * math.cos(math.radians(22.5)))
    x_rear_ring  = r3(-x_front_ring)

    for side, s in (("L", 1.0), ("R", -1.0)):
        jb_f = b.cope(f"base_beam_f_{side}", oct_tids[7], point=pt(x_front_ring, s * y_carm, z_ring))
        jb_r = b.cope(f"base_beam_r_{side}", oct_tids[3], point=pt(x_rear_ring,  s * y_carm, z_ring))
        b.tube(f"base_beam_{side}", jb_r, jb_f, H_ID, name=f"Base Main Beam {side}", weldment=W_BASE)

    # Central Servo #1 (Yaw Drive) Cross-Bridge at X = 0.0" (elevated slightly? Keep at z_ring = 3.0", servo pedestal rises!)
    js1_L = b.cope("yaw_x_L", "base_beam_L", point=pt(0.0, y_carm, z_ring))
    js1_R = b.cope("yaw_x_R", "base_beam_R", point=pt(0.0, -y_carm, z_ring))
    b.tube("yaw_cross", js1_L, js1_R, H_ID, name="Yaw Center Crossbeam", weldment=W_BASE)

    # Servo #1 (Axis 1 — Base Yaw Servo / Slewing Drive) Vertical Mount Pedestal + 0.250" Flange at X = 0, Y = 0
    j_s1_b = b.cope("servo1_base", "yaw_cross", point=pt(0.0, 0.0, z_ring))
    j_s1_f = b.joint(
        "servo1_flange",
        pt(0.0, 0.0, z_yaw_plane - 2.0),
        flange={"name": "Servo #1 Yaw Slewing Drive Flange (Hollow Wiring Bore)", "sheet": F_HVY, "bolt": "1/2"},
        tabs=True,
    )
    b.tube("servo1_pedestal", j_s1_b, j_s1_f, H_ID, name="Servo #1 Yaw Drive Pedestal", weldment=W_BASE)

    # Two lateral outrigger struts tying center beams to left/right base ring flats (oct_tids[1] at +Y, oct_tids[5] at -Y)
    y_side_ring = r3(R * math.cos(math.radians(22.5)))
    for side, s, seg_idx in (("L", 1.0, 1), ("R", -1.0, 5)):
        jout_in = b.cope(f"base_out_in_{side}", f"base_beam_{side}", point=pt(-3.5, s * y_carm, z_ring))
        jout_ex = b.cope(f"base_out_ex_{side}", oct_tids[seg_idx],    point=pt(-3.5, s * y_side_ring, z_ring))
        b.tube(f"base_outrigger_{side}", jout_in, jout_ex, S_ID, name=f"Base Lateral Outrigger {side}", weldment=W_BASE)

    # 4 Bolted Yaw Interface Pedestals rising from Base Beams (X = -8.0" and +3.0", Y = +/-7.5") to z_yaw_plane (10.5")
    # These form the 4 bolted slewing-ring carrier flanges joining Weldment 1 (Base) <-> Weldment 2 (C-Arm)!
    x_yaw_r = -8.0
    x_yaw_f = 3.0
    yaw_flange_jids: dict[str, str] = {}
    for side, s in (("L", 1.0), ("R", -1.0)):
        for tag, xp in (("r", x_yaw_r), ("f", x_yaw_f)):
            jy_b = b.cope(f"yaw_post_b_{tag}_{side}", f"base_beam_{side}", point=pt(xp, s * y_carm, z_ring))
            jy_t = b.joint(
                f"yaw_flange_{tag}_{side}",
                pt(xp, s * y_carm, z_yaw_plane),
                flange={
                    "name": f"Yaw Turntable Carrier Flange {tag.upper()}{side}",
                    "sheet": F_HVY,
                    "bolt": "3/8",
                    "plane": f"yaw_post_{tag}_{side}",
                },
                tabs=True,
            )
            b.tube(f"yaw_post_{tag}_{side}", jy_b, jy_t, H_ID, name=f"Yaw Turntable Post {tag.upper()}{side}", weldment=W_BASE)
            yaw_flange_jids[f"{tag}_{side}"] = jy_t

    # Twin Front Ingress Step Platforms (flanking front center X = +9.5..+21.0", Y = +/-10.5..+/-19.5", Z = 6.5")
    # Mirrors the twin hazard-striped walk-up entry steps in the Expanse Crash Couch render!
    z_step = 6.5
    x_st_r, x_st_f = 9.5, 21.0
    y_st_in, y_st_out = 10.5, 19.5
    for side, s in (("L", 1.0), ("R", -1.0)):
        # 4 corners of step top frame (all in horizontal plane Z = z_step -> supports native laser-cut step cover!)
        js_ri = b.joint(f"step_ri_{side}", pt(x_st_r, s * y_st_in,  z_step))
        js_ro = b.joint(f"step_ro_{side}", pt(x_st_r, s * y_st_out, z_step))
        js_fo = b.joint(f"step_fo_{side}", pt(x_st_f, s * y_st_out, z_step))
        js_fi = b.joint(f"step_fi_{side}", pt(x_st_f, s * y_st_in,  z_step))

        st_in  = b.tube(f"step_in_{side}",  js_ri, js_fi, S_ID, name=f"Ingress Step Inner Rail {side}", weldment=W_BASE)
        st_f   = b.tube(f"step_f_{side}",   js_fi, js_fo, S_ID, name=f"Ingress Step Front Rail {side}", weldment=W_BASE)
        st_out = b.tube(f"step_out_{side}", js_fo, js_ro, S_ID, name=f"Ingress Step Outer Rail {side}", weldment=W_BASE)
        st_r   = b.tube(f"step_r_{side}",   js_ro, js_ri, S_ID, name=f"Ingress Step Rear Rail {side}",  weldment=W_BASE)

        # Two support struts tying each step inner rail down to base_beam
        jleg_t1 = b.cope(f"step_leg1_t_{side}", st_in, point=pt(x_st_r + 2.5, s * y_st_in, z_step))
        jleg_b1 = b.cope(f"step_leg1_b_{side}", f"base_beam_{side}", point=pt(x_st_r + 2.5, s * y_carm, z_ring))
        b.tube(f"step_leg1_{side}", jleg_b1, jleg_t1, S_ID, name=f"Step Inner Strut R {side}", weldment=W_BASE)

        jleg_t2 = b.cope(f"step_leg2_t_{side}", st_in, point=pt(x_st_f - 2.0, s * y_st_in, z_step))
        jleg_b2 = b.cope(f"step_leg2_b_{side}", f"base_beam_{side}", point=pt(x_st_f - 2.0, s * y_carm, z_ring))
        b.tube(f"step_leg2_{side}", jleg_b2, jleg_t2, S_ID, name=f"Step Inner Strut F {side}", weldment=W_BASE)

        # Rear outer step leg copes cleanly right onto the diagonal Base Ring rail (oct_tids[0] / oct_tids[6])!
        # Front outer step leg drops outside the ring to a floor anchor flange at Z = 0.0"!
        ring_diag_tid = oct_tids[0] if side == "L" else oct_tids[6]
        jlo_rt = b.cope(f"step_oleg_t_r_{side}", st_out, point=pt(x_st_r + 1.5, s * y_st_out, z_step))
        jlo_rb = b.cope(f"step_oleg_b_r_{side}", ring_diag_tid, point=pt(x_st_r + 2.0, s * y_st_out, z_ring))
        b.tube(f"step_oleg_r_{side}", jlo_rt, jlo_rb, S_ID, name=f"Step Ring Support Strut R{side}", weldment=W_BASE)

        jlo_ft = b.cope(f"step_oleg_t_f_{side}", st_out, point=pt(x_st_f - 1.5, s * y_st_out, z_step))
        jlo_fb = b.joint(
            f"step_oleg_b_f_{side}",
            pt(x_st_f - 1.5, s * y_st_out, 0.0),
            flange={"name": f"Step Floor Foot F{side}", "sheet": F_STR, "bolt": "5/16"},
            tabs=True,
        )
        b.tube(f"step_oleg_f_{side}", jlo_ft, jlo_fb, S_ID, name=f"Step Floor Leg F{side}", weldment=W_BASE)

        if cfg.include_stealth_covers:
            b.cover(f"step_tread_{side}", f"Ingress Step Tread Plate {side}", [st_in, st_f, st_out, st_r], C_STEP, side="positive")

    # =========================================================================
    # 2. WELDMENT 2: EXTENDED C-ARM PITCH SUPPORT (CNC-Bent Twin Backbone + Stealth Cladding)
    # =========================================================================
    # Compute upper & lower gimbal pivot coordinates for the requested nearly-vertical ingress angle!
    z_gimb_lo = 15.0
    z_gimb_hi = cfg.c_arm_height - 2.0   # 74.0" default
    gimb_dz = z_gimb_hi - z_gimb_lo      # 59.0" clear gimbal span!
    gimb_dx = gimb_dz * math.tan(math.radians(cfg.ingress_angle_deg))  # ~14.7" at 14 deg
    x_gimb_lo = r3(6.5)
    x_gimb_hi = r3(x_gimb_lo - gimb_dx)  # ~ -8.2" -> seat reclines gently 14 deg for easy walk-in entry!

    # Twin CNC-bent C-arm outer spine rails (Y = +/- y_carm = +/-7.5", 4 clean facets forming iconic Expanse C-arc!)
    # Each bend has > 12" straight runs (well over 4.5" minStraight for 1.5"x0.120" 1020 DOM!)
    carm_segs: dict[str, list[str]] = {}
    carm_base_rails: dict[str, str] = {}
    for side, s in (("L", 1.0), ("R", -1.0)):
        # Lower horizontal C-arm carrier rail sitting on the 2 Yaw Flanges (x_yaw_r=-8 to x_gimb_lo=+6.5 -> extend to +9.0)
        jc_r = b.joint(f"carm_base_r_{side}", pt(x_yaw_r - 3.0, s * y_carm, z_yaw_plane + 2.5))
        jc_f = b.joint(f"carm_base_f_{side}", pt(x_gimb_lo + 2.5, s * y_carm, z_yaw_plane + 2.5))
        carm_base_rails[side] = b.tube(f"carm_base_{side}", jc_r, jc_f, H_ID, name=f"C-Arm Base Carrier Rail {side}", weldment=W_CARM)

        # Short mating stubs down to the 2 Yaw Carrier Flanges (creates clean flange pairs between Base & C-Arm!)
        for tag, xp in (("r", x_yaw_r), ("f", x_yaw_f)):
            jup = b.cope(f"carm_yaw_up_{tag}_{side}", carm_base_rails[side], point=pt(xp, s * y_carm, z_yaw_plane + 2.5))
            b.tube(f"carm_yaw_stub_{tag}_{side}", yaw_flange_jids[f"{tag}_{side}"], jup, H_ID, name=f"C-Arm Yaw Mating Stub {tag.upper()}{side}", weldment=W_CARM)

        # Extended 3-bend CNC-bent C-Arm Backbone Rail (sweeps deep rearward behind seat & up to upper crown!)
        # Starts cleanly from jc_r (rear end of base carrier) -> lower knee -> mid spine -> upper shoulder -> upper crown
        p_c0 = pt(x_yaw_r - 3.0, s * y_carm, z_yaw_plane + 2.5)          # (-11.0, +/-7.5, 13.0)
        p_c1 = pt(-26.0,         s * y_carm, 22.0)                       # Lower rear knee
        p_c2 = pt(-34.0,         s * y_carm, 45.0)                       # Deep mid-back arc
        p_c3 = pt(-25.0,         s * y_carm, cfg.c_arm_height - 5.0)     # Upper shoulder (71")
        p_c4 = pt(x_gimb_hi,     s * y_carm, z_gimb_hi)                  # Upper gimbal crown (-8.2, +/-7.5, 74")

        ctids = b.bent_run(
            f"carm_arc_{side}",
            [p_c0, p_c1, p_c2, p_c3, p_c4],
            H_ID,
            H_CLR,
            start_joint=jc_r,
            weldment=W_CARM,
            label=f"Extended C-Arm Backbone {side}",
        )
        carm_segs[side] = ctids  # 4 straight segments connected by 3 smooth 4.5" CLR bends!

        # Inner parallel stealth flange chord (turns the C-arm into a deep boxed F-117 stealth truss!)
        # Connects front of C-arm base carrier (x=+9, z=13) along a crisp 2-bend inner arc up to p_c3/p_c4!
        ji_start = b.cope(f"carm_in_s_{side}", carm_base_rails[side], point=pt(-5.0, s * y_carm, z_yaw_plane + 2.5))
        ji_end   = b.cope(f"carm_in_e_{side}", ctids[3],              point=pt((p_c3[0] + p_c4[0]) / 2.0, s * y_carm, (p_c3[2] + p_c4[2]) / 2.0))
        b.bent_run(
            f"carm_inner_{side}",
            [
                pt(-5.0,  s * y_carm, z_yaw_plane + 2.5),
                pt(-19.5, s * y_carm, 24.5),
                pt(-26.5, s * y_carm, 44.5),
                pt(-19.0, s * y_carm, cfg.c_arm_height - 7.5),
                pt((p_c3[0] + p_c4[0]) / 2.0, s * y_carm, (p_c3[2] + p_c4[2]) / 2.0),
            ],
            S_ID,
            S_CLR,
            start_joint=ji_start,
            end_joint=ji_end,
            weldment=W_CARM,
            label=f"C-Arm Inner Truss Chord {side}",
        )

    # C-Arm Cross-Ties (spanning Y = -7.5" to +7.5", leaving clean center cable-routing channel!)
    # 1) Lower Pitch/Gimbal Trunnion Crossbeam at (X = x_gimb_lo = 6.5", Z = 13.0")
    j_lo_trun_L = b.cope("carm_lo_trun_L", carm_base_rails["L"], point=pt(x_gimb_lo, y_carm, z_yaw_plane + 2.5))
    j_lo_trun_R = b.cope("carm_lo_trun_R", carm_base_rails["R"], point=pt(x_gimb_lo, -y_carm, z_yaw_plane + 2.5))
    b.tube("carm_lo_trunnion", j_lo_trun_L, j_lo_trun_R, H_ID, name="Lower Gimbal Trunnion Crossbeam", weldment=W_CARM)

    # 2) Upper Gimbal Crown Crossbeam (mitered to top free ends of C-Arm L & R at X = x_gimb_hi, Z = z_gimb_hi)
    b.tube("carm_hi_crown", "carm_arc_L_j4", "carm_arc_R_j4", H_ID, name="Upper Gimbal Crown Crossbeam", weldment=W_CARM)

    # 3) Mid-C-Arm Box Cross-Ties (3 stations along the rear outer spine — define 2 planar stealth rear panels!)
    c_tie_pts = [
        ("carm_tie_lo",  1, 0.35),
        ("carm_tie_mid", 1, 0.72),
        ("carm_tie_up",  2, 0.35),
        ("carm_tie_top", 2, 0.72),
    ]
    tie_tids: dict[str, str] = {}
    for tid, seg_i, uval in c_tie_pts:
        jl = b.cope(f"{tid}_L", carm_segs["L"][seg_i], u=uval)
        jr = b.cope(f"{tid}_R", carm_segs["R"][seg_i], u=uval)
        tie_tids[tid] = b.tube(tid, jl, jr, H_ID, name=f"C-Arm Rear Cross-Tie {tid}", weldment=W_CARM)

    # Native OSH Cut Stealth Faceted Sheet Metal Cladding on the Back of the C-Arm!
    if cfg.include_stealth_covers:
        b.cover(
            "carm_stealth_mid_panel",
            "C-Arm Mid Faceted Stealth Shroud",
            [carm_segs["L"][1], tie_tids["carm_tie_lo"], carm_segs["R"][1], tie_tids["carm_tie_mid"]],
            C_SKIN,
            side="positive",
        )
        b.cover(
            "carm_stealth_up_panel",
            "C-Arm Upper Faceted Stealth Shroud",
            [carm_segs["L"][2], tie_tids["carm_tie_up"], carm_segs["R"][2], tie_tids["carm_tie_top"]],
            C_SKIN,
            side="positive",
        )

    # Servo #2 (Axis 2 — Main Support Pitch Servo + Gearbox Mount Flange) at lower C-arm knee (X = -15", Y = 0)
    j_s2_cross_L = b.cope("servo2_x_L", carm_segs["L"][0], u=0.50)
    j_s2_cross_R = b.cope("servo2_x_R", carm_segs["R"][0], u=0.50)
    b.tube("servo2_cross", j_s2_cross_L, j_s2_cross_R, H_ID, name="Servo #2 Pitch Drive Crossbeam", weldment=W_CARM)
    j_s2_b = b.cope("servo2_stub_b", "servo2_cross", u=0.50)
    p_s2_b = b._joint_pos[j_s2_b]
    j_s2_f = b.joint(
        "servo2_flange",
        pt(p_s2_b[0] + 3.5, 0.0, p_s2_b[2] + 1.5),
        flange={"name": "Servo #2 Pitch Gearbox Mount Flange", "sheet": F_HVY, "bolt": "1/2"},
        tabs=True,
    )
    b.tube("servo2_stub", j_s2_b, j_s2_f, H_ID, name="Servo #2 Pitch Drive Mount Stub", weldment=W_CARM)

    # Outer Fiberglass / Stealth Cladding Mount Flanges along C-Arm cheeks (L & R, mid-height)
    for side, s in (("L", 1.0), ("R", -1.0)):
        jcf_b = b.cope(f"carm_body_b_{side}", carm_segs[side][1], u=0.55)
        p_cb = b._joint_pos[jcf_b]
        jcf_o = b.joint(
            f"carm_body_fl_{side}",
            pt(p_cb[0], s * (y_carm + 3.0), p_cb[2]),
            flange={"name": f"C-Arm Body Shell Mount Flange {side}", "sheet": F_STR, "bolt": "5/16"},
            tabs=True,
        )
        b.tube(f"carm_body_stub_{side}", jcf_b, jcf_o, S_ID, name=f"C-Arm Body Shell Stub {side}", weldment=W_CARM)

    # =========================================================================
    # 3. WELDMENT 3: ROLL GIMBAL SPINE, SERVO #3 & QUICK-SWAP SEAT CARRIAGE
    # =========================================================================
    # Unit vector along the 14-deg tilted Axis 3 Roll Spine (from lower trunnion up to upper crown)
    p_trun_lo = pt(x_gimb_lo, 0.0, z_yaw_plane + 2.5)
    p_trun_hi = pt(x_gimb_hi, 0.0, z_gimb_hi)
    axis_len = math.dist(p_trun_lo, p_trun_hi)
    ax_u = [(p_trun_hi[i] - p_trun_lo[i]) / axis_len for i in range(3)]  # Up-back along spine
    # Forward normal perpendicular to the spine (points forward-up in occupant's local +X)
    fwd_u = [ax_u[2], 0.0, -ax_u[0]]  # (+cos(14), 0, +sin(14))

    def spine_pt(s_along: float, fwd_off: float = 0.0, lat_y: float = 0.0) -> list[float]:
        return pt(
            p_trun_lo[0] + s_along * ax_u[0] + fwd_off * fwd_u[0],
            lat_y,
            p_trun_lo[2] + s_along * ax_u[2] + fwd_off * fwd_u[2],
        )

    # Lower Roll Bearing Stub + Flange Pair on carm_lo_trunnion (at s = 3.5" along spine)
    j_g_lo_host = b.cope("gimb_lo_host", "carm_lo_trunnion", point=p_trun_lo)
    j_g_lo_fl = b.joint(
        "gimb_lo_flange",
        spine_pt(3.5),
        flange={
            "name": "Axis 3 Lower Roll Bearing Flange",
            "sheet": F_HVY,
            "bolt": "3/8",
            "plane": "gimb_lo_carm_stub",
        },
        tabs=True,
    )
    b.tube("gimb_lo_carm_stub", j_g_lo_host, j_g_lo_fl, SP_ID, name="Lower Gimbal Bearing Stub (C-Arm)", weldment=W_CARM)

    # Upper Servo #3 (Axis 3 — Roll / Rotation Servo) Stub + Flange Pair on carm_hi_crown (at s = axis_len - 4.0")
    j_g_hi_host = b.cope("gimb_hi_host", "carm_hi_crown", point=p_trun_hi)
    j_g_hi_fl = b.joint(
        "servo3_roll_flange",
        spine_pt(axis_len - 4.0),
        flange={
            "name": "Servo #3 Upper Roll Drive Flange (Hollow Wiring Bore)",
            "sheet": F_HVY,
            "bolt": "3/8",
            "plane": "gimb_hi_carm_stub",
        },
        tabs=True,
    )
    b.tube("gimb_hi_carm_stub", j_g_hi_host, j_g_hi_fl, SP_ID, name="Servo #3 Roll Drive Stub (C-Arm)", weldment=W_CARM)

    # Main Central Hollow Roll Gimbal Spine (1.5"x0.095" 1020 DOM, spans cleanly between lower & upper roll flanges!)
    b.tube("gimbal_spine", j_g_lo_fl, j_g_hi_fl, SP_ID, name="Central Hollow Roll Gimbal Spine", weldment=W_GIMB)

    # Universal Quick-Swap Seat Carriage Subframe (s = 13.0" to 31.0" along spine, offset forward +5.5" from spine)
    # Standardized 4-bolt (3/8") seat mount datum: 12.0" wide x 13.0" along seat back/pan -> matches Stealth EV!
    s_seat_lo = 13.5
    s_seat_hi = 31.5
    y_seat = 6.0
    fwd_cradle = 5.5

    # Lower & upper spine-to-carriage crossbars (offset forward from gimbal_spine by fwd_cradle = 5.5")
    for tag, s_pos in (("lo", s_seat_lo), ("hi", s_seat_hi)):
        j_sp = b.cope(f"seat_sp_{tag}", "gimbal_spine", point=spine_pt(s_pos))
        j_st = b.joint(f"seat_hub_{tag}", spine_pt(s_pos, fwd_cradle))
        b.tube(f"seat_standoff_{tag}", j_sp, j_st, S_ID, name=f"Seat Carriage Standoff {tag.upper()}", weldment=W_GIMB)

        j_cL = b.joint(f"seat_bar_L_{tag}", spine_pt(s_pos, fwd_cradle, y_seat))
        j_cR = b.joint(f"seat_bar_R_{tag}", spine_pt(s_pos, fwd_cradle, -y_seat))
        b.tube(f"seat_xbar_L_{tag}", j_st, j_cL, S_ID, name=f"Seat Crossbar {tag.upper()} L", weldment=W_GIMB)
        b.tube(f"seat_xbar_R_{tag}", j_st, j_cR, S_ID, name=f"Seat Crossbar {tag.upper()} R", weldment=W_GIMB)

    # Twin longitudinal quick-swap seat mounting rails (18" long, Y = +/-6.0") + 4 Universal Quick-Swap Flanges!
    for side, s in (("L", 1.0), ("R", -1.0)):
        b.tube(f"seat_rail_{side}", f"seat_bar_{side}_lo", f"seat_bar_{side}_hi", S_ID, name=f"Quick-Swap Seat Rail {side}", weldment=W_GIMB)
        for tag, s_pad in (("lo", s_seat_lo + 2.5), ("hi", s_seat_hi - 2.5)):
            jp_b = b.cope(f"qseat_b_{tag}_{side}", f"seat_rail_{side}", point=spine_pt(s_pad, fwd_cradle, s * y_seat))
            jp_f = b.joint(
                f"qseat_fl_{tag}_{side}",
                spine_pt(s_pad, fwd_cradle + 2.75, s * y_seat),
                flange={"name": f"Quick-Swap Universal Seat Flange {tag.upper()}{side}", "sheet": F_STR, "bolt": "3/8"},
                tabs=True,
            )
            b.tube(f"qseat_stub_{tag}_{side}", jp_b, jp_f, S_ID, name=f"Quick-Swap Seat Stub {tag.upper()}{side}", weldment=W_GIMB)

    # Upper Headrest / Backrest / Pod-Shell Stabilizer Crossbar (at s = 44.0" along spine, behind shoulders/head)
    j_hd_sp = b.cope("head_sp", "gimbal_spine", point=spine_pt(44.0))
    j_hd_c  = b.joint("head_hub", spine_pt(44.0, 4.5))
    b.tube("head_standoff", j_hd_sp, j_hd_c, S_ID, name="Upper Shell/Headrest Standoff", weldment=W_GIMB)
    for side, s in (("L", 1.0), ("R", -1.0)):
        jh_end = b.joint(
            f"shell_up_fl_{side}",
            spine_pt(44.0, 4.5, s * 9.5),
            flange={"name": f"Upper Pod Shell / Fiberglass Mount Flange {side}", "sheet": F_STR, "bolt": "5/16"},
            tabs=True,
        )
        b.tube(f"shell_up_arm_{side}", j_hd_c, jh_end, S_ID, name=f"Upper Pod Shell Mount Arm {side}", weldment=W_GIMB)

    # =========================================================================
    # 4. CANTILEVERED ARMRESTS (UHK60 Split Keyboard + HOTAS Throttle/Stick)
    #    & FOOTREST / PEDAL DECK + REMOVABLE FFB STEERING WHEEL BRIDGE
    # =========================================================================
    # Armrest booms emerge cleanly at hip/elbow level (s = 23.0") out to Y = +/-13.5", then sweep forward +19"
    # so occupant's forearms & hands rest right on UHK60 Left/Right halves AND HOTAS Throttle (L) / Stick (R)!
    y_arm = 13.5
    s_arm = 23.0
    fwd_arm_hand = 23.5     # Hand position forward of spine (natural seated reach for UHK60 + HOTAS!)
    wheel_bridge_flanges: dict[str, str] = {}

    for side, s in (("L", 1.0), ("R", -1.0)):
        # CNC-bent cantilevered armrest boom: starts on seat_rail -> flares out to Y=+/-13.5" -> runs forward to hands!
        ja_start = b.cope(f"arm_root_{side}", f"seat_rail_{side}", point=spine_pt(s_arm, fwd_cradle, s * y_seat))
        p_a0 = spine_pt(s_arm, fwd_cradle, s * y_seat)
        p_a1 = spine_pt(s_arm, fwd_cradle + 2.0, s * y_arm)
        p_a2 = spine_pt(s_arm + 1.5, fwd_arm_hand, s * y_arm)

        arm_tids = b.bent_run(
            f"arm_boom_{side}",
            [p_a0, p_a1, p_a2],
            S_ID,
            S_CLR,
            start_joint=ja_start,
            weldment=W_GIMB,
            label=f"Control Armrest Boom {side}",
        )

        # Short vertical riser stub at the forward hand end -> flat 0-deg horizontal UHK60 + HOTAS combo flange!
        j_uhk_b = b.cope(f"uhk_stub_b_{side}", arm_tids[1], u=0.92)
        p_uhk = b._joint_pos[j_uhk_b]
        j_uhk_t = b.joint(
            f"uhk_flange_{side}",
            pt(p_uhk[0], p_uhk[1], p_uhk[2] + 2.5),
            flange={
                "name": f"UHK60 + HOTAS {'Throttle' if side == 'L' else 'Joystick'} Mount Flange {side}",
                "sheet": F_STR,
                "bolt": "5/16",
            },
            tabs=True,
        )
        b.tube(f"uhk_stub_{side}", j_uhk_b, j_uhk_t, S_ID, name=f"UHK60 + HOTAS Riser Stub {side}", weldment=W_GIMB)

        # Lower diagonal gusset brace under armrest boom (coped cleanly between lower & upper seat stubs -> zero clash!)
        jab_lo = b.cope(f"arm_brace_lo_{side}", f"seat_rail_{side}", point=spine_pt(s_seat_lo + 6.5, fwd_cradle, s * y_seat))
        jab_hi = b.cope(f"arm_brace_hi_{side}", arm_tids[1], u=0.42)
        b.tube(f"arm_brace_{side}", jab_lo, jab_hi, S_ID, name=f"Armrest Gusset Brace {side}", weldment=W_GIMB)

        # Lateral outer body-shell flange stub off the armrest elbow (for fiberglass/stealth pod side walls!)
        jpb_in = b.cope(f"pod_side_b_{side}", arm_tids[1], u=0.20)
        p_pb = b._joint_pos[jpb_in]
        jpb_out = b.joint(
            f"pod_side_fl_{side}",
            pt(p_pb[0], s * (y_arm + 3.0), p_pb[2]),
            flange={"name": f"Lower Pod Shell / Fiberglass Mount Flange {side}", "sheet": F_STR, "bolt": "5/16"},
            tabs=True,
        )
        b.tube(f"pod_side_stub_{side}", jpb_in, jpb_out, S_ID, name=f"Lower Pod Shell Stub {side}", weldment=W_GIMB)

        # Upward-facing bolted mount stub on armrest boom (u=0.65) for Removable FFB Steering Wheel Bridge!
        jwb_b = b.cope(f"whl_stub_b_{side}", arm_tids[1], u=0.65)
        p_wb = b._joint_pos[jwb_b]
        whl_fc: dict[str, Any] = {
            "name": f"FFB Wheel Bridge Mount Flange {side}",
            "sheet": F_STR,
            "bolt": "5/16",
        }
        if cfg.include_wheel_bridge:
            whl_fc["plane"] = f"whl_stub_{side}"
        jwb_f = b.joint(f"whl_flange_{side}", pt(p_wb[0], p_wb[1], p_wb[2] + 2.75), flange=whl_fc, tabs=True)
        b.tube(f"whl_stub_{side}", jwb_b, jwb_f, S_ID, name=f"FFB Wheel Mount Stub {side}", weldment=W_GIMB)
        wheel_bridge_flanges[side] = jwb_f

    # Lower Footrest / Pedal / Rudder / Moto-Peg Boom (extends forward from lower gimbal spine at s = 8.0")
    j_ped_sp = b.cope("ped_sp", "gimbal_spine", point=spine_pt(8.0))
    j_ped_c  = b.joint("ped_hub", spine_pt(8.0, 17.5))
    b.tube("ped_boom", j_ped_sp, j_ped_c, S_ID, name="Pedal / Footrest Main Boom", weldment=W_GIMB)
    p_ped_L = spine_pt(8.0, 17.5, 9.0)
    p_ped_R = spine_pt(8.0, 17.5, -9.0)
    jp_bar_L = b.joint("ped_bar_end_L", p_ped_L)
    jp_bar_R = b.joint("ped_bar_end_R", p_ped_R)
    b.tube("ped_bar_L", j_ped_c, jp_bar_L, S_ID, name="Pedal / Footrest Crossbar L", weldment=W_GIMB)
    b.tube("ped_bar_R", j_ped_c, jp_bar_R, S_ID, name="Pedal / Footrest Crossbar R", weldment=W_GIMB)
    # Two vertical upward pedal-deck mounting stubs -> flat horizontal flanges for racing/rudder pedals or moto pegs!
    for side, s in (("L", 1.0), ("R", -1.0)):
        p_stub_b = spine_pt(8.0, 17.5, s * 6.5)
        jps_b = b.cope(f"ped_stub_b_{side}", f"ped_bar_{side}", point=p_stub_b)
        jps_t = b.joint(
            f"ped_fl_{side}",
            pt(p_stub_b[0], p_stub_b[1], p_stub_b[2] + 2.5),
            flange={"name": f"Pedal / Rudder / Footpeg Mount Flange {side}", "sheet": F_STR, "bolt": "5/16"},
            tabs=True,
        )
        b.tube(f"ped_stub_{side}", jps_b, jps_t, S_ID, name=f"Pedal Deck Riser Stub {side}", weldment=W_GIMB)

    # =========================================================================
    # 5. WELDMENT 4: REMOVABLE FORCE-FEEDBACK STEERING WHEEL BRIDGE
    # =========================================================================
    if cfg.include_wheel_bridge:
        p_wl = b._joint_pos[wheel_bridge_flanges["L"]]
        p_wr = b._joint_pos[wheel_bridge_flanges["R"]]
        z_bridge_top = p_wl[2] + 9.0
        x_bridge_top = p_wl[0] + 1.5
        whl_tids = b.bent_run(
            "ffb_bridge",
            [
                p_wl,
                pt(x_bridge_top, y_arm - 1.5, z_bridge_top),
                pt(x_bridge_top, -(y_arm - 1.5), z_bridge_top),
                p_wr,
            ],
            S_ID,
            S_CLR,
            start_joint=wheel_bridge_flanges["L"],
            end_joint=wheel_bridge_flanges["R"],
            weldment=W_WHL,
            label="Removable FFB Wheel Bridge",
        )
        # Centered heavy Direct-Drive FFB Steering Wheelbase Mount Flange!
        j_dd_b = b.cope("ffb_dd_base", whl_tids[1], point=pt(x_bridge_top, 0.0, z_bridge_top))
        j_dd_f = b.joint(
            "ffb_dd_flange",
            pt(x_bridge_top - 3.0, 0.0, z_bridge_top - 0.8),
            flange={"name": "Direct-Drive FFB Steering Wheelbase Flange", "sheet": F_STR, "bolt": "3/8"},
            tabs=True,
        )
        b.tube("ffb_dd_stub", j_dd_b, j_dd_f, S_ID, name="Direct-Drive FFB Wheel Stub", weldment=W_WHL)

    meta = {
        "config": asdict(cfg),
        "key_dimensions_in": {
            "base_footprint_diameter": r3(2.0 * R),
            "c_arm_apex_height": cfg.c_arm_height,
            "ingress_tilt_from_vertical_deg": cfg.ingress_angle_deg,
            "gimbal_spine_clear_span": r3(axis_len),
            "servo_mounts": 3,
            "universal_seat_pattern": "12.0 x 13.0 in (4x 3/8-in flanges, shared with Stealth EV)",
            "armrest_controls": "UHK60 Split Keyboard (L/R) + HOTAS Throttle (L) & Joystick (R)",
            "ffb_wheel_bridge": "Removable 2-flange DD wheelbase arch",
        },
        "tube_count": len(b.tubes),
        "joint_count": len(b.joints),
        "cover_count": len(b.covers),
    }
    return b.to_dict(), meta


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate parametric 3-DOF Expanse Crash Couch OSH Cut design.")
    parser.add_argument("--base-radius", type=float, default=24.0)
    parser.add_argument("--c-arm-height", type=float, default=76.0)
    parser.add_argument("--ingress-angle", type=float, default=14.0)
    parser.add_argument("--no-wheel-bridge", action="store_true")
    parser.add_argument("--no-covers", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("build/crash_couch.json"))
    args = parser.parse_args()

    cfg = CouchConfig(
        base_radius=args.base_radius,
        c_arm_height=args.c_arm_height,
        ingress_angle_deg=args.ingress_angle,
        include_wheel_bridge=not args.no_wheel_bridge,
        include_stealth_covers=not args.no_covers,
    )
    design, meta = build_crash_couch(cfg)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(design, indent=2), encoding="utf-8")
    print(f"Generated {args.out} ({meta['tube_count']} tubes, {meta['joint_count']} joints, {meta['cover_count']} stealth covers)")
    print(json.dumps(meta["key_dimensions_in"], indent=2))


if __name__ == "__main__":
    main()
