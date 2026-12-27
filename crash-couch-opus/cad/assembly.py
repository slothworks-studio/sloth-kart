"""Kinematic assembly: joint transforms, tessellation cache and a quick shaded preview renderer."""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from geom import IN
from params import Design

GROUPS = ("base", "yaw", "pitch", "roll", "ref")


def _rz(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], float)


def _ry(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]], float)


def _t(x, y, z):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def group_matrices(d: Design, yaw: float, pitch: float, roll: float) -> dict[str, np.ndarray]:
    """4x4 transforms (millimetres) taking each group's local frame into the world."""
    Y = _rz(yaw)
    P = Y @ _t(d.C_x * IN, 0, d.C_z * IN) @ _ry(-pitch)
    R = P @ _t(d.e * IN, 0, 0) @ _rz(roll - 90.0)
    return {"base": np.eye(4), "yaw": Y, "pitch": P, "roll": R, "ref": R}


def tessellate(shape, tol=0.6, ang=0.3):
    verts, tris = shape.tessellate(tol, ang)
    v = np.array([[p.X, p.Y, p.Z] for p in verts], float)
    t = np.array(tris, int) if len(tris) else np.zeros((0, 3), int)
    return v, t


def hex_rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)


class Scene:
    def __init__(self, parts, tol=0.8):
        self.parts = parts
        self.mesh = {}
        for p in parts:
            self.mesh[p.pid] = tessellate(p.shape, tol, 0.35)

    def world_tris(self, d, yaw, pitch, roll, include=None):
        M = group_matrices(d, yaw, pitch, roll)
        out = []
        for p in self.parts:
            if include and not include(p):
                continue
            v, t = self.mesh[p.pid]
            if len(t) == 0:
                continue
            m = M[p.group]
            vw = v @ m[:3, :3].T + m[:3, 3]
            out.append((p, vw, t))
        return out

    def render(self, d, yaw, pitch, roll, az=-35.0, el=18.0, size=(900, 700), title="", include=None,
               target=None, fov=None, scale=None, ortho=False, ground=True):
        W, H = size
        data = self.world_tris(d, yaw, pitch, roll, include)
        tgt = np.array(target if target is not None else (0.0, 0.0, 44.0 * IN))
        a, e = math.radians(az), math.radians(el)
        fwd = -np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
        right = np.cross(fwd, [0, 0, 1.0])
        right /= np.linalg.norm(right)
        up = np.cross(right, fwd)
        dist = 4200.0
        eye = tgt - fwd * dist
        f = (scale or (W * 1.25))
        light = np.array([0.45, -0.35, 0.82])
        light /= np.linalg.norm(light)
        fill = np.array([-0.6, 0.7, 0.25])
        fill /= np.linalg.norm(fill)
        polys = []
        for p, vw, t in data:
            col = hex_rgb(p.color)
            rel = vw - eye
            cz = rel @ fwd
            cx = rel @ right
            cy = rel @ up
            if ortho:
                sx = W / 2 + cx * (f / dist)
                sy = H * 0.52 - cy * (f / dist)
            else:
                sx = W / 2 + cx / cz * f
                sy = H * 0.52 - cy / cz * f
            tri = vw[t]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            ln = np.linalg.norm(n, axis=1)
            ok = ln > 1e-9
            n[ok] /= ln[ok, None]
            vd = -(tri.mean(axis=1) - eye)
            vd /= np.linalg.norm(vd, axis=1)[:, None]
            facing = (n * vd).sum(1)
            n[facing < 0] *= -1
            dif = np.clip(n @ light, 0, 1)
            fil = np.clip(n @ fill, 0, 1) * 0.3
            h = vd + light
            h /= np.linalg.norm(h, axis=1)[:, None]
            spec = np.clip((n * h).sum(1), 0, 1) ** 28 * 70
            shade = 0.30 + 0.62 * dif + fil
            depth = cz[t].mean(axis=1)
            for i in range(len(t)):
                c = np.clip(col * shade[i] + spec[i], 0, 255).astype(int)
                polys.append((depth[i], [(sx[t[i, k]], sy[t[i, k]]) for k in range(3)], tuple(c)))
        polys.sort(key=lambda q: -q[0])
        img = Image.new("RGB", (W, H), (14, 18, 26))
        dr = ImageDraw.Draw(img)
        if ground:
            for g in range(-60, 61, 6):
                for p0, p1 in (((g, -60, 0), (g, 60, 0)), ((-60, g, 0), (60, g, 0))):
                    P0 = np.array(p0, float) * IN - eye
                    P1 = np.array(p1, float) * IN - eye
                    z0, z1 = P0 @ fwd, P1 @ fwd
                    if z0 <= 50 or z1 <= 50:
                        continue
                    if ortho:
                        q0 = (W / 2 + (P0 @ right) * f / dist, H * 0.52 - (P0 @ up) * f / dist)
                        q1 = (W / 2 + (P1 @ right) * f / dist, H * 0.52 - (P1 @ up) * f / dist)
                    else:
                        q0 = (W / 2 + (P0 @ right) / z0 * f, H * 0.52 - (P0 @ up) / z0 * f)
                        q1 = (W / 2 + (P1 @ right) / z1 * f, H * 0.52 - (P1 @ up) / z1 * f)
                    dr.line([q0, q1], fill=(30, 38, 52), width=1)
        for _, pts, c in polys:
            dr.polygon(pts, fill=c)
        if title:
            try:
                font = ImageFont.truetype("DejaVuSansMono.ttf", 15)
            except Exception:
                font = ImageFont.load_default()
            dr.rectangle([(0, 0), (W, 28)], fill=(10, 13, 20))
            dr.text((10, 6), title, fill=(226, 170, 60), font=font)
        return img
