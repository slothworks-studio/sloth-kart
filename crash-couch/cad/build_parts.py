#!/usr/bin/env python3
"""Parametric OpenCascade B-Rep 3D CAD Generator (build123d) for the SlothWorks 3-DOF Crash Couch.

Generates 19 individual machinable/fabricatable STEP + STL parts, a JSON kinematic assembly
manifest, and multi-pose assembled STEP files (Ingress 12 deg, Zero-G 50 deg, Horizontal 90 deg,
Negative -25 deg / 115 deg).

All STEP exports use standard millimeters (exact inch conversions via IN = 25.4).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import build123d as bd
from build123d import (
    Align,
    Axis,
    Box,
    Cylinder,
    Location,
    Locations,
    Mode,
    Plane,
    Polygon,
    Rot,
    Vector,
    chamfer,
    export_step,
    export_stl,
    extrude,
    fillet,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kinematics import CouchKinematics, IN


def reg_polygon_pts(n: int, radius: float, phase_deg: float = 0.0) -> list[tuple[float, float]]:
    return [
        (
            radius * math.cos(math.radians(phase_deg + i * 360.0 / n)),
            radius * math.sin(math.radians(phase_deg + i * 360.0 / n)),
        )
        for i in range(n)
    ]


def arc_band_polygon(
    r_in: float,
    r_out: float,
    a0_deg: float,
    a1_deg: float,
    steps: int = 48,
) -> list[tuple[float, float]]:
    """Closed 2D circular-arc ring sector polygon in X-Z (mapped onto Plane.XZ)."""
    pts: list[tuple[float, float]] = []
    for i in range(steps + 1):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * (i / steps))
        pts.append((r_out * math.cos(a), r_out * math.sin(a)))
    for i in range(steps, -1, -1):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * (i / steps))
        pts.append((r_in * math.cos(a), r_in * math.sin(a)))
    return pts


def extrude_xz(pts_xz: list[tuple[float, float]], thickness_y: float, y_center: float = 0.0) -> bd.Part:
    """Create a solid by extruding an (x, z) polygon symmetrically along Y around y_center."""
    # Plane.XZ has local X = global +X, local Y = global +Z, normal = global -Y!
    with bd.BuildPart() as p:
        with bd.BuildSketch(Plane.XZ.offset(-y_center)):
            Polygon(*pts_xz, align=None)
        extrude(amount=thickness_y / 2.0, both=True)
    return p.part


def make_servo_unit(include_pinion: bool = True, pinion_od_in: float = 2.6) -> bd.Part:
    """Reference 130mm industrial AC servo + planetary gearbox + rear encoder housing.

    Local frame: flange mounting face at Z = 0, shaft extends along +Z, motor body along -Z.
    """
    flange = 130.0
    gb_len = 115.0
    mot_len = 155.0
    with bd.BuildPart() as p:
        # Gearbox front flange (chamfered stealth square)
        with bd.BuildSketch(Plane.XY):
            c = 14.0
            hw = flange / 2.0
            Polygon(
                (-hw + c, -hw), (hw - c, -hw), (hw, -hw + c), (hw, hw - c),
                (hw - c, hw), (-hw + c, hw), (-hw, hw - c), (-hw, -hw + c),
                align=None,
            )
        extrude(amount=-18.0)
        # Planetary gearbox cylinder
        with Locations((0, 0, -18.0 - gb_len / 2.0)):
            Cylinder(56.0, gb_len)
        # 130mm AC Servo motor body
        with Locations((0, 0, -18.0 - gb_len - mot_len / 2.0)):
            Box(126.0, 126.0, mot_len)
        # Rear encoder & power connector box
        with Locations((0, 52.0, -18.0 - gb_len - mot_len + 28.0)):
            Box(42.0, 32.0, 48.0)
        # Pilot spigot & output shaft (+Z)
        with Locations((0, 0, 5.0)):
            Cylinder(55.0, 10.0)
        with Locations((0, 0, 34.0)):
            Cylinder(16.0, 58.0)
        if include_pinion:
            with Locations((0, 0, 42.0)):
                Cylinder(pinion_od_in * IN / 2.0, 38.0)
        # 4x M10 flange holes
        bc = 145.0 / 2.0
        with Locations(*[(bc * math.cos(math.radians(45 + 90 * i)), bc * math.sin(math.radians(45 + 90 * i)), -9.0) for i in range(4)]):
            Cylinder(5.5, 22.0, mode=Mode.SUBTRACT)
    return p.part


# =============================================================================
# GROUP 1: BASE FIXED (World Frame, Z = 0 is floor)
# =============================================================================
def build_01_base_floor_ring(k: CouchKinematics) -> bd.Part:
    """Heavy 48" stealth 16-sided bolted floor flange ring with slewing bearing seat & slip-ring bore."""
    r_od = (k.base_od_in / 2.0) * IN
    r_slew_seat = (k.slew_od_in / 2.0 + 0.5) * IN
    r_bore = 5.5 * IN  # 11" central hollow bore for rotary slip ring & umbilical!
    h = k.base_ring_h_in * IN

    with bd.BuildPart() as p:
        # Stealth 16-sided heavy base plate
        with bd.BuildSketch(Plane.XY):
            Polygon(*reg_polygon_pts(16, r_od, 11.25), align=None)
        extrude(amount=h)
        # Raised machined slewing-bearing spigot lip
        with bd.BuildSketch(Plane.XY.offset(h)):
            bd.Circle(r_slew_seat)
        extrude(amount=0.35 * IN)
        # Center hollow slip-ring bore
        with Locations((0, 0, h / 2.0)):
            Cylinder(r_bore, h + 2.0 * IN, mode=Mode.SUBTRACT)
        # 16x 1/2" floor anchor bolt holes around perimeter
        r_anc = (k.base_od_in / 2.0 - 1.75) * IN
        with Locations(*[(r_anc * math.cos(math.radians(i * 22.5)), r_anc * math.sin(math.radians(i * 22.5)), h / 2.0) for i in range(16)]):
            Cylinder(0.281 * IN, h + 10.0, mode=Mode.SUBTRACT)
        # 16x M12 slewing-bearing inner-race bolt circle
        r_sb = (k.slew_id_in / 2.0 + 1.0) * IN
        with Locations(*[(r_sb * math.cos(math.radians(i * 22.5)), r_sb * math.sin(math.radians(i * 22.5)), h / 2.0) for i in range(16)]):
            Cylinder(0.26 * IN, h + 2.0 * IN, mode=Mode.SUBTRACT)
    return p.part


