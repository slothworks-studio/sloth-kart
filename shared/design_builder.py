"""Shared OSH Cut Tube Assembly Designer graph builder & verified catalog constants."""

from __future__ import annotations

import math
from typing import Any

# Verified OSH Cut bendable round steel tube profiles (from search_tube_designer_catalog)
TUBE_PROFILES: dict[str, dict[str, Any]] = {
    "2.0x0.120_1020": {"id": 339, "od": 2.0,  "wall": 0.120, "clr": 6.0,  "min_straight": 6.0,   "label": "2.0x0.120 1020 DOM"},
    "2.0x0.120_a513": {"id": 163, "od": 2.0,  "wall": 0.120, "clr": 6.0,  "min_straight": 6.0,   "label": "2.0x0.120 A513"},
    "1.5x0.120_1020": {"id": 222, "od": 1.5,  "wall": 0.120, "clr": 4.5,  "min_straight": 4.5,   "label": "1.5x0.120 1020 DOM"},
    "1.5x0.095_1020": {"id": 221, "od": 1.5,  "wall": 0.095, "clr": 4.5,  "min_straight": 3.25,  "label": "1.5x0.095 1020 DOM"},
    "1.5x0.083_1020": {"id": 241, "od": 1.5,  "wall": 0.083, "clr": 4.5,  "min_straight": 3.25,  "label": "1.5x0.083 1020 DOM"},
    "1.5x0.120_4130": {"id": 359, "od": 1.5,  "wall": 0.120, "clr": 4.5,  "min_straight": 4.5,   "label": "1.5x0.120 4130 CD"},
    "1.25x0.083_4130": {"id": 278, "od": 1.25, "wall": 0.083, "clr": 3.75, "min_straight": 3.0,  "label": "1.25x0.083 4130 CD"},
    "1.25x0.120_1020": {"id": 304, "od": 1.25, "wall": 0.120, "clr": 3.75, "min_straight": 3.0,  "label": "1.25x0.120 1020 DOM"},
    "1.25x0.083_a513": {"id": 264, "od": 1.25, "wall": 0.083, "clr": 2.5,  "min_straight": 3.375,"label": "1.25x0.083 A513"},
    "1.0x0.083_4130":  {"id": 306, "od": 1.0,  "wall": 0.083, "clr": 3.0,  "min_straight": 2.25, "label": "1.0x0.083 4130 CD"},
    "1.0x0.095_1020":  {"id": 228, "od": 1.0,  "wall": 0.095, "clr": 3.0,  "min_straight": 2.25, "label": "1.0x0.095 1020 DOM"},
    "1.0x0.083_a513":  {"id": 263, "od": 1.0,  "wall": 0.083, "clr": 2.0,  "min_straight": 2.0,  "label": "1.0x0.083 A513"},
    "0.75x0.065_4130": {"id": 273, "od": 0.75, "wall": 0.065, "clr": 2.25, "min_straight": 1.5,  "label": "0.75x0.065 4130 CD"},
}

# Verified OSH Cut steel sheet catalog IDs (for flanges, covers, and DXF laser-cut plates)
SHEET_STOCK: dict[str, dict[str, Any]] = {
    "0.060_a36": {"id": 3,   "thickness": 0.060, "label": "0.060\" A36 HRPO (Stealth Skin)"},
    "0.075_a36": {"id": 39,  "thickness": 0.075, "label": "0.075\" A36 HRPO (Stealth Body Panel)"},
    "0.120_a36": {"id": 4,   "thickness": 0.120, "label": "0.120\" A36 HRPO (Skid Pan / Bracket)"},
    "0.188_a36": {"id": 41,  "thickness": 0.188, "label": "0.188\" A36 HRPO (Structural Flange)"},
    "0.250_a36": {"id": 6,   "thickness": 0.250, "label": "0.250\" A36 HRPO (Heavy Servo Flange)"},
}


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
    return math.degrees(math.asin(cos_a))


class DesignBuilder:
    """Graph builder for OSH Cut Tube Assembly Designer shorthand JSON."""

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
            # Interpolate approximate position for angle checking
            ht = self.tubes.get(host_tube)
            if ht and ht["start"] in self._joint_pos and ht["end"] in self._joint_pos:
                p0, p1 = self._joint_pos[ht["start"]], self._joint_pos[ht["end"]]
                self._joint_pos[jid] = [p0[i] + float(u) * (p1[i] - p0[i]) for i in range(3)]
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

    def cover(
        self,
        cid: str,
        name: str,
        tube_ids: list[str],
        sheet: int,
        side: str = "positive",
        joint_margin: float = 0.125,
    ) -> str:
        """Add a planar laser-cut sheet metal stealth body panel cover."""
        self.covers[cid] = {
            "name": name,
            "tubeIds": tube_ids,
            "sheet": sheet,
            "side": side,
            "jointMargin": joint_margin,
        }
        return cid

    def _resolve_auto_tabs(self, max_angle_from_square: float = 28.5) -> None:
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
