"use client";
// 모드 ② 월식 정렬 (three.js 3D). 해·땅·달이 공전한다. 달의 속도를 조절해 해–땅–달을 한 직선에 세우고
//   '닫기' 를 누르면 e^(iπ)+1=0 이 하늘에 뜬다 (한 바퀴 닫힘). 판정: 정렬이면 참, 아니면 미결.
//   패턴: 상태(정렬 상태기)·전략(정렬도→판정)·옵저버(렌더 루프).
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import 캐릭터 from "./캐릭터";
import s from "./모드.module.css";

export default function 모드월식({ 점수올림, 알림놓기 }) {
  const 랩=useRef(null); const 상태=useRef({ a1:0, a2:0, w1:0.25, w2:0.9, 가속:0, 닫힘:0 });
  const [기분,기분놓기]=useState("기본"); const [정렬도,정렬도놓기]=useState(0);

  function 닫기(){ const g=상태.current;
    // 땅 위치(해=원점)와 달의 상대 방향
    const ex=Math.cos(g.a1), ez=Math.sin(g.a1);
    const sunDir=[-ex,-ez];                      // 땅 → 해
    const mdir=[Math.cos(g.a2),Math.sin(g.a2)];  // 땅 → 달
    const dot=sunDir[0]*mdir[0]+sunDir[1]*mdir[1]; // 1 이면 완전 정렬
    const 정렬=(dot+1)/2;
    if(dot>0.985){ 기분놓기("참"); 점수올림(Math.round(80+120*dot)); 알림놓기("참 — e^(iπ) + 1 = 0, 한 바퀴가 닫혔다"); g.닫힘=60; g.w1+=0.05; g.w2+=0.08; }
    else { 기분놓기("미결"); 알림놓기(`미결 — 아직 안 맞음 (정렬도 ${(정렬*100).toFixed(0)}%). 달 속도를 조절하라`); }
  }

  useEffect(()=>{ const host=랩.current;
    const W=host.clientWidth,H=360;
    const ren=new THREE.WebGLRenderer({antialias:true}); ren.setPixelRatio(Math.min(devicePixelRatio,2)); ren.setSize(W,H); host.appendChild(ren.domElement);
    const scene=new THREE.Scene(); scene.background=new THREE.Color(0x07091a);
    const cam=new THREE.PerspectiveCamera(45,W/H,0.1,100); cam.position.set(0,7.5,9.5); cam.lookAt(0,0,0);
    // 별 배경
    const N=900, pos=new Float32Array(N*3); for(let i=0;i<N*3;i++) pos[i]=(Math.random()-0.5)*80;
    const 별=new THREE.Points(new THREE.BufferGeometry().setAttribute("position",new THREE.BufferAttribute(pos,3)), new THREE.PointsMaterial({color:0x9fb3ff,size:0.18,transparent:true,opacity:0.8}));
    scene.add(별);
    scene.add(new THREE.AmbientLight(0x404a7a,0.6));
    const 해빛=new THREE.PointLight(0xfff0c0,2.4,60); scene.add(해빛);
    const 해=new THREE.Mesh(new THREE.SphereGeometry(1.1,32,32), new THREE.MeshBasicMaterial({color:0xffd874})); scene.add(해);
    const 해글=new THREE.Mesh(new THREE.SphereGeometry(1.7,24,24), new THREE.MeshBasicMaterial({color:0xffcf6a,transparent:true,opacity:0.22})); scene.add(해글);
    const 땅=new THREE.Mesh(new THREE.SphereGeometry(0.62,32,32), new THREE.MeshStandardMaterial({color:0x3b82f6,roughness:0.7,metalness:0.1})); scene.add(땅);
    const 달=new THREE.Mesh(new THREE.SphereGeometry(0.3,24,24), new THREE.MeshStandardMaterial({color:0xe5e7f5,roughness:0.9})); scene.add(달);
    // 공전 궤도 링
    function 링(r,c){ const g=new THREE.RingGeometry(r-0.02,r+0.02,96); const m=new THREE.MeshBasicMaterial({color:c,side:THREE.DoubleSide,transparent:true,opacity:0.25}); const o=new THREE.Mesh(g,m); o.rotation.x=-Math.PI/2; return o; }
    scene.add(링(4.3,0x3b82f6));
    const R1=4.3,R2=1.5; let raf,last=performance.now();
    function loop(now){ const dt=Math.min(0.05,(now-last)/1000); last=now; const g=상태.current;
      g.a1+=dt*g.w1; g.a2+=dt*(g.w2+g.가속);
      const ex=Math.cos(g.a1)*R1, ez=Math.sin(g.a1)*R1; 땅.position.set(ex,0,ez);
      달.position.set(ex+Math.cos(g.a2)*R2,0,ez+Math.sin(g.a2)*R2);
      // 정렬도 (땅→해 vs 땅→달)
      const sd=[-Math.cos(g.a1),-Math.sin(g.a1)], md=[Math.cos(g.a2),Math.sin(g.a2)]; const dot=sd[0]*md[0]+sd[1]*md[1];
      정렬도놓기(Math.round((dot+1)/2*100));
      별.rotation.y+=dt*0.01;
      if(g.닫힘>0){ g.닫힘--; const k=1+Math.sin(g.닫힘*0.3)*0.4; 해글.scale.setScalar(k); 해글.material.opacity=0.22+0.3*(g.닫힘/60); } else { 해글.scale.setScalar(1); 해글.material.opacity=0.22; }
      ren.render(scene,cam); raf=requestAnimationFrame(loop); } raf=requestAnimationFrame(loop);
    function key(e){ const g=상태.current; if(e.key==="ArrowUp"){g.가속=Math.min(1.5,g.가속+0.08); e.preventDefault();} else if(e.key==="ArrowDown"){g.가속=Math.max(-1.0,g.가속-0.08); e.preventDefault();} else if(e.key===" "||e.key==="Enter"){닫기(); e.preventDefault();} }
    window.addEventListener("keydown",key);
    function fit(){ const w=host.clientWidth; ren.setSize(w,H); cam.aspect=w/H; cam.updateProjectionMatrix(); } window.addEventListener("resize",fit);
    return ()=>{ cancelAnimationFrame(raf); window.removeEventListener("keydown",key); window.removeEventListener("resize",fit);
      ren.dispose(); scene.traverse(o=>{ if(o.geometry)o.geometry.dispose(); if(o.material)o.material.dispose(); }); if(ren.domElement.parentNode) ren.domElement.parentNode.removeChild(ren.domElement); };
  },[]);

  return (
    <div>
      <div className={s.무대}>
        <div ref={랩} className={s.three} />
        <div className={s.캐릭}><캐릭터 기분={기분} 크기={74} /></div>
        <div className={s.정렬}>정렬도 <b>{정렬도}%</b></div>
      </div>
      <div className={s.조작}>
        <button onClick={()=>{상태.current.가속=Math.max(-1.0,상태.current.가속-0.1);}}>달 느리게</button>
        <button className={s.주버튼} onClick={닫기}>닫기(판정)</button>
        <button onClick={()=>{상태.current.가속=Math.min(1.5,상태.current.가속+0.1);}}>달 빠르게</button>
      </div>
      <p className={s.도움}>↑ ↓ 달 속도 · Space 닫기 — 해·땅·달을 한 직선에 세워 정렬도 99%↑ 에서 닫으면 e^(iπ)+1=0 (참). 아니면 미결.</p>
    </div>
  );
}
