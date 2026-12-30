"use client";
// 코드편집기 — 고른 전략의 파이썬 코드를 고치고 바로 돌린다. 코드 · 시험 · 자료에 적용 세 칸, 실행하면 시험 판정과 수치 · 관점별 경향이 나온다.
//   코드는 이 브라우저의 따로 떨어진 일꾼(public/pyrun.mjs)에서만 돌고 서버로 가지 않는다.
import { useCallback, useEffect, useRef, useState } from "react";
import { basicSetup } from "codemirror";
import { EditorView, keymap } from "@codemirror/view";
import { EditorState, Prec } from "@codemirror/state";
import { indentWithTab } from "@codemirror/commands";
import { indentUnit } from "@codemirror/language";
import { python } from "@codemirror/lang-python";
import { oneDark } from "@codemirror/theme-one-dark";
import { 파이썬실행 } from "@/lib/파이썬실행";
import { 구독자 } from "@/lib/내구독";
import { 불러, 저장 } from "@/lib/브릿지";
import { 숫 } from "@/lib/보임";
import 경향판 from "./경향판";
import s from "./도구.module.css";
import c from "./코드편집기.module.css";
const 칸들 = [["코드", "코드"], ["시험", "시험"], ["적용", "자료에 적용"]], 셋 = (x) => ({ 코드: x.코드, 시험: x.시험 || "", 적용: x.적용 || "" }), 같 = (a, b) => 칸들.every(([k]) => a[k] === b[k]);
const 열쇠 = (이름) => `편집_${이름}`;
const 읽은 = (원) => { const d = 불러(열쇠(원.이름), null); return d?.원본 && 같(d.원본, 셋(원)) && d.글 ? d.글 : 셋(원); };   // 원본이 달라졌으면(다른 자료) 예전에 고친 것을 쓰지 않는다

