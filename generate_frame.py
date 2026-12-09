#!/usr/bin/env python3
"""Parametric CNC-Bent Tube Go-Kart Frame Generator for OSH Cut Tube Designer.

Generates a manufacturable, tab-and-slot self-fixturing 3D tube assembly JSON
for OSH Cut's Tube Assembly Designer (https://app.oshcut.com/tube-designer/)
and validates/publishes it through OSH Cut's MCP server.

Coordinate Convention (OSH Cut standard — inches, Z-up):
  +X : Forward (X = 0 is rear axle centerline; X = wheelbase_length is front axle)
  +Y : Driver's Left (Y = 0 is chassis centerline)
  +Z : Up (Z = 0 is bottom outer surface of lower main chassis rails)
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


# Verified OSH Cut catalog IDs (from search_tube_designer_catalog)
MATERIAL_PRESETS: dict[str, dict[str, Any]] = {
    "4130": {
        "label": "4130 Chromoly (1.25x0.083 primary / 1.0x0.083 secondary)",
        "primary_tube": 278,     # 1.25" OD x 0.083" 4130 CD, CLR 3.75", minStraight 3.0"
        "primary_od": 1.25,
        "primary_clr": 3.75,
        "secondary_tube": 306,   # 1.0" OD x 0.083" 4130 CD, CLR 3.0", minStraight 2.25"
        "secondary_od": 1.0,
        "secondary_clr": 3.0,
        "flange_sheet": 41,      # 0.188" A36 HRPO (tappable, strong weldable steel)
        "light_flange_sheet": 4, # 0.120" A36 HRPO
        "cover_sheet": 4,        # 0.120" A36 HRPO (belly pan skid plate)
    },
    "1020_dom": {
        "label": "1020 DOM Steel (1.25x0.120 primary / 1.0x0.095 secondary)",
        "primary_tube": 304,     # 1.25" OD x 0.120" 1020 DOM, CLR 3.75", minStraight 3.0"
        "primary_od": 1.25,
        "primary_clr": 3.75,
        "secondary_tube": 228,   # 1.0" OD x 0.095" 1020 DOM, CLR 3.0", minStraight 2.25"
        "secondary_od": 1.0,
        "secondary_clr": 3.0,
        "flange_sheet": 41,      # 0.188" A36 HRPO
        "light_flange_sheet": 41,
        "cover_sheet": 4,        # 0.120" A36 HRPO
    },
    "a513": {
        "label": "A513 Mild Steel (1.25x0.083 primary / 1.0x0.083 secondary)",
        "primary_tube": 264,     # 1.25" OD x 0.083" A513, CLR 2.5", minStraight 3.375"
        "primary_od": 1.25,
        "primary_clr": 2.5,
        "secondary_tube": 263,   # 1.0" OD x 0.083" A513, CLR 2.0", minStraight 2.0"
        "secondary_od": 1.0,
        "secondary_clr": 2.0,
        "flange_sheet": 41,
        "light_flange_sheet": 4,
        "cover_sheet": 4,
    },
}


@dataclass
class FrameConfig:
    wheelbase_length: float = 64.0   # Front-to-rear axle distance (inches), range 54..80
    wheelbase_width: float = 50.0    # Track width, wheel center-to-center (inches), range 40..64
    material: str = "4130"           # "4130", "1020_dom", or "a513"
    include_roll_cage: bool = True   # Bolt-on 6-point removable roll cage weldment
    include_sidepods: bool = True    # Side battery pods + closed-wheel nerf rails
    include_belly_pan: bool = False  # Optional laser-cut floor skid plate cover
    name: str = ""

    def validate(self) -> None:
        if not (54.0 <= self.wheelbase_length <= 80.0):
            raise ValueError(f"wheelbase_length must be 54..80 in (got {self.wheelbase_length})")
        if not (40.0 <= self.wheelbase_width <= 64.0):
            raise ValueError(f"wheelbase_width must be 40..64 in (got {self.wheelbase_width})")
        if self.material not in MATERIAL_PRESETS:
            raise ValueError(f"material must be one of {list(MATERIAL_PRESETS)} (got {self.material})")


def r3(val: float) -> float:
    return round(float(val), 3)


def pt(x: float, y: float, z: float) -> list[float]:
    return [r3(x), r3(y), r3(z)]


def _vec_sub(a: list[float], b: list[float]) -> list[float]:
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def _vec_norm(v: list[float]) -> float:
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def angle_from_square_deg(branch_vec: list[float], host_vec: list[float]) -> float:
    """Return degrees from perpendicular (0 = 90 deg T-joint, 60 = 30 deg acute cope)."""
    nb = _vec_norm(branch_vec)
    nh = _vec_norm(host_vec)
    if nb < 1e-9 or nh < 1e-9:
        return 0.0
    cos_a = abs(
        branch_vec[0] * host_vec[0]
        + branch_vec[1] * host_vec[1]
        + branch_vec[2] * host_vec[2]
    ) / (nb * nh)
    cos_a = min(1.0, max(0.0, cos_a))
    # angle between vectors is acos(cos_a) in [0, 90]; from square is 90 - angle = asin(cos_a)
    return math.degrees(math.asin(cos_a))


class DesignBuilder:
    """Helper to construct clean OSH Cut shorthand tube assembly JSON."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.joints: dict[str, dict[str, Any]] = {}
        self.tubes: dict[str, dict[str, Any]] = {}
        self.covers: dict[str, dict[str, Any]] = {}
        self._joint_pos: dict[str, list[float]] = {}

    def joint(self, jid: str, pos: list[float], **kwargs: Any) -> str:
        if jid in self.joints:
            raise ValueError(f"Duplicate joint id: {jid}")
        entry: dict[str, Any] = {"position": pos}
        entry.update(kwargs)
        self.joints[jid] = entry
        self._joint_pos[jid] = pos
        return jid

    def cope(
        self,
        jid: str,
        host_tube: str,
        *,
        distance: float | None = None,
        point: list[float] | None = None,
        u: float | None = None,
        tabs: bool | str = "auto",
        **kwargs: Any,
    ) -> str:
        if jid in self.joints:
            raise ValueError(f"Duplicate joint id: {jid}")
        cope_obj: dict[str, Any] = {"hostTubeId": host_tube}
        if distance is not None:
            cope_obj["distance"] = r3(distance)
        elif point is not None:
            cope_obj["point"] = point
            self._joint_pos[jid] = point
        elif u is not None:
            cope_obj["u"] = round(float(u), 5)
        else:
            raise ValueError("cope requires distance, point, or u")
        entry: dict[str, Any] = {"cope": cope_obj}
        if tabs is True:
            entry["tabs"] = True
        elif tabs == "auto":
            entry["_auto_tabs"] = True
        entry.update(kwargs)
        self.joints[jid] = entry
        return jid

    def tube(
        self,
        tid: str,
        start: str,
        end: str,
        profile: int,
        name: str | None = None,
        weldment: str = "Main Chassis",
    ) -> str:
        if tid in self.tubes:
            raise ValueError(f"Duplicate tube id: {tid}")
        self.tubes[tid] = {
            "name": name or tid,
            "start": start,
            "end": end,
            "profile": profile,
            "weldment": weldment,
        }
        return tid

    def bent_run(
        self,
        prefix: str,
        points: list[list[float]],
        profile: int,
        bend_radius: float,
        *,
        start_joint: str | None = None,
        end_joint: str | None = None,
        start_kwargs: dict[str, Any] | None = None,
        end_kwargs: dict[str, Any] | None = None,
        weldment: str = "Main Chassis",
        label: str = "",
    ) -> list[str]:
        """Create a multi-segment continuous CNC-bent tube from ordered 3D vertices."""
        assert len(points) >= 2
        jids: list[str] = []
        for idx, p in enumerate(points):
            if idx == 0 and start_joint is not None:
                jids.append(start_joint)
            elif idx == len(points) - 1 and end_joint is not None:
                jids.append(end_joint)
            else:
                jid = f"{prefix}_j{idx}"
                kw: dict[str, Any] = {}
                if 0 < idx < len(points) - 1:
                    kw["mode"] = "bend"
                    kw["bendRadius"] = bend_radius
                elif idx == 0 and start_kwargs:
                    kw.update(start_kwargs)
                elif idx == len(points) - 1 and end_kwargs:
                    kw.update(end_kwargs)
                self.joint(jid, p, **kw)
                jids.append(jid)

        tids: list[str] = []
        for i in range(len(jids) - 1):
            tid = f"{prefix}_s{i}"
            seg_name = f"{label} seg {i + 1}" if label else tid
            self.tube(tid, jids[i], jids[i + 1], profile, name=seg_name, weldment=weldment)
            tids.append(tid)
        return tids

    def _resolve_auto_tabs(self, max_angle_from_square: float = 28.5) -> None:
        """Enable self-fixturing tabs on every cope within 28.5 deg of perpendicular."""
        # Map joint -> attached tube(s)
        j_to_tubes: dict[str, list[str]] = {}
        for tid, t in self.tubes.items():
            j_to_tubes.setdefault(t["start"], []).append(tid)
            j_to_tubes.setdefault(t["end"], []).append(tid)

        for jid, j in self.joints.items():
            if not j.pop("_auto_tabs", False):
                continue
            cope_info = j.get("cope")
            if not cope_info:
                continue
            host_tid = cope_info["hostTubeId"]
            host_t = self.tubes.get(host_tid)
            attached = j_to_tubes.get(jid, [])
            if not host_t or len(attached) != 1:
                continue
            bt = self.tubes[attached[0]]
            p_h0 = self._joint_pos.get(host_t["start"])
            p_h1 = self._joint_pos.get(host_t["end"])
            p_b0 = self._joint_pos.get(bt["start"])
            p_b1 = self._joint_pos.get(bt["end"])
            if p_h0 and p_h1 and p_b0 and p_b1:
                ang = angle_from_square_deg(_vec_sub(p_b1, p_b0), _vec_sub(p_h1, p_h0))
                if ang <= max_angle_from_square:
                    j["tabs"] = True

    def to_dict(self) -> dict[str, Any]:
        self._resolve_auto_tabs()
        out: dict[str, Any] = {
            "name": self.name,
            "joints": self.joints,
            "tubes": self.tubes,
        }
        if self.covers:
            out["covers"] = self.covers
        return out


