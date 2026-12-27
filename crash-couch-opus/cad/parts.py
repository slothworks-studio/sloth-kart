"""Every part of the C-Track Crash Couch as a build123d solid.

Each part is modelled in the coordinate frame of the joint group it rides on (see params.py):
  base  -> world frame          yaw   -> yaw frame (world at yaw = 0)
  pitch -> P frame (origin C)   roll  -> R frame (origin A, Z = trunnion axis)
  ref   -> R frame, non-manufactured reference geometry (occupant, controls)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

import build123d as bd
from build123d import Face, Solid, Wire

from geom import (IN, V, arc_band, arc_band_face, bar, box, chamfer_rect, convex_hull, cyl, fuse, group,
                  ngon, polar, prism_plane, prism_xy, prism_xz, prism_yz, rod, thick_poly3, unit, vec)
from params import Design


@dataclass
class Part:
    pid: str
    name: str
    group: str                 # base | yaw | pitch | roll | ref
    shape: object
    material: str = ""
    process: str = ""
    qty: int = 1
    color: str = "#555b66"
    notes: str = ""
    purchased: bool = False
    flats: list = field(default_factory=list)   # [(label, list[(x,y)] outline, list[holes (x,y,d)])] inches


# Stealth palette
C_GRAPHITE = "#2b3038"
C_GUNMETAL = "#3d4450"
C_STEEL = "#59606c"
C_TRACK = "#4a5262"
C_ACCENT = "#e0a526"     # hazard amber
C_BRONZE = "#b8743c"
C_SERVO = "#9e2b2b"
C_SHELL = "#454c58"
C_PAD = "#20242a"
C_REF = "#7fb3c8"
C_BODY = "#c9b08f"


class Builder:
    def __init__(self, d: Design | None = None):
        self.d = d or Design()
        self.parts: list[Part] = []

    def add(self, **kw) -> Part:
        p = Part(**kw)
        self.parts.append(p)
        return p

    # ======================================================================
    # BASE (fixed to floor)
    # ======================================================================
    def base(self):
        d = self.d
        t = d.floor_plate_t
        outline = ngon(12, 22.0, 15.0)
        plate = prism_xy(outline, 0.0, t)
        holes = []
        for i in range(12):
            x, y = polar(0, 0, 20.0, 15 + 30 * i)
            holes.append((x, y, 0.81))
        for i in range(16):
            x, y = polar(0, 0, 12.0, 11.25 + 22.5 * i)
            holes.append((x, y, 0.53))
        holes.append((0.0, 0.0, 4.0))
        for x, y, dia in holes:
            plate = plate - cyl((x, y, t / 2), (0, 0, 1), dia / 2, t + 0.2)
        self.add(pid="CC-101", name="Floor base plate (12-sided)", group="base", shape=plate,
                 material="A36 steel plate 3/4\"", process="Waterjet / plasma, drill", color=C_GRAPHITE,
                 notes="Anchor to slab with 12x 3/4\" wedge anchors. Outer ring of slewing bearing bolts on top.",
                 flats=[("CC-101 floor plate", outline, holes)])

        z0 = t
        ring = arc_band_face  # noqa (keep import used)
        outer = cyl((0, 0, z0 + d.slew_ring_h / 2), (0, 0, 1), 13.0, d.slew_ring_h, ri=11.1)
        teeth = cyl((0, 0, z0 + (d.slew_ring_h - 0.25) / 2), (0, 0, 1), d.slew_gear_od / 2, d.slew_ring_h - 0.25, ri=12.9)
        for i in range(96):  # tooth gaps (visual)
            a = 360.0 * i / 96
            x, y = polar(0, 0, d.slew_gear_od / 2, a)
            teeth = teeth - box((x, y, z0 + (d.slew_ring_h - 0.25) / 2), (0.32, 0.32, d.slew_ring_h), (0, 0, a))
        self.add(pid="CC-102", name="Slewing ring - stationary outer race w/ external gear", group="base",
                 shape=fuse([outer, teeth]), material="Purchased", process="Purchased",
                 color=C_STEEL, purchased=True,
                 notes="4-point-contact ball slewing ring, ~26\" OD, external gear (e.g. Kaydon/Rotek/SilverThin class). "
                       "Outer race bolted to CC-101; inner race (CC-201) carries the turntable.")

        slip = fuse([cyl((0, 0, z0 + 1.1), (0, 0, 1), 2.6, 2.2), cyl((0, 0, z0 + 2.4), (0, 0, 1), 1.0, 0.6)])
        self.add(pid="CC-103", name="Yaw slip ring (pancake, power + data)", group="base", shape=slip,
                 material="Purchased", process="Purchased", color=C_ACCENT, purchased=True,
                 notes="Pancake/platter slip ring under the deck for unlimited 360 deg yaw. "
                       "Size circuits for 3 servo power + brake + encoder + USB/Ethernet.")

    # ======================================================================
    # YAW TURNTABLE
    # ======================================================================
    def yaw(self):
        d = self.d
        z_ring0 = d.floor_plate_t + 0.25
        inner = cyl((0, 0, z_ring0 + 1.125), (0, 0, 1), 11.0, 2.25, ri=9.0)
        self.add(pid="CC-201", name="Slewing ring - rotating inner race", group="yaw", shape=inner,
                 material="Purchased (part of CC-102)", process="Purchased", color=C_STEEL, purchased=True,
                 qty=1, notes="Same bearing as CC-102. Listed separately because it rotates with the turntable.")

        z0 = d.deck_top - d.deck_t
        outline = [(-31, -9), (-31, 9), (-22, 16), (6, 16), (9, 30.5), (27, 30.5), (29.5, 26),
                   (29.5, -26), (27, -30.5), (9, -30.5), (6, -16), (-22, -16)]
        deck = prism_xy(outline, z0, d.deck_top)
        holes = [(0.0, 0.0, 6.0)]
        for i in range(16):
            x, y = polar(0, 0, 10.0, 11.25 + 22.5 * i)
            holes.append((x, y, 0.53))
        yx, yy = self.yaw_drive_xy()
        holes.append((yx, yy, 3.6))
        for vx, vy in outline:   # body / skirt mount points at every facet corner
            n = math.hypot(vx, vy)
            holes.append((vx - 1.6 * vx / n, vy - 1.6 * vy / n, 0.34))
        for x, y, dia in holes:
            deck = deck - cyl((x, y, (z0 + d.deck_top) / 2), (0, 0, 1), dia / 2, d.deck_t + 0.2)
        self.add(pid="CC-202", name="Turntable deck (stealth faceted)", group="yaw", shape=deck,
                 material="6061-T6 aluminium plate 3/4\"", process="Waterjet / CNC router, drill & tap",
                 color=C_GUNMETAL, flats=[("CC-202 turntable deck", outline, holes)],
                 notes="Bolts to inner race. Perimeter M8 holes at each facet corner carry the base skirt / "
                       "fibreglass or sheet-metal body panels.")

        self.carriage()
        self.yaw_drive()
        self.steps()

    def yaw_drive_xy(self):
        a = math.radians(237.0)
        r = self.d.slew_gear_od / 2 + 1.3
        return (r * math.cos(a), r * math.sin(a))

    def yaw_drive(self):
        d = self.d
        x, y = self.yaw_drive_xy()
        pin = cyl((x, y, d.floor_plate_t + 1.25), (0, 0, 1), 1.5, 1.75)
        shaft = cyl((x, y, d.deck_top - 0.6), (0, 0, 1), 0.6, 2.6)
        gear = cyl((x, y, d.deck_top + 2.0), (0, 0, 1), 2.25, 4.0)
        flange = prism_xy(chamfer_rect(x, y, 5.1, 5.1, 0.6), d.deck_top, d.deck_top + 0.6)
        motor = prism_xy(chamfer_rect(x, y, 5.1, 5.1, 0.35), d.deck_top + 4.0, d.deck_top + 12.0)
        enc = box((x + 1.9, y, d.deck_top + 10.5), (1.4, 1.8, 2.2))
        self.add(pid="CC-203", name="Yaw servo + 20:1 planetary + pinion", group="yaw",
                 shape=group([pin, shaft, gear, flange, motor, enc]), material="Purchased", process="Purchased",
                 color=C_SERVO, purchased=True,
                 notes="2 kW 130-frame AC servo with spring-applied holding brake, 20:1 planetary, "
                       "pinion meshing the stationary slewing-ring gear (servo rides the turntable).")

    # ----------------------------------------------------------------------
    def carriage_geom(self):
        d = self.d
        thc = -90.0 - d.carriage_delta          # world polar angle of carriage centre about C
        a1, a2 = thc - d.carriage_half, thc + d.carriage_half
        return thc, a1, a2

    def cpt(self, r: float, a_deg: float) -> tuple[float, float]:
        return polar(self.d.C_x, self.d.C_z, r, a_deg)

    def carriage(self):
        d = self.d
        thc, a1, a2 = self.carriage_geom()
        r_spr = d.r_out + 0.3125 + (d.chain_pitch / math.sin(math.pi / d.sprocket_teeth)) / 2
        self.r_spr = r_spr
        # Cheek outline: hull of inner/outer arcs + deck footprint, clipped above the deck
        pts = []
        for k in range(7):
            a = thc - 17 + 34 * k / 6
            pts.append(self.cpt(d.r_in - 3.6, a))
            pts.append(self.cpt(d.r_out + 2.9, a))
        pts.append(self.cpt(r_spr + 3.2, thc))
        pts.append(self.cpt(r_spr + 2.8, thc - 6))
        pts.append(self.cpt(r_spr + 2.8, thc + 6))
        xs = [p[0] for p in pts]
        pts += [(min(xs) - 1.0, d.deck_top), (max(xs) + 0.5, d.deck_top)]
        hull = convex_hull(pts)
        hull = [(x, max(z, d.deck_top)) for x, z in hull]
        hull = convex_hull(hull)
        cheek_y = (4.25, 5.25)
        holes_xz = []
        for a in (a1, a2):
            for r in (d.r_out + d.roller_d / 2, d.r_in - d.roller_d / 2):
                holes_xz.append((*self.cpt(r, a), 1.0))
        holes_xz.append((*self.cpt(r_spr, thc), 1.5))
        cheeks = []
        for s in (1, -1):
            y0, y1 = (cheek_y if s > 0 else (-cheek_y[1], -cheek_y[0]))
            c = prism_xz(hull, y0, y1)
            for x, z, dia in holes_xz:
                c = c - cyl((x, (y0 + y1) / 2, z), (0, 1, 0), dia / 2, 1.4)
            # lightening window (stealth trapezoid)
            win = [self.cpt(d.r_out + 7.2, thc - 9), self.cpt(d.r_out + 7.2, thc + 9),
                   self.cpt(d.r_out + 4.6, thc + 6), self.cpt(d.r_out + 4.6, thc - 6)]
            try:
                c = c - prism_xz(win, y0 - 0.1, y1 + 0.1)
            except Exception:
                pass
            cheeks.append(c)
        xmin = min(p[0] for p in hull)
        xmax = max(p[0] for p in hull)
        base = prism_xy(chamfer_rect((xmin + xmax) / 2, 0, xmax - xmin, 10.5, 1.0), d.deck_top, d.deck_top + 0.75)
        # keep the base plate below the track's lowest pass
        self.add(pid="CC-210", name="Pitch carriage weldment (twin cheeks + base)", group="yaw",
                 shape=group(cheeks + [base]), material="A36 steel plate 1\" cheeks, 3/4\" base",
                 process="Waterjet cheeks, weld to base, line-bore axle holes after welding", color=C_GRAPHITE,
                 flats=[("CC-210 carriage cheek (x2)", hull, holes_xz)],
                 notes="Line-bore the 4 axle holes and sprocket bore together after welding. Inner roller "
                       "axles run in eccentric bushings to preload the track.")

        # Support rollers (cam followers) + axles
        parts = []
        for a in (a1, a2):
            for r in (d.r_out + d.roller_d / 2, d.r_in - d.roller_d / 2):
                x, z = self.cpt(r, a)
                parts.append(cyl((x, 0, z), (0, 1, 0), 0.5, 10.5))
                for yy in (1.7, -1.7):
                    parts.append(cyl((x, yy, z), (0, 1, 0), d.roller_d / 2, 1.25))
        # Lateral guide rollers riding the flange edges (axis radial)
        for a in (a1, a2):
            for rm in (d.r_out - d.flange_t / 2, d.r_in + d.flange_t / 2):
                x, z = self.cpt(rm, a)
                rad = unit((x - d.C_x, 0, z - d.C_z))
                for s in (1, -1):
                    c = vec((x, s * (d.flange_w / 2 + 0.625), z))
                    parts.append(cyl(c, rad, 0.625, d.flange_t))
                    parts.append(rod(c, c + vec((0, s * 1.2, 0)), 0.25))
        self.add(pid="CC-211", name="Track rollers: 8 support + 8 guide cam followers", group="yaw",
                 shape=group(parts), material="Purchased cam followers + 4140 axles", process="Purchased / lathe",
                 color=C_BRONZE, purchased=True, qty=1,
                 notes="Support: 2.5\" OD crowned yoke-type cam followers (8). Guide: 1.25\" OD stud-type (8). "
                       "Axles 1.0\" 4140 ground, eccentric bushings on the inner pair.")

        # Sprocket + shaft + pitch servo
        x, z = self.cpt(r_spr, thc)
        pd = d.chain_pitch / math.sin(math.pi / d.sprocket_teeth)
        spro = cyl((x, 0, z), (0, 1, 0), pd / 2 + 0.3, 0.57)
        hub = cyl((x, 0, z), (0, 1, 0), 1.2, 1.6)
        shaft = cyl((x, 3.0, z), (0, 1, 0), 0.625, 6.0)
        gh = cyl((x, 5.25 + 2.4, z), (0, 1, 0), 2.3, 4.8)
        fl = prism_xz(chamfer_rect(x, z, 5.1, 5.1, 0.6), 5.25, 5.85)
        mot = prism_xz(chamfer_rect(x, z, 5.1, 5.1, 0.35), 5.25 + 4.8, 5.25 + 12.3)
        self.add(pid="CC-212", name=f"Pitch drive: #80 {d.sprocket_teeth}T sprocket + 30:1 planetary + servo",
                 group="yaw", shape=group([spro, hub, shaft, gh, fl, mot]), material="Purchased",
                 process="Purchased", color=C_SERVO, purchased=True,
                 notes="2 kW 130-frame AC servo with holding brake, 30:1 low-backlash planetary, "
                       f"#80 {d.sprocket_teeth}T hardened sprocket ({pd:.2f}\" PD) meshing the chain on the C-track.")

    def steps(self):
        d = self.d
        parts = []
        for s in (1, -1):
            for (ya, yb, top) in ((19.0, 24.5, 10.5), (24.5, 30.0, 6.5)):
                y0, y1 = (ya, yb) if s > 0 else (-yb, -ya)
                prof = [(10.0, y0), (26.0, y0), (26.0, y1), (11.5, y1)] if s > 0 else [(11.5, y0), (26.0, y0), (26.0, y1), (10.0, y1)]
                body = prism_xy(prof, d.deck_top, top)
                body = body - prism_xy([(x, y) for x, y in chamfer_rect(18, (y0 + y1) / 2, 14.0, (yb - ya) - 1.0, 0.8)],
                                       d.deck_top - 0.1, top - 0.19)
                for ix in range(5):
                    for iy in range(2):
                        cx = 13.0 + ix * 2.8
                        cy = (y0 + y1) / 2 + (iy - 0.5) * 2.4
                        body = body - cyl((cx, cy, top - 0.1), (0, 0, 1), 0.45, 0.5)
                parts.append(body)
                # hazard nosing strip
                parts.append(prism_xy([(26.0, y0), (26.6, y0), (26.6, y1), (26.0, y1)], top - 0.9, top))
            self.add(pid="CC-220" if s > 0 else "CC-221", name=f"Ingress step pod {'left' if s > 0 else 'right'} (two-tier)",
                     group="yaw", shape=group(parts), material="5052 aluminium sheet 3/16\", perforated tread",
                     process="Laser/punch, press-brake (angular bends), weld", color=C_ACCENT if False else C_GUNMETAL,
                     notes="Two-tier walk-up: 6.5\" then 10.5\". Outboard of the foot yoke arms. "
                           "Perforated anti-slip treads; amber nosing strips.")
            parts = []

    # ======================================================================
    # PITCH: C-track, yokes, trunnion housings
    # ======================================================================
    def pitch(self):
        d = self.d
        a0, a1 = d.alpha(-d.psi_beam_end), d.alpha(d.psi_beam_end)
        rt = d.flange_t
        hw = d.flange_w / 2
        web = arc_band(0, 0, d.r_in + rt - 0.02, d.r_out - rt + 0.02, a0, a1, -d.web_t / 2, d.web_t / 2)
        windows = []
        k = 0
        a = 122.0
        while a + 9 <= 238.0:
            windows.append(arc_band(0, 0, d.r_in + rt + 0.9, d.r_out - rt - 0.9, a, a + 9.0, -1, 1))
            a += 13.0
            k += 1
        for w in windows:
            web = web - w
        fin = arc_band(0, 0, d.r_in, d.r_in + rt, a0, a1, -hw, hw)
        fout = arc_band(0, 0, d.r_out - rt, d.r_out, a0, a1, -hw, hw)
        da = math.degrees(0.75 / d.r_op)
        ep1 = arc_band(0, 0, d.r_in - 0.25, d.r_out + 0.25, a0 - da, a0, -hw - 0.25, hw + 0.25)
        ep2 = arc_band(0, 0, d.r_in - 0.25, d.r_out + 0.25, a1, a1 + da, -hw - 0.25, hw + 0.25)
        self.track_end_alpha = (a0 - da, a1 + da)
        # body-panel / fairing mount tabs along both flange edges every 20 deg
        tabs = []
        for aa in range(120, 241, 20):
            for r_t in (d.r_in + rt / 2, d.r_out - rt / 2):
                x, z = polar(0, 0, r_t, aa)
                for s in (1, -1):
                    tb = cyl((x, s * (hw + 0.05), z), (0, 1, 0), 0.4, 0.1)
                    tabs.append(tb)
        beam = fuse([web, fin, fout, ep1, ep2])
        flat_web = self._arc_band_outline(d.r_in + rt, d.r_out - rt, a0, a1)
        self.add(pid="CC-301", name="Curved C-track I-beam weldment (single track)", group="pitch", shape=beam,
                 material="A36: 1/2\" web plate + 5\"x5/8\" flat bar flanges rolled 'easy way'",
                 process="Waterjet web (1 piece), roll flanges to R34.0\"/R40.0\", tack, weld, stress-relieve, "
                         "skim flange faces true",
                 color=C_TRACK,
                 flats=[("CC-301 web plate", flat_web, [])],
                 notes=f"Operating arc R{d.r_op:.1f}\" centreline, {2 * d.psi_beam_end:.0f} deg. Flange faces are "
                       "the roller races: true to +/-0.010\". Web windows double as cable-carrier pass-throughs.")

        chain = arc_band(0, 0, d.r_out, d.r_out + d.chain_h, d.alpha(-66), d.alpha(66), -0.65, 0.65)
        anchors = [arc_band(0, 0, d.r_out, d.r_out + 1.25, d.alpha(s * 66) + (0 if s > 0 else -2.0),
                            d.alpha(s * 66) + (2.0 if s > 0 else 0), -0.9, 0.9) for s in (1, -1)]
        self.add(pid="CC-302", name="#80 roller chain 'rack' + tensioning anchors", group="pitch",
                 shape=group([chain] + anchors), material="Purchased ANSI #80 chain + machined anchors",
                 process="Purchased / mill", color=C_BRONZE, purchased=True,
                 notes="Chain laid in the centre lane of the outer flange, anchored & tensioned at both ends. "
                       "Acts as a curved rack for the carriage sprocket (classic drum-drive).")

        # Faceted stealth fairings (both sides, between flanges)
        fair = []
        r1, r2, rm = d.r_in + rt + 0.45, d.r_out - rt - 0.45, d.r_op
        ye, yr = hw - 0.05, 3.45
        n = 14
        for i in range(n):
            aa0 = a0 + 0.8 + (a1 - a0 - 1.6) * i / n
            aa1 = a0 + 0.8 + (a1 - a0 - 1.6) * (i + 1) / n
            for s in (1, -1):
                def P(r, a, y):
                    x, z = polar(0, 0, r, a)
                    return (x, s * y, z)
                fair.append(thick_poly3([P(r1, aa0, ye), P(rm, aa0, yr), P(rm, aa1, yr), P(r1, aa1, ye)], 0.08, toward=(0, -s, 0)))
                fair.append(thick_poly3([P(rm, aa0, yr), P(r2, aa0, ye), P(r2, aa1, ye), P(rm, aa1, yr)], 0.08, toward=(0, -s, 0)))
        self.add(pid="CC-303", name="C-track stealth fairing panels (28 facets per side)", group="pitch",
                 shape=group(fair), material="0.060\" aluminium or 3 mm ACM / carbon", process="Laser + brake (single bend per facet)",
                 color=C_GRAPHITE,
                 notes="Flat trapezoid facets - each is one sheet with one bend along the ridge. Stays inside "
                       "the carriage cheeks (|y| < 3.5\"). Hides the cable carrier riding in the web.")

        for end in ("head", "foot"):
            self.yoke(end)

    @staticmethod
    def _arc_band_outline(r_in, r_out, a0, a1, n=72):
        pts = [polar(0, 0, r_out, a0 + (a1 - a0) * i / n) for i in range(n + 1)]
        pts += [polar(0, 0, r_in, a1 - (a1 - a0) * i / n) for i in range(n + 1)]
        return pts

    def yoke(self, end: str):
        d = self.d
        s = 1.0 if end == "head" else -1.0
        ea = self.track_end_alpha[0] if end == "head" else self.track_end_alpha[1]
        half_t = 1.75
        da = math.degrees(half_t / d.r_op)
        a_s = ea - da if end == "head" else ea + da
        cx, cz = polar(0, 0, d.r_op, a_s)
        rad = unit((cx, 0, cz))
        tan = unit((-rad.Z, 0, rad.X))
        prof = chamfer_rect(0, 0, 2 * half_t, 6.5, 0.8)
        spreader = prism_plane((cx, 0, cz), tan, rad, prof, -(d.yoke_y + d.yoke_t / 2), d.yoke_y + d.yoke_t / 2)
        spreader = spreader - prism_plane((cx, 0, cz), tan, rad, chamfer_rect(0, 0, 2 * half_t - 0.5, 6.0, 0.6),
                                          -(d.yoke_y - d.yoke_t / 2), d.yoke_y - d.yoke_t / 2)
        # Arm plates
        corners = []
        for u, v in [(-half_t, -3.25), (half_t, -3.25), (half_t, 3.25), (-half_t, 3.25)]:
            corners.append((cx + tan.X * u + rad.X * v, cz + tan.Z * u + rad.Z * v))
        L, e = d.L, d.e
        front = [(e + 3.5, s * (L + 2.5)), (e + 3.5, s * (L - 1.25)), (e - 3.5, s * (L - 3.5))]
        arm_pts = convex_hull(corners + front)
        arms = []
        for sy in (1, -1):
            arm = prism_xz(arm_pts, sy * d.yoke_y - d.yoke_t / 2, sy * d.yoke_y + d.yoke_t / 2)
            # stealth lightening windows: shrink the hull toward its centroid
            cxm = sum(p[0] for p in arm_pts) / len(arm_pts)
            czm = sum(p[1] for p in arm_pts) / len(arm_pts)
            win = [(cxm + 0.55 * (x - cxm), czm + 0.45 * (z - czm)) for x, z in arm_pts]
            arm = arm - prism_xz(win, sy * d.yoke_y - 1.0, sy * d.yoke_y + 1.0)
            arms.append(arm)
        # Crossbar
        z0, z1 = (L + 1.25, L + 2.5) if s > 0 else (-L - 2.5, -L - 1.25)
        cb_out = [(e - 3.0, -d.yoke_y + d.yoke_t / 2), (e + 2.2, -d.yoke_y + d.yoke_t / 2), (e + 3.0, -d.yoke_y + 2.0),
                  (e + 3.0, d.yoke_y - 2.0), (e + 2.2, d.yoke_y - d.yoke_t / 2), (e - 3.0, d.yoke_y - d.yoke_t / 2),
                  (e - 3.0, 3.6), (e - 3.6, 3.0), (e - 3.6, -3.0), (e - 3.0, -3.6)]
        crossbar = prism_xy(cb_out, z0, z1)
        crossbar = crossbar - cyl((e, 0, (z0 + z1) / 2), (0, 0, 1), 1.75, 2.0)
        for sy in (1, -1):   # weight-relief pockets from the outer face (leave 0.35" web)
            pk = chamfer_rect(e, sy * 10.4, 4.2, 9.0, 1.2)
            pz = (z1 - 0.9, z1 + 0.1) if s > 0 else (z0 - 0.1, z0 + 0.9)
            crossbar = crossbar - prism_xy(pk, *pz)
        # Housing (octagonal, stealth) with bearing bore
        h0, h1 = (L - 1.25, L + 1.25) if s > 0 else (-L - 1.25, -L + 1.25)
        housing = prism_xy(ngon(8, 3.25, 22.5, e, 0), h0, h1) - cyl((e, 0, (h0 + h1) / 2), (0, 0, 1), 3.937 / 2, 3.0)
        label = "Head" if s > 0 else "Foot"
        self.add(pid="CC-310" if s > 0 else "CC-311", name=f"{label} trunnion yoke (bolted: spreader, arms, crossbar, housing)",
                 group="pitch", shape=group([spreader] + arms + [crossbar, housing]),
                 material="6061-T6 aluminium: 3/4\" arm plates, 1-1/4\" crossbar, 3x6.5 spreader box; 4140 steel housing",
                 process="Waterjet plates, BOLTED + dowelled (no aluminium welding); bore housings coaxial on assembly",
                 color=C_GUNMETAL,
                 flats=[(f"CC-31{0 if s > 0 else 1} yoke arm plate (x2)", arm_pts, []),
                        (f"CC-31{0 if s > 0 else 1} crossbar", cb_out, [(e, 0, 3.5)])],
                 notes="Arms run at |y| = 17.5\", outside the seat's roll-swept radius. Housing bores of both "
                       "yokes must be coaxial within 0.005\" (bore both on assembly, or shim the foot housing).")
        brg = []
        if s > 0:
            brg.append(cyl((e, 0, L), (0, 0, 1), 3.937 / 2, 1.654, ri=2.165 / 2))
        else:
            brg.append(cyl((e, 0, -L), (0, 0, 1), 3.937 / 2, 0.827, ri=2.165 / 2))
        self.add(pid="CC-312" if s > 0 else "CC-313",
                 name=f"{label} trunnion bearing{'s 2x 7211 (DB pair, locating)' if s > 0 else ' 6211 (floating)'}",
                 group="pitch", shape=group(brg), material="Purchased", process="Purchased", color=C_BRONZE,
                 purchased=True, qty=1)
        if s > 0:
            pul = fuse([cyl((e, 0, L - 1.875), (0, 0, 1), 3.72, 1.05), cyl((e, 0, L - 2.45), (0, 0, 1), 3.85, 0.1),
                        cyl((e, 0, L - 1.30), (0, 0, 1), 3.85, 0.1)]) - cyl((e, 0, L - 1.875), (0, 0, 1), 1.5, 2.0)
            self.add(pid="CC-314", name="Fixed roll pulley HTD-8M 72T (bolted to head housing)", group="pitch",
                     shape=pul, material="Purchased taper-lock pulley, re-bored", process="Purchased / lathe",
                     color=C_BRONZE, purchased=True,
                     notes="Does NOT rotate. The roll servo on the seat cradle walks its 18T pulley around it "
                           "(4:1). Bore clears the stub shaft.")

    # ======================================================================
    # ROLL: seat cradle, stub shafts, roll drive, bucket, controls
    # ======================================================================
    def roll(self):
        d = self.d
        L = d.L
        # --- stub shafts ---
        head = [cyl((0, 0, L - 0.7), (0, 0, 1), 2.165 / 2, 4.6, ri=1.375 / 2),
                cyl((0, 0, L - 2.8), (0, 0, 1), 3.0, 0.4, ri=1.375 / 2),
                cyl((0, 0, L + 1.55), (0, 0, 1), 1.55, 0.5, ri=1.15)]
        self.add(pid="CC-401", name="Head trunnion stub shaft (hollow, flanged)", group="roll", shape=group(head),
                 material="4140 HT, 2-1/2\" bar", process="Lathe: bearing seats 55 k5, M55 locknut thread, 6x M10 flange",
                 color=C_STEEL, notes="1.375\" through-bore = seat cable path. Locknut sits in the crossbar pocket.")
        foot = [cyl((0, 0, -L + 0.85), (0, 0, 1), 2.165 / 2, 3.8, ri=1.375 / 2),
                cyl((0, 0, -L + 2.55), (0, 0, 1), 3.0, 0.4, ri=1.375 / 2),
                cyl((0, 0, -L - 1.55), (0, 0, 1), 1.55, 0.5, ri=1.15)]
        self.add(pid="CC-402", name="Foot trunnion stub shaft (hollow, flanged)", group="roll", shape=group(foot),
                 material="4140 HT, 2-1/2\" bar", process="Lathe", color=C_STEEL)

        self.cradle()
        self.roll_drive()
        self.bucket()
        self.neck_support()
        self.armrests()
        self.wheel_arch()
        self.footrest()
        self.reference()

    # Seat-surface profile (x', z') from the occupant model: head -> heel
    def seat_profile(self):
        b = self.d.body_pts
        g = lambda k: (b[k][0], b[k][2])
        hip, knee, ankle, heel = g("hip"), g("knee"), g("ankle"), g("heel")
        sh, hc, ht = g("shoulder"), g("head_c"), g("head_top")
        thigh = unit((knee[0] - hip[0], 0, knee[1] - hip[1]))
        n_th = (-thigh.Z, thigh.X) if (-thigh.Z) < 0 else (thigh.Z, -thigh.X)
        shank = unit((ankle[0] - knee[0], 0, ankle[1] - knee[1]))
        n_sh = (-shank.Z, shank.X) if (-shank.Z) < 0 else (shank.Z, -shank.X)
        Q = [
            (hc[0] - 4.4, ht[1] + 1.6),
            (hc[0] - 4.4, hc[1] - 0.4),
            (sh[0] - 2.3, sh[1] + 2.8),
            (sh[0] - 4.5, sh[1] - 1.7),
            (hip[0] + 0.55 * (sh[0] - hip[0]) - 4.6, hip[1] + 0.55 * (sh[1] - hip[1])),
            (hip[0] + 0.2 * (sh[0] - hip[0]) - 4.3, hip[1] + 0.2 * (sh[1] - hip[1])),
            (hip[0] - 5.0, hip[1] - 2.5),
            (hip[0] + 0.35 * (knee[0] - hip[0]) + 3.0 * n_th[0], hip[1] + 0.35 * (knee[1] - hip[1]) + 3.0 * n_th[1]),
            (hip[0] + 0.92 * (knee[0] - hip[0]) + 3.0 * n_th[0], hip[1] + 0.92 * (knee[1] - hip[1]) + 3.0 * n_th[1]),
            (knee[0] + 0.4 * (ankle[0] - knee[0]) + 2.5 * n_sh[0], knee[1] + 0.4 * (ankle[1] - knee[1]) + 2.5 * n_sh[1]),
            (heel[0] + 1.6 * n_sh[0], heel[1] + 1.6 * n_sh[1] + 0.4),
        ]
        widths = [11.0, 11.5, 13.0, 20.5, 20.0, 18.0, 18.0, 17.5, 15.5, 14.5, 13.5]
        bolster = [3.6, 4.5, 2.5, 4.5, 5.5, 6.0, 6.5, 6.0, 4.0, 4.0, 3.5]
        # outward (backward) normals at vertices
        normals = []
        for i in range(len(Q)):
            a = Q[max(i - 1, 0)]
            c = Q[min(i + 1, len(Q) - 1)]
            dx, dz = c[0] - a[0], c[1] - a[1]
            nx, nz = dz, -dx
            l = math.hypot(nx, nz)
            nx, nz = nx / l, nz / l
            if nx > 0.2 and i < 7:
                nx, nz = -nx, -nz
            normals.append((nx, nz))
        # shell surface = seat surface pushed back by cushion thickness
        S = [(q[0] + 1.0 * n[0], q[1] + 1.0 * n[1]) for q, n in zip(Q, normals)]
        return Q, S, normals, widths, bolster

    def cradle(self):
        d = self.d
        L = d.L
        Q, S, N, W, _ = self.seat_profile()
        zh0, zh1 = L - 3.75, L - 3.0
        zf0, zf1 = -L + 1.6, -L + 2.35
        head_pl = [(4.2, -2.4), (4.2, 2.4), (1.5, 4.6), (-6.0, 4.6), (-10.3, 2.4), (-10.3, -2.4), (-6.0, -4.6), (1.5, -4.6)]
        foot_pl = [(4.6, -2.4), (4.6, 2.4), (2.0, 4.6), (-2.6, 4.6), (-4.8, 2.4), (-4.8, -2.4), (-2.6, -4.6), (2.0, -4.6)]
        hp = prism_xy(head_pl, zh0, zh1) - cyl((0, 0, (zh0 + zh1) / 2), (0, 0, 1), 1.2, 1.0) \
            - cyl((-7.5, 0, (zh0 + zh1) / 2), (0, 0, 1), 0.8, 1.0)
        fp = prism_xy(foot_pl, zf0, zf1) - cyl((0, 0, (zf0 + zf1) / 2), (0, 0, 1), 1.2, 1.0)
        # Rail nodes: behind the shell, inboard of the bucket edges
        nodes = {1: [], -1: []}
        for s in (1, -1):
            nodes[s].append((-3.0, s * 3.4, zh0))
            for i, (p, n, w) in enumerate(zip(S, N, W)):
                if i in (0, 2, 3, 5, 6, 7, 8, 9, 10):
                    off = 1.75
                    yy = s * max(2.6, min(w / 2 - 1.8, 7.6))
                    nodes[s].append((p[0] + off * n[0], yy, p[1] + off * n[1]))
            nodes[s].append((1.0, s * 3.4, zf1))
        rails = []
        for s in (1, -1):
            pts = nodes[s]
            for a, b in zip(pts[:-1], pts[1:]):
                rails.append(bar(a, b, 1.25, 2.0, up=(1, 0, 0), wall=0.12))
            for p in pts[1:-1]:
                rails.append(box(p, (2.0, 1.25, 2.0)))  # node gussets (stealth blocks)
        self.rail_nodes = nodes
        # Crossbars at seat-mount stations (13" apart for the universal 12x13 pattern)
        cross = []
        mounts = []
        for z_c in (4.0, 17.0, -12.5, -26.0):
            pl, pr = self._rail_at(nodes[1], z_c), self._rail_at(nodes[-1], z_c)
            cross.append(bar(pl, pr, 1.25, 2.0, up=(1, 0, 0), wall=0.12))
            if z_c in (4.0, 17.0):
                for yy in (6.0, -6.0):
                    t = (yy - pr[1]) / (pl[1] - pr[1])
                    c = tuple(pr[i] + t * (pl[i] - pr[i]) for i in range(3))
                    rec = box((c[0] + 1.45, c[1], c[2]), (0.9, 1.5, 1.5))
                    rec = rec - cyl((c[0] + 1.45, c[1], c[2]), (0, 0, 1), 0.2, 2.0)
                    mounts.append(rec)
        self.add(pid="CC-410", name="Seat cradle weldment (end plates, rails, crossbars, quick-release receivers)",
                 group="roll", shape=group([hp, fp] + rails + cross + mounts),
                 material="4130 or A513 2\"x1-1/4\"x0.120 rect tube, 3/4\" 6061 end plates",
                 process="Cut/notch tube, jig-weld; end plates waterjet + bore",
                 color=C_GRAPHITE, flats=[("CC-410 head end plate", head_pl, [(0, 0, 2.4), (-7.5, 0, 1.6)]),
                                          ("CC-410 foot end plate", foot_pl, [(0, 0, 2.4)])],
                 notes="Universal seat interface: 4 quick-release pins (3/8\") on a 12.0\" x 13.0\" pattern. "
                       "Any seat with a matching adapter drops in: zero-G bucket, racing bucket, moto saddle. "
                       "Rails are the anchor points for armrests, footrest, wheel arch and shell panels.")

    @staticmethod
    def _rail_at(pts, z):
        for a, b in zip(pts[:-1], pts[1:]):
            if (a[2] - z) * (b[2] - z) <= 0 and a[2] != b[2]:
                t = (z - a[2]) / (b[2] - a[2])
                return tuple(a[i] + t * (b[i] - a[i]) for i in range(3))
        return min(pts, key=lambda p: abs(p[2] - z))

    def roll_drive(self):
        d = self.d
        L = d.L
        x, y = -7.5, 0.0
        zt = L - 3.75
        parts = [
            cyl((x, y, zt - 1.6), (0, 0, 1), 1.6, 3.2),
            prism_xy(chamfer_rect(x, y, 3.25, 3.25, 0.3), zt - 10.0, zt - 3.2),
            box((x - 1.9, y, zt - 8.6), (0.9, 1.6, 1.8)),
            cyl((x, y, zt + 0.9), (0, 0, 1), 0.4, 1.8),
            cyl((x, y, L - 1.875), (0, 0, 1), 0.98, 1.05),
        ]
        self.add(pid="CC-420", name="Roll servo 750 W + 10:1 planetary + HTD-8M 18T pulley", group="roll",
                 shape=group(parts), material="Purchased", process="Purchased", color=C_SERVO, purchased=True,
                 notes="Mounted on the seat cradle head plate; rides with the seat and walks around the fixed "
                       "72T pulley (CC-314): 4:1 x 10:1 = 40:1 total. Holding brake required.")
        # Belt loop
        r1, r2 = 3.61 + 0.12, 0.90 + 0.12
        ang = [i * 360 / 48 for i in range(48)]
        outer = [(r1 * math.cos(math.radians(a)), r1 * math.sin(math.radians(a))) for a in ang] + \
                [(x + r2 * math.cos(math.radians(a)), y + r2 * math.sin(math.radians(a))) for a in ang]
        inner = [(0.88 * r1 * math.cos(math.radians(a)), 0.88 * r1 * math.sin(math.radians(a))) for a in ang] + \
                [(x + 0.75 * r2 * math.cos(math.radians(a)), y + 0.75 * r2 * math.sin(math.radians(a))) for a in ang]
        belt = prism_xy(convex_hull(outer), L - 2.30, L - 1.55) - prism_xy(convex_hull(inner), L - 2.5, L - 1.2)
        self.add(pid="CC-421", name="Roll timing belt HTD-8M 20 mm", group="roll", shape=belt,
                 material="Purchased", process="Purchased", color=C_PAD, purchased=True)

    def bucket(self):
        Q, S, N, W, H = self.seat_profile()
        t = 0.25
        panels = []
        for i in range(len(S) - 1):
            p0, p1 = S[i], S[i + 1]
            w0, w1 = W[i] / 2, W[i + 1] / 2
            pts = [(p0[0], -w0, p0[1]), (p1[0], -w1, p1[1]), (p1[0], w1, p1[1]), (p0[0], w0, p0[1])]
            nb = ((N[i][0] + N[i + 1][0]) / 2, 0, (N[i][1] + N[i + 1][1]) / 2)
            panels.append(thick_poly3(pts, t, toward=nb))
            for s in (1, -1):
                h = (H[i] + H[i + 1]) / 2
                fwd0 = (-N[i][0], -N[i][1])
                fwd1 = (-N[i + 1][0], -N[i + 1][1])
                a = (p0[0], s * w0, p0[1])
                b = (p1[0], s * w1, p1[1])
                c = (p1[0] + fwd1[0] * h, s * (w1 + 1.1), p1[1] + fwd1[1] * h)
                dd = (p0[0] + fwd0[0] * h, s * (w0 + 1.1), p0[1] + fwd0[1] * h)
                panels.append(thick_poly3([a, b, c], t, toward=(0, s, 0)))
                panels.append(thick_poly3([a, c, dd], t, toward=(0, s, 0)))
        # head-top cap
        p0 = S[0]
        panels.append(thick_poly3([(p0[0], -W[0] / 2, p0[1]), (p0[0], W[0] / 2, p0[1]),
                                   (p0[0] - N[0][0] * 3.0 + 0.0, W[0] / 2 + 1.1, p0[1] + 0.6),
                                   (p0[0] - N[0][0] * 3.0, -W[0] / 2 - 1.1, p0[1] + 0.6)], t, toward=(0, 0, 1)))
        self.add(pid="CC-430", name="Stealth zero-G bucket shell (faceted, 6'0\" fit)", group="roll",
                 shape=group(panels), material="Fibreglass/carbon over foam plug, or 0.090\" 5052 folded facets",
                 process="Facets = flat patterns with angular bends; or use as a plug for a composite layup",
                 color=C_SHELL,
                 notes="Optional - any seat with a 12x13 adapter fits the cradle. Cushions (not modelled) are "
                       "1.0\" thick. Neck support passes through the back slot.")

    def neck_support(self):
        Q, S, N, W, _ = self.seat_profile()
        b = self.d.body_pts
        hx, hz = b["head_c"][0], b["head_c"][2]
        L = self.d.L
        parts = [
            box((-4.9, 0, (hz - 6.0 + L - 3.75) / 2), (0.6, 1.25, (L - 3.75) - (hz - 6.0))),
            box((-4.2, 0, hz - 0.5), (1.6, 2.2, 2.6)),
        ]
        pad = prism_yz(chamfer_rect(0, hz - 0.3, 7.0, 5.0, 1.1), hx - 4.4 - 0.1, hx - 4.4 + 1.2)
        parts.append(pad)
        for s in (1, -1):
            parts.append(thick_poly3([(hx - 4.0, s * 3.4, hz - 2.6), (hx - 4.0, s * 3.4, hz + 1.9),
                                      (hx - 1.0, s * 4.6, hz + 1.5), (hx - 1.0, s * 4.6, hz - 2.2)], 0.9, toward=(0, s, 0)))
        parts.append(cyl((-5.6, 0, hz - 0.5), (1, 0, 0), 0.7, 0.8))
        self.add(pid="CC-440", name="Adjustable neck / head support (height + fore-aft + winged pad)", group="roll",
                 shape=group(parts), material="6061 slide bar + clamp, foam pad on ABS/composite backer",
                 process="Mill slide + clamp block; pad sourced or moulded", color=C_PAD,
                 notes="Slides on a bar hung from the cradle head plate: 5\" height travel, 1.5\" fore-aft "
                       "(slotted clamp), wings hold the head during roll. Works with any swapped-in seat.")

    def armrests(self):
        d = self.d
        b = d.body_pts
        o = d.occ
        j = o.joints()
        # forearm line in body frame, pad 1.7" below it (body-frame down)
        def roll_pt(pb, y):
            return d.body_to_roll(pb, y)
        y_arm = 11.75
        for s in (1, -1):
            side = "left" if s > 0 else "right"
            el = j["elbow"]
            wr = j["wrist"]
            hd = j["hand"]
            e_b = (el[0] - 0.6, el[1] - 1.9)
            h_b = (hd[0] + 2.2, hd[1] - 1.9)
            pe = roll_pt(e_b, s * y_arm)
            ph = roll_pt(h_b, s * y_arm)
            # boom from rail node near elbow height outward, then along forearm
            rn = self._rail_at(self.rail_nodes[s], pe[2] + 1.0)
            p_out = (rn[0], s * y_arm, rn[2])
            parts = [bar(rn, p_out, 1.25, 1.5, up=(0, 0, 1), wall=0.12),
                     bar(p_out, pe, 1.25, 1.5, up=(0, 0, 1), wall=0.12),
                     bar(pe, ph, 1.25, 1.5, up=(0, 0, 1), wall=0.12)]
            # forearm pad
            fwd = unit((ph[0] - pe[0], 0, ph[2] - pe[2]))
            up_b = unit((-fwd.Z, 0, fwd.X)) if (-fwd.Z) > 0 else unit((fwd.Z, 0, -fwd.X))
            mid = ((pe[0] + ph[0]) / 2, s * y_arm, (pe[2] + ph[2]) / 2)
            Lp = math.dist((pe[0], pe[2]), (ph[0], ph[2]))
            parts.append(prism_plane(vec(mid) + up_b * 0.75, fwd, (0, 1, 0),
                                     chamfer_rect(-2.5, 0, Lp - 5.0, 3.6, 0.8), 0.0, 0.6))
            # UHK60 deck at the hand + HOTAS shelf outboard
            hand = roll_pt((hd[0], hd[1] - 1.4), s * y_arm)
            deck_c = vec(hand) + up_b * 0.0
            parts.append(prism_plane(deck_c + up_b * 0.75, fwd, (0, 1, 0), chamfer_rect(0.8, 0, 6.8, 6.0, 0.9), 0.0, 0.25))
            shelf_c = vec((hand[0], s * (y_arm + 6.4), hand[2])) - up_b * 1.0
            parts.append(prism_plane(shelf_c + up_b * 0.75, fwd, (0, 1, 0), chamfer_rect(0.0, 0, 7.0, 6.4, 0.9), 0.0, 0.25))
            parts.append(bar(vec(hand) - fwd * 1.5 + vec((0, s * 2.0, 0)) + up_b * 0.4,
                             shelf_c - fwd * 1.5 + up_b * 0.4, 1.0, 0.6, up=tuple(up_b)))
            # slotted universal pattern on both decks
            for c0, wslot in ((deck_c, 5.0), (shelf_c, 5.2)):
                for k in (-1, 1):
                    for m in (-1, 1):
                        cc = c0 + fwd * (k * 2.0 + 0.4) + vec((0, m * wslot / 2 - m * 0.4, 0)) + up_b * 0.85
                        parts[-1] = parts[-1]  # keep list stable
                        # slots are documented on the drawing; small bosses mark them in 3-D
            self.arm_frames = getattr(self, "arm_frames", {})
            self.arm_frames[s] = dict(pe=pe, ph=ph, hand=hand, fwd=fwd, up=up_b, shelf=shelf_c)
            self.add(pid="CC-450" if s > 0 else "CC-451",
                     name=f"Armrest {side}: forearm pad + UHK60 half deck + {'throttle' if s > 0 else 'joystick'} shelf",
                     group="roll", shape=group(parts), material="6061 1-1/2\"x1-1/4\" tube + 1/4\" plate decks",
                     process="Weld; decks waterjet with slotted universal patterns", color=C_GUNMETAL,
                     notes=("UHK60 left half on the hand deck; HOTAS throttle on the outboard shelf." if s > 0 else
                            "UHK60 right half on the hand deck; joystick on the outboard shelf.") +
                           " Slotted pattern - drill/tap an adapter for your exact device. Pivot-up for ingress "
                           "(add pin hinge at the rail).")

    def wheel_arch(self):
        af = self.arm_frames
        pts_l, pts_r = af[1]["ph"], af[-1]["ph"]
        b = self.d.body_pts
        sh = b["shoulder"]
        # Wheel centre ahead of the chest; deck behind it (further forward)
        wc = (sh[0] + 17.0, 0.0, sh[2] - 9.0)
        axis = unit((-0.86, 0, 0.51))        # wheel axis points at the chest
        deck_c = vec(wc) - axis * 6.5
        parts = []
        for s, p in ((1, pts_l), (-1, pts_r)):
            p1 = (p[0] + 2.5, s * 11.0, p[2] + 2.5)
            p2 = (deck_c.X - 1.0, s * 5.2, deck_c.Z - 2.5)
            parts.append(bar(p, p1, 1.25, 1.25, up=(1, 0, 0), wall=0.12))
            parts.append(bar(p1, p2, 1.25, 1.25, up=(1, 0, 0), wall=0.12))
            parts.append(bar(p2, (deck_c.X, s * 2.5, deck_c.Z), 1.25, 1.25, up=(1, 0, 0), wall=0.12))
        u = unit((0, 1, 0))
        v = axis.cross(u) * -1
        parts.append(prism_plane(deck_c, u, v, chamfer_rect(0, 0, 8.0, 7.0, 1.0), -0.375, 0.0))
        self.wheel_frame = dict(center=wc, axis=axis, deck=deck_c)
        self.add(pid="CC-460", name="Removable direct-drive wheel arch + deck", group="roll", shape=group(parts),
                 material="4130 1-1/4\" sq tube + 3/8\" 6061 deck", process="Weld; quick-release pins at armrests",
                 color=C_ACCENT,
                 notes="Pins off the armrest ends for ingress or flight/moto use. Deck slotted for common "
                       "direct-drive bases (bottom or front mount via adapter).")

    def footrest(self):
        d = self.d
        b = d.body_pts
        heel, toe = (b["heel"][0], b["heel"][2]), (b["toe"][0], b["toe"][2])
        sole = unit((toe[0] - heel[0], 0, toe[1] - heel[1]))
        nrm = unit((sole.Z, 0, -sole.X)) if sole.Z < 0 else unit((-sole.Z, 0, sole.X))
        if nrm.Z > 0:
            nrm = -nrm
        c = vec((heel[0], 0, heel[1])) + sole * 4.2 + nrm * 0.9
        plate = prism_plane(c, sole, (0, 1, 0), chamfer_rect(0, 0, 11.0, 13.0, 1.6), 0.0, 0.375)
        for k in (-1, 1):
            for m in (-1, 1):
                plate = plate - cyl(c + sole * (k * 3.0) + vec((0, m * 4.0, 0)) + nrm * 0.2, nrm, 0.2, 1.0)
        zf = -d.L + 2.35
        posts = []
        for m in (-1, 1):
            top = c + sole * (-2.2) + vec((0, m * 3.4, 0)) + nrm * 0.4
            posts.append(bar(top, (top.X - 1.0, m * 3.4, zf + 0.05), 1.0, 1.0, up=(1, 0, 0), wall=0.1))
        self.add(pid="CC-470", name="Adjustable footrest / pedal plate", group="roll", shape=group([plate] + posts),
                 material="3/8\" 6061 plate, 1\" sq tube posts", process="Waterjet, slotted for +/-1.5\" travel",
                 color=C_GUNMETAL, notes="Slotted for occupant height and for bolting sim pedals or moto pegs.")

    # ------------------------------------------------------------------
    def reference(self):
        d = self.d
        b = d.body_pts
        segs = [("head_c", None, 4.3), ("shoulder", "hip", 4.5), ("hip", "knee", 2.9), ("knee", "ankle", 2.1),
                ("heel", "toe", 1.6), ("shoulder", "elbow", 1.7), ("elbow", "wrist", 1.4)]
        parts = []
        for a, bb, r in segs:
            pa = vec(b[a])
            if bb is None:
                parts.append(Solid.make_sphere(r * IN).moved(bd.Location(pa * IN)))
                continue
            pb = vec(b[bb])
            if a in ("hip", "knee", "heel", "shoulder") and bb not in ("elbow",):
                for y in ((-4.2, 4.2) if a in ("hip", "knee") or bb in ("ankle", "toe") else (0.0,)):
                    parts.append(rod(pa + vec((0, y, 0)), pb + vec((0, y, 0)), r))
                    parts.append(Solid.make_sphere(r * IN).moved(bd.Location((pa + vec((0, y, 0))) * IN)))
            else:
                for y in (-10.0, 10.0):
                    parts.append(rod(pa + vec((0, y, 0)), pb + vec((0, y, 0)), r))
                    parts.append(Solid.make_sphere(r * IN).moved(bd.Location((pa + vec((0, y, 0))) * IN)))
        self.add(pid="REF-901", name="Reference occupant 6'0\" zero-G (not manufactured)", group="ref",
                 shape=group(parts), material="-", process="-", color=C_BODY)

        af = self.arm_frames
        ctrl = []
        for s in (1, -1):
            f = af[s]
            hand, up, fwd = vec(f["hand"]), f["up"], f["fwd"]
            ctrl.append(prism_plane(hand + up * 1.0, fwd, (0, 1, 0), chamfer_rect(0.6, 0, 5.2, 5.5 if s > 0 else 6.1, 0.3), 0.0, 0.9))
            sc = vec(f["shelf"]) + up * 1.0
            ctrl.append(prism_plane(sc, fwd, (0, 1, 0), chamfer_rect(0, 0, 5.0, 4.6, 0.5), 0.0, 1.6))
            if s < 0:
                ctrl.append(rod(sc + up * 1.6, sc + up * 10.5 + fwd * 0.6, 0.7))
                ctrl.append(box(tuple(sc + up * 10.5 + fwd * 0.8), (2.0, 1.8, 2.4)))
            else:
                ctrl.append(box(tuple(sc + up * 4.0 - fwd * 0.4), (2.0, 3.5, 4.0)))
        w = self.wheel_frame
        wc, ax = vec(w["center"]), w["axis"]
        rim = Solid.make_torus(6.5 * IN, 0.6 * IN, bd.Plane(origin=wc * IN, z_dir=ax))
        ctrl.append(rim)
        ctrl.append(rod(wc, w["deck"] + ax * 0.1, 0.9))
        ctrl.append(cyl(tuple(w["deck"] - ax * 3.2), tuple(ax), 2.6, 6.0))
        self.add(pid="REF-902", name="Reference controls: UHK60 halves, joystick, throttle, DD wheel", group="ref",
                 shape=group(ctrl), material="-", process="-", color=C_REF)

    # ======================================================================
    def build_all(self) -> list[Part]:
        self.base()
        self.yaw()
        self.pitch()
        self.roll()
        return self.parts


if __name__ == "__main__":
    import time
    t = time.time()
    bl = Builder()
    for p in bl.build_all():
        bbx = p.shape.bounding_box()
        print(f"{p.pid:8s} {p.group:5s} {p.name[:62]:62s} {bbx.size.X / IN:6.1f} {bbx.size.Y / IN:6.1f} {bbx.size.Z / IN:6.1f}")
    print(f"built in {time.time() - t:.1f}s")
