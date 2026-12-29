"use client";
// 로봇판별 — 2관절 팔의 명령을 '그대로 / 줄여서 / 멈춤' 으로 가린다. 직접 조작 · 목표 시험 · 로그 파일.
import { useMemo, useState } from "react";
import { 로봇판정 } from "@/lib/로봇판정";
import { 파일읽기 } from "@/lib/파일읽기";
import { 기록추가 } from "@/lib/기록";
import { 숫, 퍼 } from "@/lib/보임";
import { 내것 } from "@/lib/내구독";
import 경향판 from "./경향판";
import s from "./도구.module.css";

const R = new 로봇판정(), e = R.e, 색 = { 그대로: s.참, 줄여서: s.미결, 멈춤: s.거짓, 거부: s.기각 };
const X = (x) => 130 + x * 420, Y = (y) => 210 - y * 420;
const 칸 = (이름, 값, c) => <div className={s.칸} key={이름}><span>{이름}</span><b className={c}>{값}</b></div>;
const 로그예 = "q1,q2,w1,w2\n-0.8,1.2,0.1,0.1\n-0.8,1.2,1.5,0.4\n-0.9,1.1,-0.2,0.1\n-1.19,1.2,-0.2,0.0\n0.99,1.2,0.4,0\n-0.5,1.4,,0.2";

function 팔({ q, 길, 목표 }) {
  const a = R.팔꿈치(q), b = R.끝위치(q);
  return (
    <svg className={s.그림} viewBox="0 0 440 390" role="img" aria-label="로봇 팔 자세와 작업 공간">
      <rect x={X(e.작업하한[0])} y={Y(e.작업상한[1])} width={X(e.작업상한[0]) - X(e.작업하한[0])} height={Y(e.작업하한[1]) - Y(e.작업상한[1])} fill="#eef2ff" stroke="#a5b4fc" strokeDasharray="5 4" />
      <rect x="0" y={Y(e.표면높이)} width="440" height="90" fill="#fecaca" opacity=".55" /><text x="8" y={Y(e.표면높이) + 16} fontSize="12" fill="#991b1b">환자 표면</text><text x={X(e.작업하한[0]) + 6} y={Y(e.작업상한[1]) + 15} fontSize="12" fill="#4338ca">작업 공간</text>
      {길 && <polyline points={길.map((p) => `${X(p.끝[0])},${Y(p.끝[1])}`).join(" ")} fill="none" stroke="#0ea5e9" strokeWidth="2.5" />}
      {목표 && <path d={`M${X(목표[0]) - 6} ${Y(목표[1])}h12M${X(목표[0])} ${Y(목표[1]) - 6}v12`} stroke="#b91c1c" strokeWidth="2.5" />}
      <polyline points={[[0, 0], a, b].map((p) => `${X(p[0])},${Y(p[1])}`).join(" ")} fill="none" stroke="#1e293b" strokeWidth="9" strokeLinecap="round" strokeLinejoin="round" /><circle cx={X(0)} cy={Y(0)} r="9" fill="#1e293b" /><circle cx={X(b[0])} cy={Y(b[1])} r="6" fill="#4f46e5" />
    </svg>
  );
}

