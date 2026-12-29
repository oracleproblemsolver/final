"use client";
// [디자인 패턴] 상태(State) + 전략(Strategy) + 옵저버(Observer)
//   게임 상태기(조준 → 판정 → 결과)가 State, 판정값→연출(색·점수)이 Strategy,
//   requestAnimationFrame 루프가 상태를 구독해 화면을 다시 그리는 게 Observer.
//   WebGL 로 달(0점)·잔상 순환·참값·구간 밴드를 프래그먼트 셰이더 한 장으로 그린다.
//   게임 규칙 = 판정틀: 떠다니는 참값을 구간 [L,U] 에 가둬 참(안)·거짓(밖)·미결(경계)로 가린다.
import { useEffect, useRef, useState } from "react";
import s from "./미니게임.module.css";

const 정점셰이더 = `
attribute vec2 p; void main(){ gl_Position = vec4(p, 0.0, 1.0); }`;

// 프래그먼트: 모든 걸 절차적으로 그린다 (uniform: 시간·구간 L/U·참값·판정·해상도)
const 조각셰이더 = `
precision highp float;
uniform vec2 res; uniform float t; uniform float L; uniform float U; uniform float truth; uniform float verdict;
float h(vec2 v){ return fract(sin(dot(v, vec2(41.3, 289.1))) * 43758.5453); }
float disc(vec2 p, vec2 c, float r){ return smoothstep(r, r*0.6, length(p - c)); }
void main(){
  vec2 uv = gl_FragCoord.xy / res.xy;         // 0..1
  vec2 px = gl_FragCoord.xy;
  float W = res.x, H = res.y;
  // 밤하늘 그라데이션
  vec3 col = mix(vec3(0.04,0.05,0.11), vec3(0.09,0.11,0.22), uv.y);
  // 잔상 — 달 둘레를 도는 별 (순환 우주)
  vec2 moon = vec2(0.5*W, 0.17*H); float mr = 0.085*H;
  for(int i=0;i<36;i++){
    float fi = float(i);
    float ang = h(vec2(fi,1.0))*6.2831 + t*(0.06 + h(vec2(fi,2.0))*0.12);
    float rad = (0.18 + h(vec2(fi,3.0))*0.72) * min(W,H)*0.52;
    vec2 sp = moon + vec2(cos(ang), sin(ang))*rad;
    float tw = 0.5 + 0.5*sin(t*2.0 + fi);
    col += vec3(0.5,0.6,0.9) * disc(px, sp, 1.6+tw*1.2) * (0.18+0.22*tw);
  }
  // 값 축
  float axisY = 0.52*H; float mL = 0.10*W, mR = 0.90*W;
  float lx = mix(mL,mR,L), ux = mix(mL,mR,U), tx = mix(mL,mR,truth);
  float onAxis = smoothstep(2.0,0.0,abs(px.y-axisY)) * step(mL-4.0,px.x) * step(px.x,mR+4.0);
  col += vec3(0.30,0.36,0.48)*onAxis;
  // 구간 밴드 [L,U]
  vec3 band = verdict<0.5 ? vec3(0.18,0.55,0.95) : (verdict<1.5 ? vec3(0.13,0.72,0.42) : (verdict<2.5 ? vec3(0.92,0.26,0.30) : vec3(0.92,0.75,0.18)));
  float inX = step(lx,px.x)*step(px.x,ux);
  float inY = smoothstep(0.075*H,0.0,abs(px.y-axisY));
  col += band * inX * inY * 0.33;
  // 괄호 L·U
  col += band * smoothstep(3.0,0.0,abs(px.x-lx)) * smoothstep(0.085*H,0.0,abs(px.y-axisY));
  col += band * smoothstep(3.0,0.0,abs(px.x-ux)) * smoothstep(0.085*H,0.0,abs(px.y-axisY));
  // 참값 — 맥동하는 밝은 점
  float pulse = 0.6+0.4*sin(t*6.0);
  col += vec3(1.0,0.95,0.7) * disc(px, vec2(tx,axisY), 5.0+pulse*4.0) * (0.8+pulse*0.5);
  col += vec3(1.0,0.9,0.6) * disc(px, vec2(tx,axisY), 16.0) * 0.25;
  // 달 (0점) — 글로우 + 원반
  col += vec3(0.75,0.82,1.0) * disc(px, moon, mr*2.4) * 0.22;
  float md = disc(px, moon, mr);
  vec3 moonc = mix(vec3(0.86,0.90,1.0), vec3(0.70,0.76,0.95), h(px*0.04));
  col = mix(col, moonc, md);
  // 판정 섬광
  if(verdict>0.5){ col += band * 0.10; }
  gl_FragColor = vec4(col, 1.0);
}`;

