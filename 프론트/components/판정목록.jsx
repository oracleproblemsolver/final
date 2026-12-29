"use client";
// [디자인 패턴] 상태(State) + 옵저버(Observer) + 메멘토(Memento)
//   필터 탭이 '상태' 다. 상태가 바뀌면 React 가 구독자(목록)에게 알려 다시 그린다(옵저버).
//   직전 상태를 메멘토로 담아 '되돌리기' 한 번을 제공한다.
//   패턴들/행동20_상태.py · 행동19_옵저버.py · 행동18_메멘토.py 의 프론트판.
import { useMemo, useState } from "react";
import { 판정카드 } from "@/components/카드";
import { 종류목록 } from "@/lib/전략";
import s from "./판정목록.module.css";

export default function 판정목록({ 행들 }) {
  const [고름, 고르기] = useState("전체");        // 상태
  const [이전, 담기] = useState(null);             // 메멘토 (직전 상태 하나)

  function 바꾸기(다음) {
    담기(고름);        // 지금 상태를 메멘토에 담고
    고르기(다음);      // 새 상태로 (옵저버가 아래 목록을 다시 그림)
  }
  function 되돌리기() {
    if (이전 === null) return;
    고르기(이전);
    담기(null);
  }

  // 최적화: 고름/행들 이 그대로면 필터를 다시 돌리지 않는다
  const 보임 = useMemo(
    () => (고름 === "전체" ? 행들 : 행들.filter((r) => r.종류 === 고름)),
    [고름, 행들]
  );

  return (
    <div>
      <div className={s.탭들} role="tablist">
        {종류목록.map((k) => (
          <button key={k} role="tab" aria-selected={고름 === k}
            className={`${s.탭} ${고름 === k ? s.켜짐 : ""}`} onClick={() => 바꾸기(k)}>
            {k}
          </button>
        ))}
        <button className={s.되돌림} onClick={되돌리기} disabled={이전 === null} title="직전 필터로 되돌리기 (메멘토)">↶ 되돌리기</button>
      </div>
      <div className={s.격자}>
        {보임.map((r) => <판정카드 key={r.항목} 행={r} />)}
      </div>
      {보임.length === 0 && <p className={s.빔}>그 종류의 판정은 없습니다.</p>}
    </div>
  );
}
