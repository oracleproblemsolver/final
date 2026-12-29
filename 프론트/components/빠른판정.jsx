"use client";
// 빠른판정 — 메인에서 바로 숫자가 나오는 작은 도구 셋: 정상 범위 · 단위 · 환율
import { useState } from "react";
import Link from "next/link";
import { 참조범위, 분류목록 } from "@/lib/참조범위";
import { 변환목록, 변환분류 } from "@/lib/변환";
import { 통화들, 환율값 } from "@/lib/환율";
import { 파일검증 } from "@/lib/파일검증";
import { 숫, 퍼 } from "@/lib/보임";
import s from "./도구.module.css";

export default function 빠른판정() {
  const [곳, 곳놓기] = useState("indoor-humidity"), [값, 값놓기] = useState("65");
  const [단, 단놓기] = useState("sqm-pyeong"), [양, 양놓기] = useState("84");
  const [돈, 돈놓기] = useState("100"), [에서, 에서놓기] = useState("USD"), [으로, 으로놓기] = useState("KRW");
  const r = 참조범위.find((x) => x.slug === 곳) || 참조범위[0], q = 파일검증.수(값), 판 = 파일검증.판정(q, r.하한, r.상한), 여유 = Math.min(q - r.하한, r.상한 - q);
  const c = 변환목록.find((x) => x.slug === 단) || 변환목록[0], v = 파일검증.수(양), 원 = 파일검증.수(돈);
  return (
    <div className={`${s.틀} ${s.셋}`}>
      <section className={s.판}><h2>정상 범위인가</h2>
        <div className={s.줄}><label style={{ flexBasis: "100%" }}>무엇<select value={r.slug} onChange={(e) => 곳놓기(e.target.value)}>{분류목록.map((g) => <optgroup key={g} label={g}>{참조범위.filter((x) => x.분류 === g).map((x) => <option key={x.slug} value={x.slug}>{x.이름}</option>)}</optgroup>)}</select></label><label>값 ({r.단위})<input inputMode="decimal" value={값} onChange={(e) => 값놓기(e.target.value)} /></label></div>
        <p className={s.답}>{판 === "기각" ? "숫자를 넣어 주세요." : <><b className={s[판]}>{판}</b> 기준 {r.하한}~{r.상한}{r.단위}, {여유 < 0 ? `${숫(-여유)} 벗어남` : `여유 ${숫(여유)}`}{r.상한 > r.하한 && `, 위치 ${퍼(((q - r.하한) / (r.상한 - r.하한)) * 100, 0)}`}</>}</p>
        <p className={s.작게}>{r.건강 ? "일반 참고용이며 의료 조언이 아닙니다. " : ""}<Link href={`/ref/${r.slug}/`}>기준 자세히</Link></p></section>
      <section className={s.판}><h2>단위 바꾸기</h2>
        <div className={s.줄}><label style={{ flexBasis: "100%" }}>무엇<select value={단} onChange={(e) => 단놓기(e.target.value)}>{변환분류.map((g) => <optgroup key={g} label={g}>{변환목록.filter((x) => x.분류 === g).map((x) => <option key={x.slug} value={x.slug}>{x.from} → {x.to}</option>)}</optgroup>)}</select></label><label>값 ({c.from})<input inputMode="decimal" value={양} onChange={(e) => 양놓기(e.target.value)} /></label></div>
        <p className={s.답}>{Number.isFinite(v) ? <><b className={s.경}>{숫(v * c.factor + c.offset, 6)}</b> {c.to}</> : "숫자를 넣어 주세요."}</p></section>
      <section className={s.판}><h2>환율 계산</h2>
        <div className={s.줄}><label style={{ flexBasis: "100%" }}>금액<input inputMode="decimal" value={돈} onChange={(e) => 돈놓기(e.target.value)} /></label><label>에서<select value={에서} onChange={(e) => 에서놓기(e.target.value)}>{통화들.map((t) => <option key={t}>{t}</option>)}</select></label><label>으로<select value={으로} onChange={(e) => 으로놓기(e.target.value)}>{통화들.map((t) => <option key={t}>{t}</option>)}</select></label></div>
        <p className={s.답}>{Number.isFinite(원) ? <><b className={s.경}>{숫(원 * 환율값(에서, 으로), 6)}</b> {으로}</> : "숫자를 넣어 주세요."}</p><p className={s.작게}>고정된 예시 환율이며 실시간 시세가 아닙니다.</p></section>
    </div>
  );
}
