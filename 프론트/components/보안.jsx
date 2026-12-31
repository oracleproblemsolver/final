"use client";
// 보안 — 백엔드 보안 모델을 브라우저에서 직접 돌려 보인다: 샤미르 금고(조각) · Merkle 식별 · scrypt/세션.
import { useEffect, useMemo, useState } from "react";
import { 나눔, 복원, hex } from "@/lib/샤미르";
import { 새번호, 루트, 경로, 확인 } from "@/lib/식별";
import { 코드만들기, 검증, 남은초, 설정 as 인증설정 } from "@/lib/인증코드";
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

  // 30초 인증코드 데모 — 식별번호별 비밀로 지금 창의 코드를 만든다. 매초 갱신.
  const [비밀티오티피] = useState("vault-secret-" + 나.slice(0, 4));
  const [지금, 지금Set] = useState(() => Date.now() / 1000);
  useEffect(() => { const t = setInterval(() => 지금Set(Date.now() / 1000), 1000); return () => clearInterval(t); }, []);
  const 현재코드 = 코드만들기(나, 비밀티오티피, 지금);
  const 남음 = 남은초(지금);
  const [입력코드, 입력코드Set] = useState("");
  const 검증결과 = 입력코드.length === 인증설정.자릿수 ? 검증(나, 비밀티오티피, 입력코드, 지금) : null;

  return (
    <div className={s.틀}>
      <header className={s.머리}>
        <p>여기부터는 이 사이트가 쓰는 보안 방식을 직접 해 보는 체험입니다. 올린 파일이나 진짜 열쇠와는 상관없습니다.</p>
      </header>

      <section className={s.블록}>
        <h2>① 샤미르 금고 — 털어도 가져갈 게 없다</h2>
        <p className={s.설명}>주열쇠를 통째로 두지 않고 <b>n조각</b>으로 나눠, <b>k조각</b>이 모여야만 복원됩니다. 조각이 모자라면 아무 정보도 안 나와요. 이 사이트도 장부를 잠근 열쇠를 이렇게 5조각으로 나눠 서로 다른 곳에 두고, 3조각이 모여야 엽니다.</p>
        <div className={s.줄}>
          <label>비밀<input value={비밀} onChange={(e) => 비밀Set(e.target.value)} /></label>
          <label>k(필요)<input type="number" min={2} max={n} value={k} onChange={(e) => kSet(Math.min(n, Math.max(2, Math.floor(+e.target.value) || 2)))} /></label>
          <label>n(전체)<input type="number" min={k} max={8} value={n} onChange={(e) => nSet(Math.min(8, Math.max(k, Math.floor(+e.target.value) || k)))} /></label>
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
          <li><b>적게 받기</b> — 아이디와 이메일만 받고 이름은 안 받음. 거래와 장부에서는 회원식별번호로만 구별.</li>
          <li><b>운영자의 범위</b> — 화면에서는 환불 · 신고 · 멈춘 거래만 본다. 서버 주인은 장부를 열 수 있지만, 비밀번호와 토큰의 원문은 거기에도 없다.</li>
        </ul>
        <p className={s.주}>기밀성·가용성·무결성 세 원칙 — 자세한 건 <a href="/how/">원리</a>와 GitHub.</p>
      </section>

      <section className={s.블록}>
        <h2>④ 30초 인증코드 — 식별번호를 '지금 창'으로 검증</h2>
        <p className={s.설명}>DB·SQL·NoSQL 없이, 식별번호별 비밀을 노드 키스토어에 두고 검증은 <b>30초마다 바뀌는 코드</b>로 합니다(TOTP, HMAC-SHA256). 코드는 저장하지 않고 매 창마다 다시 계산돼요. 시계 오차는 ±1창까지 허용.</p>
        <div className={s.식별칸}><span>내 식별번호</span><code>{나}</code></div>
        <div className={s.식별칸}>
          <span>지금 코드</span>
          <code style={{ fontSize: "1.5rem", letterSpacing: ".25em", fontWeight: 800 }}>{현재코드}</code>
          <small>{남음}초 뒤 갱신</small>
        </div>
        <div style={{ height: 6, background: "#eee", borderRadius: 4, overflow: "hidden", margin: ".3rem 0 .8rem" }}>
          <div style={{ height: "100%", width: `${(남음 / 인증설정.주기) * 100}%`, background: "#2874a6", transition: "width 1s linear" }} />
        </div>
        <div className={s.줄}>
          <label>코드 입력(검증)
            <input inputMode="numeric" maxLength={인증설정.자릿수} value={입력코드}
              onChange={(e) => 입력코드Set(e.target.value.replace(/[^0-9]/g, ""))} placeholder="6자리" />
          </label>
          {검증결과 === null ? <b className={s.대기}> 6자리 입력</b>
            : 검증결과 ? <b className={s.참}> 참 — 유효한 코드</b>
            : <b className={s.거짓}> 거짓 — 만료·오류</b>}
        </div>
      </section>
    </div>
  );
}
