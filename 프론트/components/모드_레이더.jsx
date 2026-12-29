"use client";
// 모드 ④ AR 레이더 (하드웨어/포켓몬 GO 느낌). 카메라 배경 + 레이더 스윕 + 라이다 스캔 HUD.
//   주변 방위에 '판정 대상'(참/거짓/미결 신호)이 뜬다. 기기를 돌려(나침반) 레티클에 맞추고 포획(판정)한다.
//   센서: getUserMedia(카메라) · DeviceOrientation(나침반). 없으면 데모 모드로 합성 배경 + 드래그 조준.
//   패턴: 상태(센서/조준 상태기)·전략(신호 종류→판정)·옵저버(RAF + 센서 이벤트).
import { useEffect, useRef, useState } from "react";
import { 위치구독, 방위거리, 진동 } from "@/lib/브릿지";
import { 소리 } from "@/lib/소리";
import { 도감추가 } from "@/lib/도감";
import s from "./모드.module.css";

const 종류 = [
  { t: "참", 색: "#4ade80", 점: 60 },
  { t: "거짓", 색: "#f87171", 점: 40 },
  { t: "미결", 색: "#fde047", 점: 25 },
];
const FOV = 46;      // 화면 시야각(도)
const 사정 = 150;    // 신호 사정거리(m) — dist=1 에 해당

function 랜덤종류(){ return 종류[Math.floor(Math.random()*종류.length)]; }
function 신호(){ return { bearing: Math.random()*360, dist: 0.3+Math.random()*0.65, ...랜덤종류(), 스캔: 0 }; }
// 실제 GPS 좌표 둘레에 신호를 뿌린다 (20~130m)
function 신호지오(lat, lon){ const θ=Math.random()*2*Math.PI, dm=20+Math.random()*110;
  const dLat=dm*Math.cos(θ)/111320, dLon=dm*Math.sin(θ)/(111320*Math.cos(lat*Math.PI/180));
  return { lat: lat+dLat, lon: lon+dLon, bearing:0, dist:0.5, ...랜덤종류(), 스캔:0 }; }
function 정규(a){ a=((a+180)%360+360)%360-180; return a; }

