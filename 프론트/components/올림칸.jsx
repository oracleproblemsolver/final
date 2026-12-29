"use client";
// 올림칸 — 컨텐츠마다 자기 계산을 파일에 돌린다 (표: lib/일괄안내.js). 파일 → 연산 → 수치 → 관점별 경향성.
import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import dynamic from "next/dynamic";
import { 안내 } from "@/lib/일괄안내";
import { 숫 } from "@/lib/보임";
import 올림 from "./올림";
import s from "./도구.module.css";
const 경향판 = dynamic(() => import("./경향판"), { ssr: false }), 서버확인 = dynamic(() => import("./서버확인"), { ssr: false });
const 색 = { 참: s.참, 그대로: s.참, 거짓: s.거짓, 멈춤: s.거짓, 미결: s.미결, 줄여서: s.미결, 기각: s.기각, 거부: s.기각 };

export default function 올림칸({ 실험 }) {
  const 길 = usePathname() || "/", a = 실험 ? { 키: "실험", 매개: 실험.slug, ...실험 } : 길.startsWith("/lab/") ? null : 안내(길), [r, 놓기] = useState(null), [볼, 볼놓기] = useState("");
  useEffect(() => { 놓기(null); }, [길]);
  if (!a) return null;
  async function 연산(바이트, 이름, 셈) {
    const [{ 파일읽기 }, { 일괄 }, { 구독자 }, { 기록추가 }] = await Promise.all([import("@/lib/파일읽기"), import("@/lib/일괄"), import("@/lib/내구독"), import("@/lib/기록")]);
    if (셈) await 구독자.파일확인(바이트.length);
    const 표 = await 파일읽기.읽기(바이트, 이름), 답 = 일괄.돌리기(a.키, 표, a.매개); if (셈) await 구독자.실행하기(표.행.length, 이름);
    const c = 답.셈, 거짓 = c.거짓 || 0, 참 = c.참 || 0, 미결 = c.미결 || 0; if (참 + 거짓 + 미결) 기록추가({ 종류: "데이터", 제목: `${a.제목}: ${이름}`, 참, 거짓, 미결, 전체: 표.행.length, 판정: 거짓 ? "거짓" : 미결 ? "미결" : "참" });
    놓기({ 이름, 바이트, ...답 }); 볼놓기(답.궤적 ? Object.keys(답.궤적)[0] : 답.경향열 || "");
  }
  async function 받기() { const { 파일검증 } = await import("@/lib/파일검증"), u = URL.createObjectURL(new Blob([파일검증.표글([r.머리, ...r.행])], { type: "text/csv;charset=utf-8" })), x = document.createElement("a"); x.href = u; x.download = r.이름.replace(/\.[^.]+$/, "") + "_결과.csv"; x.click(); setTimeout(() => URL.revokeObjectURL(u), 5000); }
  const 곳 = r ? r.머리.indexOf(볼) : -1, 온 = 곳 > 0 ? r.행.filter((x) => typeof x[곳] === "number") : [], 볼것 = r ? (r.궤적 ? Object.keys(r.궤적) : r.요약.map((x) => x.이름)) : [];
  const 값 = r?.궤적?.[볼] || 온.map((x) => x[곳]), 열들 = r?.궤적 ? { [볼]: r.궤적[볼], ...r.궤적 } : Object.fromEntries([볼, ...볼것.filter((k) => k !== 볼 && k !== "하한" && k !== "상한")].map((k) => [k, r ? r.머리.indexOf(k) : -1]).filter(([, i]) => i > 0 && 온.every((x) => typeof x[i] === "number")).map(([k, i]) => [k, 온.map((x) => x[i])]));
  return (
    <div className={s.틀}>
      <올림 key={길} 제목={a.제목} 열={a.열말 || a.열} 예시={a.예시} 연산={연산} 비우기={() => 놓기(null)} />
      {r && <>
        <section className={s.판}><h2>수치 결과 <small className={s.작게}>{r.행.length.toLocaleString()}줄</small></h2>
          {r.말?.map((x) => <p key={x} style={{ overflowWrap: "anywhere" }}>{x}</p>)}{a.판정뜻 && <p className={s.작게}>{a.판정뜻}</p>}
          <div className={s.칸들}>{Object.entries(r.셈).map(([k, n]) => <div key={k} className={s.칸}><span>{k}</span><b className={색[k]}>{n.toLocaleString()}</b></div>)}{r.실패 > 0 && !r.셈.기각 && <div className={s.칸}><span>계산 못 한 줄</span><b className={s.거짓}>{r.실패}</b></div>}{r.요약.filter((x) => x.이름 === 볼).flatMap((x) => [["합", x.합], ["평균", x.평균], ["최소", x.최소], ["최대", x.최대]].map(([k, v]) => <div key={k} className={s.칸}><span>{x.이름} {k}</span><b>{숫(v, 5)}</b></div>))}</div>
          <div className={s.표틀}><table><thead><tr>{r.머리.map((h, i) => <th key={i}>{h}</th>)}</tr></thead><tbody>{r.행.slice(0, 200).map((x, i) => <tr key={i}>{x.map((v, j) => <td key={j}>{r.머리[j] === "판정" ? <b className={색[v]}>{v}</b> : typeof v === "number" ? 숫(v, 6) : v ?? "—"}</td>)}</tr>)}</tbody></table></div>
          <div className={s.줄}><button className={s.버튼} onClick={받기}>결과 CSV 받기</button>{r.행.length > 200 && <span className={s.작게}>화면에는 200줄까지 보입니다.</span>}</div>
          <서버확인 키={a.키} 매개={a.매개} 이름={r.이름} 바이트={r.바이트} />
        </section>
        {값.length > 0 && <>{볼것.length > 1 && <div className={`${s.줄} ${s.고르기}`}><label>경향을 볼 값<select value={볼} onChange={(e) => 볼놓기(e.target.value)}>{볼것.map((k) => <option key={k}>{k}</option>)}</select></label></div>}
          <경향판 제목={`관점별 수치 경향성: ${볼}`} 값={값} 글={[]} 열들={열들} 기준={r.공통 && 볼 === r.경향열 ? r.공통 : null} /></>}
      </>}
    </div>
  );
}