def build_02_slewing_ring_bearing(k: CouchKinematics) -> bd.Part:
    """30" OD x 22" ID crossed-roller external-gear slewing ring bearing (Axis 1 Yaw)."""
    z0 = k.base_ring_h_in * IN
    h = k.slew_h_in * IN
    with bd.BuildPart() as p:
        with Locations((0, 0, z0 + h / 2.0)):
            Cylinder((k.slew_od_in / 2.0) * IN, h)
            Cylinder((k.slew_id_in / 2.0) * IN, h + 4.0, mode=Mode.SUBTRACT)
            # Subtle center race split groove
            Cylinder((k.slew_od_in / 2.0 + 0.1) * IN, 0.25 * IN, mode=Mode.SUBTRACT)
            Cylinder((k.slew_od_in / 2.0 - 0.35) * IN, 0.25 * IN)
            Cylinder((k.slew_id_in / 2.0) * IN, 0.4 * IN, mode=Mode.SUBTRACT)
    return p.part


# =============================================================================
# GROUP 2: TURNTABLE YAW (Rotates 0..360 deg around Z)
# =============================================================================
def build_03_turntable_deck_plate(k: CouchKinematics) -> bd.Part:
    """Stealth-chamfered heavy steel turntable deck plate supporting cradle, steps & Servo #1."""
    z0 = (k.base_ring_h_in + k.slew_h_in) * IN
    h = k.deck_h_in * IN
    # Stealth octagonal/chamfered deck plate (38" L x 34" W)
    pts = [
        (-16.0 * IN, -13.0 * IN), (16.0 * IN, -13.0 * IN),
        (21.0 * IN, -8.0 * IN),   (21.0 * IN, 8.0 * IN),
        (16.0 * IN, 13.0 * IN),   (-16.0 * IN, 13.0 * IN),
        (-20.0 * IN, 8.0 * IN),   (-20.0 * IN, -8.0 * IN),
    ]
    with bd.BuildPart() as p:
        with bd.BuildSketch(Plane.XY.offset(z0)):
            Polygon(*pts, align=None)
        extrude(amount=h)
        # Central hollow wiring pass-through bore (8" dia)
        with Locations((0, 0, z0 + h / 2.0)):
            Cylinder(4.0 * IN, h + 10.0, mode=Mode.SUBTRACT)
        # Slewing ring outer-race mounting holes (16x)
        r_out_b = (k.slew_od_in / 2.0 - 1.25) * IN
        with Locations(*[(r_out_b * math.cos(math.radians(11.25 + i * 22.5)), r_out_b * math.sin(math.radians(11.25 + i * 22.5)), z0 + h / 2.0) for i in range(16)]):
            Cylinder(0.26 * IN, h + 10.0, mode=Mode.SUBTRACT)
        # Servo #1 pinion pass-through bore at (-13.5", +9.6") engaging the 30" slewing gear OD!
        with Locations((-13.5 * IN, 9.6 * IN, z0 + h / 2.0)):
            Cylinder(2.25 * IN, h + 10.0, mode=Mode.SUBTRACT)
    return p.part


def build_ingress_step(k: CouchKinematics, side: float) -> bd.Part:
    """Two-tier F-117 stealth ingress step pod flanking the curved C-track roller cradle.

    side = +1.0 for Left (+Y), -1.0 for Right (-Y).
    """
    z0 = k.deck_top_z_in * IN  # 4.75"
    # Upper platform: Y = [10.5..18.5], X = [4.0..18.5], Z = [4.75..10.25]
    # Lower outer step: Y = [18.5..24.5], X = [6.5..17.5], Z = [1.5..6.0] (cantilevered down like render!)
    with bd.BuildPart() as p:
        # Upper step stealth box
        y_up_c = side * 14.5 * IN
        with Locations((11.25 * IN, y_up_c, z0 + 2.75 * IN)):
            Box(14.5 * IN, 8.0 * IN, 5.5 * IN)
        # Hollow underside weight pocket
        with Locations((11.25 * IN, y_up_c, z0 + 2.2 * IN)):
            Box(12.5 * IN, 6.2 * IN, 4.6 * IN, mode=Mode.SUBTRACT)
        # Lower outboard walk-up step tread
        y_lo_c = side * 21.5 * IN
        with Locations((12.0 * IN, y_lo_c, 4.75 * IN)):
            Box(11.0 * IN, 6.2 * IN, 1.5 * IN)
        # Angled stealth riser bracket connecting upper & lower step
        with Locations((12.0 * IN, side * 18.6 * IN, 6.8 * IN)):
            Box(11.0 * IN, 0.75 * IN, 5.2 * IN)
        # Anti-slip tread grip holes on upper & lower treads
        for ix in range(4):
            for iy in range(2):
                tx = (6.5 + ix * 3.0) * IN
                ty = side * (12.8 + iy * 3.2) * IN
                with Locations((tx, ty, z0 + 5.5 * IN)):
                    Cylinder(0.45 * IN, 2.0 * IN, mode=Mode.SUBTRACT)
        for ix in range(3):
            tx = (8.5 + ix * 3.2) * IN
            with Locations((tx, y_lo_c, 4.75 * IN)):
                Cylinder(0.45 * IN, 2.5 * IN, mode=Mode.SUBTRACT)
    return p.part


def build_06_roller_cradle_housing(k: CouchKinematics) -> bd.Part:
    """Heavy twin-cheek machined stealth steel roller cradle guiding the single curved C-Track I-Beam."""
    z0 = k.deck_top_z_in * IN
    a_c = k.cradle_alpha_deg
    da = k.cradle_half_span_deg + 4.5  # Cheek housing extends slightly past roller centers
    vcx = k.vc_x_in * IN
    vcz = k.vc_z_in * IN

    # Build twin vertical cheek plates at Y = +/- 5.1" (outside the 8.0" wide C-track flanges with 0.35" clearance!)
    # Each cheek has a curved arc profile capturing inner & outer roller pins + base mounting foot down to z0!
    r_cheek_in = (k.r_inner_in - 3.0) * IN
    r_cheek_out = (k.r_outer_in + 3.0) * IN

    # Compute cheek silhouette polygon in X-Z
    pts_cheek: list[tuple[float, float]] = []
    # Top curved inner arc (from rear angle to front angle)
    for i in range(17):
        a = math.radians((a_c - da) + 2.0 * da * (i / 16))
        pts_cheek.append((vcx + r_cheek_in * math.cos(a), vcz + r_cheek_in * math.sin(a)))
    # Front face dropping down cleanly to turntable deck z0
    a_f = math.radians(a_c + da)
    pts_cheek.append((vcx + r_cheek_out * math.cos(a_f), z0))
    # Rear face on turntable deck z0
    a_r = math.radians(a_c - da)
    pts_cheek.append((vcx + r_cheek_out * math.cos(a_r), z0))

    cheek_t = 1.0 * IN
    cheek_y = 5.25 * IN  # Inner face at 4.75" (clears 4.0" track half-width by 0.75" for thrust rollers!)

    with bd.BuildPart() as p:
        # Left & Right machined cradle cheeks
        for s in (-1.0, 1.0):
            p.part += extrude_xz(pts_cheek, cheek_t, y_center=s * cheek_y)

        # Heavy base mounting flanges along bottom of cheeks (bolt straight to turntable deck!)
        x_rear_b = vcx + r_cheek_out * math.cos(a_r)
        x_front_b = vcx + r_cheek_out * math.cos(a_f)
        x_mid_b = (x_rear_b + x_front_b) / 2.0
        span_b = abs(x_front_b - x_rear_b)
        with Locations((x_mid_b, 0.0, z0 + 0.5 * IN)):
            Box(span_b, 14.5 * IN, 1.0 * IN)

        # Cut out central underside relief so outer C-track flange (R_out = 44.5", Z_min = 6.5") clears cleanly!
        # And bore the 4 through-shaft roller pin holes (2 inner, 2 outer) + Servo #2 pinion mount on +Y cheek!
        for r_rol in (k.r_inner_in - 1.5, k.r_outer_in + 1.5):
            for ang_off in (-k.cradle_half_span_deg, k.cradle_half_span_deg):
                rx, rz = k.arc_point_in(a_c + ang_off, r_rol)
                with Locations(Location((rx * IN, 0.0, rz * IN)) * Rot(90, 0, 0)):
                    Cylinder(0.625 * IN, 14.0 * IN, mode=Mode.SUBTRACT)

        # Servo #2 (Pitch Drive) mounting boss on Left (+Y) cradle cheek at a_c, R = r_outer + 1.75"
        sx, sz = k.arc_point_in(a_c, k.r_outer_in + 1.75)
        with Locations(Location((sx * IN, cheek_y + 0.75 * IN, sz * IN)) * Rot(90, 0, 0)):
            Cylinder(3.25 * IN, 1.5 * IN)
            Cylinder(2.2 * IN, 4.0 * IN, mode=Mode.SUBTRACT)
    return p.part


