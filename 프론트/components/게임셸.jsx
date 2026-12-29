"use client";
// 게임 셸 — 세 모드 탭 + 공유 점수·알림 + 스토리 연결. 패턴: 상태(모드 전환)·퍼사드(모드 공통 입구).
import { useState } from "react";
import 모드가두기 from "./모드_가두기";
import 모드월식 from "./모드_월식";
import 모드넘침 from "./모드_넘침";
import 모드레이더 from "./모드_레이더";
import s from "./게임셸.module.css";

const 모드들 = [
  { id: "가두기", 이름: "① 구간에 가두기", 줄: "연주시차·잔상 — 참값을 구간에 가둬 참·거짓·미결로 가린다", C: 모드가두기 },
  { id: "월식", 이름: "② 월식 정렬", 줄: "월식의 문 — 해·땅·달을 정렬해 e^(iπ)+1=0 을 닫는다 (3D)", C: 모드월식 },
  { id: "넘침", 이름: "③ 넘침 벽", 줄: "순환의 탑 — int32·double 벽을 두 자리 분해로 넘는다", C: 모드넘침 },
  { id: "레이더", 이름: "④ AR 레이더", 줄: "하드웨어 — 카메라·레이더·라이다 센서로 참·거짓·미결 신호를 사냥한다", C: 모드레이더 },
];

export default function 게임셸() {
  const [모드, 모드놓기] = useState("가두기");
  const [점수, 점수놓기] = useState(0);
  const [알림, 알림놓기] = useState("참값을 구간에 가두고 판정하라");
  const 현재 = 모드들.find((m) => m.id === 모드);
  const C = 현재.C;
  function 바꾸기(id) { 모드놓기(id); 점수놓기(0); 알림놓기(""); }
  return (
    <div className={s.셸}>
      <div className={s.탭들} role="tablist">
        {모드들.map((m) => (
          <button key={m.id} role="tab" aria-selected={모드 === m.id}
            className={`${s.탭} ${모드 === m.id ? s.켜짐 : ""}`} onClick={() => 바꾸기(m.id)}>{m.이름}</button>
        ))}
        <span className={s.점수}>점수 <b>{점수}</b></span>
      </div>
      <p className={s.줄}>{현재.줄}</p>
      <div className={s.알림}>{알림}</div>
      <C key={모드} 점수올림={(d) => 점수놓기((p) => p + d)} 알림놓기={알림놓기} />
    </div>
  );
}
