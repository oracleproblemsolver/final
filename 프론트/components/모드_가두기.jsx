"use client";
// 모드 ① 구간에 가두기 (WebGL 2D). 떠다니는 참값을 구간 [L,U] 에 가두고 판정 → 참·거짓·미결.
//   패턴: 상태(게임 상태기)·전략(판정→연출/기분)·옵저버(RAF 루프). 판정틀 그대로.
import { useEffect, useRef, useState } from "react";
import 캐릭터 from "./캐릭터";
import s from "./모드.module.css";

const 정점셰이더 = `attribute vec2 p; void main(){ gl_Position = vec4(p,0.0,1.0); }`;
const 조각셰이더 = `
precision highp float;
uniform vec2 res; uniform float t; uniform float L; uniform float U; uniform float truth; uniform float verdict;
float h(vec2 v){ return fract(sin(dot(v, vec2(41.3,289.1)))*43758.5453); }
float disc(vec2 p, vec2 c, float r){ return smoothstep(r, r*0.6, length(p-c)); }
void main(){
  vec2 uv = gl_FragCoord.xy/res.xy; vec2 px = gl_FragCoord.xy; float W=res.x,H=res.y;
  vec3 col = mix(vec3(0.05,0.06,0.14), vec3(0.10,0.13,0.26), uv.y);
  col += vec3(0.12,0.10,0.22) * pow(1.0-abs(uv.x-0.5)*2.0, 2.0) * 0.4;
  vec2 moon = vec2(0.5*W, 0.17*H); float mr = 0.08*H;
  for(int i=0;i<40;i++){ float fi=float(i);
    float ang=h(vec2(fi,1.0))*6.2831 + t*(0.05+h(vec2(fi,2.0))*0.12);
    float rad=(0.16+h(vec2(fi,3.0))*0.76)*min(W,H)*0.55;
    vec2 sp=moon+vec2(cos(ang),sin(ang))*rad; float tw=0.5+0.5*sin(t*2.0+fi);
    col+=vec3(0.55,0.65,0.95)*disc(px,sp,1.5+tw*1.3)*(0.16+0.22*tw); }
  float axisY=0.52*H, mL=0.10*W, mR=0.90*W;
  float lx=mix(mL,mR,L), ux=mix(mL,mR,U), tx=mix(mL,mR,truth);
  float onAxis=smoothstep(2.0,0.0,abs(px.y-axisY))*step(mL-4.0,px.x)*step(px.x,mR+4.0);
  col+=vec3(0.30,0.36,0.50)*onAxis;
  vec3 band = verdict<0.5?vec3(0.20,0.58,0.98):(verdict<1.5?vec3(0.15,0.78,0.45):(verdict<2.5?vec3(0.96,0.28,0.33):vec3(0.96,0.78,0.20)));
  float inX=step(lx,px.x)*step(px.x,ux), inY=smoothstep(0.075*H,0.0,abs(px.y-axisY));
  col+=band*inX*inY*0.34;
  col+=band*smoothstep(3.0,0.0,abs(px.x-lx))*smoothstep(0.085*H,0.0,abs(px.y-axisY));
  col+=band*smoothstep(3.0,0.0,abs(px.x-ux))*smoothstep(0.085*H,0.0,abs(px.y-axisY));
  float pulse=0.6+0.4*sin(t*6.0);
  col+=vec3(1.0,0.95,0.7)*disc(px,vec2(tx,axisY),5.0+pulse*4.0)*(0.85+pulse*0.5);
  col+=vec3(1.0,0.9,0.6)*disc(px,vec2(tx,axisY),18.0)*0.22;
  col+=vec3(0.78,0.85,1.0)*disc(px,moon,mr*2.6)*0.22;
  float md=disc(px,moon,mr); col=mix(col, mix(vec3(0.88,0.92,1.0),vec3(0.72,0.78,0.97),h(px*0.04)), md);
  if(verdict>0.5) col+=band*0.12;
  gl_FragColor=vec4(col,1.0);
}`;

function 만들기(gl, k, src){ const sh=gl.createShader(k); gl.shaderSource(sh,src); gl.compileShader(sh); if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(sh)); return sh; }
function 평가(truth,L,U){ const 폭=U-L, e=0.02;
  if(truth<L-e||truth>U+e) return {코드:2,판정:"거짓",기분:"거짓",점수:0,말:"구간 밖 — 반례"};
  if(Math.abs(truth-L)<=e||Math.abs(truth-U)<=e) return {코드:3,판정:"미결",기분:"미결",점수:20,말:"경계에 걸침"};
  return {코드:1,판정:"참",기분:"참",점수:Math.max(10,Math.round(120*(1-폭))),말:`구간 안 — 폭 ${(폭*100).toFixed(0)}%`}; }

