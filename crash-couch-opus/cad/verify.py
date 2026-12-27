"""Motion-envelope verification: sampled-surface clearance sweep, ceiling/floor heights, roll limits,
mass properties and gravity/dynamic loads for servo sizing.

Run:  python verify.py  -> writes ../output/verification.json and prints a report.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from assembly import group_matrices, tessellate
from geom import IN
from params import Design
from parts import Builder

LB_PER_IN3 = {"steel": 0.284, "alu": 0.098, "composite": 0.065, "purchased": 0.16, "foam": 0.03}

# Pairs that touch by design (rolling / bearing / meshing contact)
MATING = {
    frozenset(("CC-301", "CC-211")), frozenset(("CC-302", "CC-211")), frozenset(("CC-302", "CC-212")),
    frozenset(("CC-301", "CC-212")),
    frozenset(("CC-401", "CC-310")), frozenset(("CC-401", "CC-312")), frozenset(("CC-401", "CC-314")),
    frozenset(("CC-402", "CC-311")), frozenset(("CC-402", "CC-313")), frozenset(("CC-421", "CC-314")),
}
OCCUPANT_TOUCHES = {"CC-430", "CC-440", "CC-450", "CC-451", "CC-470", "REF-902"}


def material_class(p) -> str:
    m = (p.material + " " + p.name).lower()
    if p.group == "ref":
        return "none"
    if p.purchased:
        return "purchased"
    if "foam" in m or "pad" in p.name.lower() and "neck" in p.name.lower():
        return "foam"
    if "fibreglass" in m or "carbon" in m or "acm" in m:
        return "composite"
    if "6061" in m or "5052" in m or "alumin" in m:
        return "alu"
    return "steel"


def sample_points(v, t, spacing=0.3 * IN, cap=9000, seed=0):
    rng = np.random.default_rng(seed)
    tri = v[t]
    area = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    total = area.sum()
    n = int(min(cap, max(200, total / spacing ** 2)))
    idx = rng.choice(len(t), size=n, p=area / total)
    r1, r2 = rng.random(n), rng.random(n)
    s = np.sqrt(r1)
    pts = tri[idx, 0] * (1 - s)[:, None] + tri[idx, 1] * (s * (1 - r2))[:, None] + tri[idx, 2] * (s * r2)[:, None]
    return np.vstack([pts, v])


def run(margin_in: float = 0.25, pitch_step: float = 2.5, roll_step: float = 10.0) -> dict:
    t0 = time.time()
    b = Builder()
    parts = b.build_all()
    d = b.d
    pts, pid_of = {}, {}
    info = {}
    for p in parts:
        v, t = tessellate(p.shape, 0.5, 0.3)
        pts[p.pid] = sample_points(v, t, cap=12000 if p.pid in ("CC-301", "CC-202", "CC-430", "CC-410") else 7000)
        info[p.pid] = p
    by_group = {}
    for p in parts:
        by_group.setdefault(p.group, []).append(p.pid)

    def stack(pids):
        arr = [pts[k] for k in pids]
        lab = np.concatenate([np.full(len(pts[k]), i) for i, k in enumerate(pids)])
        return np.vstack(arr), lab, list(pids)

    # Static (yaw-frame) obstacle set: base + yaw groups
    yb_pids = by_group["base"] + by_group["yaw"]
    YB, YB_lab, YB_ids = stack(yb_pids)
    tree_yb = cKDTree(YB)
    # Pitch set in its own frame (for roll-vs-pitch, roll points are rotated into P frame)
    P_ids = by_group["pitch"]
    Pp, P_lab, _ = stack(P_ids)
    tree_p = cKDTree(Pp)
    R_ids = by_group["roll"] + by_group["ref"]

    marg = margin_in * IN
    pitches = np.arange(d.pitch_min, d.pitch_max + 1e-6, pitch_step)
    rolls = np.arange(d.roll_min, d.roll_max + 1e-6, roll_step)

    def min_pair(tree, labA, idsA, Q, labQ, idsQ, skip_pairs=MATING):
        dd, ii = tree.query(Q, k=1, distance_upper_bound=3.0 * IN)
        best = (np.inf, None, None)
        ok = np.isfinite(dd)
        if not ok.any():
            return best
        for qi in np.unique(labQ[ok]):
            m = ok & (labQ == qi)
            if not m.any():
                continue
            # per obstacle part
            for ai in np.unique(labA[ii[m]]):
                pa, pq = idsA[ai], idsQ[qi]
                if frozenset((pa, pq)) in skip_pairs:
                    continue
                mm = m.copy()
                mm[m] = labA[ii[m]] == ai
                dmin = dd[mm].min()
                if dmin < best[0]:
                    best = (float(dmin), pq, pa)
        return best

    results = {"pitch_vs_base": [], "roll_vs_base": [], "roll_vs_pitch": [], "heights": []}
    allowed = {}
    # Pitch group vs base/yaw (per pitch)
    for pch in pitches:
        M = group_matrices(d, 0.0, pch, 90.0)
        Pw = Pp @ M["pitch"][:3, :3].T + M["pitch"][:3, 3]
        dmin, a, bb = min_pair(tree_yb, YB_lab, YB_ids, Pw, P_lab, P_ids)
        results["pitch_vs_base"].append(dict(pitch=float(pch), clearance_in=dmin / IN, parts=(a, bb)))

    # Roll group: vs base/yaw and vs pitch, over the roll sweep
    R_pts, R_lab, _ = stack(R_ids)
    for pch in pitches:
        ok_rolls = []
        for rl in rolls:
            M = group_matrices(d, 0.0, pch, rl)
            Rw = R_pts @ M["roll"][:3, :3].T + M["roll"][:3, 3]
            d1, a1, b1 = min_pair(tree_yb, YB_lab, YB_ids, Rw, R_lab, R_ids)
            # roll -> pitch frame
            Minv = np.linalg.inv(M["pitch"]) @ M["roll"]
            Rp = R_pts @ Minv[:3, :3].T + Minv[:3, 3]
            d2, a2, b2 = min_pair(tree_p, P_lab, P_ids, Rp, R_lab, R_ids)
            floor_z = Rw[:, 2].min()
            good = (d1 >= marg) and (d2 >= marg)
            if good:
                ok_rolls.append(float(rl))
            if rl == 90.0 or not good:
                results["roll_vs_base"].append(dict(pitch=float(pch), roll=float(rl), clearance_in=d1 / IN, parts=(a1, b1)))
                results["roll_vs_pitch"].append(dict(pitch=float(pch), roll=float(rl), clearance_in=d2 / IN, parts=(a2, b2)))
        allowed[float(pch)] = ok_rolls
        # Heights at roll 90
        M = group_matrices(d, 0.0, pch, 90.0)
        top = max((pts[k] @ M[info[k].group][:3, :3].T + M[info[k].group][:3, 3])[:, 2].max() for k in pts)
        results["heights"].append(dict(pitch=float(pch), top_in=float(top / IN)))

    # Occupant fit (static, roll frame)
    occ = pts["REF-901"]
    fit = []
    for k in by_group["roll"]:
        if k in OCCUPANT_TOUCHES:
            continue
        dd, _ = cKDTree(pts[k]).query(occ, k=1)
        fit.append((k, float(dd.min() / IN)))
    fit.sort(key=lambda x: x[1])

    # Roll-limit table (contiguous range containing 90)
    limits = {}
    for pch, rs in allowed.items():
        rs = sorted(rs)
        if 90.0 not in rs:
            limits[pch] = None
            continue
        lo = hi = 90.0
        while lo - roll_step in rs:
            lo -= roll_step
        while hi + roll_step in rs:
            hi += roll_step
        limits[pch] = (lo, hi)

    # ---------------- mass properties & loads ----------------
    mass = {}
    for p in parts:
        mc = material_class(p)
        if mc == "none":
            continue
        try:
            vol = p.shape.volume / IN ** 3
            cg = p.shape.center()
            cg = np.array([cg.X, cg.Y, cg.Z]) / IN
        except Exception:
            continue
        m = vol * LB_PER_IN3[mc]
        if p.pid == "CC-302":
            m *= 0.45       # chain is not solid
        if p.pid in ("CC-212", "CC-203"):
            m = 48.0
        if p.pid == "CC-420":
            m = 16.0
        if p.pid == "CC-102":
            m = 120.0
        if p.pid == "CC-201":
            m = 0.0         # counted in CC-102
        mass[p.pid] = dict(lb=round(m, 1), cg_local_in=cg.round(2).tolist(), group=p.group, cls=mc)
    occ_cg = np.array([0.0, 0.0, d.cg_axial])
    occ_m = d.occ.mass_lb

    def group_mass(g):
        ms = [(v["lb"], np.array(v["cg_local_in"])) for v in mass.values() if v["group"] == g]
        mt = sum(m for m, _ in ms)
        c = sum(m * c for m, c in ms) / mt if mt else np.zeros(3)
        return mt, c

    m_pitch, c_pitch = group_mass("pitch")       # P frame
    m_roll, c_roll = group_mass("roll")          # R frame
    m_roll_tot = m_roll + occ_m
    c_roll_tot = (m_roll * c_roll + occ_m * occ_cg) / m_roll_tot
    # Combined moving mass about C (P frame): roll frame origin at (e,0,0), roll 90 => same axes
    c_rollP = c_roll_tot + np.array([d.e, 0, 0])
    m_mov = m_pitch + m_roll_tot
    c_mov = (m_pitch * c_pitch + m_roll_tot * c_rollP) / m_mov
    taus = []
    for pch in np.arange(d.pitch_min, d.pitch_max + 0.1, 1.0):
        a = math.radians(pch)
        # world horizontal lever arm of CG about C:  x_w = x' cos p - z' sin p
        xw = c_mov[0] * math.cos(a) - c_mov[2] * math.sin(a)
        taus.append((float(pch), float(m_mov * xw)))     # lb-in (sign = direction)
    tau_pitch_static = max(abs(t) for _, t in taus)
    # Inertia about the pitch axis (rough): point masses at part CGs + occupant
    I_pitch = sum(v["lb"] * (np.array(v["cg_local_in"])[[0, 2]] ** 2).sum() for v in mass.values() if v["group"] == "pitch")
    I_pitch += sum(v["lb"] * ((np.array(v["cg_local_in"]) + [d.e, 0, 0])[[0, 2]] ** 2).sum() for v in mass.values() if v["group"] == "roll")
    I_pitch += occ_m * ((occ_cg + [d.e, 0, 0])[[0, 2]] ** 2).sum() + occ_m * 18.0 ** 2 / 3  # body length spread
    alpha = 2.0  # rad/s^2 motion-cue acceleration target
    G = 386.1    # in/s^2
    tau_pitch_dyn = I_pitch / G * alpha        # lb-in
    r_chain = d.r_out + 0.3125
    pd = d.chain_pitch / math.sin(math.pi / d.sprocket_teeth)
    F_chain = (tau_pitch_static + tau_pitch_dyn) / r_chain
    T_spr = F_chain * pd / 2                    # lb-in at sprocket
    T_spr_Nm = T_spr * 0.112985
    pitch_ratio = 30.0
    servo_pitch_Nm = T_spr_Nm / (pitch_ratio * 0.92)

    r_off = math.hypot(c_roll_tot[0], c_roll_tot[1])
    I_roll = sum(v["lb"] * (np.array(v["cg_local_in"])[:2] ** 2).sum() for v in mass.values() if v["group"] == "roll")
    I_roll += occ_m * (8.0 ** 2)               # body radius of gyration about the axis ~8"
    tau_roll = m_roll_tot * r_off + I_roll / G * 3.0
    servo_roll_Nm = tau_roll * 0.112985 / (40.0 * 0.9)

    m_yaw, c_yaw = group_mass("yaw")
    R_gyr = 30.0
    I_yaw = (m_yaw + m_mov) * R_gyr ** 2
    tau_yaw = I_yaw / G * 1.5
    yaw_ratio = 20.0 * (d.slew_gear_od / 3.0)
    servo_yaw_Nm = tau_yaw * 0.112985 / (yaw_ratio * 0.9)

    loads = dict(
        moving_mass_lb=round(m_mov, 1), pitch_group_lb=round(m_pitch, 1), seat_group_lb=round(m_roll, 1),
        occupant_lb=occ_m, cg_moving_P_in=c_mov.round(2).tolist(), cg_seat_R_in=c_roll_tot.round(2).tolist(),
        pitch_gravity_torque_max_lbin=round(tau_pitch_static), pitch_dynamic_torque_lbin=round(tau_pitch_dyn),
        chain_pull_lbf=round(F_chain), sprocket_torque_Nm=round(T_spr_Nm, 1), pitch_servo_Nm=round(servo_pitch_Nm, 2),
        roll_cg_offset_in=round(r_off, 2), roll_torque_lbin=round(tau_roll), roll_servo_Nm=round(servo_roll_Nm, 2),
        yaw_turning_mass_lb=round(m_yaw + m_mov, 1), yaw_servo_Nm=round(servo_yaw_Nm, 2),
        total_machine_lb=round(sum(v["lb"] for v in mass.values()), 1),
        pitch_torque_curve=taus[::5],
    )

    def worst(key):
        return min(results[key], key=lambda r: r["clearance_in"])

    summary = dict(
        margin_in=margin_in,
        min_pitch_vs_base=worst("pitch_vs_base"),
        min_roll_vs_base_at_roll90=min((r for r in results["roll_vs_base"] if r["roll"] == 90.0), key=lambda r: r["clearance_in"]),
        min_roll_vs_pitch_at_roll90=min((r for r in results["roll_vs_pitch"] if r["roll"] == 90.0), key=lambda r: r["clearance_in"]),
        max_height_in=max(h["top_in"] for h in results["heights"]),
        max_height_pitch=max(results["heights"], key=lambda h: h["top_in"])["pitch"],
        roll_limits=limits,
        occupant_nearest=fit[:5],
        loads=loads,
        elapsed_s=round(time.time() - t0, 1),
    )
    return dict(summary=summary, detail=results, mass=mass)


if __name__ == "__main__":
    out = run()
    s = out["summary"]
    print(json.dumps({k: v for k, v in s.items() if k not in ("roll_limits", "loads")}, indent=1, default=str))
    print("roll limits per pitch:")
    for p, r in s["roll_limits"].items():
        print(f"  pitch {p:6.1f}: {r}")
    print(json.dumps(s["loads"], indent=1))
    od = Path(__file__).resolve().parent.parent / "output"
    od.mkdir(exist_ok=True)
    (od / "verification.json").write_text(json.dumps(out, indent=1, default=str))
