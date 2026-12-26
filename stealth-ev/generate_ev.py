#!/usr/bin/env python3
"""Parametric Full-Canopy Stealth Electric Recreation Vehicle (Paved & Dirt Variants) for OSH Cut.

Inspired by F-117 Nighthawk faceted stealth geometry + Tesla Roadster low-slung proportions:
- Angular planar tube facets -> OSH Cut Tube Designer natively generates laser-cut Stealth
  Sheet Metal Body Panels (nose hood, nose cheeks, sidepod decks & skirts, rear deck, belly skid pan)!
- Full independent double-wishbone & integrated coilover shock towers incorporated directly into
  the front & rear frame bulkheads (road-tuned low towers on Paved, tall long-travel towers on Dirt).
- Exact same 12.0" x 13.0" (4x 3/8") Universal Quick-Swap Seat Interface as the 3-DOF Crash Couch!
- Separate Bolt-On / Hinged Full Fighter-Jet Canopy weldment (4 coplanar horizontal flanges).

Coordinate Convention (OSH Cut standard — inches, Z-up):
  +X : Forward (X = 0 is rear axle centerline; X = wheelbase_length is front axle centerline)
  +Y : Driver's Left (Y = 0 is centerline)
  +Z : Up (Z = 0 is bottom outer surface of lower main chassis rails)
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


VARIANT_DEFAULTS: dict[str, dict[str, float]] = {
    "paved": {
        "wheelbase_length": 78.0,
        "track_width": 56.0,
        "ground_clearance": 4.0,
        "tire_od": 20.0,
        "tire_width": 8.0,
        "beltline_z": 12.5,
        "canopy_peak_z": 36.5,
        "shock_tower_z": 18.2,
    },
    "dirt": {
        "wheelbase_length": 82.0,
        "track_width": 62.0,
        "ground_clearance": 8.5,
        "tire_od": 25.0,
        "tire_width": 10.0,
        "beltline_z": 13.5,
        "canopy_peak_z": 38.5,
        "shock_tower_z": 22.0,
    },
}


@dataclass
class StealthEVConfig:
    variant: str = "paved"              # "paved" or "dirt"
    wheelbase_length: float | None = None
    track_width: float | None = None
    include_canopy: bool = True
    include_stealth_body: bool = True   # Native OSH Cut laser-cut F-117 stealth sheet-metal body covers
    name: str = ""

    def resolved(self) -> dict[str, float]:
        if self.variant not in VARIANT_DEFAULTS:
            raise ValueError(f"variant must be one of {list(VARIANT_DEFAULTS)}")
        d = dict(VARIANT_DEFAULTS[self.variant])
        if self.wheelbase_length is not None:
            d["wheelbase_length"] = self.wheelbase_length
        if self.track_width is not None:
            d["track_width"] = self.track_width
        return d


def build_stealth_ev(cfg: StealthEVConfig) -> tuple[dict[str, Any], dict[str, Any]]:
    p = cfg.resolved()
    wb = p["wheelbase_length"]
    tw = p["track_width"]
    z_mid = p["beltline_z"]
    z_peak = p["canopy_peak_z"]
    z_tower = p["shock_tower_z"]

    # 4130 Chromoly spaceframe (primary 1.25"x0.083" + secondary 1.0"x0.083" for bracing/mounts)
    # Using consistent 1.25" around every cover facet -> 0.000" gap on all stealth sheet-metal panels!
    PRI = TUBE_PROFILES["1.25x0.083_4130"]
    SEC = TUBE_PROFILES["1.0x0.083_4130"]
    P_ID, P_CLR = PRI["id"], PRI["clr"]
    S_ID, S_CLR = SEC["id"], SEC["clr"]

    F_STR = SHEET_STOCK["0.188_a36"]["id"]
    C_SKIN = SHEET_STOCK["0.060_a36"]["id"]   # Razor-crisp 0.060" steel stealth body panels!
    C_SKID = SHEET_STOCK["0.120_a36"]["id"] if cfg.variant == "dirt" else SHEET_STOCK["0.075_a36"]["id"]

    title = cfg.name or f"SlothWorks Stealth EV — {cfg.variant.title()} Variant (WB {wb:g}x{tw:g} in)"
    b = DesignBuilder(title)

    W_CHASSIS = "Stealth EV Chassis"
    W_CANOPY  = "Full Fighter-Jet Canopy"

    # ---- Longitudinal X Stations (X = 0 rear axle, X = wb front axle) ----
    x_tail = -13.0                # Kamm-tail rear overhang (electric motor + inverter bay)
    x_r_susp_r = -6.0             # Rear suspension bulkhead aft
    x_r_susp_f = 6.0              # Rear suspension bulkhead fore
    x_firewall = 10.5             # Rear cockpit firewall
    x_dash = wb - 23.0            # Forward cockpit / stealth cowl bulkhead (55" paved, 59" dirt)
    x_f_susp_r = wb - 8.0         # Front suspension bulkhead aft
    x_f_susp_f = wb + 6.0         # Front suspension bulkhead fore
    x_nose_tip = wb + 15.0        # Aggressive F-117 / Roadster stealth nose cone tip!

    # Sidepod battery/stealth wing zone (clear of 20" paved OR 25" dirt tires AND front canopy cowl!)
    tire_r = p["tire_od"] / 2.0
    x_pod_r = r3(max(x_firewall + 3.5, tire_r + 3.5))          # 14.0" paved, 16.0" dirt
    x_pod_f = r3(min(x_dash - 4.5, wb - tire_r - 4.5))         # Clear of Canopy Front Mount Stub!

    # ---- Lateral Y Half-Widths ----
    y_cockpit = 11.0              # 22" C-to-C (20.75" clear cockpit — fits Crash Couch quick-swap seat!)
    y_front = 8.5                 # Compact front suspension bulkhead for long double wishbones!
    y_nose = 4.5                  # Sharp tapered F-117 stealth nose prow!
    y_rear = 10.0                 # Sleek tapered Kamm-tail rear deck
    y_pod = r3(min(tw / 2.0 - p["tire_width"] / 2.0 - 3.0, y_cockpit + 9.5))  # 20.5" paved / dirt!

    # ---- Vertical Z Elevations ----
    z_low = PRI["od"] / 2.0       # 0.625" (bottom flush at Z = 0.0")
    z_front_up = 10.5             # Front suspension upper bulkhead height
    z_nose_up = 5.5               # Low knife-edge stealth nose height!
    z_tail_up = z_mid + 2.0       # Subtle fastback Kamm-tail kick-up!
    z_pod_up = 9.0                # Sloped stealth sidepod shoulder height
    z_canopy_base = z_mid + 2.5   # Common flat horizontal bolted/hinged canopy datum plane!

    # =========================================================================
    # 1. FACETED ANGULAR LOWER & UPPER MAIN CHASSIS RAILS (1.25" 4130)
    #    Built as crisp mitered stealth facets so every outer polygon is 100% planar for OSH Cut covers!
    # =========================================================================
    lo_j: dict[str, dict[str, str]] = {"L": {}, "R": {}}
    up_j: dict[str, dict[str, str]] = {"L": {}, "R": {}}

    # Key longitudinal spine nodes (6 crisp angular stations per side)
    spine_stations = [
        ("tail",    x_tail,     y_rear,    z_low, z_tail_up),
        ("fw",      x_firewall, y_cockpit, z_low, z_mid),
        ("dash",    x_dash,     y_cockpit, z_low, z_mid),
        ("fsusp_r", x_f_susp_r, y_front,   z_low, z_front_up),
        ("fsusp_f", x_f_susp_f, y_front,   z_low, z_front_up),
        ("nose",    x_nose_tip, y_nose,    z_low + 1.5, z_nose_up),
    ]

    lo_seg: dict[str, dict[str, str]] = {"L": {}, "R": {}}
    up_seg: dict[str, dict[str, str]] = {"L": {}, "R": {}}

    for side, s in (("L", 1.0), ("R", -1.0)):
        for st_name, x, y, zl, zu in spine_stations:
            lo_j[side][st_name] = b.joint(f"lo_{st_name}_{side}", pt(x, s * y, zl))
            up_j[side][st_name] = b.joint(f"up_{st_name}_{side}", pt(x, s * y, zu))

        # Connect sequential segments cleanly (mitered stealth corners!)
        pairs = [("tail", "fw"), ("fw", "dash"), ("dash", "fsusp_r"), ("fsusp_r", "fsusp_f"), ("fsusp_f", "nose")]
        for a, c in pairs:
            lo_seg[side][f"{a}_{c}"] = b.tube(f"lo_{a}_{c}_{side}", lo_j[side][a], lo_j[side][c], P_ID, name=f"Lower Spine {a}-{c} {side}", weldment=W_CHASSIS)
            up_seg[side][f"{a}_{c}"] = b.tube(f"up_{a}_{c}_{side}", up_j[side][a], up_j[side][c], P_ID, name=f"Upper Spine {a}-{c} {side}", weldment=W_CHASSIS)

    # End crossmembers (mitered cleanly at nose tip and Kamm-tail — 1.25" for flush stealth covers!)
    b.tube("nose_lo_x", lo_j["L"]["nose"], lo_j["R"]["nose"], P_ID, name="Stealth Nose Lower Edge", weldment=W_CHASSIS)
    b.tube("nose_up_x", up_j["L"]["nose"], up_j["R"]["nose"], P_ID, name="Stealth Nose Upper Edge", weldment=W_CHASSIS)
    b.tube("tail_lo_x", lo_j["L"]["tail"], lo_j["R"]["tail"], P_ID, name="Kamm-Tail Lower Crossmember", weldment=W_CHASSIS)
    b.tube("tail_up_x", up_j["L"]["tail"], up_j["R"]["tail"], P_ID, name="Kamm-Tail Upper Crossmember", weldment=W_CHASSIS)

    # Flush 1.25" bulkhead crossmembers bounding the planar stealth sheet-metal covers!
    # 1) Front hood trailing edge (at fsusp_f -> forms planar Stealth Center Hood facet with nose_up_x!)
    j_hood_L = b.cope("hood_rear_L", up_seg["L"]["fsusp_f_nose"], distance=1.5)
    j_hood_R = b.cope("hood_rear_R", up_seg["R"]["fsusp_f_nose"], distance=1.5)
    b.tube("hood_rear_x", j_hood_L, j_hood_R, P_ID, name="Stealth Hood Rear Crossbar", weldment=W_CHASSIS)

    # 2) Front nose belly skid crossmember (at fsusp_f lower -> bounds main flat floor pan vs angled nose skid!)
    j_fskid_L = b.cope("fskid_L", lo_seg["L"]["fsusp_r_fsusp_f"], distance=12.2)
    j_fskid_R = b.cope("fskid_R", lo_seg["R"]["fsusp_r_fsusp_f"], distance=12.2)
    b.tube("fskid_x", j_fskid_L, j_fskid_R, P_ID, name="Front Bulkhead Lower Crossmember", weldment=W_CHASSIS)

    # 3) Rear Kamm-tail deck front crossbar (forms planar Stealth Rear Motor Deck Cover!)
    j_rdeck_L = b.cope("rdeck_f_L", up_seg["L"]["tail_fw"], u=0.86)
    j_rdeck_R = b.cope("rdeck_f_R", up_seg["R"]["tail_fw"], u=0.86)
    b.tube("rdeck_f_x", j_rdeck_L, j_rdeck_R, P_ID, name="Rear Motor Deck Front Crossbar", weldment=W_CHASSIS)

    # =========================================================================
    # 2. VERTICAL BULKHEAD UPRIGHTS & SIDE TRIANGULATION (Dirt-Track Tough!)
    # =========================================================================
    x_seat_r = x_firewall + 4.0
    x_seat_f = x_seat_r + 18.0       # Fixed 18" seat sub-rail span -> holds exact 12"x13" universal seat datum!
    x_seat_m = r3((x_seat_r + x_seat_f) / 2.0)

    for side, s in (("L", 1.0), ("R", -1.0)):
        # Uprights staggered cleanly inside straight segments (zero 3-way miter clashes!)
        for tag, host_lo, host_up, uval in [
            ("tail_u",  lo_seg[side]["tail_fw"],         up_seg[side]["tail_fw"],         0.12),
            ("rsusp_u", lo_seg[side]["tail_fw"],         up_seg[side]["tail_fw"],         0.55),
            ("fw_u",    lo_seg[side]["tail_fw"],         up_seg[side]["tail_fw"],         0.90),
            ("dash_u",  lo_seg[side]["fw_dash"],         up_seg[side]["fw_dash"],         0.92),
            ("fsusp_r", lo_seg[side]["fsusp_r_fsusp_f"], up_seg[side]["fsusp_r_fsusp_f"], 0.16),
            ("fsusp_f", lo_seg[side]["fsusp_r_fsusp_f"], up_seg[side]["fsusp_r_fsusp_f"], 0.78),
        ]:
            jl = b.cope(f"upst_{tag}_lo_{side}", host_lo, u=uval)
            ju = b.cope(f"upst_{tag}_hi_{side}", host_up, u=uval)
            b.tube(f"upst_{tag}_{side}", jl, ju, S_ID, name=f"Bulkhead Upright {tag} {side}", weldment=W_CHASSIS)

        # Cockpit side V-truss triangulation (steep ~50 deg AWS D1.1 structural diagonals!)
        x_cp_mid = (x_firewall + x_dash) / 2.0
        v_dx = 9.5
        jcv1_lo = b.cope(f"cp_v1_lo_{side}", lo_seg[side]["fw_dash"], point=pt(x_cp_mid - 2.0, s * y_cockpit, z_low))
        jcv1_hi = b.cope(f"cp_v1_hi_{side}", up_seg[side]["fw_dash"], point=pt(x_cp_mid - 2.0 - v_dx, s * y_cockpit, z_mid))
        b.tube(f"cp_v1_{side}", jcv1_lo, jcv1_hi, S_ID, name=f"Cockpit Side V-Brace Rear {side}", weldment=W_CHASSIS)

        jcv2_lo = b.cope(f"cp_v2_lo_{side}", lo_seg[side]["fw_dash"], point=pt(x_cp_mid + 2.0, s * y_cockpit, z_low))
        jcv2_hi = b.cope(f"cp_v2_hi_{side}", up_seg[side]["fw_dash"], point=pt(x_cp_mid + 2.0 + v_dx, s * y_cockpit, z_mid))
        b.tube(f"cp_v2_{side}", jcv2_lo, jcv2_hi, S_ID, name=f"Cockpit Side V-Brace Front {side}", weldment=W_CHASSIS)

        # Front & Rear suspension bay side diagonals
        jfd_lo = b.cope(f"fdiag_lo_{side}", lo_seg[side]["fsusp_r_fsusp_f"], u=0.30)
        jfd_hi = b.cope(f"fdiag_hi_{side}", up_seg[side]["fsusp_r_fsusp_f"], u=0.66)
        b.tube(f"fdiag_{side}", jfd_lo, jfd_hi, S_ID, name=f"Front Susp Bay Diagonal {side}", weldment=W_CHASSIS)

        jrd_lo = b.cope(f"rdiag_lo_{side}", lo_seg[side]["tail_fw"], u=0.24)
        jrd_hi = b.cope(f"rdiag_hi_{side}", up_seg[side]["tail_fw"], u=0.46)
        b.tube(f"rdiag_{side}", jrd_lo, jrd_hi, S_ID, name=f"Rear Susp Bay Diagonal {side}", weldment=W_CHASSIS)

    # =========================================================================
    # 3. FULL INDEPENDENT SUSPENSION INCORPORATED INTO THE FRAME!
    #    Integrated Triangulated Front & Rear Coilover Shock Towers + Double-Wishbone Flanges
    # =========================================================================
    for side, s in (("L", 1.0), ("R", -1.0)):
        # --- FRONT INTEGRATED COILOVER SHOCK TOWER (A-frame arch rising above front axle!) ---
        # Front axle is at X = wb (which is u = 8/14 = 0.571 along fsusp_r_fsusp_f!)
        jf_tw_r = b.cope(f"ftower_r_{side}", up_seg[side]["fsusp_r_fsusp_f"], u=0.32)
        jf_tw_f = b.cope(f"ftower_f_{side}", up_seg[side]["fsusp_r_fsusp_f"], u=0.86)
        jf_tw_peak = b.joint(f"ftower_peak_{side}", pt(wb, s * (y_front - 0.8), z_tower))
        b.tube(f"ftower_leg_r_{side}", jf_tw_r, jf_tw_peak, S_ID, name=f"Front Shock Tower Rear Leg {side}", weldment=W_CHASSIS)
        b.tube(f"ftower_leg_f_{side}", jf_tw_f, jf_tw_peak, S_ID, name=f"Front Shock Tower Front Leg {side}", weldment=W_CHASSIS)

        # Front outboard coilover top flange (angled outboard from tower peak!)
        jf_shk_b = b.cope(f"fshock_b_{side}", f"ftower_leg_r_{side}", u=0.72)
        p_fshk = b._joint_pos[jf_shk_b]
        jf_shk_o = b.joint(
            f"fshock_fl_{side}",
            pt(p_fshk[0], s * (y_front + 2.5), p_fshk[2]),
            flange={"name": f"Front Coilover Top Mount Flange {side}", "sheet": F_STR, "bolt": "3/8"},
            tabs=True,
        )
        b.tube(f"fshock_stub_{side}", jf_shk_b, jf_shk_o, S_ID, name=f"Front Shock Mount Stub {side}", weldment=W_CHASSIS)

        # Front double-wishbone lower & upper outboard clevis flanges (at X = wb)
        jf_lo_b = b.cope(f"faarm_lo_b_{side}", lo_seg[side]["fsusp_r_fsusp_f"], point=pt(wb, s * y_front, z_low))
        jf_lo_o = b.joint(
            f"faarm_lo_fl_{side}",
            pt(wb, s * (y_front + 2.75), z_low),
            flange={"name": f"Front Lower A-Arm Clevis Flange {side}", "sheet": F_STR, "bolt": "3/8"},
            tabs=True,
        )
        b.tube(f"faarm_lo_stub_{side}", jf_lo_b, jf_lo_o, S_ID, name=f"Front Lower A-Arm Stub {side}", weldment=W_CHASSIS)

        jf_up_b = b.cope(f"faarm_up_b_{side}", up_seg[side]["fsusp_r_fsusp_f"], point=pt(wb, s * y_front, z_front_up))
        jf_up_o = b.joint(
            f"faarm_up_fl_{side}",
            pt(wb, s * (y_front + 2.75), z_front_up),
            flange={"name": f"Front Upper A-Arm Clevis Flange {side}", "sheet": F_STR, "bolt": "3/8"},
            tabs=True,
        )
        b.tube(f"faarm_up_stub_{side}", jf_up_b, jf_up_o, S_ID, name=f"Front Upper A-Arm Stub {side}", weldment=W_CHASSIS)

        # --- REAR INTEGRATED COILOVER SHOCK TOWER (A-frame arch rising above rear axle X = 0!) ---
        # X = 0 is u = 13/23.5 = 0.553 along tail_fw; compact span keeps AWS D1.1 leg angle > 35 deg on Paved & Dirt!
        jr_tw_r = b.cope(f"rtower_r_{side}", up_seg[side]["tail_fw"], u=0.36)
        jr_tw_f = b.cope(f"rtower_f_{side}", up_seg[side]["tail_fw"], u=0.70)
        jr_tw_peak = b.joint(f"rtower_peak_{side}", pt(-0.4, s * (y_rear - 0.5), z_tower))
        b.tube(f"rtower_leg_r_{side}", jr_tw_r, jr_tw_peak, S_ID, name=f"Rear Shock Tower Rear Leg {side}", weldment=W_CHASSIS)
        b.tube(f"rtower_leg_f_{side}", jr_tw_f, jr_tw_peak, S_ID, name=f"Rear Shock Tower Front Leg {side}", weldment=W_CHASSIS)

        # Rear outboard coilover top flange
        jr_shk_b = b.cope(f"rshock_b_{side}", f"rtower_leg_r_{side}", u=0.72)
        p_rshk = b._joint_pos[jr_shk_b]
        jr_shk_o = b.joint(
            f"rshock_fl_{side}",
            pt(p_rshk[0], s * (y_rear + 2.8), p_rshk[2]),
            flange={"name": f"Rear Coilover Top Mount Flange {side}", "sheet": F_STR, "bolt": "3/8"},
            tabs=True,
        )
        b.tube(f"rshock_stub_{side}", jr_shk_b, jr_shk_o, S_ID, name=f"Rear Shock Mount Stub {side}", weldment=W_CHASSIS)

        # Rear double-wishbone lower & upper outboard clevis flanges (staggered slightly aft of upright at u=0.44)
        jr_lo_b = b.cope(f"raarm_lo_b_{side}", lo_seg[side]["tail_fw"], u=0.44)
        p_rlo = b._joint_pos[jr_lo_b]
        jr_lo_o = b.joint(
            f"raarm_lo_fl_{side}",
            pt(p_rlo[0], s * (abs(p_rlo[1]) + 2.75), p_rlo[2]),
            flange={"name": f"Rear Lower A-Arm Clevis Flange {side}", "sheet": F_STR, "bolt": "3/8"},
            tabs=True,
        )
        b.tube(f"raarm_lo_stub_{side}", jr_lo_b, jr_lo_o, S_ID, name=f"Rear Lower A-Arm Stub {side}", weldment=W_CHASSIS)

        jr_up_b = b.cope(f"raarm_up_b_{side}", up_seg[side]["tail_fw"], u=0.44)
        p_rup = b._joint_pos[jr_up_b]
        jr_up_o = b.joint(
            f"raarm_up_fl_{side}",
            pt(p_rup[0], s * (abs(p_rup[1]) + 2.75), p_rup[2]),
            flange={"name": f"Rear Upper A-Arm Clevis Flange {side}", "sheet": F_STR, "bolt": "3/8"},
            tabs=True,
        )
        b.tube(f"raarm_up_stub_{side}", jr_up_b, jr_up_o, S_ID, name=f"Rear Upper A-Arm Stub {side}", weldment=W_CHASSIS)

    # Cross-brace tying Left & Right Front Shock Towers together (massive suspension lateral stiffness!)
    j_ftx_L = b.cope("ftower_tie_L", "ftower_leg_f_L", u=0.72)
    j_ftx_R = b.cope("ftower_tie_R", "ftower_leg_f_R", u=0.72)
    b.tube("ftower_tie", j_ftx_L, j_ftx_R, S_ID, name="Front Shock Tower Strut Brace", weldment=W_CHASSIS)

    # Cross-brace tying Left & Right Rear Shock Towers together
    j_rtx_L = b.cope("rtower_tie_L", "rtower_leg_f_L", u=0.72)
    j_rtx_R = b.cope("rtower_tie_R", "rtower_leg_f_R", u=0.72)
    b.tube("rtower_tie", j_rtx_L, j_rtx_R, S_ID, name="Rear Shock Tower Strut Brace", weldment=W_CHASSIS)

    # =========================================================================
    # 4. FLOOR CROSSMEMBERS, UNIVERSAL CRASH-COUCH QUICK-SWAP SEAT & EV MOTOR BAY
    # =========================================================================
    floor_crosses = [
        ("fx_steer",  lo_seg["L"]["fsusp_r_fsusp_f"], lo_seg["R"]["fsusp_r_fsusp_f"], 0.35, "Front Steering Rack Lower Crossmember"),
        ("fx_seat_f", lo_seg["L"]["fw_dash"],         lo_seg["R"]["fw_dash"],         (x_seat_f - x_firewall) / (x_dash - x_firewall), "Seat Subframe Front Crossmember"),
        ("fx_seat_m", lo_seg["L"]["fw_dash"],         lo_seg["R"]["fw_dash"],         (x_seat_m - x_firewall) / (x_dash - x_firewall), "Seat Subframe Mid Crossmember"),
        ("fx_seat_r", lo_seg["L"]["fw_dash"],         lo_seg["R"]["fw_dash"],         (x_seat_r - x_firewall) / (x_dash - x_firewall), "Seat Subframe Rear Crossmember"),
        ("fx_mot_f",  lo_seg["L"]["tail_fw"],         lo_seg["R"]["tail_fw"],         0.76, "EV Motor Bay Front Crossmember"),
        ("fx_mot_r",  lo_seg["L"]["tail_fw"],         lo_seg["R"]["tail_fw"],         0.22, "EV Motor Bay Rear Crossmember"),
    ]
    for cid, hL, hR, uval, cname in floor_crosses:
        jl = b.cope(f"{cid}_L", hL, u=uval)
        jr = b.cope(f"{cid}_R", hR, u=uval)
        b.tube(cid, jl, jr, S_ID, name=cname, weldment=W_CHASSIS)

    # Universal Quick-Swap Seat Interface (EXACT 12.0" W x 13.0" L, 4x 3/8" Flanges — matches Crash Couch!)
    y_seat = 6.0
    for side, s in (("L", 1.0), ("R", -1.0)):
        jsr_a = b.cope(f"qseat_r_a_{side}", "fx_seat_r", point=pt(x_seat_r, s * y_seat, z_low))
        jsr_b = b.cope(f"qseat_r_b_{side}", "fx_seat_m", point=pt(x_seat_m, s * y_seat, z_low))
        b.tube(f"qseat_rail_r_{side}", jsr_a, jsr_b, S_ID, name=f"Quick-Swap Seat Rail Rear {side}", weldment=W_CHASSIS)

        jsf_a = b.cope(f"qseat_f_a_{side}", "fx_seat_m", point=pt(x_seat_m, s * y_seat, z_low))
        jsf_b = b.cope(f"qseat_f_b_{side}", "fx_seat_f", point=pt(x_seat_f, s * y_seat, z_low))
        b.tube(f"qseat_rail_f_{side}", jsf_a, jsf_b, S_ID, name=f"Quick-Swap Seat Rail Front {side}", weldment=W_CHASSIS)

        # Exact 13.0" fore-aft spacing (x_seat_m - 6.5" and x_seat_m + 6.5") -> direct drop-in Crash Couch seat!
        for tag, host_seg, xpad in (
            ("r", f"qseat_rail_r_{side}", x_seat_m - 6.5),
            ("f", f"qseat_rail_f_{side}", x_seat_m + 6.5),
        ):
            jp_b = b.cope(f"qseat_st_b_{tag}_{side}", host_seg, point=pt(xpad, s * y_seat, z_low))
            jp_t = b.joint(
                f"qseat_fl_{tag}_{side}",
                pt(xpad, s * y_seat, z_low + 2.75),
                flange={"name": f"Quick-Swap Crash-Couch Seat Flange {tag.upper()}{side}", "sheet": F_STR, "bolt": "3/8"},
                tabs=True,
            )
            b.tube(f"qseat_stub_{tag}_{side}", jp_b, jp_t, S_ID, name=f"Quick-Swap Seat Stub {tag.upper()}{side}", weldment=W_CHASSIS)

    # Rear Electric Motor / Gearbox Adapter Mounts (4x 3/8" coplanar flanges in rear motor bay!)
    y_mot = 6.5
    p_mf = b._joint_pos["fx_mot_f_L"][0]
    p_mr = b._joint_pos["fx_mot_r_L"][0]
    for side, s in (("L", 1.0), ("R", -1.0)):
        jm_r = b.cope(f"evmot_r_{side}", "fx_mot_r", point=pt(p_mr, s * y_mot, z_low))
        jm_f = b.cope(f"evmot_f_{side}", "fx_mot_f", point=pt(p_mf, s * y_mot, z_low))
        b.tube(f"evmot_rail_{side}", jm_r, jm_f, S_ID, name=f"EV Motor Sub-Rail {side}", weldment=W_CHASSIS)
        for tag, u_m in (("r", 0.22), ("f", 0.78)):
            jmb = b.cope(f"evmot_st_b_{tag}_{side}", f"evmot_rail_{side}", u=u_m)
            pm = b._joint_pos[jmb]
            jmt = b.joint(
                f"evmot_fl_{tag}_{side}",
                pt(pm[0], pm[1], z_low + 2.75),
                flange={"name": f"EV Motor / Gearbox Adapter Flange {tag.upper()}{side}", "sheet": F_STR, "bolt": "3/8"},
                tabs=True,
            )
            b.tube(f"evmot_stub_{tag}_{side}", jmb, jmt, S_ID, name=f"EV Motor Mount Stub {tag.upper()}{side}", weldment=W_CHASSIS)

    # Modular Steering Mounts (Centered Dash Cowl Flange + Twin Lower Front Rack/DBW Flanges)
    j_cowl_L = b.cope("cowl_x_L", up_seg["L"]["fw_dash"], u=0.88)
    j_cowl_R = b.cope("cowl_x_R", up_seg["R"]["fw_dash"], u=0.88)
    b.tube("cowl_cross", j_cowl_L, j_cowl_R, P_ID, name="Stealth Dash Cowl Crossbar", weldment=W_CHASSIS)

    j_st_b = b.cope("steer_cowl_b", "cowl_cross", u=0.50)
    pst = b._joint_pos[j_st_b]
    j_st_f = b.joint(
        "steer_cowl_fl",
        pt(pst[0] - 3.0, 0.0, pst[2] + 3.0),
        flange={"name": "Modular Steering Column / DBW Helm Flange", "sheet": F_STR, "bolt": "5/16"},
        tabs=True,
    )
    b.tube("steer_cowl_stub", j_st_b, j_st_f, S_ID, name="Steering Column / DBW Stub", weldment=W_CHASSIS)

    p_st_x = b._joint_pos["fx_steer_L"][0]
    for side, s in (("L", 1.0), ("R", -1.0)):
        jsr_b = b.cope(f"ev_rack_b_{side}", "fx_steer", point=pt(p_st_x, s * 3.5, z_low))
        jsr_t = b.joint(
            f"ev_rack_fl_{side}",
            pt(p_st_x, s * 3.5, z_low + 2.75),
            flange={"name": f"Steering Rack / DBW Actuator Flange {side}", "sheet": F_STR, "bolt": "5/16"},
            tabs=True,
        )
        b.tube(f"ev_rack_stub_{side}", jsr_b, jsr_t, S_ID, name=f"Steering Rack Stub {side}", weldment=W_CHASSIS)

    # =========================================================================
    # 5. FACETED F-117 STEALTH SIDEPOD BATTERY WINGS (With Native Laser-Cut Sheet Metal Covers!)
    # =========================================================================
    pod_taper = 4.5
    x_pod_ro = x_pod_r + pod_taper
    x_pod_fo = x_pod_f - pod_taper
    pod_outer_lo: dict[str, str] = {}
    pod_outer_up: dict[str, str] = {}

    for side, s in (("L", 1.0), ("R", -1.0)):
        # Crisp angular 1.25" faceted sidepods (flush with 1.25" main rails -> 0.000" gap for Stealth Covers!)
        jpl_ri = b.cope(f"spod_lo_ri_{side}", lo_seg[side]["fw_dash"], point=pt(x_pod_r, s * y_cockpit, z_low))
        jpl_fi = b.cope(f"spod_lo_fi_{side}", lo_seg[side]["fw_dash"], point=pt(x_pod_f, s * y_cockpit, z_low))
        jpl_ro = b.joint(f"spod_lo_ro_{side}", pt(x_pod_ro, s * y_pod, z_low))
        jpl_fo = b.joint(f"spod_lo_fo_{side}", pt(x_pod_fo, s * y_pod, z_low))

        t_pl_r = b.tube(f"spod_lo_r_{side}", jpl_ri, jpl_ro, P_ID, name=f"Stealth Sidepod Lower Rear {side}", weldment=W_CHASSIS)
        t_pl_o = b.tube(f"spod_lo_o_{side}", jpl_ro, jpl_fo, P_ID, name=f"Stealth Sidepod Lower Skirt {side}", weldment=W_CHASSIS)
        t_pl_f = b.tube(f"spod_lo_f_{side}", jpl_fo, jpl_fi, P_ID, name=f"Stealth Sidepod Lower Front {side}", weldment=W_CHASSIS)
        pod_outer_lo[side] = t_pl_o

        jpu_ri = b.cope(f"spod_up_ri_{side}", up_seg[side]["fw_dash"], point=pt(x_pod_r, s * y_cockpit, z_mid))
        jpu_fi = b.cope(f"spod_up_fi_{side}", up_seg[side]["fw_dash"], point=pt(x_pod_f, s * y_cockpit, z_mid))
        jpu_ro = b.joint(f"spod_up_ro_{side}", pt(x_pod_ro, s * y_pod, z_pod_up))
        jpu_fo = b.joint(f"spod_up_fo_{side}", pt(x_pod_fo, s * y_pod, z_pod_up))

        t_pu_r = b.tube(f"spod_up_r_{side}", jpu_ri, jpu_ro, P_ID, name=f"Stealth Sidepod Upper Rear {side}", weldment=W_CHASSIS)
        t_pu_o = b.tube(f"spod_up_o_{side}", jpu_ro, jpu_fo, P_ID, name=f"Stealth Sidepod Upper Chine {side}", weldment=W_CHASSIS)
        t_pu_f = b.tube(f"spod_up_f_{side}", jpu_fo, jpu_fi, P_ID, name=f"Stealth Sidepod Upper Front {side}", weldment=W_CHASSIS)
        pod_outer_up[side] = t_pu_o

        # Vertical outer chine posts bounding the planar sidepod skirt cover!
        jpv_r_lo = b.cope(f"spod_vr_lo_{side}", t_pl_o, u=0.14)
        jpv_r_hi = b.cope(f"spod_vr_hi_{side}", t_pu_o, u=0.14)
        t_pv_r   = b.tube(f"spod_post_r_{side}", jpv_r_lo, jpv_r_hi, P_ID, name=f"Sidepod Outer Post Rear {side}", weldment=W_CHASSIS)

        jpv_f_lo = b.cope(f"spod_vf_lo_{side}", t_pl_o, u=0.86)
        jpv_f_hi = b.cope(f"spod_vf_hi_{side}", t_pu_o, u=0.86)
        t_pv_f   = b.tube(f"spod_post_f_{side}", jpv_f_lo, jpv_f_hi, P_ID, name=f"Sidepod Outer Post Front {side}", weldment=W_CHASSIS)

        # Mid battery tray floor cross-tie
        jpt_i = b.cope(f"spod_tie_i_{side}", lo_seg[side]["fw_dash"], point=pt((x_pod_ro + x_pod_fo) / 2.0, s * y_cockpit, z_low))
        jpt_o = b.cope(f"spod_tie_o_{side}", t_pl_o, u=0.50)
        b.tube(f"spod_tie_{side}", jpt_i, jpt_o, S_ID, name=f"EV Battery Tray Floor Support {side}", weldment=W_CHASSIS)

        # NATIVE OSH CUT STEALTH SHEET-METAL SIDEPOD COVERS (Top Sloped Wing Deck + Vertical Outer Skirt!)
        if cfg.include_stealth_body:
            # Top sloped F-117 sidepod deck (coplanar: up_seg fw_dash + t_pu_r + t_pu_o + t_pu_f -> exact plane!)
            b.cover(
                f"stealth_pod_deck_{side}",
                f"Stealth Sidepod Top Deck {side}",
                [up_seg[side]["fw_dash"], t_pu_r, t_pu_o, t_pu_f],
                C_SKIN,
                side="positive",
            )
            # Outer vertical F-117 stealth side skirt panel!
            b.cover(
                f"stealth_pod_skirt_{side}",
                f"Stealth Sidepod Outer Skirt {side}",
                [t_pl_o, t_pv_r, t_pu_o, t_pv_f],
                C_SKIN,
                side="positive" if side == "L" else "negative",
            )

    # =========================================================================
    # 6. NATIVE OSH CUT STEALTH SHEET-METAL NOSE HOOD, REAR DECK & BELLY SKID PAN!
    # =========================================================================
    if cfg.include_stealth_body:
        # 1) Planar sloped F-117 Stealth Nose Hood Panel!
        b.cover(
            "stealth_nose_hood",
            "Stealth Faceted Nose Hood",
            [up_seg["L"]["fsusp_f_nose"], "nose_up_x", up_seg["R"]["fsusp_f_nose"], "hood_rear_x"],
            C_SKIN,
            side="positive",
        )
        # 2) Planar Kamm-Tail Rear EV Motor Deck Panel (center-inset -> cleanly clears uprights below & shock towers above!)
        b.cover(
            "stealth_rear_deck",
            "Stealth Kamm-Tail Rear Deck",
            [up_seg["L"]["tail_fw"], "tail_up_x", up_seg["R"]["tail_fw"], "rdeck_f_x"],
            C_SKIN,
            side="center",
        )
        # 3) Full-Length Flat Belly Skid Pan (0.120" heavy steel on Dirt, 0.075" aero undertray on Paved!)
        b.cover(
            "stealth_belly_pan",
            "Stealth Underbody Belly Skid Pan",
            [
                lo_seg["L"]["tail_fw"], lo_seg["L"]["fw_dash"], lo_seg["L"]["dash_fsusp_r"], lo_seg["L"]["fsusp_r_fsusp_f"],
                "fskid_x",
                lo_seg["R"]["fsusp_r_fsusp_f"], lo_seg["R"]["dash_fsusp_r"], lo_seg["R"]["fw_dash"], lo_seg["R"]["tail_fw"],
                "tail_lo_x",
            ],
            C_SKID,
            side="negative",
        )

    # =========================================================================
    # 7. WELDMENT 2: FULL FIGHTER-JET STEALTH CANOPY (4 Coplanar Horizontal Bolted/Hinged Flanges!)
    # =========================================================================
    x_can_f = x_dash - 1.5       # Front windshield A-pillar cowl mounts (cleanly forward of sidepod deck!)
    x_can_r = x_tail + 4.0       # Swept fastback rear tail mounts (full stealth fastback canopy!)
    can_flanges: dict[str, str] = {}

    for side, s in (("L", 1.0), ("R", -1.0)):
        def _can_fc(lbl: str, stub_id: str) -> dict[str, Any]:
            fc: dict[str, Any] = {"name": lbl, "sheet": F_STR, "bolt": "5/16"}
            if cfg.include_canopy:
                fc["plane"] = stub_id
            return fc

        # Front cowl canopy mount stub + flange
        jcf_b = b.cope(f"can_f_stub_b_{side}", up_seg[side]["fw_dash"], point=pt(x_can_f, s * y_cockpit, z_mid))
        jcf_kw: dict[str, Any] = {"flange": _can_fc(f"Canopy Front Cowl Flange {side}", f"can_f_stub_{side}")}
        if not cfg.include_canopy:
            jcf_kw["tabs"] = True
        jcf_t = b.joint(f"can_f_fl_{side}", pt(x_can_f, s * y_cockpit, z_canopy_base), **jcf_kw)
        b.tube(f"can_f_stub_{side}", jcf_b, jcf_t, P_ID, name=f"Canopy Front Mount Stub {side}", weldment=W_CHASSIS)
        can_flanges[f"f_{side}"] = jcf_t

        # Rear fastback canopy hinge/mount stub + flange (at u = 0.17 on tail_fw -> Z = z_canopy_base!)
        jcr_b = b.cope(f"can_r_stub_b_{side}", up_seg[side]["tail_fw"], u=0.17)
        p_cr = b._joint_pos[jcr_b]
        jcr_kw: dict[str, Any] = {"flange": _can_fc(f"Canopy Rear Hinge Flange {side}", f"can_r_stub_{side}")}
        if not cfg.include_canopy:
            jcr_kw["tabs"] = True
        jcr_t = b.joint(f"can_r_fl_{side}", pt(p_cr[0], p_cr[1], z_canopy_base + 2.0), **jcr_kw)
        b.tube(f"can_r_stub_{side}", jcr_b, jcr_t, P_ID, name=f"Canopy Rear Hinge Stub {side}", weldment=W_CHASSIS)
        can_flanges[f"r_{side}"] = jcr_t

    if cfg.include_canopy:
        # Dramatic Fighter-Jet / F-117 Angular Canopy Silhouette:
        # Front cowl (x_dash-3, +/-11, z_canopy_base) -> Windshield Brow Peak (x_dash-21, +/-7.2, z_peak-2.0)
        # -> Main Cockpit Crown (x_firewall+5, +/-7.2, z_peak) -> Swept Fastback Tail (x_can_r, +/-10, z_canopy_base+2)
        x_brow = x_dash - 21.0
        x_crown = x_firewall + 5.0
        y_can_top = 7.2
        z_brow = z_peak - 2.0

        can_rails: dict[str, list[str]] = {}
        for side, s in (("L", 1.0), ("R", -1.0)):
            p_f = b._joint_pos[can_flanges[f"f_{side}"]]
            p_r = b._joint_pos[can_flanges[f"r_{side}"]]
            ctids = b.bent_run(
                f"canopy_arch_{side}",
                [
                    p_f,
                    pt(x_brow,  s * y_can_top, z_brow),
                    pt(x_crown, s * y_can_top, z_peak),
                    p_r,
                ],
                P_ID,
                P_CLR,
                start_joint=can_flanges[f"f_{side}"],
                end_joint=can_flanges[f"r_{side}"],
                weldment=W_CANOPY,
                label=f"Fighter Canopy Spine {side}",
            )
            can_rails[side] = ctids  # seg 0: raked windshield A-pillar, seg 1: roof halo, seg 2: fastback slope!

        # Windshield Brow Header Crossbar (on roof halo just aft of brow bend)
        j_cb_L = b.cope("can_brow_L", can_rails["L"][1], u=0.22)
        j_cb_R = b.cope("can_brow_R", can_rails["R"][1], u=0.22)
        t_cb = b.tube("can_brow_x", j_cb_L, j_cb_R, P_ID, name="Canopy Windshield Brow Bar", weldment=W_CANOPY)

        # Main Overhead Roll Crown Crossbar (just ahead of crown bend)
        j_cc_L = b.cope("can_crown_L", can_rails["L"][1], u=0.78)
        j_cc_R = b.cope("can_crown_R", can_rails["R"][1], u=0.78)
        t_cc = b.tube("can_crown_x", j_cc_L, j_cc_R, P_ID, name="Canopy Roll Crown Crossbar", weldment=W_CANOPY)

        # Fastback Mid & Lower Crossbars (define planar Stealth Fastback Rear Spine Cover!)
        j_fb1_L = b.cope("can_fb1_L", can_rails["L"][2], u=0.25)
        j_fb1_R = b.cope("can_fb1_R", can_rails["R"][2], u=0.25)
        t_fb1 = b.tube("can_fb1_x", j_fb1_L, j_fb1_R, P_ID, name="Fastback Upper Spine Bar", weldment=W_CANOPY)

        j_fb2_L = b.cope("can_fb2_L", can_rails["L"][2], u=0.78)
        j_fb2_R = b.cope("can_fb2_R", can_rails["R"][2], u=0.78)
        t_fb2 = b.tube("can_fb2_x", j_fb2_L, j_fb2_R, P_ID, name="Fastback Lower Spine Bar", weldment=W_CANOPY)

        # Stealth Roof & Fastback Sheet-Metal Skin Covers! (Front windshield & side glazing stay open!)
        if cfg.include_stealth_body:
            b.cover(
                "stealth_canopy_roof",
                "Stealth Canopy Roof Panel",
                [can_rails["L"][1], t_cb, can_rails["R"][1], t_cc],
                C_SKIN,
                side="positive",
            )
            b.cover(
                "stealth_fastback_panel",
                "Stealth Fastback Rear Canopy Spine",
                [can_rails["L"][2], t_fb1, can_rails["R"][2], t_fb2],
                C_SKIN,
                side="positive",
            )

    meta = {
        "config": asdict(cfg),
        "resolved_params": p,
        "key_dimensions_in": {
            "variant": cfg.variant,
            "wheelbase_length": wb,
            "track_width": tw,
            "ground_clearance_design": p["ground_clearance"],
            "overall_frame_length": r3(x_nose_tip - x_tail + PRI["od"]),
            "total_ride_height_from_ground": r3(z_peak + PRI["od"] / 2.0 + p["ground_clearance"]),
            "shock_tower_height": z_tower,
            "universal_seat_pattern": "12.0 x 13.0 in (4x 3/8-in flanges, direct swap with 3-DOF Crash Couch)",
            "stealth_sheet_covers": len(b.covers),
        },
        "tube_count": len(b.tubes),
        "joint_count": len(b.joints),
        "cover_count": len(b.covers),
    }
    return b.to_dict(), meta


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate parametric Stealth EV OSH Cut Tube Designer JSON.")
    parser.add_argument("--variant", choices=["paved", "dirt"], default="paved")
    parser.add_argument("--wheelbase-length", type=float, default=None)
    parser.add_argument("--track-width", type=float, default=None)
    parser.add_argument("--no-canopy", action="store_true")
    parser.add_argument("--no-body", action="store_true")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    cfg = StealthEVConfig(
        variant=args.variant,
        wheelbase_length=args.wheelbase_length,
        track_width=args.track_width,
        include_canopy=not args.no_canopy,
        include_stealth_body=not args.no_body,
    )
    design, meta = build_stealth_ev(cfg)
    out = args.out or Path(f"build/stealth_ev_{cfg.variant}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(design, indent=2), encoding="utf-8")
    print(f"Generated {out} ({meta['tube_count']} tubes, {meta['joint_count']} joints, {meta['cover_count']} stealth covers)")
    print(json.dumps(meta["key_dimensions_in"], indent=2))


if __name__ == "__main__":
    main()