def build_07_track_rollers_and_pinion(k: CouchKinematics) -> bd.Part:
    """8 heavy steel cam-follower track rollers (4 inner + 4 outer) + shafts + Servo #2 pitch pinion."""
    a_c = k.cradle_alpha_deg
    with bd.BuildPart() as p:
        for r_rol in (k.r_inner_in - 1.5, k.r_outer_in + 1.5):
            for ang_off in (-k.cradle_half_span_deg, k.cradle_half_span_deg):
                rx, rz = k.arc_point_in(a_c + ang_off, r_rol)
                # Full-width hardened axle shaft spanning both cheeks
                with Locations(Location((rx * IN, 0.0, rz * IN)) * Rot(90, 0, 0)):
                    Cylinder(0.60 * IN, 12.0 * IN)
                # Left & Right crowned steel cam-follower rollers riding on the 8.0" wide I-beam flanges!
                for sy in (-2.5 * IN, 2.5 * IN):
                    with Locations(Location((rx * IN, sy, rz * IN)) * Rot(90, 0, 0)):
                        Cylinder(1.50 * IN, 2.4 * IN)
        # Servo #2 Pitch Drive Pinion engaging outer C-Track curved rack at a_c
        px, pz = k.arc_point_in(a_c, k.r_outer_in + 1.75)
        with Locations(Location((px * IN, 0.0, pz * IN)) * Rot(90, 0, 0)):
            Cylinder(1.65 * IN, 2.0 * IN)
            Cylinder(0.75 * IN, 11.5 * IN)
    return p.part


def build_08_servo1_yaw_drive(k: CouchKinematics) -> bd.Part:
    """Servo #1 (360-deg Base Yaw Drive) positioned on turntable deck driving the slewing ring gear."""
    # Shaft points DOWN (-Z) through deck plate at (-13.5", +9.6") into the 30" slewing gear!
    z_mount = k.deck_top_z_in * IN
    mot = make_servo_unit(include_pinion=True, pinion_od_in=3.4)
    return mot.located(Location((-13.5 * IN, 9.6 * IN, z_mount)) * Rot(180, 0, 0))


def build_09_servo2_pitch_drive(k: CouchKinematics) -> bd.Part:
    """Servo #2 (Curved C-Track Pitch Drive) mounted on the +Y roller cradle cheek."""
    sx, sz = k.arc_point_in(k.cradle_alpha_deg, k.r_outer_in + 1.75)
    mot = make_servo_unit(include_pinion=False)
    # Flange faces -Y (into cradle cheek at y = +6.0"), motor body extends toward +Y
    return mot.located(Location((sx * IN, 6.25 * IN, sz * IN)) * Rot(90, 0, 0))


# =============================================================================
# GROUP 3: C-TRACK PITCH (Local origin = Virtual Pitch Center; Pitch = 0 deg)
#   Midpoint behind seat is at alpha = 180 deg (-X, 0, 0).
#   Head end is at alpha = 180 - 84 = 96 deg (+Z); Foot end is at alpha = 180 + 94 = 274 deg (-Z).
#   Axis-3 Trunnion Line is PURELY VERTICAL at X = -trunnion_r * cos(72 deg) = -10.198", Y = 0!
# =============================================================================
def build_10_curved_c_track_ibeam(k: CouchKinematics) -> bd.Part:
    """THE HERO PART: Single machined wide-flange curved steel I-Beam C-Track (R_c=41.5", 178 deg arc).

    Features:
    - True circular-arc inner (R=38.5") & outer (R=44.5") roller flanges, 8.0" wide x 0.75" thick
    - Heavy 1.0" central curved web with 9 stealth trapezoidal lightening & internal wiring cutouts
    - Curved gear-rack drive spine along the outer radius engaged by Servo #2 pinion
    - Bolt bosses at beta = +/-72 deg for the machined Foot & Head Trunnion Yokes
    """
    a0 = 180.0 + k.beta_head_end_deg  # 96 deg (Head tip)
    a1 = 180.0 + k.beta_foot_end_deg  # 274 deg (Foot tip)

    r_in = k.r_inner_in * IN
    r_out = k.r_outer_in * IN
    ft = k.flange_t_in * IN
    bw = k.beam_width_in * IN
    wt = k.web_t_in * IN

    # 1. Inner curved flange (R_in .. R_in + ft, width 8.0")
    inner_fl = extrude_xz(arc_band_polygon(r_in, r_in + ft, a0, a1, 72), bw)
    # 2. Outer curved flange (R_out - ft .. R_out, width 8.0")
    outer_fl = extrude_xz(arc_band_polygon(r_out - ft, r_out, a0, a1, 72), bw)
    # 3. Central curved web (R_in + ft - 2mm .. R_out - ft + 2mm, thickness 1.0")
    web = extrude_xz(arc_band_polygon(r_in + ft - 2.0, r_out - ft + 2.0, a0, a1, 72), wt)
    # 4. Curved rack / drive spine rail along center of outer flange (width 1.75", height 0.50")
    rack_spine = extrude_xz(arc_band_polygon(r_out - 2.0, r_out + 0.45 * IN, a0 + 4.0, a1 - 4.0, 64), 1.75 * IN)
    # 5. End stealth end-caps closing the I-beam tips cleanly
    end_caps = []
    for a_tip in (a0, a1):
        da_cap = 1.6 if a_tip == a0 else -1.6
        end_caps.append(extrude_xz(arc_band_polygon(r_in, r_out, min(a_tip, a_tip + da_cap), max(a_tip, a_tip + da_cap), 4), bw))

    beam = inner_fl + outer_fl + web + rack_spine + end_caps[0] + end_caps[1]

    # Cut 7 stealth trapezoidal lightening & internal cable-routing cutouts through the web!
    cutouts = []
    r_w0 = (k.r_inner_in + 1.6) * IN
    r_w1 = (k.r_outer_in - 1.6) * IN
    for idx in range(7):
        ac = 126.0 + idx * 18.0  # Evenly spaced strictly between Head & Foot yoke bolt pads
        cutouts.append(extrude_xz(arc_band_polygon(r_w0, r_w1, ac - 5.2, ac + 5.2, 6), wt + 20.0))
    for cut in cutouts:
        beam = beam - cut

    return beam


