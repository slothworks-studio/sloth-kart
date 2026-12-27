"""Design parameters, occupant model and mechanism geometry for the C-Track Crash Couch.

All design values are in INCHES. CAD solids are built in millimetres (multiply by IN).

Frames (right-handed, Z up):
  W  World      : floor is z = 0, yaw axis is the world Z axis.
  Y  Yaw        : W rotated about Z by `yaw`.
  P  Pitch      : origin at the C-track arc centre C.  Z' = trunnion (roll) axis direction
                  pointing toward the occupant's head, X' = the direction the occupant faces.
                  P = Y * T(C_x, 0, C_z) * RotY(-pitch)
  R  Roll       : origin at A (midpoint of the trunnion axis), A = C + e * X'.
                  R = P * T(e, 0, 0) * RotZ(roll - 90)

Joint conventions (the numbers you see on the controls):
  yaw    0..360   continuous base swivel
  pitch  angle of the trunnion axis from vertical:
         ~20 = walk-in ingress, ~49 = zero-G (thighs level), 90 = flat, 115 = 25 deg head-down
  roll   0..180   rotation about the trunnion axis, 90 = normal seated
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

IN = 25.4


def _unit(v):
    n = math.hypot(*v)
    return tuple(c / n for c in v)


# ---------------------------------------------------------------------------
# Occupant model: 6'0" (72 in) adult, zero-G posture, sagittal plane.
# Body frame B: hip joint at origin, +x forward, +z up, thighs horizontal.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Occupant:
    stature: float = 72.0
    heel_to_ankle: float = 3.0
    shank: float = 18.5          # ankle -> knee
    thigh: float = 17.5          # knee -> hip joint
    torso: float = 20.0          # hip joint -> shoulder joint
    shoulder_to_top: float = 13.0
    trunk_thigh_deg: float = 128.0   # zero-G (NASA neutral-body-posture style) hip angle
    knee_deg: float = 133.0
    ankle_deg: float = 100.0
    foot_len: float = 10.5
    shoulder_width: float = 19.0
    hip_width: float = 15.5
    upper_arm: float = 12.0
    forearm: float = 11.0
    mass_lb: float = 250.0           # design occupant (heavy 6'0")

    def joints(self) -> dict[str, tuple[float, float]]:
        hip = (0.0, 0.0)
        knee = (self.thigh, 0.0)
        a_t = math.radians(self.trunk_thigh_deg)
        torso_dir = (math.cos(a_t), math.sin(a_t))
        shoulder = (hip[0] + self.torso * torso_dir[0], hip[1] + self.torso * torso_dir[1])
        a_neck = a_t - math.radians(18.0)  # head carried a little more upright than the trunk
        neck_dir = (math.cos(a_neck), math.sin(a_neck))
        head_c = (shoulder[0] + 7.0 * neck_dir[0], shoulder[1] + 7.0 * neck_dir[1])
        head_top = (shoulder[0] + self.shoulder_to_top * neck_dir[0], shoulder[1] + self.shoulder_to_top * neck_dir[1])
        a_sh = math.radians(180.0 + self.knee_deg)  # knee->ankle
        shank_dir = (math.cos(a_sh), math.sin(a_sh))
        ankle = (knee[0] + self.shank * shank_dir[0], knee[1] + self.shank * shank_dir[1])
        heel = (ankle[0] + self.heel_to_ankle * shank_dir[0], ankle[1] + self.heel_to_ankle * shank_dir[1])
        up_shank = (-shank_dir[0], -shank_dir[1])
        a_up = math.atan2(up_shank[1], up_shank[0])
        foot_dir = (math.cos(a_up - math.radians(self.ankle_deg)), math.sin(a_up - math.radians(self.ankle_deg)))
        toe = (heel[0] + self.foot_len * foot_dir[0], heel[1] + self.foot_len * foot_dir[1])
        # Arms: upper arm hangs 25 deg forward of the trunk line, forearm runs along the thigh, raised 12 deg
        a_ua = a_t + math.radians(180.0) + math.radians(25.0)
        elbow = (shoulder[0] + self.upper_arm * math.cos(a_ua), shoulder[1] + self.upper_arm * math.sin(a_ua))
        a_fa = math.radians(12.0)
        wrist = (elbow[0] + self.forearm * math.cos(a_fa), elbow[1] + self.forearm * math.sin(a_fa))
        hand = (wrist[0] + 3.0 * math.cos(a_fa), wrist[1] + 3.0 * math.sin(a_fa))
        return dict(hip=hip, knee=knee, ankle=ankle, heel=heel, toe=toe, shoulder=shoulder,
                    head_c=head_c, head_top=head_top, elbow=elbow, wrist=wrist, hand=hand)

    def cg(self) -> tuple[float, float]:
        j = self.joints()
        mid = lambda a, b, f=0.5: (j[a][0] + f * (j[b][0] - j[a][0]), j[a][1] + f * (j[b][1] - j[a][1]))
        segs = [
            (0.497, mid("hip", "shoulder", 0.45)),   # trunk incl. pelvis
            (0.081, j["head_c"]),                    # head + neck
            (0.055, mid("shoulder", "elbow")),       # upper arms
            (0.045, mid("elbow", "hand")),           # forearms + hands
            (0.200, mid("hip", "knee", 0.43)),       # thighs
            (0.093, mid("knee", "ankle", 0.43)),     # shanks
            (0.029, mid("heel", "toe")),             # feet
        ]
        m = sum(s[0] for s in segs)
        return (sum(s[0] * s[1][0] for s in segs) / m, sum(s[0] * s[1][1] for s in segs) / m)


@dataclass
class Design:
    occ: Occupant = field(default_factory=Occupant)

    # --- Base / yaw stack (inches above floor) ---
    floor_plate_t: float = 0.75
    slew_ring_h: float = 2.25          # stationary outer (geared) ring height
    slew_ring_od: float = 26.0
    slew_ring_id: float = 18.0
    slew_gear_od: float = 27.6         # external gear tip diameter
    deck_t: float = 0.75
    deck_gap: float = 0.25             # inner-ring riser so the deck clears the stationary outer ring

    # --- C-track (fabricated curved I-beam) ---
    r_op: float = 37.0                 # centreline radius of the circular operating arc (C = centre)
    beam_depth: float = 6.0            # radial depth outer-to-outer
    flange_w: float = 5.0              # flange width (lateral)
    flange_t: float = 0.625
    web_t: float = 0.5
    psi_op: float = 70.0               # operating arc runs psi = -70..+70 deg (psi measured from rear midpoint)
    chain_h: float = 0.80              # #80 roller chain height above the outer flange
    chain_pitch: float = 1.0

    # --- Trunnion / roll axis ---
    e: float = 12.0                    # roll axis sits this far IN FRONT of the arc centre C
    head_stack: float = 4.0            # axial room above the chair: housing + fixed roll pulley + stub flange + end plate
    foot_stack: float = 3.0            # axial room below the chair: housing + end plate + stub flange
    seat_adjust: float = 1.0           # +/- axial seat slide for occupant height & pitch balance
    yoke_y: float = 17.5               # trunnion yoke arm plane (lateral) - outside the chair's roll-swept radius
    yoke_t: float = 0.75
    psi_beam_end: float = 71.5         # curved I-beam ends here (end plates bolt to the yoke spreaders)

    # --- Carriage ---
    carriage_delta: float = 30.0       # carriage centre sits this far behind straight-down (deg)
    carriage_half: float = 11.0        # half angular spacing of the roller axles (deg)
    roller_d: float = 2.5
    sprocket_teeth: int = 15

    # --- Motion limits ---
    pitch_min: float = 15.0
    pitch_max: float = 115.0
    roll_min: float = 0.0
    roll_max: float = 180.0

    # ------------------------------------------------------------------
    def __post_init__(self) -> None:
        self._solve()

    def _solve(self) -> None:
        o = self.occ
        j = o.joints()
        cg = o.cg()
        heel, top = j["heel"], j["head_top"]
        u = _unit((top[0] - heel[0], top[1] - heel[1]))           # heel -> head (becomes Z')
        n1 = (-u[1], u[0])
        knee_rel = (j["knee"][0] - heel[0], j["knee"][1] - heel[1])
        fwd = n1 if (knee_rel[0] * n1[0] + knee_rel[1] * n1[1]) > 0 else (u[1], -u[0])  # becomes X'
        self.body_u, self.body_fwd = u, fwd

        def to_axis(p):  # body point -> (x', z') with axis through CG
            d = (p[0] - cg[0], p[1] - cg[1])
            return (d[0] * fwd[0] + d[1] * fwd[1], d[0] * u[0] + d[1] * u[1])

        self._to_axis_raw = to_axis
        z_top = to_axis(top)[1] + 2.0            # headrest pad / shell above head
        z_bot = min(to_axis(heel)[1], to_axis(j["toe"])[1]) - 1.25   # footplate below heel
        chair_len = z_top - z_bot
        self.chair_len = chair_len
        L = (chair_len + self.head_stack + self.foot_stack + 2 * self.seat_adjust) / 2.0
        self.L = math.ceil(L * 2.0) / 2.0
        # Centre the chair between the stacks -> axial offset of the occupant CG from A
        chair_mid_target = ((self.L - self.head_stack) + (-self.L + self.foot_stack)) / 2.0
        self.cg_axial = chair_mid_target - (z_top + z_bot) / 2.0   # CG z' in roll frame
        self.body_pts = {k: self.body_to_roll(v) for k, v in j.items()}
        self.chair_z_top = z_top + self.cg_axial
        self.chair_z_bot = z_bot + self.cg_axial

        # Track: trunnion points relative to C
        self.R_T = math.hypot(self.e, self.L)
        self.psi_T = math.degrees(math.atan2(self.L, -self.e))  # angle where R*(-cos, -sin) = (e, -L)
        self.r_in = self.r_op - self.beam_depth / 2.0
        self.r_out = self.r_op + self.beam_depth / 2.0

        # Vertical placement: track bottom (+chain) clears the turntable deck by 1.0"
        self.deck_top = self.floor_plate_t + self.slew_ring_h + self.deck_gap + self.deck_t
        self.C_z = self.deck_top + 1.0 + self.r_out + self.chain_h
        self.C_x = 0.0

    # Body (sagittal) point -> roll frame (x', 0, z')
    def body_to_roll(self, p, y: float = 0.0):
        x, z = self._to_axis_raw(p)
        return (x, y, z + getattr(self, "cg_axial", 0.0))

    def _blend_circle(self):
        """Tangent-continuous circle from the operating-arc end (psi_op) through the foot trunnion."""
        ps = math.radians(self.psi_op)
        P0 = (-self.r_op * math.cos(ps), -self.r_op * math.sin(ps))       # (x', z') rel C, foot side
        n_in = (math.cos(ps), math.sin(ps))                                # inward normal (toward C)
        T = (self.e, -self.L)
        d = (P0[0] - T[0], P0[1] - T[1])
        s = -(d[0] ** 2 + d[1] ** 2) / (2.0 * (n_in[0] * d[0] + n_in[1] * d[1]))
        Bc = (P0[0] + s * n_in[0], P0[1] + s * n_in[1])
        a0 = math.degrees(math.atan2(P0[1] - Bc[1], P0[0] - Bc[0]))
        a1 = math.degrees(math.atan2(T[1] - Bc[1], T[0] - Bc[0]))
        # sweep in the same sense as the operating arc (alpha increasing toward the foot)
        while a1 < a0:
            a1 += 360.0
        return dict(center=Bc, radius=s, a0=a0, a1=a1)

    def alpha(self, psi: float) -> float:
        """Polar angle (deg, CCW from +X' toward +Z') about C for track angle psi."""
        return 180.0 + psi

    # Carriage: world angle (in the yaw-frame X-Z plane, about C) of the carriage centre
    def carriage_psi(self, pitch: float) -> float:
        """Track angle psi engaged by the carriage centre at a given pitch."""
        return 90.0 - self.carriage_delta - pitch

    def summary(self) -> dict:
        o = self.occ
        def world_of_roll(pt, pitch):
            x, y, z = pt
            xp, zp = x + self.e, z
            p = math.radians(pitch)
            return (self.C_x + xp * math.cos(p) - zp * math.sin(p), self.C_z + xp * math.sin(p) + zp * math.cos(p))
        out = {
            "trunnion_half_span_L": self.L,
            "trunnion_span": 2 * self.L,
            "chair_len": round(self.chair_len, 2),
            "cg_axial_from_A": round(self.cg_axial, 2),
            "C_z": round(self.C_z, 3),
            "deck_top": round(self.deck_top, 3),
        }
        for p in (self.pitch_min, 49.0, 90.0, self.pitch_max):
            head = world_of_roll((0, 0, self.L), p)
            foot = world_of_roll((0, 0, -self.L), p)
            out[f"pitch_{p:g}"] = {
                "head_trunnion_xz": tuple(round(v, 2) for v in head),
                "foot_trunnion_xz": tuple(round(v, 2) for v in foot),
                "carriage_psi": round(self.carriage_psi(p), 1),
            }
        return out


if __name__ == "__main__":
    import json
    d = Design()
    print(json.dumps(d.summary(), indent=2))
    for k, v in d.body_pts.items():
        print(f"{k:9s} x'={v[0]:7.2f}  z'={v[2]:7.2f}")
    print("chair z range", round(d.chair_z_bot, 2), round(d.chair_z_top, 2))
