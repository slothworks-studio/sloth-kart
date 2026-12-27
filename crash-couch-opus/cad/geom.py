"""Small geometry helpers on top of build123d.  Inputs are INCHES, solids come out in MILLIMETRES."""

from __future__ import annotations

import math
from typing import Iterable, Sequence

import build123d as bd
from build123d import Edge, Face, Location, Plane, Solid, Vector, Wire, extrude

IN = 25.4


def V(x: float, y: float, z: float) -> Vector:
    return Vector(x * IN, y * IN, z * IN)


def vec(a) -> Vector:
    return Vector(*a) if not isinstance(a, Vector) else a


def unit(a) -> Vector:
    v = vec(a)
    return v / v.length


# ---------------------------------------------------------------------------
# Prisms from polygons
# ---------------------------------------------------------------------------
def prism_xz(pts_xz: Sequence[tuple[float, float]], y0: float, y1: float) -> Solid:
    """Polygon in the X-Z plane extruded along +Y from y0 to y1."""
    f = Face(Wire.make_polygon([V(x, y0, z) for x, z in pts_xz], close=True))
    return extrude(f, amount=(y1 - y0) * IN, dir=(0, 1, 0))


def prism_xy(pts_xy: Sequence[tuple[float, float]], z0: float, z1: float) -> Solid:
    f = Face(Wire.make_polygon([V(x, y, z0) for x, y in pts_xy], close=True))
    return extrude(f, amount=(z1 - z0) * IN, dir=(0, 0, 1))


def prism_yz(pts_yz: Sequence[tuple[float, float]], x0: float, x1: float) -> Solid:
    f = Face(Wire.make_polygon([V(x0, y, z) for y, z in pts_yz], close=True))
    return extrude(f, amount=(x1 - x0) * IN, dir=(1, 0, 0))


def prism_plane(origin, u_dir, v_dir, pts_uv: Sequence[tuple[float, float]], t0: float, t1: float) -> Solid:
    """Polygon given in a local (u, v) frame, extruded along n = u x v from t0 to t1 (all inches)."""
    o, u, v = vec(origin), unit(u_dir), unit(v_dir)
    n = u.cross(v)
    n = n / n.length
    base = [(o + u * a + v * b + n * t0) * IN for a, b in pts_uv]
    f = Face(Wire.make_polygon(base, close=True))
    return extrude(f, amount=(t1 - t0) * IN, dir=n)


def thick_poly3(pts3: Sequence[tuple[float, float, float]], t: float, toward=None) -> Solid:
    """Planar 3-D polygon (inches) thickened by t along its normal (flipped to point along `toward`)."""
    p = [vec(q) for q in pts3]
    n = (p[1] - p[0]).cross(p[2] - p[0])
    n = n / n.length
    if toward is not None and n.dot(vec(toward)) < 0:
        n = -n
    f = Face(Wire.make_polygon([q * IN for q in p], close=True))
    return extrude(f, amount=t * IN, dir=n)


# ---------------------------------------------------------------------------
# Outlines
# ---------------------------------------------------------------------------
def chamfer_rect(cx: float, cy: float, w: float, h: float, c: float) -> list[tuple[float, float]]:
    hw, hh = w / 2, h / 2
    c = min(c, hw * 0.45, hh * 0.45)
    return [(cx - hw + c, cy - hh), (cx + hw - c, cy - hh), (cx + hw, cy - hh + c), (cx + hw, cy + hh - c),
            (cx + hw - c, cy + hh), (cx - hw + c, cy + hh), (cx - hw, cy + hh - c), (cx - hw, cy - hh + c)]


def ngon(n: int, r: float, phase_deg: float = 0.0, cx: float = 0.0, cy: float = 0.0) -> list[tuple[float, float]]:
    return [(cx + r * math.cos(math.radians(phase_deg + 360.0 * i / n)),
             cy + r * math.sin(math.radians(phase_deg + 360.0 * i / n))) for i in range(n)]


def convex_hull(points: Iterable[tuple[float, float]]) -> list[tuple[float, float]]:
    pts = sorted(set((round(x, 6), round(y, 6)) for x, y in points))
    if len(pts) <= 2:
        return pts
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def polar(cx: float, cz: float, r: float, a_deg: float) -> tuple[float, float]:
    a = math.radians(a_deg)
    return (cx + r * math.cos(a), cz + r * math.sin(a))