export default function 코드편집기({ 원본, 자료 }) {
  const 곳 = useRef(null), 뷰 = useRef(null), 글 = useRef(null), 상태들 = useRef({}), 돌릴 = useRef(null), 결과칸 = useRef(null);
  const [칸, 칸놓기] = useState("코드"), [고침, 고침놓기] = useState(false), [바쁨, 바쁨놓기] = useState(""), [r, 놓기] = useState(null), [말, 말놓기] = useState("");
  if (!글.current) 글.current = 읽은(원본);
  const 만든 = useCallback((k) => EditorState.create({ doc: 글.current[k], extensions: [
    Prec.highest(keymap.of([{ key: "Mod-Enter", run: () => { 돌릴.current?.(); return true; } }])), basicSetup, keymap.of([indentWithTab]), indentUnit.of("    "), EditorState.tabSize.of(4), python(), oneDark, EditorView.lineWrapping, EditorView.contentAttributes.of({ "aria-label": "파이썬 코드 편집기", autocapitalize: "off", autocorrect: "off", spellcheck: "false" }),
    EditorView.updateListener.of((u) => { if (!u.docChanged) return; 글.current = { ...글.current, [k]: u.state.doc.toString() }; const 달 = !같(글.current, 셋(원본)); 고침놓기(달); 저장(열쇠(원본.이름), 달 ? { 원본: 셋(원본), 글: 글.current } : null); }),
  ] }), [원본]);
  useEffect(() => { const v = new EditorView({ parent: 곳.current, state: 만든("코드") }); 뷰.current = v; 고침놓기(!같(글.current, 셋(원본))); return () => { v.destroy(); 뷰.current = null; }; }, [만든, 원본]);
  const 옮김 = (k) => { if (k === 칸 || !뷰.current) return; 상태들.current[칸] = 뷰.current.state; 뷰.current.setState(상태들.current[k] || 만든(k)); 칸놓기(k); };
  const 갈기 = (새) => { 글.current = 새; 상태들.current = {}; 뷰.current.setState(만든(칸)); const 달 = !같(새, 셋(원본)); 고침놓기(달); 저장(열쇠(원본.이름), 달 ? { 원본: 셋(원본), 글: 새 } : null); 놓기(null); };
  const 줄로 = (k, n) => { 옮김(k); setTimeout(() => { const v = 뷰.current, d = v.state.doc, l = d.line(Math.min(Math.max(1, n), d.lines)); v.dispatch({ selection: { anchor: l.from, head: l.to }, effects: EditorView.scrollIntoView(l.from, { y: "center" }) }); v.focus(); }, 0); };
  async function 실행() {
    if (바쁨) return; 바쁨놓기(파이썬실행.다음 ? "실행 중…" : "파이썬을 불러오는 중… 처음에는 몇 초 걸립니다"); 말놓기(""); 놓기(null);
    try {
      const 답 = await 파이썬실행.돌리기({ ...글.current, 자료: 자료?.열들 || {}, 값: 자료?.값 || [] }); if (!답.오류 && 파이썬실행.세나({ 고침, 내자료: 자료?.내자료 })) await 구독자.실행하기(글.current.코드.split("\n").length, "코드 편집: " + 원본.이름); 놓기(답); setTimeout(() => 결과칸.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 60);
    } catch (e) { 말놓기(e.message); } 바쁨놓기("");
  }
  돌릴.current = 실행;
  const 온글 = () => { const g = 글.current; return `${g.코드.trimEnd()}\n\n\n${g.시험.trim() ? g.시험.trimEnd() + "\n" : ""}`; };
  const 받기 = () => { const u = URL.createObjectURL(new Blob([온글()], { type: "text/x-python;charset=utf-8" })), a = document.createElement("a"); a.href = u; a.download = `${원본.이름}.py`; a.click(); setTimeout(() => URL.revokeObjectURL(u), 5000); };
  const 열기 = async (f) => { if (!f) return; if (f.size > 1e6) return 말놓기("1MB 까지의 코드 파일만 엽니다."); const t = (await f.text()).replace(/\r\n?/g, "\n"), i = t.search(/^def 시험\(/m); 갈기(i > 0 ? { ...글.current, 코드: t.slice(0, i).trimEnd() + "\n", 시험: t.slice(i) } : { ...글.current, 코드: t, 시험: "" }); 말놓기(`${f.name} 을(를) 열었습니다.`); };
  const 수 = r?.결과.length ? r.결과 : null, 남 = r?.오차;
  return (
    <div className={s.틀} onFocus={() => 파이썬실행.미리()}>
      <div className={c.틀}>
        <div className={c.머리}><div className={c.탭} role="tablist" aria-label="편집할 칸">{칸들.map(([k, 이름]) => <button key={k} role="tab" aria-selected={칸 === k} className={칸 === k ? c.켬 : ""} onClick={() => 옮김(k)}>{이름}</button>)}</div><span className={c.이름} id="편집이름">{원본.이름}.py{고침 && " · 고침"}</span></div>
        <div ref={곳} className={c.판} />
      </div>
      <div className={s.줄}><button className={`${s.버튼} ${s.켜짐} ${s.연산}`} disabled={!!바쁨} onClick={실행} title="Ctrl+Enter">{바쁨 ? "실행 중…" : "실행"}</button>
        <button className={s.버튼} disabled={!고침} onClick={() => confirm("고친 내용을 버리고 처음 코드로 되돌릴까요?") && 갈기(셋(원본))}>처음으로</button>
        <button className={s.버튼} onClick={async () => { try { await navigator.clipboard.writeText(글.current[칸]); 말놓기("복사했습니다."); } catch { 말놓기("복사할 수 없습니다."); } }}>복사</button>
        <label className={`${s.버튼} ${c.열기}`}>파일 열기<input className={s.숨김} type="file" accept=".py,.txt" onChange={(e) => { 열기(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <button className={s.버튼} onClick={받기}>.py 받기</button></div>
      <p className={s.작게}>Ctrl+Enter 로 실행합니다. 키보드로 편집기를 나가려면 Esc 를 누른 뒤 Tab. 고친 코드는 이 브라우저에만 저장됩니다. 고친 코드나 내 자료로 돌리면 실행 1회를 쓰고, 오류로 멈추면 세지 않습니다.</p>
      {(바쁨 || 말) && <p className={s.알림} role="status" style={{ marginTop: 10 }}>{바쁨 || 말}</p>}
      <div ref={결과칸} style={{ scrollMarginTop: 90 }}>{r && <div className={c.결과} id="편집결과">
        <p className={s.큰}><b className={{ 통과: s.참, 반례: s.거짓, 오류: s.거짓, 미결: s.미결 }[r.판정]}>{r.판정}</b><span>{r.시험 ? `시험 ${r.시험.length}개 중 ${r.맞음}개 통과` : r.오류 ? "" : "시험이 없어 판정하지 않았습니다"}</span></p>
        {r.시험?.length > 0 && <p className={c.시험들}>{r.시험.slice(0, 60).map((x, i) => <span key={i} className={x ? c.맞 : c.못}>{i + 1} {x ? "통과" : "반례"}</span>)}</p>}
        {r.오류 && <p className={s.오류} role="alert">{r.오류.칸 && `${칸들.find(([k]) => k === r.오류.칸)[1]} 칸`}{r.오류.줄 && ` ${r.오류.줄}번째 줄`}{r.오류.칸 && ": "}{r.오류.말} {r.오류.칸 && r.오류.줄 && <button className={c.가기} onClick={() => 줄로(r.오류.칸, r.오류.줄)}>그 줄로 가기</button>}</p>}
        {남 && <><h3>예측과 {자료?.열 || "값"}의 차이</h3><div className={s.칸들}>{[["견준 줄", 남.개수.toLocaleString()], ["평균 오차", 숫(남.평균)], ["가장 큰 오차", 숫(남.최대)], ["결정계수 R²", 남.결정계수 == null ? "—" : 숫(남.결정계수)]].map(([a, b]) => <div key={a} className={s.칸}><span>{a}</span><b>{b}</b></div>)}</div></>}
        {수 && <><h3>결과</h3><div className={s.칸들}>{[["개수", 수.length.toLocaleString()], ["평균", 숫(수.reduce((a, b) => a + b / 수.length, 0))], ["최소", 숫(수.reduce((a, b) => Math.min(a, b)))], ["최대", 숫(수.reduce((a, b) => Math.max(a, b)))]].map(([a, b]) => <div key={a} className={s.칸}><span>{a}</span><b>{b}</b></div>)}</div></>}
        {r.나온 && <><h3>출력</h3><pre className={s.코드}>{r.나온}</pre></>}
      </div>}</div>
      {남?.남.length > 2 && <경향판 제목="관점별 수치 경향성: 남은 오차 (값 − 예측)" 값={남.남} 글={[]} 열들={{ 오차: 남.남 }} 기준={null} />}
      {!남 && 수?.length > 2 && <경향판 제목="관점별 수치 경향성: 결과" 값={수} 글={[]} 열들={{ 결과: 수 }} 기준={null} />}
    </div>
  );
}
