"""Export everything a shop needs: per-part STEP + STL, DXF flat patterns for plate parts,
posed assembly STEP files, BOM (CSV) and a JSON manifest.

    python build.py            # writes ../output/{step,stl,dxf}/..., bom.csv, manifest.json
"""

from __future__ import annotations

import csv
import json
import math
import time
from pathlib import Path

import build123d as bd
import ezdxf
import numpy as np

from assembly import group_matrices
from geom import IN, polar
from params import Design
from parts import Builder

OUT = Path(__file__).resolve().parent.parent / "output"
POSES = [
    ("ingress", 0.0, None, 90.0),      # pitch filled from Design.pitch_min
    ("zero_g", 0.0, 49.0, 90.0),
    ("flat", 0.0, 90.0, 90.0),
    ("head_down", 0.0, 115.0, 90.0),
    ("banked", 30.0, 60.0, 140.0),
]


def group_locations(d: Design, yaw: float, pitch: float, roll: float) -> dict[str, bd.Location]:
    """Same transforms as assembly.group_matrices, composed as build123d Locations (mm)."""
    Y = bd.Rot(0, 0, yaw)
    P = Y * bd.Pos(d.C_x * IN, 0, d.C_z * IN) * bd.Rot(0, -pitch, 0)
    R = P * bd.Pos(d.e * IN, 0, 0) * bd.Rot(0, 0, roll - 90.0)
    return {"base": bd.Location(), "yaw": Y, "pitch": P, "roll": R, "ref": R}


def write_dxf(path: Path, label: str, outline, holes, exact=None):
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.IN
    msp = doc.modelspace()
    doc.layers.add("CUT", color=1)
    doc.layers.add("HOLES", color=3)
    doc.layers.add("NOTES", color=7)
    if exact:
        for ent in exact:
            if ent[0] == "arc":
                _, cx, cy, r, a0, a1 = ent
                msp.add_arc((cx, cy), r, a0, a1, dxfattribs={"layer": "CUT"})
            elif ent[0] == "line":
                _, p0, p1 = ent
                msp.add_line(p0, p1, dxfattribs={"layer": "CUT"})
    else:
        msp.add_lwpolyline(outline, close=True, dxfattribs={"layer": "CUT"})
    for x, y, dia in holes:
        msp.add_circle((x, y), dia / 2, dxfattribs={"layer": "HOLES"})
    xs = [p[0] for p in outline] if outline else [0]
    ys = [p[1] for p in outline] if outline else [0]
    msp.add_text(f"{label}  (inches)", height=0.5, dxfattribs={"layer": "NOTES"}).set_placement((min(xs), min(ys) - 1.5))
    doc.saveas(path)


def web_exact(d: Design):
    a0, a1 = d.alpha(-d.psi_beam_end), d.alpha(d.psi_beam_end)
    ri, ro = d.r_in + d.flange_t, d.r_out - d.flange_t
    ents = [("arc", 0, 0, ro, a0, a1), ("arc", 0, 0, ri, a0, a1),
            ("line", polar(0, 0, ri, a0), polar(0, 0, ro, a0)), ("line", polar(0, 0, ri, a1), polar(0, 0, ro, a1))]
    a = 122.0
    while a + 9 <= 238.0:
        wi, wo = ri + 0.9, ro - 0.9
        ents += [("arc", 0, 0, wo, a, a + 9), ("arc", 0, 0, wi, a, a + 9),
                 ("line", polar(0, 0, wi, a), polar(0, 0, wo, a)), ("line", polar(0, 0, wi, a + 9), polar(0, 0, wo, a + 9))]
        a += 13.0
    return ents


