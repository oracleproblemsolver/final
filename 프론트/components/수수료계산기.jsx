"use client";
// 수수료계산기 — 직접 판매에서 운영자에게 남는 몫을 어림한다. 요율은 계약마다 달라 직접 넣는다.
import { useState } from "react";
import { 숫 } from "@/lib/보임";
import s from "./도구.module.css";
export default function 수수료계산기() {
  const [v, 놓기] = useState({ 가격: "10000", 건수: "100", 요율: "", 몫: "50" }), n = Object.fromEntries(Object.entries(v).map(([k, x]) => [k, x.trim() === "" ? NaN : Number(x)]));
  const 거래 = n.가격 * n.건수, 남음 = (거래 * n.요율) / 100 * (n.몫 / 100), 됨 = [n.가격, n.건수, n.요율, n.몫].every((x) => x >= 0) && n.요율 <= 100 && n.몫 <= 100;
  return (
    <section className={`${s.틀} ${s.판}`}><h2>한 달에 얼마 남나</h2>
      <div className={s.줄}>{[["가격", "상품 가격 (원)"], ["건수", "한 달 판매 건수"], ["요율", "나눌 마진율 (%)"], ["몫", "내 몫 (%)"]].map(([k, t]) => <label key={k}>{t}<input inputMode="decimal" value={v[k]} placeholder={k === "요율" ? "계약서의 값" : ""} onChange={(e) => 놓기({ ...v, [k]: e.target.value })} /></label>)}</div>
      <p className={s.답}>{됨 ? <><b className={s.경}>{숫(Math.floor(남음), 9)}원</b> / 월 (거래액 {숫(거래, 9)}원)</> : "마진율을 넣으면 계산합니다. 페이앱 리셀러 계약에서 정해지는 값이라 미리 채워 두지 않았습니다."}</p></section>
  );
}
