#!/usr/bin/env python3
"""Render crisp 3D Phong-shaded verification images directly from the exported OpenCascade STL meshes."""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def load_stl_tris(path: Path) -> tuple[np.ndarray, np.ndarray]:
    raw = path.read_bytes()
    n = struct.unpack_from("<I", raw, 80)[0]
    dt = np.dtype([("n", "<3f4"), ("v", "<3f4", 3), ("attr", "<u2")])
    arr = np.frombuffer(raw, dtype=dt, count=n, offset=84)
    return arr["v"].astype(np.float64), arr["n"].astype(np.float64)


def mat_rot_y(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]], dtype=np.float64)


def mat_rot_z(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], dtype=np.float64)


def mat_trans(x: float, y: float, z: float) -> np.ndarray:
    m = np.eye(4, dtype=np.float64)
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def hex_rgb(h: str) -> np.ndarray:
    v = int(h.lstrip("#"), 16)
    return np.array([(v >> 16) & 255, (v >> 8) & 255, v & 255], dtype=np.float64)


def render_pose_panel(
    parts_data: list[tuple[str, str, np.ndarray, np.ndarray, np.ndarray]],
    kin: dict,
    yaw_deg: float,
    pitch_deg: float,
    roll_deg: float,
    cam_az_deg: float,
    cam_el_deg: float,
    w: int = 800,
    h: int = 560,
    title: str = "",
) -> Image.Image:
    vc = kin["vc_mm"]
    trun_x = kin["trunnion_x_local_mm"]

    m_base = np.eye(4)
    m_yaw = mat_rot_z(yaw_deg)
    m_pitch = m_yaw @ mat_trans(vc[0], vc[1], vc[2]) @ mat_rot_y(-pitch_deg)
    m_roll = m_pitch @ mat_trans(trun_x, 0.0, 0.0) @ mat_rot_z(roll_deg - 90.0)
    gm = {"base_fixed": m_base, "turntable_yaw": m_yaw, "ctrack_pitch": m_pitch, "trunnion_roll": m_roll}

    # Camera basis looking at center of chair envelope with full headroom & base visible
    tgt = np.array([180.0, 0.0, 1060.0])
    az, el = math.radians(cam_az_deg), math.radians(cam_el_deg)
    cam_dir = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    eye = tgt + cam_dir * 3850.0
    fwd = tgt - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, np.array([0.0, 0.0, 1.0]))
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)

    light1 = np.array([0.55, 0.45, 0.75])
    light1 /= np.linalg.norm(light1)
    light2 = np.array([-0.6, -0.5, 0.35])
    light2 /= np.linalg.norm(light2)

    all_polys = []
    f_len = w * 1.18

    for pid, grp, verts, norms, col in parts_data:
        M = gm[grp]
        R = M[:3, :3]
        t = M[:3, 3]
        # Transform vertices & normals
        vw = verts @ R.T + t
        nw = norms @ R.T
        # Camera coordinates
        rel = vw - eye
        cz = rel @ fwd
        cx = rel @ right
        cy = rel @ up
        # Perspective projection
        sx = (w * 0.5) + (cx / cz) * f_len
        sy = (h * 0.54) - (cy / cz) * f_len

        # Backface / frustum filter & painter depth
        mean_z = cz.mean(axis=1)
        # Lighting per triangle
        d1 = np.clip(nw @ light1, 0.0, 1.0)
        d2 = np.clip(nw @ light2, 0.0, 1.0) * 0.35
        # Half-vector specular
        vdir = eye - vw.mean(axis=1)
        vdir /= np.maximum(np.linalg.norm(vdir, axis=1, keepdims=True), 1e-6)
        hv = vdir + light1
        hv /= np.maximum(np.linalg.norm(hv, axis=1, keepdims=True), 1e-6)
        spec = np.power(np.clip((nw * hv).sum(axis=1), 0.0, 1.0), 24.0) * 65.0

        # Only draw front-facing triangles (dot(nw, vdir) > -0.05)
        facing = (nw * vdir).sum(axis=1) > -0.05
        idxs = np.nonzero(facing)[0]
        for i in idxs:
            shade = 0.25 + 0.75 * d1[i] + d2[i]
            rgb = np.clip(col * shade + spec[i], 0, 255).astype(int)
            pts2 = ((sx[i, 0], sy[i, 0]), (sx[i, 1], sy[i, 1]), (sx[i, 2], sy[i, 2]))
            all_polys.append((mean_z[i], pts2, (int(rgb[0]), int(rgb[1]), int(rgb[2]))))

    # Painter's algorithm (back to front)
    all_polys.sort(key=lambda item: item[0], reverse=True)

    img = Image.new("RGB", (w, h), (15, 23, 42))
    draw = ImageDraw.Draw(img)

    # Subtle floor grid on Z = 0
    for g in range(-1524, 1525, 254):
        for p0, p1 in [
            (np.array([g, -1524.0, 0.0]), np.array([g, 1524.0, 0.0])),
            (np.array([-1524.0, g, 0.0]), np.array([1524.0, g, 0.0])),
        ]:
            r0, r1 = p0 - eye, p1 - eye
            z0, z1 = r0 @ fwd, r1 @ fwd
            if z0 > 100 and z1 > 100:
                x0, y0 = w * 0.5 + ((r0 @ right) / z0) * f_len, h * 0.54 - ((r0 @ up) / z0) * f_len
                x1, y1 = w * 0.5 + ((r1 @ right) / z1) * f_len, h * 0.54 - ((r1 @ up) / z1) * f_len
                draw.line([(x0, y0), (x1, y1)], fill=(30, 41, 59), width=1)

    for _, pts2, rgb in all_polys:
        draw.polygon(pts2, fill=rgb)

    # HUD title bar
    draw.rectangle([(12, 10), (w - 12, 42)], fill=(11, 17, 32), outline=(51, 65, 85))
    draw.text((22, 19), title, fill=(56, 189, 248))
    return img


