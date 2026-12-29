"use client";
// 보안 — 백엔드 보안 모델을 브라우저에서 직접 돌려 보인다: 샤미르 금고(조각) · Merkle 식별 · scrypt/세션.
import { useMemo, useState } from "react";
import { 나눔, 복원, hex } from "@/lib/샤미르";
import { 새번호, 루트, 경로, 확인 } from "@/lib/식별";
import s from "./보안.module.css";

export default function 보안() {
  // 샤미르 데모
  const [비밀, 비밀Set] = useState("my-master-key");
  const [k, kSet] = useState(3), [n, nSet] = useState(5);
  const [고름, 고름Set] = useState([0, 2, 4]);
  const 조각 = useMemo(() => 나눔(new TextEncoder().encode(비밀), Math.min(k, n), n), [비밀, k, n]);
  const 모음 = 고름.filter((i) => i < n).map((i) => 조각[i]);
  const 복원됨 = 모음.length >= k ? new TextDecoder().decode(복원(모음.slice(0, k))) : null;
  const 성공 = 복원됨 === 비밀;
  function 토글(i) { 고름Set((g) => g.includes(i) ? g.filter((x) => x !== i) : [...g, i]); }

  // Merkle 식별 데모
  const [장부] = useState(() => [새번호(), 새번호(), 새번호(), 새번호(), 새번호()]);
  const [나] = useState(() => 장부[2]);
  const 루트값 = useMemo(() => 루트(장부), [장부]);
  const 길 = useMemo(() => 경로(장부, 나), [장부]);
  const 참 = 확인(나, 길, 루트값);

  return (
    <div className={s.틀}>
      <header className={s.머리}>
        <h1>보안 — 직접 돌려 보기</h1>
        <p>판정뱅크의 보안은 설명이 아니라 코드예요. 백엔드와 같은 방식을 이 화면에서 바로 돌려 봅니다.</p>
      </header>

      <section className={s.블록}>
        <h2>① 샤미르 금고 — 털어도 가져갈 게 없다</h2>
        <p className={s.설명}>주열쇠를 통째로 두지 않고 <b>n조각</b>으로 나눠, <b>k조각</b>이 모여야만 복원됩니다. 조각 몇 개로는 아무 정보도 안 나와요.</p>
        <div className={s.줄}>
          <label>비밀<input value={비밀} onChange={(e) => 비밀Set(e.target.value)} /></label>
          <label>k(필요)<input type="number" min={2} max={n} value={k} onChange={(e) => kSet(+e.target.value)} /></label>
          <label>n(전체)<input type="number" min={k} max={8} value={n} onChange={(e) => nSet(+e.target.value)} /></label>
        </div>
        <div className={s.조각들}>
          {조각.map((sh, i) => (
            <button key={i} className={고름.includes(i) ? s.조각on : s.조각} onClick={() => 토글(i)}>
              조각 {i + 1}<code>{hex(sh).slice(0, 12)}…</code>
            </button>
          ))}
        </div>
        <div className={s.판정줄}>
          고른 조각 {모음.length}개 / 필요 {k}개 →
          {모음.length < k ? <b className={s.대기}> 부족 — 복원 불가</b>
            : 성공 ? <b className={s.참}> 복원 성공: “{복원됨}”</b>
            : <b className={s.거짓}> 복원 실패</b>}
        </div>
      </section>

      <section className={s.블록}>
        <h2>② Merkle 식별 — 개인정보 없이 '나'를 증명</h2>
        <p className={s.설명}>개인정보 대신 식별번호 하나로, 내 번호가 장부에 있다는 걸 <b>포함증명</b>으로 보입니다. 확인은 몇 단계면 되고, 위조는 장부 전체를 알아야 해요(P-NP 해석).</p>
        <div className={s.식별칸}><span>내 식별번호</span><code>{나}</code></div>
        <div className={s.식별칸}><span>장부 루트</span><code>{루트값.slice(0, 28)}…</code></div>
        <div className={s.식별칸}><span>포함증명</span><b className={참 ? s.참 : s.거짓}>{참 ? "참" : "거짓"}</b> <small>경로 {길.length}단계 · 장부 {장부.length}개</small></div>
      </section>

      <section className={s.블록}>
        <h2>③ 비밀번호·세션 — 저장소엔 알맹이가 없다</h2>
        <ul className={s.목록}>
          <li><b>scrypt</b> 비번 해시 — 원문은 저장 안 함(백엔드). 느린 해시라 털려도 역추적이 어렵다.</li>
          <li><b>세션 토큰</b> — 서버엔 <b>SHA-256</b>만 보관. 토큰이 새도 저장본으로는 복제 불가.</li>
          <li><b>개인정보 0</b> — 이름 안 받음. 번호계좌·식별번호로만 구별.</li>
          <li><b>루트·관리자 없음</b> — 운영자라도 남의 계좌 내용을 못 본다.</li>
        </ul>
        <p className={s.주}>기밀성·가용성·무결성 세 원칙 — 자세한 건 <a href="/how/">원리</a>와 GitHub.</p>
      </section>
    </div>
  );
}