export default function 모드가두기({ 점수올림, 알림놓기 }) {
  const 캔=useRef(null);
  const g=useRef({L:0.4,U:0.6,truth:0.5,phase:0,speed:0.5,verdict:0,잠금:0});
  const [기분,기분놓기]=useState("기본"); const [목숨,목숨놓기]=useState(3); const [끝,끝놓기]=useState(false);
  function 움직(d){ const x=g.current,w=x.U-x.L; let c=(x.L+x.U)/2+d; c=Math.min(1-w/2,Math.max(w/2,c)); x.L=c-w/2; x.U=c+w/2; }
  function 폭조절(d){ const x=g.current,w=Math.min(0.9,Math.max(0.04,(x.U-x.L)+d)),c=(x.L+x.U)/2; x.L=Math.max(0,c-w/2); x.U=Math.min(1,c+w/2); }
  function 판정(){ const x=g.current; if(x.잠금>0||끝) return; const r=평가(x.truth,x.L,x.U); x.verdict=r.코드; x.잠금=45; 기분놓기(r.기분); 알림놓기(`${r.판정} — ${r.말}`);
    if(r.코드===2){ 목숨놓기(m=>{const n=m-1; if(n<=0){끝놓기(true); 알림놓기("게임 끝 — 다시 하기를 눌러라");} return n;}); }
    else { 점수올림(r.점수); x.speed=Math.min(1.8,x.speed+0.12); }
    x.phase=Math.random()*6.28; }
  function 다시(){ g.current={L:0.4,U:0.6,truth:0.5,phase:0,speed:0.5,verdict:0,잠금:0}; 목숨놓기(3); 끝놓기(false); 기분놓기("기본"); 알림놓기("참값을 구간에 가두고 판정하라"); }

  useEffect(()=>{ const cv=캔.current, gl=cv.getContext("webgl"); if(!gl){알림놓기("WebGL 미지원 브라우저"); return;}
    const pr=gl.createProgram(); gl.attachShader(pr,만들기(gl,gl.VERTEX_SHADER,정점셰이더)); gl.attachShader(pr,만들기(gl,gl.FRAGMENT_SHADER,조각셰이더)); gl.linkProgram(pr); gl.useProgram(pr);
    const b=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,b); gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);
    const lo=gl.getAttribLocation(pr,"p"); gl.enableVertexAttribArray(lo); gl.vertexAttribPointer(lo,2,gl.FLOAT,false,0,0);
    const U=n=>gl.getUniformLocation(pr,n); const uRes=U("res"),uT=U("t"),uL=U("L"),uU=U("U"),uTr=U("truth"),uV=U("verdict");
    function fit(){ const d=Math.min(window.devicePixelRatio||1,2),w=cv.clientWidth,h=cv.clientHeight; cv.width=w*d; cv.height=h*d; gl.viewport(0,0,cv.width,cv.height); } fit(); window.addEventListener("resize",fit);
    let raf,t0=performance.now();
    function fr(now){ const t=(now-t0)/1000,x=g.current; if(x.잠금<=0&&!끝) x.truth=0.5+0.42*Math.sin(t*x.speed+x.phase); else if(x.잠금>0){x.잠금--; if(x.잠금===0){x.verdict=0; 기분놓기("기본");}}
      gl.uniform2f(uRes,cv.width,cv.height); gl.uniform1f(uT,t); gl.uniform1f(uL,x.L); gl.uniform1f(uU,x.U); gl.uniform1f(uTr,x.truth); gl.uniform1f(uV,x.verdict);
      gl.drawArrays(gl.TRIANGLE_STRIP,0,4); raf=requestAnimationFrame(fr); } raf=requestAnimationFrame(fr);
    function key(e){ if(["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"," "].includes(e.key)) e.preventDefault();
      if(e.key==="ArrowLeft")움직(-0.02); else if(e.key==="ArrowRight")움직(0.02); else if(e.key==="ArrowUp")폭조절(-0.02); else if(e.key==="ArrowDown")폭조절(0.02); else if(e.key===" "||e.key==="Enter")판정(); }
    window.addEventListener("keydown",key);
    return ()=>{ cancelAnimationFrame(raf); window.removeEventListener("resize",fit); window.removeEventListener("keydown",key); };
  },[끝]);

  return (
    <div>
      <div className={s.무대}>
        <canvas ref={캔} className={s.캔} />
        <div className={s.캐릭}><캐릭터 기분={기분} 크기={74} /></div>
        <div className={s.목숨}>{"◆".repeat(목숨)}{"◇".repeat(3-목숨)}</div>
        {끝 && <div className={s.끝판}><h3>게임 끝</h3><button className={s.주버튼} onClick={다시}>다시 하기</button></div>}
      </div>
      <div className={s.조작}>
        <button onClick={()=>움직(-0.03)}>◀</button>
        <button onClick={()=>폭조절(-0.03)}>좁게</button>
        <button className={s.주버튼} onClick={판정} disabled={끝}>판정</button>
        <button onClick={()=>폭조절(0.03)}>넓게</button>
        <button onClick={()=>움직(0.03)}>▶</button>
      </div>
      <p className={s.도움}>← → 이동 · ↑ ↓ 폭 · Space 판정 — 좁게 가둘수록 고득점, 밖이면 반례(목숨 −1), 경계는 미결.</p>
    </div>
  );
}