def build_trunnion_yoke(k: CouchKinematics, is_head: bool) -> bd.Part:
    """Machined stealth-faceted radial trunnion yoke bolting onto the C-Track inner flange.

    Reaches radially inward from R_in = 38.5" to the exact Axis-3 Trunnion Centerline at
    X = -r_t*cos(72) = -10.198", Z = +/- r_t*sin(72) = +/- 31.385".
    Head yoke also integrates the Belt-Drive Servo #3 mounting ear & tensioner slot!
    """
    sign_z = 1.0 if is_head else -1.0
    beta = k.beta_head_trun_deg if is_head else k.beta_foot_trun_deg
    alpha = 180.0 + beta  # 108 deg (Head) or 252 deg (Foot)

    x_trun = -k.trunnion_r_in * math.cos(math.radians(abs(k.beta_foot_trun_deg))) * IN
    z_trun = sign_z * k.trunnion_r_in * math.sin(math.radians(abs(k.beta_foot_trun_deg))) * IN

    # Radial arm polygon in X-Z connecting C-Track inner flange (alpha +/- 5.2 deg) straight to Trunnion Bearing Boss!
    a_lo = math.radians(alpha - 5.2)
    a_hi = math.radians(alpha + 5.2)
    r_pad = (k.r_inner_in + 0.1) * IN
    pts_arm = [
        (r_pad * math.cos(a_lo), r_pad * math.sin(a_lo)),
        (r_pad * math.cos(a_hi), r_pad * math.sin(a_hi)),
        (x_trun + 2.4 * IN, z_trun + sign_z * 2.4 * IN),
        (x_trun + 2.4 * IN, z_trun - sign_z * 1.6 * IN),
        (x_trun - 2.6 * IN, z_trun - sign_z * 1.6 * IN),
        (x_trun - 2.6 * IN, z_trun + sign_z * 2.4 * IN),
    ]
    # Order polygon cleanly by angle around its centroid so Polygon never self-intersects
    cx = sum(p[0] for p in pts_arm) / len(pts_arm)
    cz = sum(p[1] for p in pts_arm) / len(pts_arm)
    pts_arm.sort(key=lambda pt: math.atan2(pt[1] - cz, pt[0] - cx))

    with bd.BuildPart() as p:
        # Twin stealth-faceted machined yoke cheeks straddling centerline (Y = +/- 2.6", leaving 4" wide inner yoke bay!)
        for sy in (-2.6 * IN, 2.6 * IN):
            p.part += extrude_xz(pts_arm, 0.85 * IN, y_center=sy)
        # Curved backing saddle plate bolting flush against the C-Track inner flange (+/- 5.5 deg)
        p.part += extrude_xz(
            arc_band_polygon((k.r_inner_in - 0.85) * IN, (k.r_inner_in + 0.05) * IN, alpha - 5.5, alpha + 5.5, 10),
            7.2 * IN,
        )
        # Heavy precision Axis-3 Trunnion Bearing Housing block centered at (x_trun, 0, z_trun)
        with Locations((x_trun, 0.0, z_trun + sign_z * 0.4 * IN)):
            Box(5.2 * IN, 6.0 * IN, 3.6 * IN)
        # Precision vertical Axis-3 bearing bore (3.50" OD angular-contact bearing seat + 2.25" shaft pass-through)
        with Locations((x_trun, 0.0, z_trun + sign_z * 0.4 * IN)):
            Cylinder(1.75 * IN, 4.2 * IN, mode=Mode.SUBTRACT)

        if is_head:
            # Integrated Belt-Drive Servo #3 Mounting Ear extending 7.5" rearward (-X) from Head Trunnion!
            # Holds Servo #3 parallel to Axis 3 so its HTD drive pulley aligns cleanly with the 9.0" Trunnion Pulley!
            x_mot = x_trun - 7.5 * IN
            z_mot = z_trun + 1.0 * IN
            with Locations(((x_trun + x_mot) / 2.0, 0.0, z_mot)):
                Box(8.5 * IN, 6.2 * IN, 1.0 * IN)
            # Servo spigot bore at (x_mot, 0, z_mot)
            with Locations((x_mot, 0.0, z_mot)):
                Cylinder(2.2 * IN, 2.0 * IN, mode=Mode.SUBTRACT)
            # 4x M10 servo mounting holes (145mm BC)
            bc = 145.0 / 2.0
            with Locations(*[(x_mot + bc * math.cos(math.radians(45 + 90 * i)), bc * math.sin(math.radians(45 + 90 * i)), z_mot) for i in range(4)]):
                Cylinder(5.5, 2.0 * IN, mode=Mode.SUBTRACT)
    return p.part


def build_13_servo3_roll_drive(k: CouchKinematics) -> bd.Part:
    """Servo #3 (180-deg Belt-Driven Roll Servo) + HTD pinion + belt loop mounted on Head Trunnion Yoke."""
    x_trun = -k.trunnion_r_in * math.cos(math.radians(abs(k.beta_foot_trun_deg))) * IN
    z_trun = k.trunnion_r_in * math.sin(math.radians(abs(k.beta_foot_trun_deg))) * IN
    x_mot = x_trun - 7.5 * IN
    z_mot = z_trun + 0.5 * IN
    # Shaft points DOWN (-Z) so the drive pulley sits right at z_trun - 1.5", coplanar with the 9" driven pulley!
    mot = make_servo_unit(include_pinion=True, pinion_od_in=2.5)
    placed = mot.located(Location((x_mot, 0.0, z_mot)) * Rot(180, 0, 0))

    # Add visual HTD timing belt loop connecting drive pulley (x_mot) to driven trunnion pulley (x_trun)
    z_belt = z_trun - 1.2 * IN
    with bd.BuildPart() as belt:
        with bd.BuildSketch(Plane.XY.offset(z_belt)):
            with Locations((x_trun, 0)):
                bd.Circle(4.65 * IN)
            with Locations((x_mot, 0)):
                bd.Circle(1.35 * IN)
            Polygon(
                (x_trun, 4.65 * IN), (x_mot, 1.35 * IN),
                (x_mot, -1.35 * IN), (x_trun, -4.65 * IN),
                align=None,
            )
        extrude(amount=1.25 * IN)
        # Hollow out inside of belt loop
        with bd.BuildSketch(Plane.XY.offset(z_belt - 2.0)):
            with Locations((x_trun, 0)):
                bd.Circle(4.35 * IN)
            with Locations((x_mot, 0)):
                bd.Circle(1.05 * IN)
            Polygon(
                (x_trun, 4.35 * IN), (x_mot, 1.05 * IN),
                (x_mot, -1.05 * IN), (x_trun, -4.35 * IN),
                align=None,
            )
        extrude(amount=1.25 * IN + 4.0, mode=Mode.SUBTRACT)
    return placed + belt.part


