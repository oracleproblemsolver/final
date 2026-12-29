"use client";
// 모드 ③ 넘침 벽 (2D 캔버스 클라이머). 순환의 탑을 오른다. 165층 int32 벽·407층 double 벽에서 막히면
//   '두 자리 분해' 로 돌파한다 (반례를 고쳐 증명으로). 패턴: 상태(오름 상태기)·옵저버(RAF).
import { useEffect, useRef, useState } from "react";
import 캐릭터 from "./캐릭터";
import s from "./모드.module.css";

const 벽들 = [{ 층: 165, 이름: "int32 벽 (2³¹)" }, { 층: 407, 이름: "double 벽 (2⁵³)" }];
const 최대층 = 600;

export default function 모드넘침({ 점수올림, 알림놓기 }) {
  const 캔=useRef(null); const g=useRef({ 층:1, 속도:14, 막힌벽:null, 깬벽:new Set(), 끝:false });
  const [기분,기분놓기]=useState("기본"); const [층표시,층표시놓기]=useState(1); const [막힘,막힘놓기]=useState(false);

  function 분해(){ const x=g.current; if(!x.막힌벽) return; x.깬벽.add(x.막힌벽.층); 점수올림(150); 기분놓기("참"); 알림놓기(`${x.막힌벽.이름} 돌파 — 두 자리 분해로 넘침 없이 정확히`); x.막힌벽=null; 막힘놓기(false); setTimeout(()=>기분놓기("기본"),900); }
  function 다시(){ g.current={층:1,속도:14,막힌벽:null,깬벽:new Set(),끝:false}; 층표시놓기(1); 막힘놓기(false); 기분놓기("기본"); 알림놓기("오르다 벽을 만나면 '두 자리 분해'"); }

  useEffect(()=>{ const cv=캔.current, c=cv.getContext("2d");
    function fit(){ const d=Math.min(devicePixelRatio,2); cv.width=cv.clientWidth*d; cv.height=360*d; c.setTransform(d,0,0,d,0,0); } fit(); window.addEventListener("resize",fit);
    const 별=Array.from({length:60},()=>({x:Math.random(),y:Math.random(),r:Math.random()*1.4+0.3}));
    let raf,last=performance.now();
    function 누적(L){ // 누적 경험치 근사(로그 스케일 표시용)
      return L<=100 ? 15*Math.pow(L,2.6)*L/3.6 : 1e8*Math.pow(1.065,L-100); }
    function fr(now){ const dt=Math.min(0.05,(now-last)/1000); last=now; const x=g.current; const W=cv.clientWidth,H=360;
      if(!x.끝 && !x.막힌벽){ x.층+=x.속도*dt;
        for(const w of 벽들){ if(!x.깬벽.has(w.층) && x.층>=w.층){ x.층=w.층; x.막힌벽=w; 막힘놓기(true); 기분놓기("거짓"); 알림놓기(`${w.이름} — 누적이 자료형을 넘겼다 (반례). '두 자리 분해' 로 돌파`); break; } }
        if(x.층>=최대층){ x.층=최대층; x.끝=true; 점수올림(300); 기분놓기("참"); 알림놓기("정상 도달 — 순환의 탑 완주"); }
      }
      층표시놓기(Math.floor(x.층));
      // 배경
      const grd=c.createLinearGradient(0,0,0,H); grd.addColorStop(0,"#0b1026"); grd.addColorStop(1,"#141a38"); c.fillStyle=grd; c.fillRect(0,0,W,H);
      const cam=x.층; // 카메라가 따라 오름
      for(const st of 별){ c.globalAlpha=0.5+0.5*Math.sin((cam*0.1+st.y*10)); c.fillStyle="#9fb3ff"; c.beginPath(); c.arc(st.x*W,((st.y*H+cam*4)%H),st.r,0,7); c.fill(); } c.globalAlpha=1;
      // 탑 기둥 + 눈금 (현재 층 주변)
      const cx=W/2, 픽셀당층=6;
      function y(층){ return H*0.5 + (cam-층)*픽셀당층; }
      c.strokeStyle="#2a335e"; c.lineWidth=36; c.beginPath(); c.moveTo(cx,0); c.lineTo(cx,H); c.stroke();
      for(let L=Math.floor(cam-30); L<=cam+30; L++){ if(L<1||L>최대층) continue; const yy=y(L); if(yy<0||yy>H) continue;
        c.strokeStyle= L%10===0?"#49548a":"#333c66"; c.lineWidth=L%10===0?2:1; c.beginPath(); c.moveTo(cx-22,yy); c.lineTo(cx+22,yy); c.stroke(); }
      // 벽
      for(const w of 벽들){ const yy=y(w.층); if(yy<-10||yy>H+10) continue; const 깸=x.깬벽.has(w.층);
        c.fillStyle= 깸?"rgba(74,222,128,.35)":"rgba(239,68,68,.75)"; c.fillRect(cx-60,yy-7,120,14);
        c.fillStyle= 깸?"#86efac":"#fecaca"; c.font="11px sans-serif"; c.textAlign="center"; c.fillText(w.이름+(깸?" ✓":""), cx, yy-11); }
      // 클라이머 (빛 구슬) — 캐릭터 SVG 는 오버레이로
      const py=y(x.층); c.fillStyle="#fde68a"; c.shadowColor="#fde68a"; c.shadowBlur=18; c.beginPath(); c.arc(cx,py,9,0,7); c.fill(); c.shadowBlur=0;
      raf=requestAnimationFrame(fr); } raf=requestAnimationFrame(fr);
    function key(e){ if(e.key===" "||e.key==="Enter"){ 분해(); e.preventDefault(); } }
    window.addEventListener("keydown",key);
    return ()=>{ cancelAnimationFrame(raf); window.removeEventListener("resize",fit); window.removeEventListener("keydown",key); };
  },[]);

  return (
    <div>
      <div className={s.무대}>
        <canvas ref={캔} className={s.캔} style={{height:360}} />
        <div className={s.캐릭}><캐릭터 기분={기분} 크기={74} /></div>
        <div className={s.층}> {층표시} 층 / {최대층}</div>
        {g.current.끝 && <div className={s.끝판}><h3>완주!</h3><button className={s.주버튼} onClick={다시}>다시</button></div>}
      </div>
      <div className={s.조작}>
        <button className={s.주버튼} onClick={분해} disabled={!막힘}>두 자리 분해</button>
        <button onClick={다시}>처음부터</button>
      </div>
      <p className={s.도움}>자동으로 오른다. 165·407 벽에서 막히면 <b>두 자리 분해</b>(Space)로 돌파 — 넘침(반례)을 고쳐 증명으로.</p>
    </div>
  );
}
