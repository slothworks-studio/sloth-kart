#!/usr/bin/env python3
"""Generate a zero-dependency standalone WebGL Interactive 3D Motion Simulator HTML from the real STL CAD meshes.

Works 100% offline (file://) with zero external CDN scripts, using raw WebGL1 + Phong shading +
orbit/zoom/pan camera + exact 4-level hierarchical 3-DOF kinematics:
  Base -> Yaw(0..360) -> Pitch(12..115 around Virtual Pitch Center) -> Roll(0..180 around Trunnion Axis)
"""

from __future__ import annotations

import base64
import json
import struct
import zlib
from pathlib import Path


def parse_binary_stl_to_packed_bytes(stl_path: Path) -> tuple[str, int]:
    """Read binary STL and pack triangle positions + face normals as float32 base64 (zlib-compressed? raw b64 for zero-dep JS)."""
    raw = stl_path.read_bytes()
    if len(raw) >= 84 and not raw[:5].lower().startswith(b"solid"):
        tri_count = struct.unpack_from("<I", raw, 80)[0]
        # Pack interleaved [nx, ny, nz, v0x, v0y, v0z, v1x, v1y, v1z, v2x, v2y, v2z] -> actually expand to 3 verts * 6 floats (pos+norm)
        out = bytearray(tri_count * 3 * 6 * 4)
        off_in = 84
        off_out = 0
        for _ in range(tri_count):
            nx, ny, nz, x0, y0, z0, x1, y1, z1, x2, y2, z2 = struct.unpack_from("<12f", raw, off_in)
            off_in += 50
            struct.pack_into(
                "<18f", out, off_out,
                x0, y0, z0, nx, ny, nz,
                x1, y1, z1, nx, ny, nz,
                x2, y2, z2, nx, ny, nz,
            )
            off_out += 72
        return base64.b64encode(out).decode("ascii"), tri_count

    # Fallback ASCII STL parser
    verts = []
    cur_n = (0.0, 0.0, 1.0)
    tri_v = []
    for line in raw.decode("utf-8", errors="ignore").splitlines():
        s = line.strip().split()
        if not s:
            continue
        if s[0] == "facet" and len(s) >= 5:
            cur_n = (float(s[2]), float(s[3]), float(s[4]))
            tri_v = []
        elif s[0] == "vertex" and len(s) >= 4:
            tri_v.append((float(s[1]), float(s[2]), float(s[3])))
            if len(tri_v) == 3:
                for vx, vy, vz in tri_v:
                    verts.extend([vx, vy, vz, cur_n[0], cur_n[1], cur_n[2]])
    packed = struct.pack(f"<{len(verts)}f", *verts)
    return base64.b64encode(packed).decode("ascii"), len(verts) // 18


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>SlothWorks 3-DOF Curved C-Track Crash Couch — Interactive CAD Motion Simulator</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: #0b1120; color: #e2e8f0; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; overflow: hidden; display: flex; height: 100vh; }
  #viewport { flex: 1; position: relative; }
  canvas { width: 100%; height: 100%; display: block; cursor: grab; }
  canvas:active { cursor: grabbing; }
  #hud { position: absolute; top: 14px; left: 16px; pointer-events: none; background: rgba(15,23,42,0.82); border: 1px solid #334155; border-radius: 8px; padding: 10px 14px; backdrop-filter: blur(6px); }
  #hud h1 { font-size: 15px; font-weight: 700; color: #38bdf8; letter-spacing: 0.3px; }
  #hud .sub { font-size: 11px; color: #94a3b8; margin-top: 2px; }
  #hud .telemetry { margin-top: 6px; font-family: ui-monospace, monospace; font-size: 11px; color: #cbd5e1; }
  #panel { width: 320px; background: #0f172a; border-left: 1px solid #1e293b; padding: 14px; overflow-y: auto; display: flex; flex-direction: column; gap: 14px; }
  .sec { background: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 10px 12px; }
  .sec h2 { font-size: 11px; text-transform: uppercase; letter-spacing: 0.8px; color: #94a3b8; margin-bottom: 8px; }
  .slider-row { margin-bottom: 9px; }
  .slider-row label { display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 3px; }
  .slider-row label span.val { font-family: ui-monospace, monospace; color: #38bdf8; font-weight: 600; }
  input[type=range] { width: 100%; accent-color: #38bdf8; cursor: pointer; }
  .presets { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  button { background: #0f172a; color: #e2e8f0; border: 1px solid #475569; border-radius: 6px; padding: 6px 8px; font-size: 11px; font-weight: 600; cursor: pointer; transition: 0.12s; }
  button:hover { background: #334155; border-color: #38bdf8; }
  button.primary { background: #0284c7; border-color: #38bdf8; color: #fff; grid-column: span 2; }
  button.primary.active { background: #ea580c; border-color: #fb923c; }
  .part-list { max-height: 240px; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; font-size: 11px; }
  .part-item { display: flex; align-items: center; gap: 6px; padding: 2px 4px; border-radius: 4px; }
  .part-item:hover { background: #334155; }
  .swatch { width: 10px; height: 10px; border-radius: 2px; flex-shrink: 0; }
  .part-item span.dim { margin-left: auto; color: #94a3b8; font-family: ui-monospace, monospace; font-size: 10px; }
  .help { font-size: 11px; color: #94a3b8; line-height: 1.45; }
</style>
</head>
<body>
<div id="viewport">
  <canvas id="gl"></canvas>
  <div id="hud">
    <h1>SlothWorks 3-DOF Curved C-Track Crash Couch</h1>
    <div class="sub">Real OpenCascade B-Rep CAD Meshes · Single Curved I-Beam Track · Belt-Driven 180° Trunnion Roll</div>
    <div class="telemetry" id="telem">Yaw: 0.0° | C-Track Pitch: 50.0° | Trunnion Roll: 90.0° (Normal)</div>
  </div>
</div>
<div id="panel">
  <div class="sec">
    <h2>3-DOF Motion Controls</h2>
    <div class="slider-row">
      <label><span>Axis 1: Base Swivel (Yaw)</span><span class="val" id="vYaw">0°</span></label>
      <input id="sYaw" type="range" min="0" max="360" step="1" value="0" />
    </div>
    <div class="slider-row">
      <label><span>Axis 2: C-Track Pitch (Vert→Neg)</span><span class="val" id="vPitch">50°</span></label>
      <input id="sPitch" type="range" min="12" max="115" step="0.5" value="50" />
    </div>
    <div class="slider-row">
      <label><span>Axis 3: Trunnion Roll (90°=Norm)</span><span class="val" id="vRoll">90°</span></label>
      <input id="sRoll" type="range" min="0" max="180" step="1" value="90" />
    </div>
    <div class="slider-row">
      <label><span>Exploded View</span><span class="val" id="vExplode">0%</span></label>
      <input id="sExplode" type="range" min="0" max="100" step="1" value="0" />
    </div>
  </div>

  <div class="sec">
    <h2>Kinematic Presets</h2>
    <div class="presets">
      <button onclick="setPose(0, 12, 90)">Walk-In Ingress (12°)</button>
      <button onclick="setPose(0, 50, 90)">Zero-G Cruise (50°)</button>
      <button onclick="setPose(0, 90, 90)">Flat Horizontal (90°)</button>
      <button onclick="setPose(0, 115, 90)">Negative Dive (-25°)</button>
      <button onclick="setPose(20, 50, 150)">Left Roll Bank (150°)</button>
      <button onclick="setPose(-20, 50, 30)">Right Roll Bank (30°)</button>
      <button id="btnDemo" class="primary" onclick="toggleDemo()">▶ Play 3-DOF Motion Demo</button>
    </div>
  </div>

  <div class="sec">
    <h2>Camera Views</h2>
    <div class="presets">
      <button onclick="setCam(-40, 22, 3100)">3/4 Stealth Hero</button>
      <button onclick="setCam(-90, 4, 3000)">Right Side (X-Z)</button>
      <button onclick="setCam(0, 8, 2900)">Front View (Y-Z)</button>
      <button onclick="setCam(-90, 85, 3100)">Top Planform</button>
    </div>
  </div>

  <div class="sec">
    <h2>Parts & Visibility (19 CAD Solids)</h2>
    <div class="part-list" id="partList"></div>
  </div>

  <div class="help">
    <b>Mouse:</b> Left-drag orbit · Right-drag or Shift-drag pan · Wheel zoom.<br/>
    Every part shown here has a matching machinable <code>.step</code> file in <code>crash-couch/output/step/</code>.
  </div>
</div>

<script>
const MODEL_DATA = __MODEL_DATA__;

// Minimal 4x4 column-major matrix math
const M4 = {
  ident: () => new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]),
  mul: (a, b) => {
    const o = new Float32Array(16);
    for (let c = 0; c < 4; c++)
      for (let r = 0; r < 4; r++)
        o[c*4+r] = a[0*4+r]*b[c*4+0] + a[1*4+r]*b[c*4+1] + a[2*4+r]*b[c*4+2] + a[3*4+r]*b[c*4+3];
    return o;
  },
  trans: (x, y, z) => new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, x,y,z,1]),
  rotX: (deg) => { const r=deg*Math.PI/180, c=Math.cos(r), s=Math.sin(r); return new Float32Array([1,0,0,0, 0,c,s,0, 0,-s,c,0, 0,0,0,1]); },
  rotY: (deg) => { const r=deg*Math.PI/180, c=Math.cos(r), s=Math.sin(r); return new Float32Array([c,0,-s,0, 0,1,0,0, s,0,c,0, 0,0,0,1]); },
  rotZ: (deg) => { const r=deg*Math.PI/180, c=Math.cos(r), s=Math.sin(r); return new Float32Array([c,s,0,0, -s,c,0,0, 0,0,1,0, 0,0,0,1]); },
  persp: (fovDeg, aspect, near, far) => {
    const f = 1.0 / Math.tan(fovDeg * Math.PI / 360), nf = 1 / (near - far);
    return new Float32Array([f/aspect,0,0,0, 0,f,0,0, 0,0,(far+near)*nf,-1, 0,0,2*far*near*nf,0]);
  },
  lookAt: (eye, tgt, up) => {
    const sub = (a,b) => [a[0]-b[0], a[1]-b[1], a[2]-b[2]];
    const norm = v => { const l = Math.hypot(v[0],v[1],v[2])||1; return [v[0]/l,v[1]/l,v[2]/l]; };
    const cross = (a,b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
    const dot = (a,b) => a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
    const z = norm(sub(eye, tgt)), x = norm(cross(up, z)), y = cross(z, x);
    return new Float32Array([
      x[0], y[0], z[0], 0,
      x[1], y[1], z[1], 0,
      x[2], y[2], z[2], 0,
      -dot(x,eye), -dot(y,eye), -dot(z,eye), 1
    ]);
  }
};

function hexToRgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n>>16&255)/255, (n>>8&255)/255, (n&255)/255];
}
function b64ToF32(b64) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Float32Array(bytes.buffer);
}

const canvas = document.getElementById("gl");
const gl = canvas.getContext("webgl", { antialias: true, preserveDrawingBuffer: true });

const vsSrc = `
  attribute vec3 aPos;
  attribute vec3 aNorm;
  uniform mat4 uMVP;
  uniform mat4 uModel;
  varying vec3 vNorm;
  varying vec3 vPos;
  void main() {
    vec4 wp = uModel * vec4(aPos, 1.0);
    vPos = wp.xyz;
    vNorm = normalize(mat3(uModel) * aNorm);
    gl_Position = uMVP * wp;
  }
`;
const fsSrc = `
  precision mediump float;
  uniform vec3 uColor;
  uniform vec3 uCamPos;
  varying vec3 vNorm;
  varying vec3 vPos;
  void main() {
    vec3 N = normalize(vNorm);
    vec3 L1 = normalize(vec3(0.6, 0.5, 0.85));
    vec3 L2 = normalize(vec3(-0.7, -0.4, 0.3));
    vec3 V = normalize(uCamPos - vPos);
    float d1 = max(dot(N, L1), 0.0);
    float d2 = max(dot(N, L2), 0.0) * 0.35;
    vec3 H = normalize(L1 + V);
    float spec = pow(max(dot(N, H), 0.0), 32.0) * 0.28;
    vec3 col = uColor * (0.28 + 0.72 * d1 + d2) + vec3(spec);
    gl_FragColor = vec4(col, 1.0);
  }
`;

function compile(type, src) {
  const s = gl.createShader(type);
  gl.shaderSource(s, src);
  gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
  return s;
}
const prog = gl.createProgram();
gl.attachShader(prog, compile(gl.VERTEX_SHADER, vsSrc));
gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, fsSrc));
gl.linkProgram(prog);
gl.useProgram(prog);

const locPos = gl.getAttribLocation(prog, "aPos");
const locNorm = gl.getAttribLocation(prog, "aNorm");
const uMVP = gl.getUniformLocation(prog, "uMVP");
const uModel = gl.getUniformLocation(prog, "uModel");
const uColor = gl.getUniformLocation(prog, "uColor");
const uCamPos = gl.getUniformLocation(prog, "uCamPos");

// Build floor grid buffer (Z = 0, +-2000 mm)
const gridVerts = [];
for (let i = -2000; i <= 2000; i += 254) {
  gridVerts.push(i,-2000,0, 0,0,1,  i,2000,0, 0,0,1);
  gridVerts.push(-2000,i,0, 0,0,1,  2000,i,0, 0,0,1);
}
const gridBuf = gl.createBuffer();
gl.bindBuffer(gl.ARRAY_BUFFER, gridBuf);
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(gridVerts), gl.STATIC_DRAW);

// Upload all 19 CAD part meshes
const meshes = MODEL_DATA.parts.map(p => {
  const data = b64ToF32(p.verts_b64);
  const buf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
  return {
    id: p.id, label: p.label, group: p.group, color: hexToRgb(p.color), hex: p.color,
    bbox: p.bbox_in, weight: p.est_weight_lb, visible: true, buf, count: data.length / 6
  };
});

// Populate part checklist UI
const partListEl = document.getElementById("partList");
meshes.forEach(m => {
  const row = document.createElement("label");
  row.className = "part-item";
  row.innerHTML = `<input type="checkbox" checked /> <span class="swatch" style="background:${m.hex}"></span><span>${m.id.slice(0,2)} ${m.label}</span><span class="dim">${m.weight} lb</span>`;
  row.querySelector("input").addEventListener("change", e => { m.visible = e.target.checked; });
  partListEl.appendChild(row);
});

// State
let yaw = 0, pitch = 50, roll = 90, explode = 0;
let camAz = -42, camEl = 20, camDist = 3100, tgt = [120, 0, 1050];
let demoOn = false, demoT = 0;

// Allow URL hash/query params for automated verification screenshots! (?yaw=0&pitch=12&roll=90&az=-90&el=5&dist=3000)
const qp = new URLSearchParams(location.search);
if (qp.has("yaw")) yaw = parseFloat(qp.get("yaw"));
if (qp.has("pitch")) pitch = parseFloat(qp.get("pitch"));
if (qp.has("roll")) roll = parseFloat(qp.get("roll"));
if (qp.has("az")) camAz = parseFloat(qp.get("az"));
if (qp.has("el")) camEl = parseFloat(qp.get("el"));
if (qp.has("dist")) camDist = parseFloat(qp.get("dist"));

const sYaw = document.getElementById("sYaw"), sPitch = document.getElementById("sPitch"), sRoll = document.getElementById("sRoll"), sExp = document.getElementById("sExplode");
function syncUI() {
  sYaw.value = yaw; sPitch.value = pitch; sRoll.value = roll; sExp.value = explode;
  document.getElementById("vYaw").textContent = `${yaw.toFixed(0)}°`;
  const pitchTag = pitch <= 16 ? "Ingress" : (pitch >= 88 && pitch <= 92 ? "Horizontal" : (pitch > 92 ? `Neg -${(pitch-90).toFixed(0)}°` : "Zero-G"));
  document.getElementById("vPitch").textContent = `${pitch.toFixed(1)}° (${pitchTag})`;
  document.getElementById("vRoll").textContent = `${roll.toFixed(0)}°`;
  document.getElementById("vExplode").textContent = `${explode}%`;
  document.getElementById("telem").textContent = `Yaw: ${yaw.toFixed(1)}° | C-Track Pitch: ${pitch.toFixed(1)}° (${pitchTag}) | Trunnion Roll: ${roll.toFixed(1)}° (90°=Normal)`;
}
sYaw.oninput = () => { demoOn = false; yaw = parseFloat(sYaw.value); syncUI(); };
sPitch.oninput = () => { demoOn = false; pitch = parseFloat(sPitch.value); syncUI(); };
sRoll.oninput = () => { demoOn = false; roll = parseFloat(sRoll.value); syncUI(); };
sExp.oninput = () => { explode = parseFloat(sExp.value); syncUI(); };

window.setPose = (y, p, r) => { demoOn = false; document.getElementById("btnDemo").classList.remove("active"); yaw = y; pitch = p; roll = r; syncUI(); };
window.setCam = (az, el, d) => { camAz = az; camEl = el; camDist = d; };
window.toggleDemo = () => {
  demoOn = !demoOn;
  const b = document.getElementById("btnDemo");
  b.classList.toggle("active", demoOn);
  b.textContent = demoOn ? "⏸ Pause 3-DOF Motion Demo" : "▶ Play 3-DOF Motion Demo";
};

// Orbit / Pan / Zoom mouse handlers
let dragMode = 0, lx = 0, ly = 0;
canvas.addEventListener("contextmenu", e => e.preventDefault());
canvas.addEventListener("mousedown", e => { dragMode = (e.button === 2 || e.shiftKey) ? 2 : 1; lx = e.clientX; ly = e.clientY; });
window.addEventListener("mouseup", () => { dragMode = 0; });
window.addEventListener("mousemove", e => {
  if (!dragMode) return;
  const dx = e.clientX - lx, dy = e.clientY - ly;
  lx = e.clientX; ly = e.clientY;
  if (dragMode === 1) {
    camAz -= dx * 0.45;
    camEl = Math.max(-85, Math.min(88, camEl + dy * 0.45));
  } else {
    const pan = camDist * 0.0012;
    const ar = camAz * Math.PI / 180;
    tgt[0] += (-Math.sin(ar) * dx) * pan;
    tgt[1] += (Math.cos(ar) * dx) * pan;
    tgt[2] += dy * pan;
  }
});
canvas.addEventListener("wheel", e => { e.preventDefault(); camDist = Math.max(700, Math.min(7000, camDist * (1 + e.deltaY * 0.001))); }, { passive: false });

function resize() {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = canvas.clientWidth * dpr;
  canvas.height = canvas.clientHeight * dpr;
  gl.viewport(0, 0, canvas.width, canvas.height);
}
window.addEventListener("resize", resize);
resize();
syncUI();

const VC = MODEL_DATA.kinematics.vc_mm;
const TRUN_X = MODEL_DATA.kinematics.trunnion_x_local_mm;

function frame() {
  if (demoOn) {
    demoT += 0.015;
    pitch = 63.5 + 51.5 * Math.sin(demoT * 0.7);         // Smoothly sweeps 12 deg -> 115 deg!
    roll = 90 + 65 * Math.sin(demoT * 1.15);             // Smoothly rolls 25 deg <-> 155 deg!
    yaw = (demoT * 20) % 360;
    syncUI();
  }

  gl.clearColor(0.055, 0.082, 0.145, 1.0);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);

  const az = camAz * Math.PI / 180, el = camEl * Math.PI / 180;
  const eye = [
    tgt[0] + camDist * Math.cos(el) * Math.cos(az),
    tgt[1] + camDist * Math.cos(el) * Math.sin(az),
    tgt[2] + camDist * Math.sin(el),
  ];
  const proj = M4.persp(38, canvas.width / Math.max(1, canvas.height), 40, 20000);
  const view = M4.lookAt(eye, tgt, [0, 0, 1]);
  const vp = M4.mul(proj, view);
  gl.uniform3fv(uCamPos, eye);

  // Draw floor grid
  gl.bindBuffer(gl.ARRAY_BUFFER, gridBuf);
  gl.enableVertexAttribArray(locPos);
  gl.enableVertexAttribArray(locNorm);
  gl.vertexAttribPointer(locPos, 3, gl.FLOAT, false, 24, 0);
  gl.vertexAttribPointer(locNorm, 3, gl.FLOAT, false, 24, 12);
  gl.uniformMatrix4fv(uModel, false, M4.ident());
  gl.uniformMatrix4fv(uMVP, false, vp);
  gl.uniform3fv(uColor, [0.18, 0.25, 0.36]);
  gl.drawArrays(gl.LINES, 0, gridVerts.length / 6);

  // Compute exact 4-level hierarchical 3-DOF kinematic transforms!
  const ex = explode * 3.5;
  const mBase = M4.ident();
  const mYaw = M4.mul(M4.trans(0, 0, ex * 0.6), M4.rotZ(yaw));
  const mPitch = M4.mul(M4.mul(mYaw, M4.trans(VC[0] - ex * 0.8, VC[1], VC[2] + ex * 0.8)), M4.rotY(-pitch));
  const mRoll = M4.mul(M4.mul(mPitch, M4.trans(TRUN_X + ex * 1.4, 0, 0)), M4.rotZ(roll - 90.0));

  const gMat = { base_fixed: mBase, turntable_yaw: mYaw, ctrack_pitch: mPitch, trunnion_roll: mRoll };

  for (const m of meshes) {
    if (!m.visible) continue;
    let model = gMat[m.group];
    if (ex > 0 && m.id === "19_ffb_wheel_bridge") model = M4.mul(model, M4.trans(ex * 1.2, 0, ex * 0.5));
    if (ex > 0 && m.id === "16_stealth_zerog_bucket") model = M4.mul(model, M4.trans(ex * 0.8, 0, 0));
    gl.bindBuffer(gl.ARRAY_BUFFER, m.buf);
    gl.vertexAttribPointer(locPos, 3, gl.FLOAT, false, 24, 0);
    gl.vertexAttribPointer(locNorm, 3, gl.FLOAT, false, 24, 12);
    gl.uniformMatrix4fv(uModel, false, model);
    gl.uniformMatrix4fv(uMVP, false, vp);
    gl.uniform3fv(uColor, m.color);
    gl.drawArrays(gl.TRIANGLES, 0, m.count);
  }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
</script>
</body>
</html>
"""


def build_viewer(out_root: Path) -> Path:
    manifest = json.loads((out_root / "cad_manifest.json").read_text(encoding="utf-8"))
    parts_payload = []
    total_tris = 0
    for p in manifest["parts"]:
        stl_path = out_root / p["stl"]
        b64, tris = parse_binary_stl_to_packed_bytes(stl_path)
        total_tris += tris
        parts_payload.append({**p, "verts_b64": b64, "triangles": tris})

    payload = {"kinematics": manifest["kinematics"], "parts": parts_payload}
    html = HTML_TEMPLATE.replace("__MODEL_DATA__", json.dumps(payload))
    out_html = out_root / "motion_viewer.html"
    out_html.write_text(html, encoding="utf-8")
    print(f"Built interactive 3D motion viewer: {out_html} ({len(html)/1024:.0f} KB, {total_tris:,} CAD triangles)")
    return out_html


if __name__ == "__main__":
    build_viewer(Path(__file__).resolve().parent.parent / "output")
