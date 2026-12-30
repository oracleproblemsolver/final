"use client";
// 코드선택 — 파일 올리기 → 연산 → 관점별 경향 → 맞는 전략 → 코드. 아래에는 난제 6개의 전략(생성/)을 보인다.
import { useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { 파일읽기 } from "@/lib/파일읽기";
import { 파일검증 } from "@/lib/파일검증";
import { 전략표, 자료전략, 빈코드 } from "@/lib/코드선택";
import { 구독자 } from "@/lib/내구독";
import 결과 from "@/data/코드선택.json";
import { 숫 } from "@/lib/보임";
import 경향판 from "./경향판";
import 올림 from "./올림";
import s from "./도구.module.css";
const 코드편집기 = dynamic(() => import("./코드편집기"), { ssr: false, loading: () => <p>편집기를 불러오는 중…</p> });

function 코드칸({ 코드, 시험, 이름, 열기 }) {
  const [말, 말놓기] = useState("");
  const 받기 = () => { const u = URL.createObjectURL(new Blob([코드 + "\n\n" + 시험], { type: "text/x-python;charset=utf-8" })), a = document.createElement("a"); a.href = u; a.download = `${이름}.py`; a.click(); setTimeout(() => URL.revokeObjectURL(u), 5000); };
  return <div style={{ marginTop: 10 }}><div className={s.줄}><button className={`${s.버튼} ${s.켜짐}`} onClick={() => 열기({ 이름, 코드, 시험, 적용: "" })}>편집기에서 열기</button><button className={s.버튼} onClick={async () => { try { await navigator.clipboard.writeText(코드); 말놓기("복사했습니다"); } catch { 말놓기("복사할 수 없습니다"); } }}>코드 복사</button><button className={s.버튼} onClick={받기}>코드와 시험 받기 (.py)</button><span className={s.작게} role="status">{말}</span></div><pre className={s.코드}>{코드}</pre><details><summary>시험 코드</summary><pre className={s.코드}>{시험}</pre></details></div>;
}
const 예시 = "일자,사용량,온도\n" + Array.from({ length: 36 }, (_, i) => `${i + 1},${(120 * 1.045 ** i * (1 + 0.015 * Math.sin(i * 2.3))).toFixed(1)},${(20 + 3 * Math.sin(i / 3)).toFixed(1)}`).join("\n");

export default function 코드선택() {
  const [r, 놓기] = useState(null), [고른, 고른놓기] = useState(""), [주제, 주제놓기] = useState("BSD"), [바꿈, 바꿈놓기] = useState({}), [연, 연놓기] = useState(빈코드), 편집칸 = useRef(null);
  const 열기 = (x) => { 연놓기(x); setTimeout(() => 편집칸.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 60); };
  async function 연산(바이트, 이름, 셈) {
    const 표 = await 파일읽기.읽기(바이트, 이름), 검 = new 파일검증(표), 추 = 검.추천(); if (셈) await 구독자.실행하기(표.행.length, 이름);
    const l = 검.열("하한"), u = 검.열("상한"), 쓸 = [추.값열, ...검.숫자열들().filter((i) => i !== 추.값열 && i !== l && i !== u && !파일검증.순번이름.test(표.머리[i].trim()))].slice(0, 8), 온 = 표.행.filter((x) => 쓸.every((i) => Number.isFinite(파일검증.수(x[i]))));
    const 값 = 온.map((x) => 파일검증.수(x[추.값열])); if (값.length < 2) throw new Error("숫자가 든 줄이 2개 이상 필요합니다."); const 열들 = Object.fromEntries(쓸.map((i) => [표.머리[i], 온.map((x) => 파일검증.수(x[i]))])), 기준 = 추.기준 === "파일" ? 검.판정하기(추).공통 : null;
    const 전 = new 자료전략(값, 열들, 기준); const 첫 = 전.고르기().이름; 놓기({ 이름, 열: 표.머리[추.값열], 값, 열들, 기준, 전, 후보: 전.후보들(), 내자료: 셈 }); 고른놓기(첫); 연놓기(전.만들기(첫));
  }
  const 자료 = useMemo(() => (r ? { 열: r.열, 값: r.값, 열들: r.열들, 내자료: r.내자료 } : null), [r]);
  const t = 결과.find((x) => x.주제 === 주제), 경 = t.경향.map((x) => ({ ...x, 판정: 바꿈[x.검사] || x.판정, ...(바꿈[x.검사] && x.검사 === "BKM지표" ? { 추정: 바꿈[x.검사] === "경향 일치" ? 0.001 : x.추정 } : {}) })), 전략 = 전략표.고르기(주제, 경), 같 = 전략 === t.전략.이름;
  return (
    <div className={s.틀}>
      <올림 제목="경향을 읽을 자료 올리기" 열="숫자 열이 하나 이상" 예시={예시} 연산={연산} 비우기={() => 놓기(null)} />
      {r && <>
        <경향판 값={r.값} 글={[]} 열들={r.열들} 기준={r.기준} 제목={`관점별 경향: ${r.열}`} />
        <section className={s.판}><h2>고른 전략: <span className={s.경}>{r.전.고르기().이름}</span></h2><p>{r.전.고르기().까닭}</p>
          <div className={s.표틀}><table><thead><tr><th>전략</th><th>근거 관점</th><th>맞나</th><th>까닭</th><th></th></tr></thead><tbody>{r.후보.map((x) => <tr key={x.이름}><td><b>{x.이름}</b></td><td style={{ whiteSpace: "nowrap" }}>{x.관점}</td><td><b className={x.맞나 ? s.참 : s.거짓}>{x.맞나 ? "참" : "거짓"}</b></td><td className={s.글}>{x.까닭}</td><td>{x.맞나 && <button className={`${s.버튼} ${고른 === x.이름 ? s.켜짐 : ""}`} onClick={() => { 고른놓기(x.이름); 열기(r.전.만들기(x.이름)); }}>편집기에서 열기</button>}</td></tr>)}</tbody></table></div>
          <p className={s.작게}>위에서부터 처음으로 참인 전략을 고릅니다. 값은 올린 자료에서 잰 것으로 채웠습니다.</p>
          </section>
      </>}
      <section className={s.판} ref={편집칸} style={{ scrollMarginTop: 90 }}><h2>코드 편집기</h2><p>{자료 ? <>고른 전략의 코드입니다. 고쳐서 실행하면 시험 판정과 올린 자료에 맞춘 수치가 나옵니다. 올린 자료는 <code>값</code>({자료.열} 열)과 <code>자료</code>(열 이름 → 목록)로 쓸 수 있습니다.</> : <>파이썬 코드를 직접 써서 돌려 보세요. 위에서 자료를 올리고 연산하면 맞는 전략의 코드가 여기에 열리고, 아래 난제 코드도 여기서 열 수 있습니다.</>}</p>
        <p className={s.작게}><code>시험()</code> 이 참·거짓 목록을 돌려주면 판정하고, <b>자료에 적용</b> 칸에서 <code>예측</code> 이나 <code>결과</code> 에 숫자 목록을 넣으면 수치와 경향을 보입니다. 넘파이(numpy)도 쓸 수 있습니다. 코드는 이 브라우저 안에서만 돕니다.</p>
        {연.이름 !== 빈코드.이름 && <p><button className={s.버튼} onClick={() => 연놓기(빈코드)}>새 코드 쓰기</button></p>}
        <코드편집기 key={연.이름 + "|" + 연.코드} 원본={연} 자료={자료} /></section>
      <section className={s.판}><h2>난제마다 고른 코드</h2><p className={s.작게}>레포의 생성/ 이 연구 경향을 읽고 고른 결과입니다. 경향의 판정을 바꾸면 전략이 어떻게 달라지는지 볼 수 있습니다.</p>
        <div className={s.줄}>{결과.map((x) => <button key={x.주제} className={`${s.버튼} ${주제 === x.주제 ? s.켜짐 : ""}`} aria-pressed={주제 === x.주제} onClick={() => { 주제놓기(x.주제); 바꿈놓기({}); }}>{x.주제}</button>)}</div>
        <div className={s.표틀}><table><thead><tr><th>근거 경향</th><th>추정</th><th>판정</th></tr></thead><tbody>{경.map((x) => <tr key={x.검사}><td className={s.글}>{x.명제}</td><td>{숫(x.추정)}</td><td><select aria-label={`${x.검사} 판정`} value={x.판정} onChange={(e) => 바꿈놓기({ ...바꿈, [x.검사]: e.target.value })}>{["경향 일치", "어긋남", "아직 모름", "기술 통계"].map((k) => <option key={k}>{k}</option>)}</select></td></tr>)}</tbody></table></div>
        <p className={s.답}>고른 전략 <b className={같 ? s.경 : s.미결}>{전략}</b></p><p>{같 ? t.전략.까닭 : "근거 경향이 전략을 고를 만큼 뚜렷하지 않습니다. 코드를 바꾸지 않고 경향만 기록합니다."}</p>
        {같 && <><p className={s.작게}>스타일 판정 {t.스타일.통과 ? "통과" : "거부"} · 자기 시험 {t.시험.맞음}/{t.시험.전체} · 판정틀 {t.전략.판정틀 ? "성립" : "아님(클래스 파편)"}</p><코드칸 코드={t.코드} 시험={t.시험코드} 이름={t.전략.이름} 열기={열기} /></>}
      </section>
    </div>
  );
}