export default function 모드레이더({ 점수올림, 알림놓기 }) {
  const 랩=useRef(null); const 캔=useRef(null); const 비디오=useRef(null);
  const g=useRef({ heading:0, blips:Array.from({length:6},신호), 조준:null, flash:0, flashc:"#67e8f9", user:{lat:null,lon:null} });
  const [센서,센서놓기]=useState("데모");  // 데모 | 켜짐
  const [조준중,조준중놓기]=useState(false);

  async function 센서켜기(){
    try {
      if (navigator.mediaDevices?.getUserMedia) {
        const st = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
        if (비디오.current) { 비디오.current.srcObject = st; await 비디오.current.play().catch(()=>{}); }
      }
    } catch { /* 카메라 거부 — 합성 배경 유지 */ }
    try {
      const D = typeof DeviceOrientationEvent !== "undefined" ? DeviceOrientationEvent : null;
      if (D && typeof D.requestPermission === "function") { const p = await D.requestPermission(); if (p !== "granted") throw 0; }
    } catch { /* 방위 거부 — 드래그 조준 유지 */ }
    try { 소리.스캔(); } catch {}   // 제스처에서 오디오 잠금 해제
    센서놓기("켜짐"); 알림놓기("센서 켜짐 — 기기를 돌려 신호를 레티클에 맞춰라");
  }

  function 포획(){ const x=g.current; if(!x.조준) { 알림놓기("조준된 신호가 없다 — 레티클에 맞춰라"); return; }
    const b=x.조준; x.flash=24; x.flashc=b.색;
    진동(60); 소리.포획(b.t); 도감추가(b.t, { 거리: Math.round(b.dist*사정) });
    알림놓기(`포획 — ${b.t} 신호 판정 (+${b.점}) · 도감 기록`); 점수올림(b.점);
    const 지오 = x.user.lat!=null; const i=x.blips.indexOf(b);
    if(i>=0) x.blips.splice(i,1, 지오? 신호지오(x.user.lat,x.user.lon) : 신호());
    x.조준=null; 조준중놓기(false);
  }

  useEffect(()=>{ const cv=캔.current, c=cv.getContext("2d"); const host=랩.current; const H=380;
    function fit(){ const d=Math.min(devicePixelRatio,2); cv.width=cv.clientWidth*d; cv.height=H*d; c.setTransform(d,0,0,d,0,0); } fit(); window.addEventListener("resize",fit);
    // 위치·방위 구독 — 네이티브 앱이면 네이티브 센서, 아니면 geolocation + 나침반
    const 해지 = 위치구독(({lat,lon,heading})=>{ const x=g.current; if(heading!=null) x.heading=heading;
      if(lat!=null){ if(x.user.lat==null){ x.blips=Array.from({length:6},()=>신호지오(lat,lon)); 알림놓기("위치 획득 — 주변에 신호를 스폰했다"); } x.user.lat=lat; x.user.lon=lon; } });
    // 데모: 드래그/버튼으로 heading
    let drag=null;
    function dn(e){ drag=(e.touches?e.touches[0].clientX:e.clientX); }
    function mv(e){ if(drag==null) return; const x=(e.touches?e.touches[0].clientX:e.clientX); g.current.heading=(g.current.heading-(x-drag)*0.4+360)%360; drag=x; }
    function up(){ drag=null; }
    cv.addEventListener("mousedown",dn); window.addEventListener("mousemove",mv); window.addEventListener("mouseup",up);
    cv.addEventListener("touchstart",dn,{passive:true}); window.addEventListener("touchmove",mv,{passive:true}); window.addEventListener("touchend",up);

    let raf,last=performance.now(), scan=0;
    function fr(now){ const dt=Math.min(0.05,(now-last)/1000); last=now; const x=g.current; const W=cv.clientWidth;
      scan=(scan+dt*0.6)%1; const 스캔y=scan*H;
      const hasCam = 비디오.current && 비디오.current.srcObject && 비디오.current.readyState>=2;
      // 배경 (카메라 없으면 합성)
      if(!hasCam){ const gr=c.createLinearGradient(0,0,0,H); gr.addColorStop(0,"#07120f"); gr.addColorStop(1,"#0a1a1e"); c.fillStyle=gr; c.fillRect(0,0,W,H);
        c.strokeStyle="rgba(45,212,191,.10)"; c.lineWidth=1; const off=(x.heading*2)%40;
        for(let gx=-off;gx<W;gx+=40){ c.beginPath(); c.moveTo(gx,0); c.lineTo(gx,H); c.stroke(); }
        for(let gy=0;gy<H;gy+=40){ c.beginPath(); c.moveTo(0,gy); c.lineTo(W,gy); c.stroke(); }
      } else { c.clearRect(0,0,W,H); }
      // 라이다 스캔라인
      const sg=c.createLinearGradient(0,스캔y-30,0,스캔y+30); sg.addColorStop(0,"rgba(103,232,249,0)"); sg.addColorStop(0.5,"rgba(103,232,249,.35)"); sg.addColorStop(1,"rgba(103,232,249,0)");
      c.fillStyle=sg; c.fillRect(0,스캔y-30,W,60); c.fillStyle="rgba(165,243,252,.6)"; c.fillRect(0,스캔y,W,1.2);
      // 점 구름(라이다) — 스캔라인 근처만 밝게
      for(let i=0;i<70;i++){ const px=(i*73%W), py=((i*149)%H); const near=1-Math.min(1,Math.abs(py-스캔y)/50); if(near<=0) continue; c.fillStyle=`rgba(94,234,212,${0.1+0.4*near})`; c.fillRect(px,py,2,2); }
      const cx=W/2, cy=H/2;
      // 신호 배치 + 조준
      let best=null,bestd=1e9;
      for(const b of x.blips){ if(b.lat!=null && x.user.lat!=null){ const r=방위거리(x.user.lat,x.user.lon,b.lat,b.lon); b.bearing=r.방위; b.dist=Math.max(0.1,Math.min(1,r.거리/사정)); }
        const rel=정규(b.bearing-x.heading); if(Math.abs(rel)>FOV) continue;
        const sx=cx+(rel/FOV)*(W*0.5-30); const sy=cy+ (b.dist-0.6)*H*0.5; const r=10+(1-b.dist)*14;
        b.스캔=Math.max(b.스캔, 1-Math.min(1,Math.abs(sy-스캔y)/40));
        // 글로우
        const gg=c.createRadialGradient(sx,sy,0,sx,sy,r*2.4); gg.addColorStop(0,b.색+"cc"); gg.addColorStop(1,b.색+"00"); c.fillStyle=gg; c.beginPath(); c.arc(sx,sy,r*2.4,0,7); c.fill();
        c.strokeStyle=b.색; c.lineWidth=2; c.beginPath(); c.arc(sx,sy,r,0,7); c.stroke();
        c.fillStyle=b.색; c.font="bold 12px system-ui"; c.textAlign="center"; c.fillText(b.t, sx, sy-r-6);
        const d=Math.abs(rel)+Math.abs(sx-cx)*0.01; if(d<bestd && Math.abs(rel)<10){ bestd=d; best={b,sx,sy,r}; } }
      x.조준 = best? best.b : null;
      // 레티클(하드웨어 HUD)
      const 맞춤 = !!best; const rc = 맞춤 ? (best.b.색) : "#67e8f9";
      c.strokeStyle=rc; c.lineWidth=2;
      [38,26].forEach(rr=>{ c.globalAlpha=rr===26?1:0.5; c.beginPath(); c.arc(cx,cy,rr,0,7); c.stroke(); }); c.globalAlpha=1;
      c.beginPath(); c.moveTo(cx-48,cy); c.lineTo(cx-20,cy); c.moveTo(cx+20,cy); c.lineTo(cx+48,cy); c.moveTo(cx,cy-48); c.lineTo(cx,cy-20); c.moveTo(cx,cy+20); c.lineTo(cx,cy+48); c.stroke();
      // 코너 브래킷
      c.strokeStyle="rgba(103,232,249,.5)"; const m=14,L=22; [[m,m,1,1],[W-m,m,-1,1],[m,H-m,1,-1],[W-m,H-m,-1,-1]].forEach(([bx,by,dx,dy])=>{ c.beginPath(); c.moveTo(bx,by+dy*L); c.lineTo(bx,by); c.lineTo(bx+dx*L,by); c.stroke(); });
      // 레이더 미니맵(좌하단)
      const R=46, ox=R+18, oy=H-R-18; c.fillStyle="rgba(5,20,20,.6)"; c.beginPath(); c.arc(ox,oy,R,0,7); c.fill(); c.strokeStyle="rgba(94,234,212,.4)"; c.stroke();
      c.beginPath(); c.moveTo(ox,oy); c.lineTo(ox,oy-R); c.stroke();
      const sweep=(now/1000*1.4)%(Math.PI*2); c.strokeStyle="rgba(94,234,212,.7)"; c.beginPath(); c.moveTo(ox,oy); c.lineTo(ox+Math.sin(sweep)*R,oy-Math.cos(sweep)*R); c.stroke();
      for(const b of x.blips){ const rel=정규(b.bearing-x.heading)*Math.PI/180; const rr=b.dist*R*0.9; c.fillStyle=b.색; c.beginPath(); c.arc(ox+Math.sin(rel)*rr, oy-Math.cos(rel)*rr, 3,0,7); c.fill(); }
      // 포획 섬광
      if(x.flash>0){ x.flash--; c.fillStyle=x.flashc+Math.floor(x.flash/24*80).toString(16).padStart(2,"0"); c.fillRect(0,0,W,H); }
      조준중놓기(맞춤);
      raf=requestAnimationFrame(fr); } raf=requestAnimationFrame(fr);
    function key(e){ if(e.key==="ArrowLeft"){g.current.heading=(g.current.heading-4+360)%360; e.preventDefault();} else if(e.key==="ArrowRight"){g.current.heading=(g.current.heading+4)%360; e.preventDefault();} else if(e.key===" "||e.key==="Enter"){포획(); e.preventDefault();} }
    window.addEventListener("keydown",key);
    return ()=>{ cancelAnimationFrame(raf); window.removeEventListener("resize",fit); 해지 && 해지(); window.removeEventListener("keydown",key);
      cv.removeEventListener("mousedown",dn); window.removeEventListener("mousemove",mv); window.removeEventListener("mouseup",up); cv.removeEventListener("touchstart",dn); window.removeEventListener("touchmove",mv); window.removeEventListener("touchend",up);
      const v=비디오.current; if(v&&v.srcObject){ v.srcObject.getTracks().forEach(t=>t.stop()); } };
  },[]);

  return (
    <div>
      <div ref={랩} className={`${s.무대} ${s.레이더무대}`}>
        <video ref={비디오} className={s.비디오} playsInline muted />
        <canvas ref={캔} className={s.캔} style={{height:380,position:"relative",zIndex:2,background:"transparent"}} />
        {센서==="데모" && <button className={s.센서버튼} onClick={센서켜기}>📷 카메라·센서 켜기</button>}
        <div className={s.모드태그}>{센서==="켜짐"?"AR · 센서":"데모 · 드래그로 회전"}</div>
      </div>
      <div className={s.조작}>
        <button onClick={()=>{g.current.heading=(g.current.heading-6+360)%360;}}>◀ 돌기</button>
        <button className={s.주버튼} onClick={포획} disabled={!조준중}>{조준중?"포획!":"조준 중…"}</button>
        <button onClick={()=>{g.current.heading=(g.current.heading+6)%360;}}>돌기 ▶</button>
      </div>
      <p className={s.도움}>기기를 돌리거나 화면을 드래그해 신호를 가운데 레티클에 맞추고 <b>포획</b>(Space). 참·거짓·미결 신호를 센서로 사냥한다 — 판정틀의 하드웨어 버전.</p>
    </div>
  );
}
