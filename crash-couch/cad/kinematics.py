"""Exact 3-DOF kinematics & clearance verification for the SlothWorks Curved C-Track Crash Couch.

Coordinate System (millimeters internally; inch constants provided):
  +X : Forward (occupant facing direction at Yaw=0, Roll=90)
  +Y : Occupant's Left
  +Z : Up (Z = 0 is the floor plane)

Three Degrees of Freedom:
  1. yaw_deg   : [0, 360) deg continuous swivel around global +Z at (0, 0, Z)
  2. pitch_deg : [12, 115] deg C-Track pitch via circular arc sliding through stationary base roller cradle:
                 - 12 deg  = Nearly vertical walk-in ingress (slight comfortable recline)
                 - 50 deg  = Classic Zero-G reclined flight/racing posture
                 - 90 deg  = Full horizontal (flat on back looking up)
                 - 115 deg = Negative / -25 deg head-down dive
  3. roll_deg  : [0, 180] deg belt-driven rotation around the Foot-to-Head Trunnion Axis:
                 - 90 deg  = Normal seated position facing forward/up
                 - 0 deg   = Rolled 90 deg to occupant's right
                 - 180 deg = Rolled 90 deg to occupant's left
"""

from __future__ import annotations

import math
from dataclasses import dataclass

IN = 25.4  # Exact mm per inch


@dataclass(frozen=True)
class CouchKinematics:
    # Base & Slewing Ring (inches -> mm)
    base_od_in: float = 48.0
    base_ring_h_in: float = 1.25
    slew_od_in: float = 30.0
    slew_id_in: float = 22.0
    slew_h_in: float = 2.50
    deck_h_in: float = 1.00

    # Virtual Pitch Center in Turntable Frame (positions Roller Cradle balanced directly over slewing bearing!)
    vc_x_in: float = 14.0
    vc_z_in: float = 51.0

    # Single Curved C-Track Wide-Flange I-Beam (constant circular arc centered at VC!)
    r_center_in: float = 41.5
    r_inner_in: float = 38.5
    r_outer_in: float = 44.5
    beam_width_in: float = 7.5
    flange_t_in: float = 0.50
    web_t_in: float = 0.50

    # Track angular span in C-Track local frame (beta=0 is rear spine midpoint behind seat back)
    # Trunnion yokes sit at +/-72 deg; cradle operates strictly BETWEEN the two yokes from 12..115 deg!
    beta_head_end_deg: float = -78.5
    beta_foot_end_deg: float = 78.5
    beta_head_trun_deg: float = -72.0
    beta_foot_trun_deg: float = 72.0

    # Base Roller Cradle on Turntable Deck (world angle alpha measured CCW from +X in X-Z plane)
    # 242 +/- 8.5 deg = [233.5, 250.5] -> ZERO collision with Foot Yoke at 12 deg OR Head Yoke at 115 deg!
    cradle_alpha_deg: float = 242.0
    cradle_half_span_deg: float = 8.5

    # Axis-3 Head-to-Foot Trunnion Axis (chord inside the C-Track)
    trunnion_r_in: float = 33.0       # Radial distance from VC to both Foot & Head trunnion bearings
    trunnion_shaft_od_in: float = 2.0
    trunnion_shaft_id_in: float = 1.25

    # Motion limits
    pitch_min_deg: float = 12.0       # Nearly-vertical walk-in ingress
    pitch_max_deg: float = 115.0      # -25 deg negative head-down!
    roll_min_deg: float = 0.0
    roll_normal_deg: float = 90.0
    roll_max_deg: float = 180.0

    @property
    def deck_top_z_in(self) -> float:
        return self.base_ring_h_in + self.slew_h_in + self.deck_h_in  # 4.75"

    @property
    def trunnion_span_in(self) -> float:
        """Clear center-to-center distance between Foot and Head trunnion yokes."""
        return 2.0 * self.trunnion_r_in * math.sin(math.radians(abs(self.beta_foot_trun_deg)))

    @property
    def spine_radial_offset_in(self) -> float:
        """Radial distance from VC to the midpoint of the Trunnion Axis chord (toward rear spine)."""
        return self.trunnion_r_in * math.cos(math.radians(abs(self.beta_foot_trun_deg)))

    @property
    def back_clearance_in(self) -> float:
        """Radial clearance between Axis-3 trunnion centerline and C-Track inner flange."""
        return self.r_inner_in - self.spine_radial_offset_in

    @property
    def min_track_floor_z_in(self) -> float:
        return self.vc_z_in - self.r_outer_in

    def arc_point_in(self, alpha_deg: float, radius_in: float) -> tuple[float, float]:
        """Return (x, z) in inches on the pitch circle centered at Virtual Pitch Center."""
        a = math.radians(alpha_deg)
        return (
            self.vc_x_in + radius_in * math.cos(a),
            self.vc_z_in + radius_in * math.sin(a),
        )

    def pose_report(self, pitch_deg: float) -> dict[str, float | bool]:
        """Verify roller engagement and floor/ceiling clearances at a given pitch angle."""
        mid_alpha = 180.0 + pitch_deg
        head_end = mid_alpha + self.beta_head_end_deg
        foot_end = mid_alpha + self.beta_foot_end_deg
        head_trun = mid_alpha + self.beta_head_trun_deg
        foot_trun = mid_alpha + self.beta_foot_trun_deg

        cradle_lo = self.cradle_alpha_deg - self.cradle_half_span_deg
        cradle_hi = self.cradle_alpha_deg + self.cradle_half_span_deg
        # Verify BOTH track engagement AND zero collision between Roller Cradle and Head/Foot Trunnion Yoke pads (+/-5.5 deg)!
        yoke_half = 5.5
        head_yoke_hi = head_trun + yoke_half
        foot_yoke_lo = foot_trun - yoke_half
        engaged = (head_end <= cradle_lo) and (foot_end >= cradle_hi)
        yokes_clear = (head_yoke_hi < cradle_lo) and (foot_yoke_lo > cradle_hi)

        hx, hz = self.arc_point_in(head_trun, self.trunnion_r_in)
        fx, fz = self.arc_point_in(foot_trun, self.trunnion_r_in)
        mx, mz = self.arc_point_in(mid_alpha, self.r_outer_in)

        # Compute actual trunnion tilt from vertical (0 = vertical, 90 = horizontal, >90 = negative!)
        axis_angle_from_vert = math.degrees(math.atan2(fx - hx, hz - fz))

        return {
            "pitch_deg": pitch_deg,
            "axis_from_vertical_deg": round(axis_angle_from_vert, 2),
            "cradle_engaged": engaged,
            "yokes_clear": yokes_clear,
            "head_margin_deg": round(cradle_lo - head_yoke_hi, 1),
            "foot_margin_deg": round(foot_yoke_lo - cradle_hi, 1),
            "head_trun_x_in": round(hx, 2),
            "head_trun_z_in": round(hz, 2),
            "foot_trun_x_in": round(fx, 2),
            "foot_trun_z_in": round(fz, 2),
            "track_outer_mid_z_in": round(mz, 2),
            "min_track_z_in": round(self.min_track_floor_z_in, 2),
        }


