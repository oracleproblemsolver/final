"use client";
// 보안 — 백엔드 보안 모델을 브라우저에서 직접 돌려 보인다: 샤미르 금고(조각) · Merkle 식별 · scrypt/세션.
import { useEffect, useMemo, useState } from "react";
import { 나눔, 복원, hex } from "@/lib/샤미르";
import { 새번호, 루트, 경로, 확인 } from "@/lib/식별";
import { 코드만들기, 검증, 남은초, 설정 as 인증설정 } from "@/lib/인증코드";
import { 무결성조회 } from "@/lib/은행";
import s from "./보안.module.css";

/** 지금 이 사이트의 장부 확인 결과 — 서버가 처음부터 다시 계산해 준다. */
function 장부상태() {
  const [r, 놓기] = useState(undefined); useEffect(() => { 무결성조회().then((x) => 놓기(x.항목 ? x : null)).catch(() => 놓기(null)); }, []);
  const 칸 = (이름, 참, 글, k) => <li key={k}><b>{이름}</b> <b className={참 === null ? s.대기 : 참 ? s.참 : s.거짓}>{참 === null ? "꺼짐" : 참 ? "참" : "거짓"}</b><br />{글}</li>;
  return <section className={s.블록}><h2>지금 이 사이트의 크레딧 장부</h2><p className={s.설명}>체험이 아니라 실제 장부입니다. 크레딧이 움직일 때마다 앞 기록의 해시를 다음 기록에 넣어 잇고, 합계와 결제까지 맞춰 봅니다. 하나라도 거짓이면 크레딧 거래와 환불이 멈춥니다.</p>
    {r === undefined ? <p role="status">확인 중…</p> : !r ? <p role="status">서버에 연결하지 못해 확인하지 못했습니다.</p> : <ul className={s.목록}>{r.항목.map((x) => 칸(x.질문, x.참, x.해석, x.질문))}{r.바깥 && 칸("옛 장부로 되돌리지 않았음", r.바깥 === "꺼짐" ? null : r.바깥 === "맞음", "마지막 해시를 DB 바깥에도 적어 두고 견준다", "바깥")}</ul>}
    <p className={s.주}>못 막는 것: 서버 주인의 AWS 계정이 뚫리거나, 서버가 스스로 틀린 규칙으로 계산하는 것은 이 확인만으로 알 수 없습니다.</p></section>;
}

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
        <p>바로 아래는 이 사이트 장부의 실제 상태이고, ①부터는 보안 방식을 직접 해 보는 체험입니다. 체험은 올린 파일이나 진짜 열쇠와 상관없습니다.</p>
      </header>
      <장부상태 />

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
        <h2>② Merkle 식별 — 번호 하나로 목록에 있음을 보이기</h2>
        <p className={s.설명}>이름 대신 식별번호 하나로, 내 번호가 목록에 있다는 걸 <b>포함증명</b>으로 보입니다. 확인은 몇 단계면 됩니다. 위조가 어려운 까닭은 같은 SHA-256 해시가 나오는 다른 값을 찾기 어려워서입니다. 실제 장부는 번호에 크레딧 잔액까지 붙여 같은 방식으로 묶습니다.</p>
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
          <li><b>운영자의 범위</b> — 관리자 화면에는 회원의 아이디, 가린 이메일, 크레딧, 환불 · 신고 · 멈춘 거래가 보인다. 비밀번호 재설정 코드를 만들 때만 그 회원의 이메일이 다 보인다. 서버 주인은 장부를 열 수 있지만, 비밀번호와 토큰의 원문은 거기에도 없다.</li>
        </ul>
        <p className={s.주}>자세한 건 <a href="/how/">원리</a>와 GitHub.</p>
      </section>

      <section className={s.블록}>
        <h2>④ 30초 인증코드 — 체험용</h2>
        <p className={s.설명}><b>30초마다 바뀌는 코드</b>(TOTP, HMAC-SHA256)가 어떻게 도는지 보여 줍니다. 이 사이트의 로그인에는 아직 쓰지 않고, 로그인은 아이디와 비밀번호로 합니다. 코드는 저장하지 않고 매 창마다 다시 계산돼요. 시계 오차는 ±1창까지 허용.</p>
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