# =============================================================================
# GROUP 4: TRUNNION ROLL (Origin = midpoint of Axis-3 Trunnion Line; rotates around +Z by roll-90!)
#   Foot bearing is at (0, 0, -31.385"); Head bearing is at (0, 0, +31.385").
#   Occupant faces +X (normal seated at roll = 90 deg), Left is +Y, Head is +Z.
# =============================================================================
def build_14_trunnion_shafts_and_pulley(k: CouchKinematics) -> bd.Part:
    """Precision hollow steel Foot & Head trunnion shafts + 9.0" HTD timing pulley on Head shaft."""
    z_half = k.trunnion_r_in * math.sin(math.radians(abs(k.beta_foot_trun_deg))) * IN  # 31.385"
    r_od = (k.trunnion_shaft_od_in / 2.0) * IN
    r_id = (k.trunnion_shaft_id_in / 2.0) * IN

    with bd.BuildPart() as p:
        # Foot hollow trunnion shaft + bolted cradle flange
        with Locations((0, 0, -z_half + 1.5 * IN)):
            Cylinder(r_od, 9.0 * IN)
        with Locations((0, 0, -z_half + 5.5 * IN)):
            Cylinder(3.2 * IN, 0.75 * IN)
        # Head hollow trunnion shaft + bolted cradle flange
        with Locations((0, 0, z_half - 1.5 * IN)):
            Cylinder(r_od, 9.0 * IN)
        with Locations((0, 0, z_half - 5.5 * IN)):
            Cylinder(3.2 * IN, 0.75 * IN)
        # Large 9.0" PD HTD-8M driven timing pulley keyed onto the Head Trunnion Shaft (belt-driven 180-deg roll!)
        with Locations((0, 0, z_half - 1.2 * IN)):
            Cylinder(4.50 * IN, 1.35 * IN)
            # Pulley side belt-keeper flanges
            with Locations((0, 0, 0.72 * IN)):
                Cylinder(4.85 * IN, 0.18 * IN)
            with Locations((0, 0, -0.72 * IN)):
                Cylinder(4.85 * IN, 0.18 * IN)
        # Hollow wiring bore straight through BOTH shafts!
        with Locations((0, 0, -z_half + 1.5 * IN)):
            Cylinder(r_id, 12.0 * IN, mode=Mode.SUBTRACT)
        with Locations((0, 0, z_half - 1.5 * IN)):
            Cylinder(r_id, 12.0 * IN, mode=Mode.SUBTRACT)
    return p.part


def build_15_quick_swap_cradle_spine(k: CouchKinematics) -> bd.Part:
    """Removable quick-swap trunnion cradle backbone spanning between Head & Foot trunnion flanges.

    Includes standardized 12.0" W x 13.0" L (4x 3/8") quick-release seat mount pads so you can
    swap between Zero-G bucket, motorcycle saddle, flight seat, or transfer directly to Stealth EV!
    """
    z_half = k.trunnion_r_in * math.sin(math.radians(abs(k.beta_foot_trun_deg))) * IN
    span = 2.0 * (z_half - 5.9 * IN)  # ~51.0" between inner trunnion hub faces

    with bd.BuildPart() as p:
        # Hollow structural box spine slightly aft of Axis 3 (X = -3.0", 0.25" wall!)
        with Locations((-3.0 * IN, 0.0, 0.0)):
            Box(2.5 * IN, 4.5 * IN, span)
            Box(2.0 * IN, 4.0 * IN, span - 1.5 * IN, mode=Mode.SUBTRACT)
        # End radial transition yokes tying spine beam cleanly to Axis 3 (X = 0) at Head & Foot hubs
        for sz in (-1.0, 1.0):
            z_end = sz * (z_half - 6.2 * IN)
            with Locations((-1.5 * IN, 0.0, z_end)):
                Box(5.5 * IN, 5.2 * IN, 1.25 * IN)
        # Standardized Quick-Swap Universal Seat Mount Frame (12.0" W x 13.0" L, 4x 3/8" quick-release bosses!)
        for z_bar in (-6.5 * IN, 6.5 * IN):
            with Locations((-1.5 * IN, 0.0, z_bar)):
                Box(3.5 * IN, 14.0 * IN, 1.5 * IN)
            for sy in (-6.0 * IN, 6.0 * IN):
                with Locations((0.5 * IN, sy, z_bar)):
                    Box(1.5 * IN, 2.2 * IN, 2.2 * IN)
                with Locations((0.5 * IN, sy, z_bar)):
                    Cylinder(0.203 * IN, 3.0 * IN, mode=Mode.SUBTRACT)  # 3/8" quick-pin / bolt hole!
        # Lower footwell support rib + upper shoulder/headrest rib
        with Locations((-0.5 * IN, 0.0, -21.0 * IN)):
            Box(5.5 * IN, 13.0 * IN, 1.25 * IN)
        with Locations((-0.5 * IN, 0.0, 19.0 * IN)):
            Box(4.5 * IN, 14.0 * IN, 1.25 * IN)
    return p.part