def build(out: Path = OUT, verification: dict | None = None):
    t0 = time.time()
    b = Builder()
    parts = b.build_all()
    d = b.d
    for sub in ("step", "stl", "dxf", "assemblies"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    manifest = []
    for p in parts:
        fn = p.pid.lower()
        p.shape.label = f"{p.pid} {p.name}"
        bd.export_step(p.shape, str(out / "step" / f"{fn}.step"))
        bd.export_stl(p.shape, str(out / "stl" / f"{fn}.stl"), tolerance=0.25, angular_tolerance=0.2)
        dx = []
        for k, (label, outline, holes) in enumerate(p.flats):
            name = f"{fn}_{k + 1}.dxf"
            exact = web_exact(d) if (p.pid == "CC-301" and k == 0) else None
            write_dxf(out / "dxf" / name, label, outline, holes, exact)
            dx.append(f"dxf/{name}")
        bb = p.shape.bounding_box()
        manifest.append(dict(pid=p.pid, name=p.name, group=p.group, qty=p.qty, material=p.material, process=p.process,
                             purchased=p.purchased, notes=p.notes, color=p.color,
                             bbox_in=[round(bb.size.X / IN, 2), round(bb.size.Y / IN, 2), round(bb.size.Z / IN, 2)],
                             step=f"step/{fn}.step", stl=f"stl/{fn}.stl", dxf=dx))

    # Posed assemblies (each part placed with its joint-group transform)
    asm_files = []
    for name, yaw, pitch, roll in POSES:
        pitch = d.pitch_min if pitch is None else pitch
        L = group_locations(d, yaw, pitch, roll)
        kids = []
        for p in parts:
            s = p.shape.moved(L[p.group])
            s.label = p.pid
            kids.append(s)
        comp = bd.Compound(children=kids)
        comp.label = f"crash_couch_{name}_y{yaw:g}_p{pitch:g}_r{roll:g}"
        fn = out / "assemblies" / f"assembly_{name}.step"
        bd.export_step(comp, str(fn))
        asm_files.append(dict(name=name, yaw=yaw, pitch=pitch, roll=roll, step=f"assemblies/{fn.name}"))

    # BOM
    mass = (verification or {}).get("mass", {})
    with open(out / "bom.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Part", "Description", "Qty", "Group", "Make/Buy", "Material / spec", "Process", "Est. mass (lb)",
                    "Envelope (in)", "STEP", "DXF", "Notes"])
        for m in manifest:
            if m["group"] == "ref":
                continue
            w.writerow([m["pid"], m["name"], m["qty"], m["group"], "BUY" if m["purchased"] else "MAKE", m["material"],
                        m["process"], mass.get(m["pid"], {}).get("lb", ""), " x ".join(f"{v:.1f}" for v in m["bbox_in"]),
                        m["step"], "; ".join(m["dxf"]), m["notes"]])

    kin = dict(
        units="inches (STEP files are millimetres)",
        frames={
            "world": "floor z=0, yaw axis = world Z",
            "yaw": "RotZ(yaw)",
            "pitch": f"yaw * T({d.C_x}, 0, {d.C_z:.3f}) * RotY(-pitch)   (origin = C-track arc centre)",
            "roll": f"pitch * T({d.e}, 0, 0) * RotZ(roll - 90)     (origin = trunnion-axis midpoint A)",
        },
        joints={
            "yaw": dict(axis_world=[0, 0, 1], through=[0, 0, 0], range=[-180, 180], note="continuous with slip ring"),
            "pitch": dict(axis="world Y through C", C=[d.C_x, 0, round(d.C_z, 3)], range=[d.pitch_min, d.pitch_max],
                          note="angle of trunnion axis from vertical"),
            "roll": dict(axis="trunnion axis (pitch-frame Z' through x'=e)", e=d.e, range=[d.roll_min, d.roll_max],
                         normal=90, half_span_L=d.L),
        },
        track=dict(r_centre=d.r_op, r_inner=d.r_in, r_outer=d.r_out, arc_deg=2 * d.psi_beam_end, carriage_delta=d.carriage_delta),
        assemblies=asm_files,
    )
    (out / "manifest.json").write_text(json.dumps(dict(kinematics=kin, parts=manifest), indent=1))
    print(f"exported {len(parts)} parts, {len(asm_files)} assemblies in {time.time() - t0:.1f}s")
    return parts, d


if __name__ == "__main__":
    vf = OUT / "verification.json"
    build(OUT, json.loads(vf.read_text()) if vf.exists() else None)
