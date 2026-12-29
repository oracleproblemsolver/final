"use client";
// 난제계산기 — 난제마다 셀 수 있는 값을 직접 계산하고, 연구 코드가 잰 경향(신뢰구간)을 나란히 보인다.
import { useEffect, useMemo, useState } from "react";
import { 난제계산 } from "@/lib/난제계산";
import { 루트, 경로, 확인 } from "@/lib/식별";
import { 숫 } from "@/lib/보임";
import s from "./도구.module.css";

function 포함증명(n) {
  if (!(Number.isInteger(n) && n >= 2 && n <= 4096)) throw new Error("장부 크기는 2 이상 4096 이하의 정수로 넣어 주세요.");
  const ids = Array.from({ length: n }, (_, i) => "번호-" + i), 내것 = ids[n >> 1], r = 루트(ids), 길 = 경로(ids, 내것), 맞음 = 확인(내것, 길, r), 가짜 = 확인("번호-가짜", 길, r);
  return { 길이: 길.length, 만듦: 2 * n - 1, 맞음, 가짜, 판정: 맞음 && !가짜 ? "참" : "거짓" };
}
const 문제들 = [
  { 키: "리만", 제목: "리만 가설", 묻기: "높이 T 까지 임계선 위 영점의 수가 이론값 θ(T)/π+1 과 1 안에서 맞나", 칸: [["T (15~100)", 50]], 셈: (T) => 난제계산.리만(T), 보임: (r) => [["임계선 위 영점", r.영점.length + "개"], ["이론값", 숫(r.예상)], ["차이", 숫(r.차, 3)], ["첫 영점들", r.영점.slice(0, 4).map((x) => x.toFixed(4)).join(", ")]], 갈래: ["영점을 부호 변화와 이분법으로 가둠", "반지름 √p 원 위의 고윳값에 빗댐", "곱(소수)을 로그로 펴 합으로", "제타의 영점 자체가 대수 대상"] },
  { 키: "BSD", 제목: "BSD 추측", 묻기: "y² = x³ + ax + b 의 점 개수가 하세 부등식 |p+1−N| ≤ 2√p 를 지키나", 칸: [["a", -1], ["b", 0], ["소수 한계", 1000]], 셈: (a, b, X) => 난제계산.타원곡선(a, b, X), 보임: (r) => [["센 소수", r.센 + "개"], ["벗어난 소수", r.벗어남 + "개"], ["한계 대비 최대", 숫(r.최대비, 3)], ["Π Nₚ/p", 숫(r.곱)], ["마지막", `p=${r.마지막.p}, N=${r.마지막.N}`]], 갈래: ["소수마다 점을 모두 셈", "프로베니우스 2×2 행렬의 대각합 p+1−N", "Π Nₚ/p 의 성장률이 계수를 가리킴", "곡선 위 유리점의 수"] },
  { 키: "양밀스", 제목: "양–밀스 질량 간극", 묻기: "2차원 격자 SU(2) 의 간극 L·ln(I₁/I₂) 이 0 보다 큰가", 칸: [["결합 β", 2], ["둘레 L", 4]], 셈: (b, L) => 난제계산.양밀스(b, L), 보임: (r) => [["고윳값 비 λ₁/λ₀", 숫(r.비)], ["질량 간극", 숫(r.간극)]], 갈래: ["베셀 급수의 합", "전달행렬의 고윳값 비", "비를 로그로 매핑해 질량으로", "고윳값은 스펙트럼 곡선 위의 점"] },
  { 키: "나비에스톡스", 제목: "나비에–스톡스", 묻기: "1차원 버거스 흐름의 에너지가 처음 값을 넘지 않나", 칸: [["점성 ν (0.02~1)", 0.1], ["시간 T (~10)", 2]], 셈: (n, T) => 난제계산.유체(n, T), 보임: (r) => [["처음 에너지", 숫(r.처음)], ["끝 에너지", 숫(r.끝)], ["최대 기울기", 숫(r.최대기울기)], ["계산 걸음", r.걸음.toLocaleString()]], 갈래: ["4차 룽게–쿠타로 적분", "반대칭 이류항은 에너지를 만들지 않음", "에너지를 로그로 펴 감쇠율로", "특이점이 생기는지는 남는 문제"] },
  { 키: "호지", 제목: "호지 추측", 묻기: "차수 d 곡면의 호지 수가 뇌터 공식 (K²+χ)/12 = 1+h²⁰ 에 맞나", 칸: [["차수 d", 4]], 셈: (d) => 난제계산.호지(d), 보임: (r) => [["h¹¹", r.h11.toLocaleString()], ["h²⁰", r.h20.toLocaleString()], ["오일러 수 χ", r.오일러.toLocaleString()], ["(K²+χ)/12", r.뇌터.toLocaleString()]], 갈래: ["정수 셈으로 정확히", "H² 의 직교 분해", "갈루아 궤도로 유리 류를 나눔", "대수적 순환이 h¹¹ 칸에 놓임"] },
  { 키: "PNP", 제목: "P vs NP", 묻기: "포함증명은 몇 단계로 확인되고, 가짜 번호는 걸러지나", 칸: [["장부 크기 (~4096)", 1024]], 셈: 포함증명, 보임: (r) => [["확인 단계", r.길이 + "단계"], ["장부 만들기", r.만듦.toLocaleString() + "번 해시"], ["내 번호", r.맞음 ? "통과" : "실패"], ["가짜 번호", r.가짜 ? "통과(문제)" : "걸러짐"]], 갈래: ["걸음 수를 셈", "이차 연립의 계수 문제", "2^(cn) 을 로그로 매핑해 c 로", "행렬식과 퍼머넌트의 차이"] },
];
const 이름 = ["수치해석", "선형대수", "산술 텐서 기하", "대수기하"];