def main() -> None:
    out_root = Path(__file__).resolve().parent.parent / "output"
    manifest = json.loads((out_root / "cad_manifest.json").read_text(encoding="utf-8"))
    parts_data = []
    for p in manifest["parts"]:
        v, n = load_stl_tris(out_root / p["stl"])
        parts_data.append((p["id"], p["group"], v, n, hex_rgb(p["color"])))

    renders_dir = out_root / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)

    panels = [
        ("POSE 1: WALK-IN INGRESS (Yaw 0°, C-Track Pitch 12°, Roll 90°)", 0.0, 12.0, 90.0, -35.0, 16.0),
        ("POSE 2: ZERO-G BANKED ROLL (Yaw 20°, C-Track Pitch 50°, Roll 140°)", 20.0, 50.0, 140.0, -35.0, 18.0),
        ("POSE 3: FLAT HORIZONTAL (Yaw 0°, C-Track Pitch 90°, Roll 90°)", 0.0, 90.0, 90.0, -68.0, 14.0),
        ("POSE 4: NEGATIVE HEAD-DOWN -25° (Yaw 0°, C-Track Pitch 115°, Roll 90°)", 0.0, 115.0, 90.0, -76.0, 12.0),
    ]

    imgs = [render_pose_panel(parts_data, manifest["kinematics"], y, p, r, az, el, title=t) for t, y, p, r, az, el in panels]

    # Stitch 2x2 showcase sheet
    W, H = 800, 560
    grid = Image.new("RGB", (W * 2 + 16, H * 2 + 16), (11, 17, 32))
    grid.paste(imgs[0], (4, 4))
    grid.paste(imgs[1], (W + 12, 4))
    grid.paste(imgs[2], (4, H + 12))
    grid.paste(imgs[3], (W + 12, H + 12))

    out_png = renders_dir / "crash_couch_3d_poses.png"
    grid.save(out_png)
    print(f"Rendered 4-pose 3D CAD showcase: {out_png}")


if __name__ == "__main__":
    main()