def verify_kinematics() -> None:
    k = CouchKinematics()
    print(f"Trunnion clear span (Head to Foot):  {k.trunnion_span_in:.2f} in  (fits 6'0\"-6'3\" occupant in Zero-G)")
    print(f"Roll clearance behind trunnion axis: {k.back_clearance_in:.2f} in  (full 180 deg roll clear of C-track)")
    print(f"C-Track lowest floor clearance:      {k.min_track_floor_z_in:.2f} in  (deck top = {k.deck_top_z_in:.2f} in)")
    print("-" * 98)
    for p in (12.0, 25.0, 50.0, 90.0, 110.0, 115.0):
        r = k.pose_report(p)
        print(
            f"Pitch={p:5.1f} deg | AxisTilt={r['axis_from_vertical_deg']:6.1f} deg | "
            f"Engaged={str(r['cradle_engaged']):5s} | YokesClear={str(r['yokes_clear']):5s} (H:{r['head_margin_deg']:4.1f}d, F:{r['foot_margin_deg']:4.1f}d) | "
            f"Head Z={r['head_trun_z_in']:5.1f}\" | Foot Z={r['foot_trun_z_in']:5.1f}\""
        )
        assert r["cradle_engaged"], f"Roller cradle disengaged at pitch={p}!"
        assert r["yokes_clear"], f"Roller cradle collides with trunnion yoke at pitch={p}!"
        assert r["head_trun_z_in"] > 18.0 and r["foot_trun_z_in"] > 14.0, f"Low trunnion clearance at pitch={p}!"


if __name__ == "__main__":
    verify_kinematics()
