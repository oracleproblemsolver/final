"use client";
// 파일검증기 — 파일을 올리면 판정 · 수치 · 네 갈래 경향이 한 번에 나온다. 파일은 브라우저 안에서만 읽는다.
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { 파일읽기 } from "@/lib/파일읽기";
import { 파일검증 } from "@/lib/파일검증";
import { 예제들 } from "@/lib/예제들";
import { 기록추가 } from "@/lib/기록";
import { 불러, 저장 } from "@/lib/브릿지";
import { 숫, 퍼 } from "@/lib/보임";
import { 내것 } from "@/lib/내구독";
import 경향판 from "./경향판";
import s from "./도구.module.css";

const 공정예 = "시각,두께,온도,압력,하한,상한\n" + Array.from({ length: 48 }, (_, i) => { const t = 0.012 * i + 0.09 * Math.sin(i * 2.4) + 0.05 * Math.sin(i * 5.1); return [i + 1, (10 + t).toFixed(3), (180 + 9 * t + 0.4 * Math.sin(i * 1.7)).toFixed(1), (2.5 + 0.1 * Math.cos(i * 3.3)).toFixed(2), 9.5, 10.5].join(","); }).join("\n");
const 보기들 = [{ 이름: "공정 두께 48줄", csv: 공정예 }, ...예제들.slice(0, 3).map((e) => ({ 이름: e.제목, csv: e.csv }))];
const 칸 = (이름, 값, 색) => <div className={s.칸} key={이름}><span>{이름}</span><b className={색}>{값}</b></div>;

function 위치그림({ 줄들 }) {
  const 점 = 줄들.filter((r) => r.위치 != null), 걸음 = Math.max(1, Math.ceil(점.length / 800)), 뽑 = 점.filter((r, i) => r.판정 !== "참" || i % 걸음 === 0).slice(0, 2000), 끝 = Math.max(1, 줄들.length - 1);
  const y = (p) => 150 - Math.max(-40, Math.min(140, p)) * 1.0;
  return (
    <svg className={s.그림} viewBox="0 0 700 200" role="img" aria-label="줄마다 값이 기준 안 어디에 있는지">
      <rect x="0" y={y(100)} width="700" height={y(0) - y(100)} fill="#dcfce7" /><line x1="0" x2="700" y1={y(100)} y2={y(100)} stroke="#15803d" /><line x1="0" x2="700" y1={y(0)} y2={y(0)} stroke="#15803d" />
      <text x="6" y={y(100) - 5} fontSize="11" fill="#166534">상한</text><text x="6" y={y(0) + 13} fontSize="11" fill="#166534">하한</text>
      {뽑.map((r) => <circle key={r.번호} cx={10 + (r.번호 / 끝) * 680} cy={y(r.위치)} r={r.판정 === "참" ? 2.6 : 4} fill={{ 참: "#15803d", 거짓: "#b91c1c", 미결: "#ca8a04" }[r.판정]}><title>{`${r.줄}줄: ${r.값} (${r.판정})`}</title></circle>)}
    </svg>
  );
}

