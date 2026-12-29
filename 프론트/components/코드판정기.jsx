"use client";
// 코드판정기 — 코드를 직접 써 넣고 연산을 누르면 많은 사례로 돌려 통과 · 반례를 가린다. 코드는 이 브라우저의 따로 떨어진 일꾼에서만 돈다.
import { useState } from "react";
import { 명세들, 코드판정 } from "@/lib/코드판정";
import { 구독자 } from "@/lib/내구독";
import { 숫 } from "@/lib/보임";
import 경향판 from "./경향판";
import s from "./도구.module.css";
const 짧 = (v) => { const t = typeof v === "string" ? v : JSON.stringify(v) ?? String(v); return t.length > 120 ? t.slice(0, 120) + "…" : t; };

export default function 코드판정기() {
  const [키, 키놓기] = useState("중앙값"), m = 명세들.find((x) => x.키 === 키), [코드, 코드놓기] = useState(명세들.find((x) => x.키 === "중앙값").틀린), [파일, 파일놓기] = useState(null), [r, 놓기] = useState(null), [오류, 오류놓기] = useState(""), [바쁨, 바쁨놓기] = useState(false);
  const 바꿈 = (k) => { const x = 명세들.find((y) => y.키 === k); 키놓기(k); 코드놓기(x.시작); 놓기(null); 오류놓기(""); };
  async function 연산() {
    바쁨놓기(true); 오류놓기(""); 놓기(null);
    try { let 표 = null; if (m.파일) { if (!파일) throw new Error("사례 파일을 먼저 올려 주세요."); const { 파일읽기 } = await import("@/lib/파일읽기"); 표 = await 파일읽기.읽기(파일.바이트, 파일.이름); }
      const j = new 코드판정(m, 표); j.미리(코드); const { 답들, 오류: 멈춤 } = await 코드판정.돌리기(코드, j.사례들); if (멈춤 && !답들.length) throw new Error(멈춤); await 구독자.실행하기(j.사례들.length, "코드 판정: " + m.이름); 놓기({ ...j.맺기(답들), 이름: m.이름, 멈춤 });
    } catch (e) { 오류놓기(e.message); } 바쁨놓기(false);
  }
  const 탭 = (e) => { if (e.key === "Tab" && !e.shiftKey) { e.preventDefault(); const t = e.target, a = t.selectionStart; t.setRangeText("  ", a, t.selectionEnd, "end"); 코드놓기(t.value); } else if (e.key === "Escape") e.target.blur(); };
  return (
    <div className={s.틀}>
      <section className={s.판}><h2>코드를 넣어 판정하기</h2><p className={s.작게}>정답을 외워 견주지 않고, 지켜야 할 식을 수백~수천 사례로 검사합니다. 코드는 이 브라우저 안의 따로 떨어진 곳에서 돌고 서버로 보내지 않습니다.</p>
        <div className={s.줄}>{명세들.map((x) => <button key={x.키} className={`${s.버튼} ${키 === x.키 ? s.켜짐 : ""}`} aria-pressed={키 === x.키} onClick={() => 바꿈(x.키)}>{x.이름}</button>)}</div>
        <div className={s.칸들}><div className={s.칸}><span>지켜야 할 식</span><b style={{ fontSize: 15 }}>{m.식}</b></div><div className={s.칸}><span>받는 값</span><b style={{ fontSize: 15 }}>{m.인자}</b></div><div className={s.칸}><span>돌려줄 값</span><b style={{ fontSize: 15 }}>{m.돌려줌}</b></div></div>
        <label className={s.작게} htmlFor="코드">JavaScript 코드 (함수 이름은 풀이)</label><textarea id="코드" className={s.편집} spellCheck={false} autoCapitalize="off" autoCorrect="off" rows={14} value={코드} onChange={(e) => 코드놓기(e.target.value)} onKeyDown={탭} />
        {m.파일 && <label className={`${s.드롭} ${s.낮음}`} style={{ marginTop: 8 }}><input className={s.숨김} type="file" accept=".csv,.tsv,.txt,.json,.xlsx" onChange={async (e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) 파일놓기({ 이름: f.name, 바이트: new Uint8Array(await f.arrayBuffer()) }); }} /><b>{파일 ? 파일.이름 : "사례 파일 올리기"}</b><small>입력 열과 하한, 상한 열</small></label>}
        <div className={s.줄}><button className={`${s.버튼} ${s.켜짐} ${s.연산}`} disabled={바쁨} onClick={연산}>{바쁨 ? "연산 중…" : "연산"}</button><button className={s.버튼} onClick={() => 코드놓기(m.시작)}>바른 예 넣기</button><button className={s.버튼} onClick={() => 코드놓기(m.틀린)}>틀린 예 넣기</button>{m.파일 && <button className={s.버튼} onClick={() => 파일놓기({ 이름: "예시 사례.csv", 바이트: new TextEncoder().encode(m.예시) })}>예시 사례 넣기</button>}</div>
        {오류 && <p className={s.오류} role="alert">{오류}</p>}
      </section>
      {r && <section className={s.판}><h2>판정: {r.이름}</h2><p className={s.큰}><b className={{ 통과: s.참, 반례: s.거짓, 미결: s.미결 }[r.판정]}>{r.판정}</b><span>{r.돈.toLocaleString()}개 사례 중 {r.통과.toLocaleString()}개 통과</span></p>{r.멈춤 && <p className={s.오류}>{r.멈춤}</p>}
        <div className={s.칸들}>{[["검사한 사례", r.돈], ["통과", r.통과], ["반례", r.틀린수], ["가장 큰 오차", r.오차들.length ? 숫(r.오차들.reduce((a, b) => Math.max(a, b), 0)) : "—"]].map(([a, b]) => <div key={a} className={s.칸}><span>{a}</span><b>{typeof b === "number" ? b.toLocaleString() : b}</b></div>)}</div>
        {r.반례.length > 0 && <><p>가장 단순한 반례: <code style={{ overflowWrap: "anywhere" }}>풀이({r.반례[0].사례.map(짧).join(", ")})</code> → <b className={s.거짓}>{짧(r.반례[0].값)}</b>. {r.반례[0].까닭}.</p><div className={s.표틀}><table><thead><tr><th>입력</th><th>답</th><th>까닭</th></tr></thead><tbody>{r.반례.map((x) => <tr key={x.i}><td className={s.글} style={{ overflowWrap: "anywhere" }}>{x.사례.map(짧).join(" ; ")}</td><td>{짧(x.값)}</td><td>{x.까닭}</td></tr>)}</tbody></table></div></>}
        <p className={s.작게}>통과는 이 사례들에서 반례를 찾지 못했다는 뜻이고, 모든 입력에 대한 증명은 아닙니다.</p></section>}
      {r && r.오차들.some((x) => x > 0) && <경향판 제목="관점별 수치 경향성: 오차" 값={r.오차들} 글={[]} 열들={{ 오차: r.오차들 }} 기준={null} />}
    </div>
  );
}