def build_16_stealth_zerog_bucket_shell(k: CouchKinematics) -> bd.Part:
    """F-117 Faceted Stealth Zero-G Bucket Shell sized for a 6'0" (72") occupant.

    Ergonomic Zero-G geometry along Axis-3 Z:
      - Upper back / shoulders: Z = +4" .. +22" (20.5" interior width, tapers to 13" at head)
      - Scooped hip / lumbar pan: Z = -6" .. +4"
      - Raised Zero-G thigh ramp (+22 deg): Z = -16" .. -6" (knees lifted comfortably!)
      - Lower calf trough + angled footrest plate: Z = -26" .. -16"
    Features stealth faceted outer side bolsters + twin exterior tubular grab handles!
    """
    # Realistic shell thickness (0.50" composite/fiberglass or folded stealth sheet-metal shell)
    inner_xz = [
        (9.5 * IN, -25.0 * IN),   # Footrest front lip
        (4.5 * IN, -25.0 * IN),   # Heel rest corner
        (9.0 * IN, -13.5 * IN),   # Raised Zero-G knee bolster crest!
        (1.5 * IN, -4.5 * IN),    # Deep scooped hip pocket
        (1.0 * IN, 3.0 * IN),     # Lumbar support
        (2.0 * IN, 21.5 * IN),    # Upper shoulder backrest top
    ]
    outer_xz = [
        (1.3 * IN, 22.0 * IN),    # Stealth upper back bevel
        (0.2 * IN, 3.0 * IN),     # Stealth back facet
        (0.6 * IN, -5.1 * IN),    # Under-hip stealth facet
        (8.1 * IN, -14.1 * IN),   # Under-knee stealth chine
        (3.8 * IN, -25.7 * IN),   # Under-heel stealth facet
        (9.5 * IN, -25.7 * IN),   # Footrest underside
    ]
    shell_poly = inner_xz + outer_xz
    seat_w = 21.0 * IN

    # Stealth side bolster cheek profile (0.50" thick angular F-117 walls rising along torso/thighs!)
    bolster_xz = [
        (3.8 * IN, -25.7 * IN),
        (9.5 * IN, -25.4 * IN),
        (12.2 * IN, -13.0 * IN),  # Thigh bolster chine
        (11.0 * IN, 2.0 * IN),    # Elbow / hip bolster
        (9.2 * IN, 15.5 * IN),    # Shoulder stealth bevel
        (1.4 * IN, 22.0 * IN),    # Top stealth taper
        (0.2 * IN, 3.0 * IN),
        (0.6 * IN, -5.1 * IN),
    ]

    with bd.BuildPart() as p:
        # Main contoured Zero-G seat pan & backrest
        p.part += extrude_xz(shell_poly, seat_w)
        # Left & Right stealth faceted side bolster walls (0.50" thick walls at Y = +/- 10.5")
        for sy in (-10.5 * IN, 10.5 * IN):
            p.part += extrude_xz(bolster_xz, 0.55 * IN, y_center=sy)
            # Iconic Expanse exterior side grab handle on each bolster!
            with Locations((8.2 * IN, sy + (1.2 * IN if sy > 0 else -1.2 * IN), 6.5 * IN)):
                Cylinder(0.45 * IN, 7.5 * IN)
            for zh in (3.0 * IN, 10.0 * IN):
                with Locations(Location((8.2 * IN, sy + (0.6 * IN if sy > 0 else -0.6 * IN), zh)) * Rot(90, 0, 0)):
                    Cylinder(0.42 * IN, 1.4 * IN)

        # Stealth head-bay tapered top cowl fairing (narrows cleanly from 21" shoulders to 13" head!)
        with Locations((0.5 * IN, 0.0, 23.0 * IN)):
            Box(3.2 * IN, 14.5 * IN, 2.0 * IN)

        # Vertical adjustment slot milled into upper backrest for the Adjustable Neck Support!
        with Locations((1.0 * IN, 0.0, 17.5 * IN)):
            Box(4.0 * IN, 2.2 * IN, 7.0 * IN, mode=Mode.SUBTRACT)
    return p.part


def build_17_adjustable_neck_support(k: CouchKinematics) -> bd.Part:
    """Sliding/tilting height-adjustable neck & winged stealth headrest support (fits 5'6" to 6'4"+)."""
    with bd.BuildPart() as p:
        # Machined vertical sliding guide rail & clamping plate (4.5" vertical travel!)
        with Locations((1.2 * IN, 0.0, 19.5 * IN)):
            Box(1.2 * IN, 3.6 * IN, 8.0 * IN)
        # Twin quick-lock clamping knobs on back of headrest rail
        for zk in (16.5 * IN, 19.5 * IN):
            with Locations(Location((-0.6 * IN, 0.0, zk)) * Rot(0, 90, 0)):
                Cylinder(0.85 * IN, 1.5 * IN)
        # Ergonomic sculpted stealth headrest pillow (angled forward at Z = +20.5..+25.5" for 6'0" head/neck!)
        with Locations((4.2 * IN, 0.0, 22.8 * IN)):
            Box(4.2 * IN, 11.5 * IN, 5.2 * IN)
        # Winged lateral stealth head-restraint cheeks (cradle head under 180-deg roll!)
        for sy in (-5.5 * IN, 5.5 * IN):
            with Locations(Location((5.8 * IN, sy, 22.8 * IN)) * Rot(0, 0, -25 if sy > 0 else 25)):
                Box(3.4 * IN, 1.4 * IN, 5.0 * IN)
        # Central neck relief vent cutout (like the Expanse headrest!)
        with Locations((4.2 * IN, 0.0, 22.0 * IN)):
            Box(5.5 * IN, 3.2 * IN, 1.2 * IN, mode=Mode.SUBTRACT)
    return p.part


def build_18_armrest_control_pods(k: CouchKinematics) -> bd.Part:
    """Left & Right stealth cantilevered armrest control pods for UHK60 Split Keyboard + HOTAS.

    Left Pod (+Y):  UHK60 Left Half (5.31"x5.20", 4x M4) + HOTAS Throttle mounting pad
    Right Pod (-Y): UHK60 Right Half (6.06"x5.20", 4x M4) + Logitech/Thrustmaster Joystick pad
    """
    with bd.BuildPart() as p:
        for side, s in (("L", 1.0), ("R", -1.0)):
            y_pod = s * 13.8 * IN
            # Stealth cantilevered structural arm bracket bolting to seat bolster side (Y = +/-11")
            with Locations((8.5 * IN, s * 12.2 * IN, -0.5 * IN)):
                Box(10.0 * IN, 3.6 * IN, 1.5 * IN)
            # Forward tilted UHK60 Split Keyboard tray right at natural hand rest (X = 11.5..18.0", Z = 0.5")
            uhk_w = (5.8 if side == "L" else 6.5) * IN
            with Locations((14.8 * IN, y_pod, 0.8 * IN)):
                Box(6.4 * IN, uhk_w, 0.6 * IN)
            # Raised lip / UHK60 silhouette reference recess & 4x M4 mounting holes
            for dx in (-2.0 * IN, 2.0 * IN):
                for dy in (-2.05 * IN, 2.05 * IN):
                    with Locations((14.8 * IN + dx, y_pod + dy, 0.8 * IN)):
                        Cylinder(0.09 * IN, 1.2 * IN, mode=Mode.SUBTRACT)
            # Outboard / Aft HOTAS Pod Shelf (Throttle on Left, Joystick on Right!)
            with Locations((8.2 * IN, s * 15.6 * IN, -0.8 * IN)):
                Box(7.2 * IN, 6.8 * IN, 0.75 * IN)
            # Universal HOTAS mounting holes (Warthog/X56/T16000M)
            for dx in (-2.2 * IN, 2.2 * IN):
                for dy in (-2.2 * IN, 2.2 * IN):
                    with Locations((8.2 * IN + dx, s * 15.6 * IN + dy, -0.8 * IN)):
                        Cylinder(0.13 * IN, 1.5 * IN, mode=Mode.SUBTRACT)
            # Quick-release FFB wheel-bridge clamp boss at front of armrest
            with Locations((16.5 * IN, y_pod, 2.0 * IN)):
                Box(2.2 * IN, 2.4 * IN, 2.0 * IN)
    return p.part