export default function 파일검증기({ 제목 = "파일 검증", 큰제목 = true }) {
  const [파일, 파일놓기] = useState(null), [설정, 설정놓기] = useState(null), [오류, 오류놓기] = useState(""), [읽는중, 읽는중놓기] = useState(false), [끌림, 끌림놓기] = useState(false), [붙임, 붙임놓기] = useState(false), [보기, 보기놓기] = useState("벗어난 줄"), [구, 구놓기] = useState(null);
  const 결과칸 = useRef(null), 차례 = useRef(0);

  // 예시는 한도에 넣지 않고, 읽기나 판정에 실패한 파일도 세지 않는다
  async function 열기(바이트, 이름, 셈 = true) {
    const 나 = ++차례.current; 읽는중놓기(true); 오류놓기("");
    try {
      if (셈) 내것.파일확인(바이트.length);
      const 표 = await 파일읽기.읽기(바이트, 이름), 검 = new 파일검증(표), 처음 = 검.추천(), r = 검.판정하기(처음);
      const 지문 = [...new Uint8Array(await crypto.subtle.digest("SHA-256", 바이트))].map((x) => x.toString(16).padStart(2, "0")).join("");
      if (나 !== 차례.current) return;
      if (셈) { 내것.실행하기(표.행.length, 이름); 구놓기(내것.내구독()); }
      파일놓기({ 이름, 크기: 바이트.length, 지문, 검, 상태: 검.상태() }); 설정놓기(처음); 보기놓기(r.거짓 + r.기각 + r.미결 ? "벗어난 줄" : "전체");
      기록추가({ 종류: "데이터", 제목: 이름, 참: r.참, 거짓: r.거짓, 미결: r.미결, 전체: r.전체, 판정: r.요약 });
      setTimeout(() => 결과칸.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
    } catch (e) { if (나 === 차례.current) { 파일놓기(null); 오류놓기(e?.message || "파일을 읽지 못했습니다."); } }
    finally { if (나 === 차례.current) 읽는중놓기(false); }
  }
  const 글로 = (글, 이름, 셈) => 열기(new TextEncoder().encode(글), 이름, 셈);
  async function 고름(f) { if (!f) return; if (f.size > 파일읽기.최대크기) { 오류놓기("20MB 이하 파일만 볼 수 있습니다."); return; } 열기(new Uint8Array(await f.arrayBuffer()), f.name); }
  useEffect(() => { 구놓기(내것.내구독()); const 미리 = 불러("데이터_미리", null); if (미리?.글) { 저장("데이터_미리", null); 글로(미리.글, 미리.이름 || "예제.csv", false); } }, []);

  const [결과, 판정오류] = useMemo(() => { if (!파일) return [null, ""]; try { return [파일.검.판정하기(설정), ""]; } catch (e) { return [null, e.message]; } }, [파일, 설정]);
  const 경 = useMemo(() => {
    if (!결과) return null; const { 머리, 행 } = 파일.검.표, 줄 = 결과.줄들.filter((r) => Number.isFinite(r.값));
    const 뺌 = 설정.기준 === "파일" ? [설정.하한열, 설정.상한열] : [파일.검.열("하한"), 파일.검.열("상한")];
    const 쓸 = [설정.값열, ...파일.검.숫자열들().filter((i) => i !== 설정.값열 && !뺌.includes(i))].slice(0, 8), 온 = 행.filter((r) => 쓸.every((i) => Number.isFinite(파일검증.수(r[i]))));
    return { 값: 줄.map((r) => r.값), 글: 줄.map((r) => r.원문), 열들: Object.fromEntries(쓸.map((i) => [`${머리[i]}${쓸.some((j) => j !== i && 머리[j] === 머리[i]) ? `(${i + 1})` : ""}`, 온.map((r) => 파일검증.수(r[i]))])) };
  }, [파일, 결과, 설정]);

  const 바꿈 = (k) => (e) => 설정놓기({ ...설정, [k]: k.endsWith("열") ? Number(e.target.value) : e.target.value });
  function 기준바꿈(e) { const 기준 = e.target.value, 공 = 결과?.공통; 설정놓기({ ...설정, 기준, ...(기준 === "직접" && 공 ? { 하한: String(+공[0].toPrecision(6)), 상한: String(+공[1].toPrecision(6)) } : {}) }); }
  function 내려받기() { const u = URL.createObjectURL(new Blob([파일.검.내보내기(결과)], { type: "text/csv;charset=utf-8" })), a = document.createElement("a"); a.href = u; a.download = 파일.이름.replace(/\.[^.]+$/, "") + "_판정.csv"; a.click(); setTimeout(() => URL.revokeObjectURL(u), 5000); }

  const H = 큰제목 ? "h1" : "h2", 골라 = 결과 ? 결과.줄들.filter((r) => 보기 === "전체" || r.판정 !== "참") : [], 정렬 = 보기 === "전체" ? 골라 : [...골라].sort((a, b) => (a.여유 ?? Infinity) - (b.여유 ?? Infinity));
  return (
    <div className={s.틀}>
      <section className={s.판}>
        <H style={{ margin: "0 0 4px", fontSize: 큰제목 ? 28 : 20 }}>{제목}</H>
        <p className={s.작게} style={{ marginBottom: 12 }}>파일을 올리면 줄마다 참·거짓·미결을 가리고, 통과율과 여유, 네 갈래 경향성을 숫자로 보여 줍니다. 파일은 이 브라우저 안에서만 읽고 서버로 보내지 않습니다.</p>
        <label className={`${s.드롭} ${끌림 ? s.끌림 : ""}`} onDragOver={(e) => { e.preventDefault(); 끌림놓기(true); }} onDragLeave={() => 끌림놓기(false)} onDrop={(e) => { e.preventDefault(); 끌림놓기(false); 고름(e.dataTransfer.files?.[0]); }}>
          <input className={s.숨김} type="file" accept=".csv,.tsv,.txt,.json,.xlsx" onChange={(e) => { 고름(e.target.files?.[0]); e.target.value = ""; }} />
          <b>{읽는중 ? "읽는 중…" : "파일 올리기"}</b><small>엑셀(.xlsx) · CSV · TSV · JSON, {구?.한도.파일MB ?? 2}MB 이하. 끌어다 놓아도 됩니다.</small>
        </label>
        <div className={s.줄}>{보기들.map((e) => <button key={e.이름} className={s.버튼} onClick={() => 글로(e.csv, e.이름 + ".csv", false)}>예시: {e.이름}</button>)}<button className={s.버튼} aria-expanded={붙임} onClick={() => 붙임놓기(!붙임)}>표 붙여넣기</button></div>
        {붙임 && <form style={{ marginTop: 10 }} onSubmit={(e) => { e.preventDefault(); 글로(new FormData(e.currentTarget).get("글"), "붙여넣은 표.txt"); }}><textarea name="글" rows={5} required aria-label="붙여넣을 표" placeholder={"엑셀에서 복사한 칸이나 숫자 목록\n예) 값\n9.8\n10.1"} /><button className={s.버튼} style={{ marginTop: 6 }}>검증하기</button></form>}
        {오류 && <p className={s.오류} role="alert">{오류}{/다 썼습니다|까지입니다/.test(오류) && <> <Link href="/credit/" style={{ textDecoration: "underline" }}>크레딧·요금제 보기</Link></>}</p>}
        {구 && <p className={s.작게}>이번 달 남은 실행 {Math.max(0, 구.한도.월실행 - 구.사용.실행).toLocaleString()}/{구.한도.월실행.toLocaleString()}회 · 크레딧 {구.크레딧.toLocaleString()} · 예시는 세지 않습니다. <Link href="/credit/">크레딧 충전</Link></p>}
      </section>

      {파일 && (
        <div ref={결과칸} style={{ scrollMarginTop: 90 }}>
          <section className={s.판}>
            <h2>{파일.이름}</h2>
            <p className={s.작게}>{파일.검.표.시트 ? `시트 '${파일.검.표.시트}' · ` : ""}{파일.상태.줄수.toLocaleString()}줄 × {파일.상태.열수}열 · 빈칸 {파일.상태.빈칸.toLocaleString()} · 겹친 줄 {파일.상태.겹침.toLocaleString()} · 칸 수가 다른 줄 {파일.상태.칸안맞음.toLocaleString()} · {숫(파일.크기 / 1024, 3)}KB</p>
            <p className={s.작게} title={파일.지문}>SHA-256 지문 <code style={{ overflowWrap: "anywhere" }}>{파일.지문}</code></p>
            <div className={s.줄}>
              <label>검사할 열<select value={설정.값열} onChange={바꿈("값열")}>{파일.검.표.머리.map((h, i) => <option key={i} value={i}>{h}</option>)}</select></label>
              <label>기준<select value={설정.기준} onChange={기준바꿈}>{Object.entries(파일검증.기준들).filter(([k]) => k !== "파일" || 설정.하한열 >= 0 && 설정.상한열 >= 0).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
              {설정.기준 === "직접" && <><label>하한<input inputMode="decimal" value={설정.하한} onChange={바꿈("하한")} /></label><label>상한<input inputMode="decimal" value={설정.상한} onChange={바꿈("상한")} /></label></>}
            </div>
            {판정오류 && <p className={s.오류} role="alert">{판정오류}</p>}
          </section>

          {결과 && <>
            <section className={s.판}>
              <h2>판정</h2>
              <p className={s.큰}><b className={s[결과.요약]}>{결과.요약}</b><span>통과율 <b style={{ fontSize: 22 }}>{퍼(결과.통과율)}</b></span>{결과.공통 && <span>기준 {숫(결과.공통[0], 5)} ~ {숫(결과.공통[1], 5)}{["사분위", "삼시그마"].includes(설정.기준) ? " (자료에서 자동 계산)" : ""}</span>}</p>
              <div className={s.칸들}>{칸("참", 결과.참.toLocaleString(), s.참)}{칸("거짓", 결과.거짓.toLocaleString(), s.거짓)}{칸("미결(경계)", 결과.미결.toLocaleString(), s.미결)}{칸("기각(숫자 아님)", 결과.기각.toLocaleString(), s.기각)}</div>
              {결과.최악 && <p>{결과.최악.여유 < 0 ? <>가장 많이 벗어난 곳은 <b>{결과.최악.줄}줄</b>, 값 {숫(결과.최악.값, 6)} 으로 기준을 <b className={s.거짓}>{숫(-결과.최악.여유)}</b> 넘었습니다.</> : <>기준에 가장 가까운 곳은 <b>{결과.최악.줄}줄</b>, 값 {숫(결과.최악.값, 6)} 이고 여유는 <b>{숫(결과.최악.여유)}</b> 입니다.</>}</p>}
              <위치그림 줄들={결과.줄들} />
              <div className={s.칸들}>{[["평균", 숫(결과.통계.평균, 5)], ["표준편차", 숫(결과.통계.표준편차)], ["중앙값", 숫(결과.통계.중앙값, 5)], ["최소", 숫(결과.통계.최소, 5)], ["최대", 숫(결과.통계.최대, 5)]].map(([a, b]) => 칸(a, b))}{결과.Cpk != null && [칸("Cp", 숫(결과.Cp, 3)), 칸("Cpk", 숫(결과.Cpk, 3), 결과.Cpk >= 1.33 ? s.참 : 결과.Cpk >= 1 ? s.미결 : s.거짓)]}</div>
              {결과.Cpk != null && <p className={s.작게}>Cpk 는 기준까지의 여유를 흩어짐(3σ)으로 나눈 값입니다. 보통 1.33 이상이면 넉넉하고 1 미만이면 모자랍니다.</p>}
            </section>
            <경향판 값={경.값} 글={경.글} 열들={경.열들} 기준={결과.공통} />
            <section className={s.판}>
              <h2>줄별 결과</h2>
              <div className={s.줄}>{["벗어난 줄", "전체"].map((k) => <button key={k} className={`${s.버튼} ${보기 === k ? s.켜짐 : ""}`} aria-pressed={보기 === k} onClick={() => 보기놓기(k)}>{k} {(k === "전체" ? 결과.전체 : 결과.전체 - 결과.참).toLocaleString()}</button>)}<button className={s.버튼} onClick={내려받기}>판정 결과 CSV 받기</button></div>
              {정렬.length ? <div className={s.표틀}><table><thead><tr><th>줄</th><th>{파일.검.표.머리[설정.값열]}</th><th>하한</th><th>상한</th><th>여유</th><th>위치</th><th>판정</th></tr></thead><tbody>{정렬.slice(0, 200).map((r) => <tr key={r.번호}><td>{r.줄}</td><td>{r.원문 || "(빈칸)"}</td><td>{숫(r.하한, 5)}</td><td>{숫(r.상한, 5)}</td><td>{숫(r.여유)}</td><td>{퍼(r.위치 ?? NaN, 0)}</td><td><b className={s[r.판정]}>{r.판정}</b></td></tr>)}</tbody></table></div> : <p>벗어난 줄이 없습니다.</p>}
              {정렬.length > 200 && <p className={s.작게}>화면에는 200줄까지 보입니다. 나머지는 CSV 로 받으세요.</p>}
              <p className={s.작게}>여유는 가까운 쪽 기준까지의 거리이고, 음수면 그만큼 벗어난 것입니다. 위치는 하한이 0%, 상한이 100%입니다.</p>
            </section>
          </>}
        </div>
      )}
    </div>
  );
}