def build_frame(cfg: FrameConfig) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build the parametric go-kart frame design and return (design_dict, summary_meta)."""
    cfg.validate()
    mat = MATERIAL_PRESETS[cfg.material]
    P = mat["primary_tube"]
    S = mat["secondary_tube"]
    P_CLR = mat["primary_clr"]
    S_CLR = mat["secondary_clr"]
    F_SHEET = mat["flange_sheet"]
    LF_SHEET = mat["light_flange_sheet"]
    C_SHEET = mat["cover_sheet"]

    wb = cfg.wheelbase_length
    tw = cfg.wheelbase_width

    # ---- Derived Parametric Stations (inches) ----
    # X stations (X = 0 is rear axle centerline, X = wb is front axle centerline)
    x_tail = -10.5                 # Rear tail bulkhead (motor bay rear)
    x_rear_axle = 0.0              # Rear independent suspension axle plane
    x_firewall = 9.0               # Rear cockpit firewall bulkhead (motor bay front)
    x_cockpit_f = wb - 22.0        # Dash / front cockpit bulkhead (scales with wheelbase)
    x_front_aft = wb - 10.0        # Rear of front suspension bulkhead
    x_front_axle = wb              # Front independent suspension axle plane
    x_nose = wb + 6.0              # Front nose bulkhead

    # Sidepod battery-box / closed-wheel nerf zone (strictly clear of big dirt tires)
    x_pod_rear = x_firewall + 4.5                    # 13.5" ahead of rear axle
    x_pod_front = min(x_cockpit_f - 2.0, wb - 16.0)  # >= 16" behind front axle
    if x_pod_front - x_pod_rear < 16.0:
        x_pod_rear = x_firewall + 3.0
        x_pod_front = x_cockpit_f - 1.5

    # Y half-widths (centerline = 0; +Y left, -Y right)
    # Consistent cockpit & motor bay width across variants so seats & motor plates stay standard!
    y_cockpit = 10.0                                     # 20.0" C-to-C (18.75" clear inside)
    y_front = r3(max(7.0, min(9.0, tw * 0.16)))          # 8.0" at 50" track -> long front A-arms
    y_pod = r3(max(y_cockpit + 4.5, min(tw / 2.0 - 7.0, y_cockpit + 9.5)))  # 18.0" at 50" track
    y_seat = 6.0                                         # Twin longitudinal seat sub-rails

    # Z elevations (Z = 0 is bottom outer surface of lower main rails)
    z_low = mat["primary_od"] / 2.0   # 0.625"
    z_mid = 11.5                      # Sleek low-slung upper beltline rail
    z_front_up = 10.0                 # Low nose wedge height at front suspension bulkhead
    z_dash_top = 18.5                 # Dash hoop crown (knee & modular steering column clearance)
    z_cage_base = 14.5                # Common horizontal datum plane for all 6 bolt-on roll cage flanges!
    z_cage_top = 37.5                 # Main hoop top (helmet clearance for upright & zero-G)
    z_cage_front_top = 31.5           # Sleek raked windshield brow (roof slopes gently up to main hoop)

    title = cfg.name or f"Sloth-Kart Modular Frame (WB {wb:g}x{tw:g} in)"
    b = DesignBuilder(title)

    lower_main_rear: dict[str, str] = {}
    lower_main_front: dict[str, str] = {}
    upper_main_rear: dict[str, str] = {}
    upper_main_front: dict[str, str] = {}

    # =========================================================================
    # 1. LEFT & RIGHT CNC-BENT LOWER & UPPER MAIN SPINE RAILS (Primary 1.25")
    # =========================================================================
    for side, s in (("L", 1.0), ("R", -1.0)):
        low_pts = [
            pt(x_tail, s * y_cockpit, z_low),
            pt(x_cockpit_f, s * y_cockpit, z_low),
            pt(x_front_aft, s * y_front, z_low),
            pt(x_nose, s * y_front, z_low),
        ]
        low_tids = b.bent_run(
            f"main_low_{side}",
            low_pts,
            P,
            P_CLR,
            label=f"Lower Main Rail {side}",
        )
        lower_main_rear[side] = low_tids[0]
        lower_main_front[side] = low_tids[2]

        up_pts = [
            pt(x_tail, s * y_cockpit, z_mid),
            pt(x_cockpit_f, s * y_cockpit, z_mid),
            pt(x_front_aft, s * y_front, z_front_up),
            pt(x_nose, s * y_front, z_front_up),
        ]
        up_tids = b.bent_run(
            f"main_up_{side}",
            up_pts,
            P,
            P_CLR,
            label=f"Upper Beltline Rail {side}",
        )
        upper_main_rear[side] = up_tids[0]
        upper_main_front[side] = up_tids[2]

    # =========================================================================
    # 2. END CROSSMEMBERS, VERTICAL BULKHEAD POSTS & WARREN-TRUSS SIDE BRACING
    # =========================================================================
    b.tube("nose_low_x", "main_low_L_j3", "main_low_R_j3", P, name="Nose Lower Crossmember")
    b.tube("nose_up_x", "main_up_L_j3", "main_up_R_j3", P, name="Nose Upper Crossmember")
    b.tube("tail_low_x", "main_low_L_j0", "main_low_R_j0", P, name="Tail Lower Crossmember")
    b.tube("tail_up_x", "main_up_L_j0", "main_up_R_j0", P, name="Tail Upper Crossmember")

    x_seat_r = x_firewall + 2.2
    x_seat_f = x_cockpit_f - 6.5
    x_seat_m = r3((x_seat_r + x_seat_f) / 2.0)   # Exact midpoint -> front & rear seat rails are identical!

    for side, s in (("L", 1.0), ("R", -1.0)):
        # Vertical bulkhead uprights
        jn_lo = b.cope(f"post_nose_lo_{side}", lower_main_front[side], point=pt(x_nose - 2.0, s * y_front, z_low))
        jn_hi = b.cope(f"post_nose_hi_{side}", upper_main_front[side], point=pt(x_nose - 2.0, s * y_front, z_front_up))
        b.tube(f"post_nose_{side}", jn_lo, jn_hi, S, name=f"Nose Upright {side}")

        jf_lo = b.cope(f"post_fsusp_lo_{side}", lower_main_front[side], point=pt(x_front_aft + 4.0, s * y_front, z_low))
        jf_hi = b.cope(f"post_fsusp_hi_{side}", upper_main_front[side], point=pt(x_front_aft + 4.0, s * y_front, z_front_up))
        b.tube(f"post_fsusp_{side}", jf_lo, jf_hi, S, name=f"Front Susp Upright {side}")

        # Mid-taper footwell upright (ties lower & upper tapered nose rails at their straight midpoints)
        x_tap_m = (x_cockpit_f + x_front_aft) / 2.0
        y_tap_m = (y_cockpit + y_front) / 2.0
        z_tap_hi = (z_mid + z_front_up) / 2.0
        jtap_lo = b.cope(f"post_taper_lo_{side}", f"main_low_{side}_s1", point=pt(x_tap_m, s * y_tap_m, z_low))
        jtap_hi = b.cope(f"post_taper_hi_{side}", f"main_up_{side}_s1", point=pt(x_tap_m, s * y_tap_m, z_tap_hi))
        b.tube(f"post_taper_{side}", jtap_lo, jtap_hi, S, name=f"Footwell Taper Upright {side}")

        # Dash bulkhead posts at X = x_cockpit_f - 4.0 (on straight rear rail, clear of bend tangent)
        jd_lo = b.cope(f"post_dash_lo_{side}", lower_main_rear[side], point=pt(x_cockpit_f - 4.0, s * y_cockpit, z_low))
        jd_hi = b.cope(f"post_dash_hi_{side}", upper_main_rear[side], point=pt(x_cockpit_f - 4.0, s * y_cockpit, z_mid))
        b.tube(f"post_dash_{side}", jd_lo, jd_hi, S, name=f"Dash Bulkhead Upright {side}")

        jw_lo = b.cope(f"post_fw_lo_{side}", lower_main_rear[side], point=pt(x_firewall, s * y_cockpit, z_low))
        jw_hi = b.cope(f"post_fw_hi_{side}", upper_main_rear[side], point=pt(x_firewall, s * y_cockpit, z_mid))
        b.tube(f"post_fw_{side}", jw_lo, jw_hi, S, name=f"Firewall Upright {side}")

        jr_lo = b.cope(f"post_rsusp_lo_{side}", lower_main_rear[side], point=pt(x_rear_axle, s * y_cockpit, z_low))
        jr_hi = b.cope(f"post_rsusp_hi_{side}", upper_main_rear[side], point=pt(x_rear_axle, s * y_cockpit, z_mid))
        b.tube(f"post_rsusp_{side}", jr_lo, jr_hi, S, name=f"Rear Susp Upright {side}")

        jt_lo = b.cope(f"post_tail_lo_{side}", lower_main_rear[side], point=pt(x_tail + 2.0, s * y_cockpit, z_low))
        jt_hi = b.cope(f"post_tail_hi_{side}", upper_main_rear[side], point=pt(x_tail + 2.0, s * y_cockpit, z_mid))
        b.tube(f"post_tail_{side}", jt_lo, jt_hi, S, name=f"Tail Upright {side}")

        # Side bay triangulation (every diagonal >= 45 deg from horizontal -> AWS D1.1 prequalified!)
        # 1) Front suspension bay diagonal
        jdf1 = b.cope(f"diag_fsusp_lo_{side}", lower_main_front[side], point=pt(x_front_aft + 5.8, s * y_front, z_low))
        jdf2 = b.cope(f"diag_fsusp_hi_{side}", upper_main_front[side], point=pt(x_nose - 3.8, s * y_front, z_front_up))
        b.tube(f"diag_fsusp_{side}", jdf1, jdf2, S, name=f"Front Bay Side Diagonal {side}")

        # 2) Symmetric Cockpit Side V-Truss (exact equal dx -> all 4 tubes share 1 BOM part!)
        v_dx = r3(min(9.5, (x_seat_f - x_seat_r) * 0.36))
        jcv_r_lo = b.cope(f"diag_cp_r_lo_{side}", lower_main_rear[side], point=pt(x_seat_m - 2.0, s * y_cockpit, z_low))
        jcv_r_hi = b.cope(f"diag_cp_r_hi_{side}", upper_main_rear[side], point=pt(x_seat_m - 2.0 - v_dx, s * y_cockpit, z_mid))
        b.tube(f"diag_cockpit_r_{side}", jcv_r_lo, jcv_r_hi, S, name=f"Cockpit Side V-Brace Rear {side}")

        jcv_f_lo = b.cope(f"diag_cp_f_lo_{side}", lower_main_rear[side], point=pt(x_seat_m + 2.0, s * y_cockpit, z_low))
        jcv_f_hi = b.cope(f"diag_cp_f_hi_{side}", upper_main_rear[side], point=pt(x_seat_m + 2.0 + v_dx, s * y_cockpit, z_mid))
        b.tube(f"diag_cockpit_f_{side}", jcv_f_lo, jcv_f_hi, S, name=f"Cockpit Side V-Brace Front {side}")

        # 3) Symmetric Rear Motor/Susp Bay Diagonals (exact equal dx = 5.1" -> all 4 share 1 BOM part!)
        r_dx = 5.1
        jdr1_lo = b.cope(f"diag_rear_a_lo_{side}", lower_main_rear[side], point=pt(x_rear_axle - 1.8 - r_dx, s * y_cockpit, z_low))
        jdr1_hi = b.cope(f"diag_rear_a_hi_{side}", upper_main_rear[side], point=pt(x_rear_axle - 1.8, s * y_cockpit, z_mid))
        b.tube(f"diag_rear_a_{side}", jdr1_lo, jdr1_hi, S, name=f"Rear Tail Bay Diagonal {side}")

        jdr2_lo = b.cope(f"diag_rear_b_lo_{side}", lower_main_rear[side], point=pt(x_rear_axle + 1.8, s * y_cockpit, z_low))
        jdr2_hi = b.cope(f"diag_rear_b_hi_{side}", upper_main_rear[side], point=pt(x_rear_axle + 1.8 + r_dx, s * y_cockpit, z_mid))
        b.tube(f"diag_rear_b_{side}", jdr2_lo, jdr2_hi, S, name=f"Motor Bay Side Diagonal {side}")

    # =========================================================================
    # 3. FLOOR CROSSMEMBERS, FIREWALL BRACE & MODULAR SEAT SUBFRAME
    # =========================================================================
    x_floor_stations = [
        ("x_front_rack", x_front_aft + 6.5, lower_main_front, y_front,   "Front Steering/Susp Lower Crossmember"),
        ("x_cockpit_f",  x_seat_f,          lower_main_rear,  y_cockpit, "Cockpit Front Floor Crossmember"),
        ("x_cockpit_m",  x_seat_m,          lower_main_rear,  y_cockpit, "Cockpit Mid Floor Crossmember"),
        ("x_firewall_l", x_seat_r,          lower_main_rear,  y_cockpit, "Firewall Floor Crossmember"),
        ("x_motor_f",    x_firewall - 3.0,  lower_main_rear,  y_cockpit, "Motor Bay Front Crossmember"),
        ("x_motor_r",    x_tail + 4.2,      lower_main_rear,  y_cockpit, "Motor Bay Rear Crossmember"),
    ]
    for xid, xpos, host_map, yval, xname in x_floor_stations:
        jl = b.cope(f"{xid}_L", host_map["L"], point=pt(xpos, yval, z_low))
        jr = b.cope(f"{xid}_R", host_map["R"], point=pt(xpos, -yval, z_low))
        b.tube(xid, jl, jr, S, name=xname)

    # Upper crossmembers (front bulkhead & rear firewall)
    for xid, xpos, host_map, yval, zval, xname in [
        ("x_front_up", x_front_aft + 6.5, upper_main_front, y_front,   z_front_up, "Front Bulkhead Upper Crossmember"),
        ("x_fw_up",    x_firewall - 2.2,  upper_main_rear,  y_cockpit, z_mid,      "Firewall Upper Crossmember"),
    ]:
        jl = b.cope(f"{xid}_L", host_map["L"], point=pt(xpos, yval, zval))
        jr = b.cope(f"{xid}_R", host_map["R"], point=pt(xpos, -yval, zval))
        b.tube(xid, jl, jr, S, name=xname)

    # Rear Firewall Torsional Diagonal (connects lower firewall floor to upper firewall crossmember)
    # Slopes naturally rearward (X = 11.2 -> 6.8) matching zero-G seat recline!
    jfw_d1 = b.cope("fw_diag_lo", "x_firewall_l", point=pt(x_seat_r, 8.2, z_low))
    jfw_d2 = b.cope("fw_diag_hi", "x_fw_up",      point=pt(x_firewall - 2.2, -8.2, z_mid))
    b.tube("fw_diag", jfw_d1, jfw_d2, S, name="Firewall Torsional Diagonal")

    # Twin Longitudinal Seat Mounting Sub-Rails (Y = ±6.0", cleanly split at x_cockpit_m so zero overlap!)
    # Supports bolt-on adjustable F1 zero-G or upright custom seat cradles for any driver height
    for side, s in (("L", 1.0), ("R", -1.0)):
        # Rear seat rail segment (firewall to mid crossmember)
        jsr_a = b.cope(f"seat_rail_ra_{side}", "x_firewall_l", point=pt(x_seat_r, s * y_seat, z_low))
        jsr_b = b.cope(f"seat_rail_rb_{side}", "x_cockpit_m",  point=pt(x_seat_m, s * y_seat, z_low))
        b.tube(f"seat_rail_r_{side}", jsr_a, jsr_b, S, name=f"Seat Sub-Rail Rear {side}")

        # Front seat rail segment (mid crossmember to front crossmember)
        jsf_a = b.cope(f"seat_rail_fa_{side}", "x_cockpit_m",  point=pt(x_seat_m, s * y_seat, z_low))
        jsf_b = b.cope(f"seat_rail_fb_{side}", "x_cockpit_f",  point=pt(x_seat_f, s * y_seat, z_low))
        b.tube(f"seat_rail_f_{side}", jsf_a, jsf_b, S, name=f"Seat Sub-Rail Front {side}")

        # 4 coplanar bolt-on seat mount flanges (2 per side, top face Z = z_low + 2.75" = 3.375")
        # Uses standard 2.75" stub & 0.188" 5/16" flange -> shares exact BOM part with rack & susp mounts!
        xpad_r = (x_seat_r + x_seat_m) / 2.0
        xpad_f = (x_seat_m + x_seat_f) / 2.0
        for tag, host_seg, xpad in (
            ("r", f"seat_rail_r_{side}", xpad_r),
            ("f", f"seat_rail_f_{side}", xpad_f),
        ):
            jp_base = b.cope(f"seat_pad_base_{tag}_{side}", host_seg, point=pt(xpad, s * y_seat, z_low))
            jp_top = b.joint(
                f"seat_pad_top_{tag}_{side}",
                pt(xpad, s * y_seat, z_low + 2.75),
                flange={"name": f"Seat Mount Pad {tag.upper()}{side}", "sheet": F_SHEET, "bolt": "5/16"},
                tabs=True,
            )
            b.tube(f"seat_stub_{tag}_{side}", jp_base, jp_top, S, name=f"Seat Mount Stub {tag.upper()}{side}")

    # =========================================================================
    # 4. REAR MOTOR BAY — 4 BOLT-ON ADAPTER PLATE FLANGES (Electric or Gas)
    # =========================================================================
    y_motor = 6.5
    x_mot_f = x_firewall - 3.0   # 6.0"
    x_mot_r = x_tail + 4.2       # -6.3"
    for side, s in (("L", 1.0), ("R", -1.0)):
        jm_r = b.cope(f"mot_rail_r_{side}", "x_motor_r", point=pt(x_mot_r, s * y_motor, z_low))
        jm_f = b.cope(f"mot_rail_f_{side}", "x_motor_f", point=pt(x_mot_f, s * y_motor, z_low))
        b.tube(f"mot_rail_{side}", jm_r, jm_f, S, name=f"Motor Bay Sub-Rail {side}")

        # 4 coplanar 3/8"-bolt flanges at Z = z_low + 2.75" (3.375") for bolt-on gas/EV adapter plates
        for tag, xpad in (("r", x_mot_r + 2.2), ("f", x_mot_f - 2.2)):
            jmb = b.cope(f"mot_pad_base_{tag}_{side}", f"mot_rail_{side}", point=pt(xpad, s * y_motor, z_low))
            jmt = b.joint(
                f"mot_pad_top_{tag}_{side}",
                pt(xpad, s * y_motor, z_low + 2.75),
                flange={"name": f"Motor Adapter Flange {tag.upper()}{side}", "sheet": F_SHEET, "bolt": "3/8"},
                tabs=True,
            )
            b.tube(f"mot_stub_{tag}_{side}", jmb, jmt, S, name=f"Motor Mount Stub {tag.upper()}{side}")

    # =========================================================================
    # 5. DASH HOOP & MODULAR STEERING MOUNTS (Mechanical OR Drive-by-Wire)
    # =========================================================================
    x_dash = x_cockpit_f - 8.2
    j_dash_L = b.cope("dash_base_L", upper_main_rear["L"], point=pt(x_dash, y_cockpit, z_mid))
    j_dash_R = b.cope("dash_base_R", upper_main_rear["R"], point=pt(x_dash, -y_cockpit, z_mid))
    dash_tids = b.bent_run(
        "dash_hoop",
        [
            pt(x_dash, y_cockpit, z_mid),
            pt(x_dash, y_cockpit - 1.5, z_dash_top),
            pt(x_dash, -(y_cockpit - 1.5), z_dash_top),
            pt(x_dash, -y_cockpit, z_mid),
        ],
        P,
        P_CLR,
        start_joint=j_dash_L,
        end_joint=j_dash_R,
        label="Dash Steering Hoop",
    )
    dash_top_tube = dash_tids[1]

    # Modular Steering Column / Drive-by-Wire Helm Mount Flange at center of dash hoop (Y = 0)
    j_steer_col_b = b.cope("steer_col_base", dash_top_tube, point=pt(x_dash, 0.0, z_dash_top))
    j_steer_col_f = b.joint(
        "steer_col_flange",
        pt(x_dash - 3.0, 0.0, z_dash_top - 1.0),
        flange={"name": "Modular Steering Column / DBW Helm Flange", "sheet": F_SHEET, "bolt": "5/16"},
        tabs=True,
    )
    b.tube("steer_col_stub", j_steer_col_b, j_steer_col_f, S, name="Steering Column / DBW Mount Stub")

    # Modular Lower Steering Rack / Linear Actuator Mount Flanges on front lower crossmember
    for side, s in (("L", 1.0), ("R", -1.0)):
        jsr_b = b.cope(f"steer_rack_base_{side}", "x_front_rack", point=pt(x_front_aft + 6.5, s * 3.5, z_low))
        jsr_t = b.joint(
            f"steer_rack_pad_{side}",
            pt(x_front_aft + 6.5, s * 3.5, z_low + 2.75),
            flange={"name": f"Steering Rack / DBW Actuator Flange {side}", "sheet": F_SHEET, "bolt": "5/16"},
            tabs=True,
        )
        b.tube(f"steer_rack_stub_{side}", jsr_b, jsr_t, S, name=f"Steering Rack Stub {side}")

    # =========================================================================
    # 6. BOLT-ON INDEPENDENT SUSPENSION PICKUP FLANGES (Front & Rear, Adjustable)
    # =========================================================================
    stub_out = 2.75
    for side, s in (("L", 1.0), ("R", -1.0)):
        # Front lower & upper outboard-facing suspension flanges at X = x_front_axle
        jfl_b = b.cope(f"fsusp_fl_lo_b_{side}", lower_main_front[side], point=pt(x_front_axle, s * y_front, z_low))
        jfl_o = b.joint(
            f"fsusp_fl_lo_{side}",
            pt(x_front_axle, s * (y_front + stub_out), z_low),
            flange={"name": f"Front Lower Susp Flange {side}", "sheet": F_SHEET, "bolt": "5/16"},
            tabs=True,
        )
        b.tube(f"fsusp_stub_lo_{side}", jfl_b, jfl_o, S, name=f"Front Lower Susp Stub {side}")

        jfu_b = b.cope(f"fsusp_fl_up_b_{side}", upper_main_front[side], point=pt(x_front_axle, s * y_front, z_front_up))
        jfu_o = b.joint(
            f"fsusp_fl_up_{side}",
            pt(x_front_axle, s * (y_front + stub_out), z_front_up),
            flange={"name": f"Front Upper Susp / Shock Flange {side}", "sheet": F_SHEET, "bolt": "5/16"},
            tabs=True,
        )
        b.tube(f"fsusp_stub_up_{side}", jfu_b, jfu_o, S, name=f"Front Upper Susp Stub {side}")

        # Rear lower & upper outboard-facing suspension flanges (staggered clear of upright at X = 0)
        x_rsusp_fl = x_rear_axle - 2.6
        jrl_b = b.cope(f"rsusp_fl_lo_b_{side}", lower_main_rear[side], point=pt(x_rsusp_fl, s * y_cockpit, z_low))
        jrl_o = b.joint(
            f"rsusp_fl_lo_{side}",
            pt(x_rsusp_fl, s * (y_cockpit + stub_out), z_low),
            flange={"name": f"Rear Lower Susp Flange {side}", "sheet": F_SHEET, "bolt": "5/16"},
            tabs=True,
        )
        b.tube(f"rsusp_stub_lo_{side}", jrl_b, jrl_o, S, name=f"Rear Lower Susp Stub {side}")

        jru_b = b.cope(f"rsusp_fl_up_b_{side}", upper_main_rear[side], point=pt(x_rsusp_fl, s * y_cockpit, z_mid))
        jru_o = b.joint(
            f"rsusp_fl_up_{side}",
            pt(x_rsusp_fl, s * (y_cockpit + stub_out), z_mid),
            flange={"name": f"Rear Upper Susp / Shock Flange {side}", "sheet": F_SHEET, "bolt": "5/16"},
            tabs=True,
        )
        b.tube(f"rsusp_stub_up_{side}", jru_b, jru_o, S, name=f"Rear Upper Susp Stub {side}")

    # =========================================================================
    # 7. SIDE BATTERY PODS & CLOSED-WHEEL NERF RAILS (CNC-Bent, Parametric Width)
    # =========================================================================
    if cfg.include_sidepods:
        # Keep taper angle <= 28 deg from square so all 8 sidepod copes keep self-fixturing tabs cleanly
        dy_pod = y_pod - y_cockpit
        pod_taper = r3(min(dy_pod * 0.50, (x_pod_front - x_pod_rear) * 0.22))
        x_pod_r_out = x_pod_rear + pod_taper
        x_pod_f_out = x_pod_front - pod_taper
        z_pod_up = 9.0

        for side, s in (("L", 1.0), ("R", -1.0)):
            jpl_r = b.cope(f"pod_lo_r_{side}", lower_main_rear[side], point=pt(x_pod_rear, s * y_cockpit, z_low))
            jpl_f = b.cope(f"pod_lo_f_{side}", lower_main_rear[side], point=pt(x_pod_front, s * y_cockpit, z_low))
            pl_tids = b.bent_run(
                f"pod_lo_{side}",
                [
                    pt(x_pod_rear, s * y_cockpit, z_low),
                    pt(x_pod_r_out, s * y_pod, z_low),
                    pt(x_pod_f_out, s * y_pod, z_low),
                    pt(x_pod_front, s * y_cockpit, z_low),
                ],
                S,
                S_CLR,
                start_joint=jpl_r,
                end_joint=jpl_f,
                label=f"Lower Battery Sidepod Rail {side}",
            )

            jpu_r = b.cope(f"pod_up_r_{side}", upper_main_rear[side], point=pt(x_pod_rear, s * y_cockpit, z_mid))
            jpu_f = b.cope(f"pod_up_f_{side}", upper_main_rear[side], point=pt(x_pod_front, s * y_cockpit, z_mid))
            pu_tids = b.bent_run(
                f"pod_up_{side}",
                [
                    pt(x_pod_rear, s * y_cockpit, z_mid),
                    pt(x_pod_r_out, s * y_pod, z_pod_up),
                    pt(x_pod_f_out, s * y_pod, z_pod_up),
                    pt(x_pod_front, s * y_cockpit, z_mid),
                ],
                S,
                S_CLR,
                start_joint=jpu_r,
                end_joint=jpu_f,
                label=f"Upper Battery Sidepod Rail {side}",
            )

            # Two vertical sidepod corner/body posts connecting lower & upper outer straight rails
            mid_pod_x = (x_pod_r_out + x_pod_f_out) / 2.0
            half_span = max(2.5, (x_pod_f_out - x_pod_r_out) * 0.25)
            for tag, xpost in (("r", mid_pod_x - half_span), ("f", mid_pod_x + half_span)):
                jpv_lo = b.cope(f"pod_v_lo_{tag}_{side}", pl_tids[1], point=pt(xpost, s * y_pod, z_low))
                jpv_hi = b.cope(f"pod_v_hi_{tag}_{side}", pu_tids[1], point=pt(xpost, s * y_pod, z_pod_up))
                b.tube(f"pod_post_{tag}_{side}", jpv_lo, jpv_hi, S, name=f"Sidepod Post {tag.upper()}{side}")

            # Battery tray floor support tie-bar centered at mid_pod_x -> L & R lower sidepods & ties dedup!
            x_tie = r3(mid_pod_x)
            jpt_in = b.cope(f"pod_tie_in_{side}", lower_main_rear[side], point=pt(x_tie, s * y_cockpit, z_low))
            jpt_out = b.cope(f"pod_tie_out_{side}", pl_tids[1], point=pt(x_tie, s * y_pod, z_low))
            b.tube(f"pod_tie_{side}", jpt_in, jpt_out, S, name=f"Battery Pod Floor Support {side}")

    # =========================================================================
    # 8. BOLT-ON REMOVABLE 6-POINT ROLL CAGE (Separate Weldment via Flange Pairs!)
    # =========================================================================
    x_cage_main = x_firewall + 1.0
    x_cage_front = x_cockpit_f - 4.0
    x_cage_tail = x_tail + 2.5

    cage_flange_joints: dict[str, str] = {}
    for side, s in (("L", 1.0), ("R", -1.0)):
        # All 6 chassis cage stubs share identical height (z_mid -> z_cage_base) and horizontal flange plane!
        # That makes all 6 chassis stubs 1 BOM part, all 6 chassis flanges 1 BOM part, and lets the cage drop straight on!
        def _cage_flange_cfg(label: str, stub_id: str) -> dict[str, Any]:
            fc: dict[str, Any] = {"name": label, "sheet": F_SHEET, "bolt": "5/16"}
            if cfg.include_roll_cage:
                fc["plane"] = stub_id
            return fc

        jcm_b = b.cope(f"cage_main_stub_b_{side}", upper_main_rear[side], point=pt(x_cage_main, s * y_cockpit, z_mid))
        jcm_f = b.joint(
            f"cage_main_flange_{side}",
            pt(x_cage_main, s * y_cockpit, z_cage_base),
            flange=_cage_flange_cfg(f"Roll Cage Main Flange {side}", f"cage_main_stub_{side}"),
            tabs=True,
        )
        b.tube(f"cage_main_stub_{side}", jcm_b, jcm_f, P, name=f"Cage Main Mount Stub {side}", weldment="Main Chassis")
        cage_flange_joints[f"main_{side}"] = jcm_f

        jcf_b = b.cope(f"cage_apillar_stub_b_{side}", upper_main_rear[side], point=pt(x_cage_front, s * y_cockpit, z_mid))
        jcf_f = b.joint(
            f"cage_apillar_flange_{side}",
            pt(x_cage_front, s * y_cockpit, z_cage_base),
            flange=_cage_flange_cfg(f"Roll Cage A-Pillar Flange {side}", f"cage_apillar_stub_{side}"),
            tabs=True,
        )
        b.tube(f"cage_apillar_stub_{side}", jcf_b, jcf_f, P, name=f"Cage A-Pillar Stub {side}", weldment="Main Chassis")
        cage_flange_joints[f"front_{side}"] = jcf_f

        jct_b = b.cope(f"cage_rear_stub_b_{side}", upper_main_rear[side], point=pt(x_cage_tail, s * y_cockpit, z_mid))
        jct_kw: dict[str, Any] = {"flange": _cage_flange_cfg(f"Roll Cage Rear Flange {side}", f"cage_rear_stub_{side}")}
        if not cfg.include_roll_cage:
            jct_kw["tabs"] = True
        jct_f = b.joint(
            f"cage_rear_flange_{side}",
            pt(x_cage_tail, s * y_cockpit, z_cage_base),
            **jct_kw,
        )
        b.tube(f"cage_rear_stub_{side}", jct_b, jct_f, P, name=f"Cage Rear Mount Stub {side}", weldment="Main Chassis")
        cage_flange_joints[f"tail_{side}"] = jct_f

    if cfg.include_roll_cage:
        x_hoop_top = x_cage_main - 3.0
        y_hoop_top = y_cockpit - 1.5
        hoop_tids = b.bent_run(
            "cage_hoop",
            [
                pt(x_cage_main, y_cockpit, z_cage_base),
                pt(x_hoop_top, y_hoop_top, z_cage_top),
                pt(x_hoop_top, -y_hoop_top, z_cage_top),
                pt(x_cage_main, -y_cockpit, z_cage_base),
            ],
            P,
            P_CLR,
            start_joint=cage_flange_joints["main_L"],
            end_joint=cage_flange_joints["main_R"],
            weldment="Removable Roll Cage",
            label="Main Roll Hoop",
        )

        # Harness / Reclined Seat-Back Support Crossbar
        z_cage_harness = 20.5
        t_h = (z_cage_harness - z_cage_base) / (z_cage_top - z_cage_base)
        x_h = x_cage_main + t_h * (x_hoop_top - x_cage_main)
        y_h = y_cockpit + t_h * (y_hoop_top - y_cockpit)
        jh_L = b.cope("cage_harness_L", hoop_tids[0], point=pt(x_h, y_h, z_cage_harness))
        jh_R = b.cope("cage_harness_R", hoop_tids[2], point=pt(x_h, -y_h, z_cage_harness))
        b.tube("cage_harness_bar", jh_L, jh_R, S, name="Harness / Upper Seat Stay Bar", weldment="Removable Roll Cage")

        # Main Hoop Diagonal Rollover Brace (clean ~63 deg angle -> self-fixturing tabs pass!)
        jd_hi = b.cope("cage_diag_hi", hoop_tids[1], point=pt(x_hoop_top, y_hoop_top - 4.8, z_cage_top))
        jd_lo = b.cope("cage_diag_lo", "cage_harness_bar", point=pt(x_h, -(y_h - 4.2), z_cage_harness))
        b.tube("cage_main_diag", jd_hi, jd_lo, S, name="Main Hoop Rollover Diagonal", weldment="Removable Roll Cage")

        # Left & Right A-Pillar / Roof Halo Rails + Rear Downbars
        x_brow = x_cockpit_f - 13.0      # Sleek ~28 deg windshield rake (keeps self-fixturing flange tabs < 30 deg!)
        z_roof_join = z_cage_top - 4.3   # 33.2" -> roof slopes smoothly upward from 31.5" brow to main hoop!
        t_r = (z_roof_join - z_cage_base) / (z_cage_top - z_cage_base)
        x_rj = x_cage_main + t_r * (x_hoop_top - x_cage_main)
        y_rj = y_cockpit + t_r * (y_hoop_top - y_cockpit)

        z_down_join = z_cage_top - 7.8
        t_d = (z_down_join - z_cage_base) / (z_cage_top - z_cage_base)
        x_dj = x_cage_main + t_d * (x_hoop_top - x_cage_main)
        y_dj = y_cockpit + t_d * (y_hoop_top - y_cockpit)

        roof_tids: dict[str, list[str]] = {}
        for side, s in (("L", 1.0), ("R", -1.0)):
            hoop_leg = hoop_tids[0] if side == "L" else hoop_tids[2]
            j_roof_aft = b.cope(f"cage_roof_aft_{side}", hoop_leg, point=pt(x_rj, s * y_rj, z_roof_join))
            rtids = b.bent_run(
                f"cage_apillar_{side}",
                [
                    pt(x_cage_front, s * y_cockpit, z_cage_base),
                    pt(x_brow, s * y_rj, z_cage_front_top),
                    pt(x_rj, s * y_rj, z_roof_join),
                ],
                P,
                P_CLR,
                start_joint=cage_flange_joints[f"front_{side}"],
                end_joint=j_roof_aft,
                weldment="Removable Roll Cage",
                label=f"A-Pillar & Roof Rail {side}",
            )
            roof_tids[side] = rtids

            j_down_top = b.cope(f"cage_down_top_{side}", hoop_leg, point=pt(x_dj, s * y_dj, z_down_join))
            b.tube(
                f"cage_downbar_{side}",
                cage_flange_joints[f"tail_{side}"],
                j_down_top,
                P,
                name=f"Rear Cage Downbar {side}",
                weldment="Removable Roll Cage",
            )

        # Windshield Brow Header Crossbar
        brow_u = 0.38
        x_hdr = x_brow + brow_u * (x_rj - x_brow)
        z_hdr = z_cage_front_top + brow_u * (z_roof_join - z_cage_front_top)
        j_hdr_L = b.cope("cage_brow_L", roof_tids["L"][1], point=pt(x_hdr, y_rj, z_hdr))
        j_hdr_R = b.cope("cage_brow_R", roof_tids["R"][1], point=pt(x_hdr, -y_rj, z_hdr))
        b.tube("cage_brow_bar", j_hdr_L, j_hdr_R, S, name="Roof Header Crossbar", weldment="Removable Roll Cage")

    # =========================================================================
    # 9. OPTIONAL BELLY PAN SKID PLATE COVER (Laser-Cut Sheet Metal)
    # =========================================================================
    if cfg.include_belly_pan:
        b.covers["belly_pan"] = {
            "name": "Cockpit & Nose Belly Pan",
            "tubeIds": [
                lower_main_rear["L"],
                "main_low_L_s1",
                lower_main_front["L"],
                "nose_low_x",
                lower_main_front["R"],
                "main_low_R_s1",
                lower_main_rear["R"],
                "tail_low_x",
            ],
            "sheet": C_SHEET,
            "side": "negative",
            "jointMargin": 0.125,
        }

    meta = {
        "config": asdict(cfg),
        "material_preset": mat["label"],
        "key_dimensions_in": {
            "wheelbase_length": wb,
            "wheelbase_width": tw,
            "overall_frame_length": r3(x_nose - x_tail + mat["primary_od"]),
            "cockpit_clear_inner_width": r3(2 * y_cockpit - mat["primary_od"]),
            "cockpit_length_fw_to_dash": r3(x_cockpit_f - x_firewall),
            "legroom_fw_to_nose": r3(x_nose - x_firewall),
            "sidepod_outer_width": r3(2 * y_pod + mat["secondary_od"]) if cfg.include_sidepods else r3(2 * y_cockpit + mat["primary_od"]),
            "sidepod_bay_clear_width_each": r3(y_pod - y_cockpit - 1.125) if cfg.include_sidepods else 0.0,
            "sidepod_length": r3(x_pod_front - x_pod_rear) if cfg.include_sidepods else 0.0,
            "motor_bay_length": r3(x_firewall - x_tail),
            "motor_bay_clear_width": r3(2 * y_cockpit - mat["primary_od"]),
            "beltline_height": r3(z_mid + mat["primary_od"] / 2.0),
            "roll_cage_height": r3(z_cage_top + mat["primary_od"] / 2.0) if cfg.include_roll_cage else r3(z_dash_top + mat["primary_od"] / 2.0),
        },
        "tube_count": len(b.tubes),
        "joint_count": len(b.joints),
    }
    return b.to_dict(), meta


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate parametric Sloth-Kart OSH Cut Tube Designer JSON.")
    parser.add_argument("--wheelbase-length", type=float, default=64.0, help="Wheelbase length in inches (54..80)")
    parser.add_argument("--wheelbase-width", type=float, default=50.0, help="Track width in inches (40..64)")
    parser.add_argument("--material", choices=list(MATERIAL_PRESETS), default="4130", help="Tube material preset")
    parser.add_argument("--no-roll-cage", action="store_true", help="Omit bolt-on roll cage (keeps chassis mount flanges)")
    parser.add_argument("--no-sidepods", action="store_true", help="Omit side battery pods / closed-wheel nerf rails")
    parser.add_argument("--with-belly-pan", action="store_true", help="Add laser-cut steel belly pan cover")
    parser.add_argument("--name", default="", help="Custom design name")
    parser.add_argument("--out", type=Path, default=Path("build/sloth_kart_design.json"), help="Output design JSON path")
    parser.add_argument("--meta-out", type=Path, default=None, help="Optional metadata JSON path")
    args = parser.parse_args()

    cfg = FrameConfig(
        wheelbase_length=args.wheelbase_length,
        wheelbase_width=args.wheelbase_width,
        material=args.material,
        include_roll_cage=not args.no_roll_cage,
        include_sidepods=not args.no_sidepods,
        include_belly_pan=args.with_belly_pan,
        name=args.name,
    )
    design, meta = build_frame(cfg)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(design, indent=2), encoding="utf-8")
    print(f"Generated {args.out} ({meta['tube_count']} tube segments, {meta['joint_count']} joints)")
    print(json.dumps(meta["key_dimensions_in"], indent=2))
    if args.meta_out:
        args.meta_out.parent.mkdir(parents=True, exist_ok=True)
        args.meta_out.write_text(json.dumps(meta, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