function 카드({ p, 경 }) {
  const [값, 값놓기] = useState(p.칸.map(([, v]) => String(v))), [늦, 늦놓기] = useState(null);
  useEffect(() => { const t = setTimeout(() => 늦놓기(값), 250); return () => clearTimeout(t); }, [값]);
  const r = useMemo(() => { if (!늦) return null; try { return p.셈(...늦.map((x) => (x.trim() === "" ? NaN : Number(x)))); } catch (e) { return { 오류: e.message }; } }, [늦, p]);
  return (
    <section className={s.판}><h2>{p.제목}</h2><p className={s.작게}>{p.묻기}</p>
      <div className={s.줄}>{p.칸.map(([n], i) => <label key={n}>{n}<input inputMode="decimal" value={값[i]} onChange={(e) => 값놓기(값.map((x, j) => (j === i ? e.target.value : x)))} /></label>)}</div>
      {!r ? <p className={s.작게}>계산 중…</p> : r.오류 ? <p className={s.오류}>{r.오류}</p> : <><p className={s.답}><b className={s[r.판정]}>{r.판정}</b></p><div className={s.칸들}>{p.보임(r).map(([a, b]) => <div key={a} className={s.칸}><span>{a}</span><b>{b}</b></div>)}</div></>}
      <details><summary>네 갈래로 읽기와 연구 경향 {경.length}건</summary>
        <div className={s.표틀}><table><tbody>{p.갈래.map((x, i) => <tr key={i}><td style={{ whiteSpace: "nowrap" }}><b>{이름[i]}</b></td><td>{x}</td></tr>)}</tbody></table></div>
        <div className={s.표틀}><table><thead><tr><th>명제</th><th>추정</th><th>95% 구간</th><th>이론</th><th>판정</th></tr></thead><tbody>{경.map((x) => <tr key={x.명제}><td className={s.글}>{x.명제}</td><td>{숫(x.추정)}</td><td>{x.하한 == null ? "—" : `${숫(x.하한)} ~ ${숫(x.상한)}`}</td><td>{숫(x.이론)}</td><td style={{ whiteSpace: "nowrap" }}><b className={{ "경향 일치": s.참, 어긋남: s.거짓, "아직 모름": s.미결 }[x.판정] || s.기각}>{x.판정}</b></td></tr>)}</tbody></table></div></details>
    </section>
  );
}
export default function 난제계산기({ 경향들 }) { return <div className={`${s.틀} ${s.셋}`}>{문제들.map((p) => <카드 key={p.키} p={p} 경={경향들[p.키] || []} />)}</div>; }