def build_19_removable_ffb_wheel_bridge(k: CouchKinematics) -> bd.Part:
    """Removable F-117 stealth faceted arch bridge for Direct-Drive Force-Feedback Steering Wheel."""
    y_arm = 13.8 * IN
    x_br = 17.5 * IN
    z_lo = 2.5 * IN
    z_hi = 10.5 * IN
    # Stealth faceted arch polygon in Y-Z plane (extruded along X)
    arch_yz = [
        (-y_arm - 1.0 * IN, z_lo),
        (-y_arm + 1.0 * IN, z_lo),
        (-y_arm + 2.8 * IN, z_hi - 1.5 * IN),
        (y_arm - 2.8 * IN, z_hi - 1.5 * IN),
        (y_arm - 1.0 * IN, z_lo),
        (y_arm + 1.0 * IN, z_lo),
        (y_arm - 1.2 * IN, z_hi + 0.5 * IN),
        (-y_arm + 1.2 * IN, z_hi + 0.5 * IN),
    ]
    with bd.BuildPart() as p:
        # Build arch on Plane.YZ at X = x_br
        with bd.BuildSketch(Plane.YZ.offset(x_br)):
            Polygon(*arch_yz, align=None)
        extrude(amount=1.25 * IN, both=True)
        # Centered heavy 0.5" Direct-Drive FFB Steering Wheelbase Mount Deck (tilted slightly toward driver!)
        with Locations(Location((x_br - 1.2 * IN, 0.0, z_hi + 0.2 * IN)) * Rot(0, -15, 0)):
            Box(5.5 * IN, 7.5 * IN, 0.5 * IN)
            # Universal DD wheelbase bolt holes (Fanatec/Moza/Simucube)
            for dx in (-1.5 * IN, 1.5 * IN):
                for dy in (-2.4 * IN, 2.4 * IN):
                    with Locations((dx, dy, 0)):
                        Cylinder(0.16 * IN, 1.2 * IN, mode=Mode.SUBTRACT)
    return p.part