# ---------------------------------------------------------------------------
# Exact circular-arc bands in the X-Z plane (angles CCW from +X toward +Z)
# ---------------------------------------------------------------------------
def _xz_plane(cx: float, cz: float) -> Plane:
    return Plane(origin=V(cx, 0, cz), x_dir=(1, 0, 0), z_dir=(0, -1, 0))


def arc_band_face(cx: float, cz: float, r_in: float, r_out: float, a0: float, a1: float, y: float = 0.0) -> Face:
    pl = Plane(origin=V(cx, y, cz), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    outer = Edge.make_circle(r_out * IN, pl, start_angle=a0, end_angle=a1)
    inner = Edge.make_circle(r_in * IN, pl, start_angle=a0, end_angle=a1)
    po0, po1 = polar(cx, cz, r_out, a0), polar(cx, cz, r_out, a1)
    pi0, pi1 = polar(cx, cz, r_in, a0), polar(cx, cz, r_in, a1)
    l1 = Edge.make_line(V(po1[0], y, po1[1]), V(pi1[0], y, pi1[1]))
    l2 = Edge.make_line(V(pi0[0], y, pi0[1]), V(po0[0], y, po0[1]))
    return Face(Wire([outer, l1, inner, l2]))


def arc_band(cx: float, cz: float, r_in: float, r_out: float, a0: float, a1: float, y0: float, y1: float) -> Solid:
    f = arc_band_face(cx, cz, r_in, r_out, a0, a1, y=y0)
    return extrude(f, amount=(y1 - y0) * IN, dir=(0, 1, 0))


# ---------------------------------------------------------------------------
# Cylinders / bars between points
# ---------------------------------------------------------------------------
def cyl(center, axis, r: float, length: float, ri: float = 0.0) -> Solid:
    """Cylinder (optionally hollow) centred at `center` (inches) along `axis`."""
    a = unit(axis)
    c = vec(center)
    base = (c - a * (length / 2)) * IN
    s = Solid.make_cylinder(r * IN, length * IN, Plane(origin=base, z_dir=a))
    if ri > 0:
        s = s - Solid.make_cylinder(ri * IN, length * IN + 2, Plane(origin=base - a * 1.0, z_dir=a))
    return s


def rod(p0, p1, r: float) -> Solid:
    a, b = vec(p0), vec(p1)
    d = b - a
    return Solid.make_cylinder(r * IN, d.length * IN, Plane(origin=a * IN, z_dir=d / d.length))


def bar(p0, p1, w: float, h: float, up=(0, 0, 1), wall: float = 0.0) -> Solid:
    """Rectangular bar (optionally hollow tube) from p0 to p1.  `w` across, `h` along the `up` hint."""
    a, b = vec(p0), vec(p1)
    d = b - a
    L = d.length
    x = d / L
    upv = unit(up)
    if abs(upv.dot(x)) > 0.98:
        upv = Vector(1, 0, 0) if abs(x.X) < 0.9 else Vector(0, 1, 0)
    y = upv.cross(x)
    y = y / y.length
    z = x.cross(y)
    pl = Plane(origin=a * IN, x_dir=x, z_dir=z)
    s = Solid.make_box(L * IN, w * IN, h * IN, pl.offset(-h * IN / 2).shift_origin(pl.offset(-h * IN / 2).origin + y * (-w * IN / 2)))
    if wall > 0:
        inner = Solid.make_box((L + 0.2) * IN, (w - 2 * wall) * IN, (h - 2 * wall) * IN,
                               pl.offset(-(h / 2 - wall) * IN).shift_origin(
                                   pl.offset(-(h / 2 - wall) * IN).origin + y * (-(w / 2 - wall) * IN) - x * 0.1 * IN))
        s = s - inner
    return s


def box(center, size, rot_deg=(0, 0, 0)) -> Solid:
    sx, sy, sz = size
    s = Solid.make_box(sx * IN, sy * IN, sz * IN).moved(Location((-sx * IN / 2, -sy * IN / 2, -sz * IN / 2)))
    return s.moved(Location(vec(center) * IN, rot_deg))


def fuse(solids: Sequence) -> bd.Shape:
    """Boolean-union a list of solids; falls back to a compound if OCC refuses."""
    solids = [s for s in solids if s is not None]
    if not solids:
        return None
    out = solids[0]
    try:
        for s in solids[1:]:
            out = out + s
        return out
    except Exception:  # pragma: no cover
        return bd.Compound(children=list(solids))


def group(solids: Sequence) -> bd.Compound:
    return bd.Compound(children=[s for s in solids if s is not None])