export default function 로봇판별() {
  const [v, 놓기] = useState({ q1: -0.8, q2: 1.2, w1: 0.3, w2: 0.2 }), [목표, 목표놓기] = useState({ x: "0.40", y: "-0.30" }), [안전, 안전놓기] = useState(true), [로그, 로그놓기] = useState(null), [오류, 오류놓기] = useState("");
  const q = [v.q1, v.q2], r = R.판정(q, [v.w1, v.w2]);
  const 시 = useMemo(() => { try { const t = [목표.x, 목표.y].map((x) => (x.trim() === "" ? NaN : Number(x))); return { t, 켬: R.시뮬(t, 600, true), 끔: R.시뮬(t, 600, false) }; } catch (x) { return { 오류: x.message }; } }, [목표]);
  const 고 = 시.오류 ? null : 안전 ? 시.켬 : 시.끔;
  const 흐름 = useMemo(() => { if (!고) return null; const 뽑 = 고.길.filter((_, i) => i % 5 === 0), y = 뽑.map((p) => p.끝[1]); return { 값: y, 열들: { "끝 높이": y, "끝 가로": 뽑.map((p) => p.끝[0]), 관절1: 뽑.map((p) => p.q[0]), 관절2: 뽑.map((p) => p.q[1]) }, 글: [] }; }, [고]);
  async function 열기(바이트, 이름, 셈 = true) { 오류놓기(""); try { if (셈) 내것.파일확인(바이트.length); const x = R.로그(await 파일읽기.읽기(바이트, 이름)); if (셈) 내것.실행하기(x.전체, 이름); 로그놓기({ 이름, ...x }); 기록추가({ 종류: "데이터", 제목: "로봇 " + 이름, 참: x.그대로, 거짓: x.멈춤 + x.거부, 미결: x.줄여서, 전체: x.전체, 판정: x.멈춤 + x.거부 ? "거짓" : x.줄여서 ? "미결" : "참" }); } catch (x) { 로그놓기(null); 오류놓기(x.message); } }
  const 밀 = (k, 이름, a, b, 단위) => <label key={k}><span>{이름}: <b>{v[k].toFixed(2)}</b> {단위}</span><input type="range" min={a} max={b} step="0.01" value={v[k]} onChange={(x) => 놓기({ ...v, [k]: +x.target.value })} /></label>;
  return (
    <div className={s.틀}>
      <h1 style={{ margin: "0 0 4px" }}>로봇 판별</h1>
      <p className={s.작게} style={{ marginBottom: 14 }}>환자 곁에서 움직이는 2관절 팔의 명령을 0.01초마다 <b>그대로 · 줄여서 · 멈춤</b>으로 가립니다. 로봇/모델.py 와 같은 계산이고, 300개 표본에서 원본과 값이 같은지 시험했습니다. 보여 주기용이며 실제 장비를 제어하지 않습니다.</p>
      <div className={s.셋} style={{ marginBottom: 16 }}>
        <section className={s.판}><h2>자세와 명령을 움직여 보기</h2><팔 q={q} />
          <div className={s.줄}>{밀("q1", "관절 1", -2, 1, "rad")}{밀("q2", "관절 2", 0.1, 2.6, "rad")}{밀("w1", "속도 명령 1", -3, 3, "rad/s")}{밀("w2", "속도 명령 2", -3, 3, "rad/s")}</div></section>
        <section className={s.판}><h2>판정</h2>
          <p className={s.큰}><b className={색[r.판정]}>{r.판정}</b><span>허용 배율 {퍼(r.배율 * 100)}{r.사유.length > 0 && ` · 막은 제약: ${r.사유.join(", ")}`}</span></p>
          {Object.entries(r.배율들).map(([k, x]) => <div key={k} className={s.막대}><span>{k}</span><i><i style={{ width: x * 100 + "%" }} /></i><span>{퍼(x * 100, 0)}</span></div>)}
          <div className={s.칸들}>{칸("나갈 속도 1", 숫(r.나갈속도[0], 3))}{칸("나갈 속도 2", 숫(r.나갈속도[1], 3))}{칸("끝 위치 (m)", r.끝.map((x) => x.toFixed(3)).join(", "))}{칸("끝 속도 상한 (m/s)", 숫(r.끝속도, 3), r.끝속도 > e.최대끝속도 ? s.거짓 : "")}{칸("누르는 힘 (N)", 숫(r.힘, 3), r.힘 > e.최대힘 ? s.거짓 : "")}</div>
          <p className={s.작게}>한계: 관절 속도 {e.최대관절속도} rad/s, 끝 속도 {e.최대끝속도} m/s, 힘 {e.최대힘} N. 배율은 다섯 제약 중 가장 작은 값입니다.</p></section>
      </div>
      <section className={s.판}><h2>목표를 주고 6초 돌려 보기</h2>
        <div className={s.줄}><label>목표 가로 x (m)<input inputMode="decimal" value={목표.x} onChange={(x) => 목표놓기({ ...목표, x: x.target.value })} /></label><label>목표 높이 y (m)<input inputMode="decimal" value={목표.y} onChange={(x) => 목표놓기({ ...목표, y: x.target.value })} /></label>{[["안전 계층 켬", true], ["안전 계층 끔", false]].map(([n, b]) => <button key={n} className={`${s.버튼} ${안전 === b ? s.켜짐 : ""}`} aria-pressed={안전 === b} onClick={() => 안전놓기(b)}>{n}</button>)}</div>
        {시.오류 ? <p className={s.오류}>{시.오류}</p> : <><div className={s.셋} style={{ marginTop: 12 }}><팔 q={고.길[고.길.length - 1].q} 길={고.길} 목표={시.t} />
          <div className={s.표틀} style={{ margin: 0 }}><table><thead><tr><th></th><th>안전 계층 켬</th><th>안전 계층 끔</th></tr></thead><tbody>{[["최대 힘 (N)", (z) => 숫(z.최대힘, 3), (z) => z.최대힘 > e.최대힘], ["한계를 어긴 주기", (z) => z.위반.toLocaleString(), (z) => z.위반 > 0], ["줄인 주기", (z, 켬) => (켬 ? z.줄임 : "—")], ["멈춘 주기", (z, 켬) => (켬 ? z.멈춤 : "—")], ["목표까지 남은 거리 (m)", (z) => 숫(z.남은거리, 3)]].map(([n, f, 나쁨]) => <tr key={n}><td>{n}</td><td className={나쁨?.(시.켬) ? s.거짓 : 나쁨 ? s.참 : ""}>{f(시.켬, true)}</td><td className={나쁨?.(시.끔) ? s.거짓 : 나쁨 ? s.참 : ""}>{f(시.끔, false)}</td></tr>)}</tbody></table></div></div>
          <p className={s.작게}>표면 높이는 −0.25m 입니다. 목표를 그 아래로 두면 안전 계층이 힘 한계에서 붙잡습니다. 센서 고장이나 구동 지연은 이 화면에 넣지 않았습니다.</p></>}
      </section>
      {흐름 && <경향판 {...흐름} 기준={[e.작업하한[1], e.작업상한[1]]} />}
      <section className={s.판}><h2>로봇 로그 파일 검증</h2>
        <label className={s.드롭}><input className={s.숨김} type="file" accept=".csv,.tsv,.txt,.json,.xlsx" onChange={async (x) => { const f = x.target.files?.[0]; x.target.value = ""; if (f) 열기(new Uint8Array(await f.arrayBuffer()), f.name); }} /><b>로그 올리기</b><small>열 이름 q1, q2 (관절각 rad), w1, w2 (속도 명령 rad/s)</small></label>
        <div className={s.줄}><button className={s.버튼} onClick={() => 열기(new TextEncoder().encode(로그예), "예시 로그.csv", false)}>예시 로그로 해보기</button></div>
        {오류 && <p className={s.오류} role="alert">{오류}</p>}
        {로그 && <><div className={s.칸들}>{["그대로", "줄여서", "멈춤", "거부"].map((k) => 칸(k, 로그[k].toLocaleString(), 색[k]))}{칸("전체", 로그.전체.toLocaleString())}</div><div className={s.표틀}><table><thead><tr><th>줄</th><th>q1</th><th>q2</th><th>w1</th><th>w2</th><th>배율</th><th>판정</th><th>막은 제약</th></tr></thead><tbody>{로그.줄들.slice(0, 200).map((x) => <tr key={x.줄}><td>{x.줄}</td>{x.값.map((y, i) => <td key={i}>{숫(y)}</td>)}<td>{퍼((x.배율 ?? NaN) * 100)}</td><td><b className={색[x.판정]}>{x.판정}</b></td><td>{x.사유?.join(", ") || x.까닭 || ""}</td></tr>)}</tbody></table></div></>}
      </section>
    </div>
  );
}