# =============================================================================
# FULL BUILD, MULTI-POSE ASSEMBLY & EXPORT PIPELINE
# =============================================================================
def build_all(out_root: Path) -> dict[str, Any]:
    k = CouchKinematics()
    step_dir = out_root / "step"
    stl_dir = out_root / "stl"
    step_dir.mkdir(parents=True, exist_ok=True)
    stl_dir.mkdir(parents=True, exist_ok=True)

    # (part_id, label, kinematic_group, hex_color, builder_fn)
    specs = [
        ("01_base_floor_ring",          "Floor Anchor Base Ring (48\" OD Stealth)",      "base_fixed",    "#2b303a", lambda: build_01_base_floor_ring(k)),
        ("02_slewing_ring_bearing",     "360-Deg Slewing Ring Bearing (30\" OD)",        "base_fixed",    "#64748b", lambda: build_02_slewing_ring_bearing(k)),
        ("03_turntable_deck_plate",     "Rotating Turntable Deck Plate",                 "turntable_yaw", "#334155", lambda: build_03_turntable_deck_plate(k)),
        ("04_ingress_step_L",           "Stealth Ingress Step Pod Left",                 "turntable_yaw", "#475569", lambda: build_ingress_step(k, 1.0)),
        ("05_ingress_step_R",           "Stealth Ingress Step Pod Right",                "turntable_yaw", "#475569", lambda: build_ingress_step(k, -1.0)),
        ("06_roller_cradle_housing",    "Curved C-Track Roller Cradle Housing",          "turntable_yaw", "#1e293b", lambda: build_06_roller_cradle_housing(k)),
        ("07_track_rollers_and_pinion", "Cam-Follower Track Rollers & Pitch Pinion",     "turntable_yaw", "#f59e0b", lambda: build_07_track_rollers_and_pinion(k)),
        ("08_servo1_yaw_drive",         "Servo #1: 360-Deg Base Yaw AC Servo",           "turntable_yaw", "#ef4444", lambda: build_08_servo1_yaw_drive(k)),
        ("09_servo2_pitch_drive",       "Servo #2: C-Track Pitch AC Servo",              "turntable_yaw", "#ef4444", lambda: build_09_servo2_pitch_drive(k)),
        ("10_curved_c_track_ibeam",     "Single Curved C-Track I-Beam (R=41.5\", 178d)", "ctrack_pitch",  "#0ea5e9", lambda: build_10_curved_c_track_ibeam(k)),
        ("11_foot_trunnion_yoke",       "Foot Trunnion Radial Yoke & Bearing Block",     "ctrack_pitch",  "#38bdf8", lambda: build_trunnion_yoke(k, is_head=False)),
        ("12_head_trunnion_yoke",       "Head Trunnion Yoke & Servo #3 Belt Mount",      "ctrack_pitch",  "#38bdf8", lambda: build_trunnion_yoke(k, is_head=True)),
        ("13_servo3_roll_drive",        "Servo #3: Belt-Driven 180-Deg Roll AC Servo",   "ctrack_pitch",  "#ef4444", lambda: build_13_servo3_roll_drive(k)),
        ("14_trunnion_shafts_pulley",   "Hollow Trunnion Shafts & 9\" Timing Pulley",    "trunnion_roll", "#f59e0b", lambda: build_14_trunnion_shafts_and_pulley(k)),
        ("15_quick_swap_cradle_spine",  "Quick-Swap Universal Seat Cradle Spine",        "trunnion_roll", "#10b981", lambda: build_15_quick_swap_cradle_spine(k)),
        ("16_stealth_zerog_bucket",     "Stealth F-117 Zero-G Bucket Shell (6'0\" Fit)", "trunnion_roll", "#3f4654", lambda: build_16_stealth_zerog_bucket_shell(k)),
        ("17_adjustable_neck_support",  "Adjustable Winged Stealth Neck/Headrest",       "trunnion_roll", "#94a3b8", lambda: build_17_adjustable_neck_support(k)),
        ("18_armrest_control_pods",     "UHK60 + HOTAS Stealth Armrest Control Pods",    "trunnion_roll", "#6366f1", lambda: build_18_armrest_control_pods(k)),
        ("19_ffb_wheel_bridge",         "Removable Force-Feedback Steering Wheel Arch",  "trunnion_roll", "#f97316", lambda: build_19_removable_ffb_wheel_bridge(k)),
    ]

    parts_built: dict[str, bd.Part] = {}
    manifest_parts: list[dict[str, Any]] = []
    # Realistic densities (lb/mm^3): Steel 7.85, 6061-T6 Al 2.70, Fiberglass 1.80, Molded Foam/Al 0.65
    DENSITY = {
        "steel":     7.85e-6 * 2.20462262,
        "aluminum":  2.70e-6 * 2.20462262,
        "composite": 1.80e-6 * 2.20462262,
        "foam_al":   0.65e-6 * 2.20462262,
    }
    PART_MATERIAL = {
        "01_base_floor_ring":          ("A36 Steel Plate",           "steel"),
        "02_slewing_ring_bearing":     ("42CrMo4 Bearing Steel",     "steel"),
        "03_turntable_deck_plate":     ("A36 Steel Plate",           "steel"),
        "04_ingress_step_L":           ("6061-T6 Aluminum / Sheet",  "aluminum"),
        "05_ingress_step_R":           ("6061-T6 Aluminum / Sheet",  "aluminum"),
        "06_roller_cradle_housing":    ("A36 / 1018 Machined Steel", "steel"),
        "07_track_rollers_and_pinion": ("4140 Hardened Steel",       "steel"),
        "08_servo1_yaw_drive":         ("130mm AC Servo + Gearbox",  "aluminum"),
        "09_servo2_pitch_drive":       ("130mm AC Servo + Gearbox",  "aluminum"),
        "10_curved_c_track_ibeam":     ("A36 / 4140 Curved I-Beam",  "steel"),
        "11_foot_trunnion_yoke":       ("6061-T6 / 1018 Machined",   "aluminum"),
        "12_head_trunnion_yoke":       ("6061-T6 / 1018 Machined",   "aluminum"),
        "13_servo3_roll_drive":        ("130mm AC Servo + HTD Belt", "aluminum"),
        "14_trunnion_shafts_pulley":   ("4140 Hollow Shaft + Al Pulley", "steel"),
        "15_quick_swap_cradle_spine":  ("6061-T6 / 4130 Box Spine",  "aluminum"),
        "16_stealth_zerog_bucket":     ("Fiberglass / Sheet Shell",  "composite"),
        "17_adjustable_neck_support":  ("Al Rail + Molded Foam",     "foam_al"),
        "18_armrest_control_pods":     ("6061-T6 Machined / Sheet",  "aluminum"),
        "19_ffb_wheel_bridge":         ("6061-T6 / Steel Arch",      "aluminum"),
    }

    for pid, label, group, color, fn in specs:
        part = fn()
        parts_built[pid] = part
        step_path = step_dir / f"{pid}.step"
        stl_path = stl_dir / f"{pid}.stl"
        export_step(part, str(step_path))
        export_stl(part, str(stl_path), tolerance=0.8, angular_tolerance=0.2)
        bb = part.bounding_box()
        mat_name, mat_key = PART_MATERIAL[pid]
        wt_lb = part.volume * DENSITY[mat_key]
        info = {
            "id": pid,
            "label": label,
            "group": group,
            "material": mat_name,
            "color": color,
            "step": f"step/{pid}.step",
            "stl": f"stl/{pid}.stl",
            "bbox_in": [round(bb.size.X / IN, 2), round(bb.size.Y / IN, 2), round(bb.size.Z / IN, 2)],
            "est_weight_lb": round(wt_lb, 1),
        }
        manifest_parts.append(info)
        print(f"Built {pid:30s} | {group:13s} | {info['bbox_in'][0]:5.1f}x{info['bbox_in'][1]:5.1f}x{info['bbox_in'][2]:5.1f} in | ~{wt_lb:5.1f} lb ({mat_name})")

    # Helper to transform every part into World coordinates for any (yaw, pitch, roll) pose!
    x_trun_local = -k.trunnion_r_in * math.cos(math.radians(abs(k.beta_foot_trun_deg))) * IN
    vc_loc = Location((k.vc_x_in * IN, 0.0, k.vc_z_in * IN))

    def assemble_pose(yaw_deg: float, pitch_deg: float, roll_deg: float) -> bd.Compound:
        loc_yaw = Location((0, 0, 0), (0, 0, yaw_deg))
        loc_pitch = loc_yaw * vc_loc * Location((0, 0, 0), (0, -pitch_deg, 0))
        loc_roll = loc_pitch * Location((x_trun_local, 0, 0), (0, 0, roll_deg - 90.0))

        group_locs = {
            "base_fixed": Location(),
            "turntable_yaw": loc_yaw,
            "ctrack_pitch": loc_pitch,
            "trunnion_roll": loc_roll,
        }
        placed_shapes = []
        for entry in manifest_parts:
            pid = entry["id"]
            shp = parts_built[pid].located(group_locs[entry["group"]])
            shp.label = pid
            placed_shapes.append(shp)
        return bd.Compound(label=f"CrashCouch_Y{yaw_deg:g}_P{pitch_deg:g}_R{roll_deg:g}", children=placed_shapes)

    # Export key motion poses as complete multi-body STEP assemblies!
    poses = [
        ("assembly_ingress_12deg",     0.0, 12.0,  90.0),
        ("assembly_zerog_50deg",       0.0, 50.0,  90.0),
        ("assembly_horizontal_90deg",  0.0, 90.0,  90.0),
        ("assembly_negative_115deg",   0.0, 115.0, 90.0),
        ("assembly_banked_roll_135deg", 25.0, 50.0, 135.0),
    ]
    pose_files = []
    for pname, y, p_deg, r_deg in poses:
        comp = assemble_pose(y, p_deg, r_deg)
        out_p = step_dir / f"{pname}.step"
        export_step(comp, str(out_p))
        pose_files.append({"name": pname, "yaw": y, "pitch": p_deg, "roll": r_deg, "step": f"step/{pname}.step"})
        print(f"Exported assembly {out_p.name} (Yaw={y}, Pitch={p_deg}, Roll={r_deg})")

    manifest = {
        "kinematics": {
            "vc_mm": [round(k.vc_x_in * IN, 3), 0.0, round(k.vc_z_in * IN, 3)],
            "trunnion_x_local_mm": round(x_trun_local, 3),
            "r_center_in": k.r_center_in,
            "r_inner_in": k.r_inner_in,
            "r_outer_in": k.r_outer_in,
            "trunnion_span_in": round(k.trunnion_span_in, 2),
            "back_clearance_in": round(k.back_clearance_in, 2),
            "pitch_range_deg": [k.pitch_min_deg, k.pitch_max_deg],
            "roll_range_deg": [k.roll_min_deg, k.roll_max_deg],
            "roll_normal_deg": k.roll_normal_deg,
        },
        "parts": manifest_parts,
        "assemblies": pose_files,
    }
    (out_root / "cad_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    out_dir = Path(__file__).resolve().parent.parent / "output"
    build_all(out_dir)