function 만들기(gl, 종류, 소스) {
  const sh = gl.createShader(종류); gl.shaderSource(sh, 소스); gl.compileShader(sh);
  if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(sh));
  return sh;
}

// 전략: 판정값 → 숫자 코드(셰이더)·점수·라벨
function 평가(truth, L, U) {
  const 폭 = U - L, eps = 0.02;
  if (truth < L - eps || truth > U + eps) return { 코드: 2, 판정: "거짓", 점수: 0, 말: "구간 밖 — 반례" };
  if (Math.abs(truth - L) <= eps || Math.abs(truth - U) <= eps) return { 코드: 3, 판정: "미결", 점수: 20, 말: "경계에 걸침" };
  return { 코드: 1, 판정: "참", 점수: Math.max(10, Math.round(120 * (1 - 폭))), 말: `구간 안 — 좁힐수록 고득점 (폭 ${(폭 * 100).toFixed(0)}%)` };
}

export default function 미니게임() {
  const 캔 = useRef(null);
  const 상태 = useRef({ L: 0.4, U: 0.6, truth: 0.5, phase: 0, speed: 0.5, verdict: 0, 잠금: 0 });
  const [점수, 점수놓기] = useState(0);
  const [라운드, 라운드놓기] = useState(1);
  const [목숨, 목숨놓기] = useState(3);
  const [끝, 끝놓기] = useState(false);
  const [알림, 알림놓기] = useState("참값을 구간에 가두고 판정하라");

  // 입력: 구간 이동/폭 조절
  function 움직(d) { const g = 상태.current; const w = g.U - g.L; let c = (g.L + g.U) / 2 + d; c = Math.min(1 - w / 2, Math.max(w / 2, c)); g.L = c - w / 2; g.U = c + w / 2; }
  function 폭조절(d) { const g = 상태.current; const w = Math.min(0.9, Math.max(0.04, (g.U - g.L) + d)); const c = (g.L + g.U) / 2; g.L = Math.max(0, c - w / 2); g.U = Math.min(1, c + w / 2); }

  function 판정() {
    const g = 상태.current; if (g.잠금 > 0) return;
    const r = 평가(g.truth, g.L, g.U);
    g.verdict = r.코드; g.잠금 = 45;
    알림놓기(`${r.판정} — ${r.말}`);
    if (r.코드 === 2) {
      목숨놓기((m) => { const n = m - 1; if (n <= 0) 끝놓기(true); return n; });
    } else {
      점수놓기((p) => p + r.점수);
      라운드놓기((n) => n + 1);
      g.speed = Math.min(1.8, g.speed + 0.12);
    }
    g.phase = Math.random() * 6.28;
  }

  function 다시() { 상태.current = { L: 0.4, U: 0.6, truth: 0.5, phase: 0, speed: 0.5, verdict: 0, 잠금: 0 }; 점수놓기(0); 라운드놓기(1); 목숨놓기(3); 끝놓기(false); 알림놓기("참값을 구간에 가두고 판정하라"); }

  useEffect(() => {
    const cv = 캔.current; const gl = cv.getContext("webgl"); if (!gl) { 알림놓기("이 브라우저는 WebGL 을 지원하지 않습니다"); return; }
    const prog = gl.createProgram();
    gl.attachShader(prog, 만들기(gl, gl.VERTEX_SHADER, 정점셰이더));
    gl.attachShader(prog, 만들기(gl, gl.FRAGMENT_SHADER, 조각셰이더));
    gl.linkProgram(prog); gl.useProgram(prog);
    const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, "p"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    const U = (n) => gl.getUniformLocation(prog, n);
    const uRes = U("res"), uT = U("t"), uL = U("L"), uU = U("U"), uTruth = U("truth"), uV = U("verdict");

    function 맞춤() { const d = Math.min(window.devicePixelRatio || 1, 2); const w = cv.clientWidth, h = cv.clientHeight; cv.width = w * d; cv.height = h * d; gl.viewport(0, 0, cv.width, cv.height); }
    맞춤(); window.addEventListener("resize", 맞춤);

    let raf, 시작 = performance.now();
    function 프레임(now) {
      const t = (now - 시작) / 1000; const g = 상태.current;
      if (g.잠금 <= 0) g.truth = 0.5 + 0.42 * Math.sin(t * g.speed + g.phase);
      else { g.잠금 -= 1; if (g.잠금 === 0) g.verdict = 0; }
      gl.uniform2f(uRes, cv.width, cv.height); gl.uniform1f(uT, t);
      gl.uniform1f(uL, g.L); gl.uniform1f(uU, g.U); gl.uniform1f(uTruth, g.truth); gl.uniform1f(uV, g.verdict);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      raf = requestAnimationFrame(프레임);
    }
    raf = requestAnimationFrame(프레임);

    function 키(e) {
      if (끝) return;
      if (e.key === "ArrowLeft") { 움직(-0.02); e.preventDefault(); }
      else if (e.key === "ArrowRight") { 움직(0.02); e.preventDefault(); }
      else if (e.key === "ArrowUp") { 폭조절(-0.02); e.preventDefault(); }
      else if (e.key === "ArrowDown") { 폭조절(0.02); e.preventDefault(); }
      else if (e.key === " " || e.key === "Enter") { 판정(); e.preventDefault(); }
    }
    window.addEventListener("keydown", 키);
    return () => { cancelAnimationFrame(raf); window.removeEventListener("resize", 맞춤); window.removeEventListener("keydown", 키); };
  }, [끝]);

  return (
    <div className={s.틀}>
      <div className={s.hud}>
        <span><b>점수</b> {점수}</span>
        <span><b>라운드</b> {라운드}</span>
        <span><b>목숨</b> {"◆".repeat(목숨) || "—"}</span>
      </div>
      <div className={s.무대}>
        <canvas ref={캔} className={s.캔} />
        <div className={s.알림}>{알림}</div>
        {끝 && (
          <div className={s.끝판}>
            <h3>게임 끝</h3>
            <p>최종 점수 {점수} · 라운드 {라운드}</p>
            <button className={s.주버튼} onClick={다시}>다시 하기</button>
          </div>
        )}
      </div>
      <div className={s.조작}>
        <button onClick={() => 움직(-0.03)} aria-label="왼쪽">◀</button>
        <button onClick={() => 폭조절(-0.03)} aria-label="좁게">좁게</button>
        <button className={s.주버튼} onClick={판정} disabled={끝}>판정</button>
        <button onClick={() => 폭조절(0.03)} aria-label="넓게">넓게</button>
        <button onClick={() => 움직(0.03)} aria-label="오른쪽">▶</button>
      </div>
      <p className={s.도움}>← → 구간 이동 · ↑ ↓ 폭 조절 · Space 판정 — 참값을 좁은 구간에 가둘수록 고득점, 구간 밖이면 반례(목숨 −1), 경계는 미결.</p>
    </div>
  );
}
