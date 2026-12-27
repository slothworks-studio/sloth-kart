"""Build a single-file, offline WebGL2 motion viewer from the CAD parts.

Geometry is embedded (quantised Int16 positions + Uint32 indices, base64). Joint math mirrors
assembly.group_matrices exactly, and the verified roll-limit table is enforced as a soft limit.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

import numpy as np

from assembly import tessellate
from geom import IN
from parts import Builder

HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Crash Couch (C-Track, 3-DOF) - Motion Viewer</title>
<style>
:root{--bg:#0c1017;--panel:#121822;--line:#263041;--txt:#d9dee7;--mut:#8a94a6;--acc:#e0a526;--acc2:#5fb3c8}
*{box-sizing:border-box}html,body{margin:0;height:100%;background:var(--bg);color:var(--txt);font:13px/1.35 ui-sans-serif,system-ui,sans-serif;overflow:hidden}
#app{display:flex;height:100%}#vp{flex:1;position:relative}canvas{width:100%;height:100%;display:block;cursor:grab}
#hud{position:absolute;left:14px;top:12px;pointer-events:none;background:rgba(12,16,23,.78);border:1px solid var(--line);border-radius:8px;padding:9px 12px;max-width:560px}
#hud b{color:var(--acc);letter-spacing:.4px}#hud .t{font:12px ui-monospace,monospace;color:#c8d0dc;margin-top:4px;white-space:pre}
#warn{position:absolute;left:14px;bottom:14px;background:rgba(80,20,20,.85);border:1px solid #a33;border-radius:6px;padding:6px 10px;display:none;font:12px ui-monospace,monospace}
#side{width:340px;background:var(--panel);border-left:1px solid var(--line);overflow-y:auto;padding:12px;display:flex;flex-direction:column;gap:12px}
.card{border:1px solid var(--line);border-radius:8px;padding:10px;background:#0f141d}.card h3{margin:0 0 8px;font-size:11px;letter-spacing:1px;text-transform:uppercase;color:var(--mut)}
.row{margin:6px 0}.row label{display:flex;justify-content:space-between}.row .v{font-family:ui-monospace,monospace;color:var(--acc2)}
input[type=range]{width:100%;accent-color:var(--acc)}
.g2{display:grid;grid-template-columns:1fr 1fr;gap:6px}button{background:#161d29;color:var(--txt);border:1px solid #334155;border-radius:6px;padding:6px 8px;font-size:12px;cursor:pointer}
button:hover{border-color:var(--acc)}button.on{background:#3a2a08;border-color:var(--acc);color:#ffd27a}
.chk{display:flex;gap:6px;align-items:center;margin:3px 0}.plist{max-height:260px;overflow:auto;font-size:12px}
.pi{display:flex;gap:6px;align-items:center;padding:2px 4px;border-radius:4px;cursor:pointer}.pi:hover{background:#1b2433}.pi.sel{background:#2a2410}
.sw{width:10px;height:10px;border-radius:2px;flex:none}.pid{font-family:ui-monospace,monospace;color:var(--mut);font-size:11px;flex:none;width:58px}
#info{font-size:12px;color:#c3cad6;white-space:pre-wrap}.mut{color:var(--mut);font-size:11px}
</style></head><body><div id="app"><div id="vp"><canvas id="c"></canvas>
<div id="hud"><b>CRASH COUCH - SINGLE C-TRACK, 3-DOF</b><div class="t" id="tele"></div></div><div id="warn"></div></div>
<div id="side">
<div class="card"><h3>Joints</h3>
<div class="row"><label><span>Yaw (base swivel)</span><span class="v" id="vy"></span></label><input id="sy" type="range" min="-180" max="180" step="1" value="0"></div>
<div class="row"><label><span>Pitch (C-track)</span><span class="v" id="vp2"></span></label><input id="sp" type="range" step="0.5"></div>
<div class="row"><label><span>Roll (trunnion, 90 = seated)</span><span class="v" id="vr"></span></label><input id="sr" type="range" step="1"></div>
<div class="row"><label><span>Explode</span><span class="v" id="ve">0</span></label><input id="se" type="range" min="0" max="100" value="0"></div>
<label class="chk"><input type="checkbox" id="lim" checked> Enforce verified roll limits</label>
</div>
<div class="card"><h3>Poses</h3><div class="g2" id="poses"></div>
<div style="margin-top:6px"><button id="demo" style="width:100%">Play motion demo</button></div></div>
<div class="card"><h3>View</h3><div class="g2">
<button onclick="cam(-38,16,1)">3/4 hero</button><button onclick="cam(-90,2,1)">Side</button>
<button onclick="cam(0,4,1)">Front</button><button onclick="cam(-90,88,1)">Top</button></div>
<label class="chk"><input type="checkbox" id="xocc" checked> Show occupant & controls (reference)</label>
<label class="chk"><input type="checkbox" id="xceil"> Show 8 ft ceiling</label></div>
<div class="card"><h3>Groups</h3><div id="groups"></div></div>
<div class="card"><h3>Parts <span class="mut">(click to inspect)</span></h3><div class="plist" id="plist"></div></div>
<div class="card"><h3>Selected part</h3><div id="info" class="mut">Click a part in the list.</div></div>
<div class="mut">Drag = orbit, right/shift-drag = pan, wheel = zoom. Every part listed here has a STEP file in output/step/.</div>
</div></div>
<script>
const D=__DATA__;
const $=id=>document.getElementById(id);
const cv=$("c"),gl=cv.getContext("webgl2",{antialias:true,preserveDrawingBuffer:true});
if(!gl){document.body.innerHTML="<p style='padding:20px'>WebGL2 is required.</p>";}
function sh(t,s){const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw gl.getShaderInfoLog(o);return o}
const pr=gl.createProgram();
gl.attachShader(pr,sh(gl.VERTEX_SHADER,`#version 300 es
in vec3 p;uniform mat4 M,VP;uniform vec3 S,O;out vec3 w;void main(){vec4 q=M*vec4(p*S+O,1.);w=q.xyz;gl_Position=VP*q;}`));
gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,`#version 300 es
precision highp float;in vec3 w;uniform vec3 C,E;uniform float A,H;out vec4 o;
void main(){vec3 n=normalize(cross(dFdx(w),dFdy(w)));vec3 v=normalize(E-w);if(dot(n,v)<0.)n=-n;
vec3 L1=normalize(vec3(.45,-.35,.82)),L2=normalize(vec3(-.6,.7,.25));float d=max(dot(n,L1),0.),f=max(dot(n,L2),0.)*.3;
float s=pow(max(dot(n,normalize(v+L1)),0.),28.)*.28;vec3 c=C*(.30+.62*d+f)+s;c=mix(c,vec3(1.,.75,.2),H*.35);o=vec4(c,A);}`));
gl.linkProgram(pr);gl.useProgram(pr);
const U=n=>gl.getUniformLocation(pr,n),uM=U("M"),uVP=U("VP"),uS=U("S"),uO=U("O"),uC=U("C"),uE=U("E"),uA=U("A"),uH=U("H");
const ap=gl.getAttribLocation(pr,"p");
function b64(s,T){const b=atob(s),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return new T(u.buffer)}
const parts=D.parts.map(p=>{const vao=gl.createVertexArray();gl.bindVertexArray(vao);
const vb=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,vb);gl.bufferData(gl.ARRAY_BUFFER,b64(p.v,Int16Array),gl.STATIC_DRAW);
gl.enableVertexAttribArray(ap);gl.vertexAttribPointer(ap,3,gl.SHORT,false,0,0);
const ib=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);const idx=b64(p.i,Uint32Array);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,idx,gl.STATIC_DRAW);
const h=p.color.slice(1);return{...p,vao,n:idx.length,col:[0,2,4].map(k=>parseInt(h.substr(k,2),16)/255),on:true}});
// ---- matrices (column-major) ----
const I=()=>[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1];
function mul(a,b){const o=new Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++){let s=0;for(let k=0;k<4;k++)s+=a[k*4+r]*b[c*4+k];o[c*4+r]=s}return o}
const T=(x,y,z)=>[1,0,0,0,0,1,0,0,0,0,1,0,x,y,z,1];
function RZ(g){const a=g*Math.PI/180,c=Math.cos(a),s=Math.sin(a);return[c,s,0,0,-s,c,0,0,0,0,1,0,0,0,0,1]}
function RY(g){const a=g*Math.PI/180,c=Math.cos(a),s=Math.sin(a);return[c,0,-s,0,0,1,0,0,s,0,c,0,0,0,0,1]}
function persp(f,a,n,fa){const t=1/Math.tan(f*Math.PI/360),nf=1/(n-fa);return[t/a,0,0,0,0,t,0,0,0,0,(fa+n)*nf,-1,0,0,2*fa*n*nf,0]}
function look(e,t,u){const z=nrm(sub(e,t)),x=nrm(cr(u,z)),y=cr(z,x);return[x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dt(x,e),-dt(y,e),-dt(z,e),1]}
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],dt=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],cr=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],nrm=a=>{const l=Math.hypot(...a)||1;return a.map(v=>v/l)};
const K=D.kin,IN=25.4;
function groups(y,p,r,ex){const Y=mul(T(0,0,ex*0.0),RZ(y));const P=mul(mul(Y,T(K.Cx*IN,0,K.Cz*IN+ex*4)),RY(-p));const R=mul(mul(P,T(K.e*IN+ex*6,0,0)),RZ(r-90));return{base:mul(T(0,0,-ex*3),I()),yaw:Y,pitch:P,roll:R,ref:R}}
// ---- state ----
let st={y:0,p:49,r:90,ex:0},az=-38,el=16,dist=4600,tgt=[0,0,44*IN],demo=false,dt0=0,sel=null;
const sp=$("sp"),sr=$("sr"),sy=$("sy"),se=$("se");sp.min=K.pmin;sp.max=K.pmax;sr.min=K.rmin;sr.max=K.rmax;
function rollLim(p){const ks=Object.keys(D.limits).map(Number).sort((a,b)=>a-b);let best=ks[0];for(const k of ks)if(Math.abs(k-p)<Math.abs(best-p))best=k;
 // conservative: use the tighter of the two neighbouring samples
 let lo=-1e9,hi=1e9;for(const k of ks){if(Math.abs(k-p)<=D.pstep+1e-6){const L=D.limits[String(k)];if(!L){return[90,90]}lo=Math.max(lo,L[0]);hi=Math.min(hi,L[1])}}return[lo,hi]}
function clampR(){if(!$("lim").checked){$("warn").style.display="none";return}const[lo,hi]=rollLim(st.p);const r0=st.r;st.r=Math.min(hi,Math.max(lo,st.r));
 const w=$("warn");if(r0!==st.r||lo>K.rmin||hi<K.rmax){w.style.display="block";w.textContent=`Roll limited to ${lo}..${hi} deg at pitch ${st.p.toFixed(1)} (verified clearance)`}else w.style.display="none"}
function ui(){clampR();sp.value=st.p;sr.value=st.r;sy.value=st.y;$("vy").textContent=st.y.toFixed(0)+"°";
 const tag=st.p<25?"ingress":st.p<70?"zero-G":st.p<=92?"flat":"head-down "+(st.p-90).toFixed(0)+"°";$("vp2").textContent=st.p.toFixed(1)+"° "+tag;$("vr").textContent=st.r.toFixed(0)+"°";$("ve").textContent=st.ex;
 const a=st.p*Math.PI/180,hx=K.e*Math.cos(a)-K.L*Math.sin(a),hz=K.Cz+K.e*Math.sin(a)+K.L*Math.cos(a),fz=K.Cz+K.e*Math.sin(a)-K.L*Math.cos(a);
 $("tele").textContent=`yaw ${st.y.toFixed(0).padStart(4)}°   pitch ${st.p.toFixed(1).padStart(5)}°   roll ${st.r.toFixed(0).padStart(3)}°\nhead trunnion z ${hz.toFixed(1)}"   foot trunnion z ${fz.toFixed(1)}"   carriage on track at psi ${(90-K.delta-st.p).toFixed(1)}°`}
sp.oninput=()=>{demo=false;st.p=+sp.value;ui()};sr.oninput=()=>{demo=false;st.r=+sr.value;ui()};sy.oninput=()=>{demo=false;st.y=+sy.value;ui()};se.oninput=()=>{st.ex=+se.value;ui()};$("lim").onchange=ui;
const P=[["Walk-in ingress",0,K.pmin,90],["Zero-G",0,49,90],["Flat",0,90,90],["Head-down -25°",0,115,90],["Bank left",15,49,150],["Bank right",-15,49,30],["Flight dive",0,105,120],["Moto lean",0,60,60]];
P.forEach(([n,y,p,r])=>{const b=document.createElement("button");b.textContent=n;b.onclick=()=>{demo=false;$("demo").classList.remove("on");st.y=y;st.p=p;st.r=r;ui()};$("poses").appendChild(b)});
$("demo").onclick=()=>{demo=!demo;$("demo").classList.toggle("on",demo);$("demo").textContent=demo?"Pause motion demo":"Play motion demo"};
window.cam=(a,e)=>{az=a;el=e};
const GN={base:"Base (fixed)",yaw:"Turntable (yaw)",pitch:"C-track + yokes (pitch)",roll:"Seat cradle (roll)",ref:"Reference occupant/controls"};
for(const g of Object.keys(GN)){const l=document.createElement("label");l.className="chk";l.innerHTML=`<input type="checkbox" checked data-g="${g}"> ${GN[g]}`;l.querySelector("input").onchange=e=>parts.forEach(p=>{if(p.group===g)p.on=e.target.checked});$("groups").appendChild(l)}
$("xocc").onchange=e=>parts.forEach(p=>{if(p.group==="ref")p.on=e.target.checked});
parts.forEach(p=>{const d=document.createElement("div");d.className="pi";d.innerHTML=`<span class="sw" style="background:${p.color}"></span><span class="pid">${p.pid}</span><span>${p.name}</span>`;
 d.onclick=()=>{sel=sel===p.pid?null:p.pid;document.querySelectorAll(".pi").forEach(x=>x.classList.remove("sel"));if(sel)d.classList.add("sel");
 $("info").textContent=sel?`${p.pid}  ${p.name}\nGroup: ${GN[p.group]}\nMaterial: ${p.material}\nProcess: ${p.process}\nSize: ${p.bbox.map(v=>v.toFixed(1)).join(' x ')} in\n${p.notes||''}\nFiles: output/step/${p.file}.step  output/stl/${p.file}.stl`:"Click a part in the list."};$("plist").appendChild(d)});
let drag=0,lx=0,ly=0;cv.oncontextmenu=e=>e.preventDefault();cv.onmousedown=e=>{drag=(e.button===2||e.shiftKey)?2:1;lx=e.clientX;ly=e.clientY};onmouseup=()=>drag=0;
onmousemove=e=>{if(!drag)return;const dx=e.clientX-lx,dy=e.clientY-ly;lx=e.clientX;ly=e.clientY;if(drag===1){az-=dx*.4;el=Math.max(-80,Math.min(88,el+dy*.4))}else{const a=az*Math.PI/180,k=dist*.0011;tgt[0]+=(Math.sin(a)*dx)*k;tgt[1]+=(-Math.cos(a)*dx)*k;tgt[2]+=dy*k}};
cv.addEventListener("wheel",e=>{e.preventDefault();dist=Math.max(900,Math.min(12000,dist*(1+e.deltaY*.001)))},{passive:false});
let tp=null;cv.addEventListener("touchstart",e=>{tp=[e.touches[0].clientX,e.touches[0].clientY]});cv.addEventListener("touchmove",e=>{e.preventDefault();const t=e.touches[0];az-=(t.clientX-tp[0])*.4;el=Math.max(-80,Math.min(88,el+(t.clientY-tp[1])*.4));tp=[t.clientX,t.clientY]},{passive:false});
const q=new URLSearchParams(location.search);for(const[k,v]of q){if(k in st)st[k]=+v;if(k==="az")az=+v;if(k==="el")el=+v;if(k==="dist")dist=+v;if(k==="ref"&&v==="0")parts.forEach(p=>{if(p.group==="ref")p.on=false});if(k==="ceil")$("xceil").checked=v==="1"}
// grid + ceiling geometry
function lineBuf(a){const vao=gl.createVertexArray();gl.bindVertexArray(vao);const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Int16Array(a),gl.STATIC_DRAW);gl.enableVertexAttribArray(ap);gl.vertexAttribPointer(ap,3,gl.SHORT,false,0,0);return{vao,n:a.length/3}}
const ga=[];for(let i=-60;i<=60;i+=6){ga.push(i,-60,0,i,60,0,-60,i,0,60,i,0)}const grid=lineBuf(ga);
const ca=[];for(let i=-48;i<=48;i+=8){ca.push(i,-48,96,i,48,96,-48,i,96,48,i,96)}const ceil=lineBuf(ca);
function resize(){const r=Math.min(devicePixelRatio||1,2);cv.width=cv.clientWidth*r;cv.height=cv.clientHeight*r;gl.viewport(0,0,cv.width,cv.height)}onresize=resize;resize();ui();
function frame(t){if(demo){dt0+=.012;st.p=(K.pmin+K.pmax)/2+(K.pmax-K.pmin)/2*Math.sin(dt0*.55);st.r=90+75*Math.sin(dt0*1.1);st.y=((dt0*14+180)%360)-180;ui()}
 gl.clearColor(.047,.063,.09,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);
 const a=az*Math.PI/180,e=el*Math.PI/180,eye=[tgt[0]+dist*Math.cos(e)*Math.cos(a),tgt[1]+dist*Math.cos(e)*Math.sin(a),tgt[2]+dist*Math.sin(e)];
 const VP=mul(persp(34,cv.width/Math.max(1,cv.height),50,40000),look(eye,tgt,[0,0,1]));gl.uniformMatrix4fv(uVP,false,VP);gl.uniform3fv(uE,eye);
 gl.uniform3fv(uS,[IN,IN,IN]);gl.uniform3fv(uO,[0,0,0]);gl.uniformMatrix4fv(uM,false,I());gl.uniform1f(uH,0);gl.uniform1f(uA,1);
 gl.uniform3fv(uC,[.16,.21,.29]);gl.bindVertexArray(grid.vao);gl.drawArrays(gl.LINES,0,grid.n);
 if($("xceil").checked){gl.uniform3fv(uC,[.55,.2,.2]);gl.bindVertexArray(ceil.vao);gl.drawArrays(gl.LINES,0,ceil.n)}
 const G=groups(st.y,st.p,st.r,st.ex);
 for(const p of parts){if(!p.on)continue;gl.uniformMatrix4fv(uM,false,G[p.group]);gl.uniform3fv(uS,p.s);gl.uniform3fv(uO,p.o);gl.uniform3fv(uC,p.col);gl.uniform1f(uH,sel===p.pid?1:0);
  gl.bindVertexArray(p.vao);gl.drawElements(gl.TRIANGLES,p.n,gl.UNSIGNED_INT,0)}
 requestAnimationFrame(frame)}requestAnimationFrame(frame);
</script></body></html>
"""


def build(out_dir: Path, verification: dict | None = None, parts=None, d=None) -> Path:
    if parts is None:
        b = Builder()
        parts = b.build_all()
        d = b.d
    payload = []
    for p in parts:
        v, t = tessellate(p.shape, 0.9, 0.4)
        if len(t) == 0:
            continue
        lo, hi = v.min(0), v.max(0)
        span = np.maximum(hi - lo, 1e-6)
        s = span / 65534.0
        o = lo + span / 2.0
        q = np.round((v - o) / s).astype(np.int16)
        bb = (hi - lo) / IN
        payload.append(dict(pid=p.pid, name=p.name, group=p.group, color=p.color, material=p.material,
                            process=p.process, notes=p.notes, file=p.pid.lower(), bbox=bb.round(2).tolist(),
                            s=s.tolist(), o=o.tolist(),
                            v=base64.b64encode(q.tobytes()).decode(), i=base64.b64encode(t.astype(np.uint32).tobytes()).decode()))
    limits = {}
    pstep = 2.5
    if verification:
        limits = {f"{float(k):g}": v for k, v in verification["summary"]["roll_limits"].items()}
    kin = dict(Cx=d.C_x, Cz=d.C_z, e=d.e, L=d.L, delta=d.carriage_delta, pmin=d.pitch_min, pmax=d.pitch_max,
               rmin=d.roll_min, rmax=d.roll_max)
    data = dict(parts=payload, kin=kin, limits=limits, pstep=pstep)
    html = HTML.replace("__DATA__", json.dumps(data, separators=(",", ":")))
    out = out_dir / "motion_viewer.html"
    out.write_text(html, encoding="utf-8")
    return out


if __name__ == "__main__":
    od = Path(__file__).resolve().parent.parent / "output"
    od.mkdir(exist_ok=True)
    vf = od / "verification.json"
    ver = json.loads(vf.read_text()) if vf.exists() else None
    p = build(od, ver)
    print(p, round(p.stat().st_size / 1e6, 2), "MB")
