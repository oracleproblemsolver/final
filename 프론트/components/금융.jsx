"use client";
// 판정뱅크 — 스위스식 번호계좌 결제. 코인 거래 아님: 예금·출금·현금결제·크레딧결제·상환만.
// 보안은 저장소에서: 개인정보 0(식별번호), scrypt 비번, 세션 SHA-256, 샤미르 금고(Node), 환율은 판정기 증명 게이트.
// CIA: 기밀성(개인정보 없음) · 가용성(DB·WAS 없음, XML·정적) · 무결성(밀레니엄 4질문 형식화).
import { useEffect, useMemo, useState } from "react";
import * as 은 from "@/lib/은행";
import { 검사 as xml검사 } from "@/lib/xml-wasm/xml";
import { 진동 } from "@/lib/브릿지";
import s from "./금융.module.css";

const 색 = { 증명: "#15803d", 반례: "#b91c1c", 미결: "#a16207", 검증기미빌드: "#64748b" };
const 통화들 = ["CHF", "USD", "EUR", "GBP", "KRW"];

export default function 금융() {
  const [토큰있음, 토큰있음놓기] = useState(false);
  const [계좌, 계좌놓기] = useState(null);         // 개설/로그인 응답
  const [나정보, 나정보놓기] = useState(null);      // 잔액 등
  const [환율, 환율놓기] = useState(null);
  const [무결성, 무결성놓기] = useState(null);
  const [알림, 알림놓기] = useState("");
  const [api, api놓기] = useState("/api");
  const [xml상태, xml상태놓기] = useState(null);

  useEffect(() => { 토큰있음놓기(!!은.토큰()); api놓기(은.API()); 새로고침(); 자가무결성(); }, []);

  async function 새로고침() {
    const e = await 은.환율조회(); if (e && e.성공) 환율놓기(e);
    const g = await 은.무결성조회(); if (g && g.성공) 무결성놓기(g);
    if (은.토큰()) { const m = await 은.나(); if (m && m.성공) 나정보놓기(m); else if (m && !m.성공) { 은.로그아웃(); 토큰있음놓기(false); } }
  }

  // 백엔드가 없어도 의미 있게: 샘플 장부 XML 의 구조 무결성을 WASM 으로 직접 확인
  async function 자가무결성() {
    const 샘플 = `<?xml version="1.0"?>\n<장부 루트="…"><계좌들><계좌 번호="CH-판정-0001"><잔 통화="CHF" 값="1000"/></계좌></계좌들></장부>`;
    const 깨짐 = `<장부><계좌></장부>`;
    xml상태놓기({ 정상: await xml검사(샘플), 깨짐: await xml검사(깨짐) });
  }

  async function 개설() {
    const pw = prompt("이 번호계좌의 비밀번호(8자+). 이름·개인정보는 받지 않습니다."); if (!pw) return;
    const r = await 은.개설(pw);
    if (!r.성공) return 알림놓기("✗ " + r.말);
    은.토큰설정(r.토큰); 토큰있음놓기(true); 계좌놓기(r); 진동(50);
    알림놓기(`✓ 번호계좌 개설: ${r.계좌번호} — 비밀번호를 안전히 보관하세요(복구 불가).`); 새로고침();
  }
  async function 로그인() {
    const num = prompt("계좌번호 (CH-판정-…)"); if (!num) return;
    const pw = prompt("비밀번호"); if (!pw) return;
    const r = await 은.로그인(num, pw);
    if (!r.성공) return 알림놓기("✗ " + r.말);
    은.토큰설정(r.토큰); 토큰있음놓기(true); 진동(50); 알림놓기("✓ 로그인"); 새로고침();
  }
  function 로그아웃() { 은.로그아웃(); 토큰있음놓기(false); 나정보놓기(null); 알림놓기("로그아웃됨"); }

  async function 작업(fn, 말) { const r = await fn(); 알림놓기((r.성공 ? "✓ " : "✗ ") + (r.말 || 말)); if (r.성공) { 진동(40); 새로고침(); } }

  function API저장() { 은.API설정(api); 알림놓기("백엔드 주소 저장: " + api); 새로고침(); }

  const 일관색 = 환율 ? (색[환율.일관] || "#64748b") : "#64748b";

  return (
    <div className={s.틀}>
      <header className={s.머리}>
        <div className={s.로고}>판정뱅크 <span className={s.부제}>Numbered · 판정틀</span></div>
        <p className={s.강령}>기밀성 · 가용성 · 무결성 — 세 원칙을 모두 지킨 결제. 개인정보 없이 식별번호로만.</p>
      </header>

      {/* CIA 카드 */}
      <section className={s.cia}>
        <div className={s.cia칸}><span className={s.c}>C</span><b>기밀성</b><small>개인정보 0 · scrypt · 세션 SHA-256 · 샤미르 금고. 털려도 복원 불가.</small></div>
        <div className={s.cia칸}><span className={s.a}>A</span><b>가용성</b><small>DB·WAS 없음. XML 파일 · 정적 프론트 · 리버스 프록시 + VPN.</small></div>
        <div className={s.cia칸}><span className={s.i}>I</span><b>무결성</b><small>밀레니엄 4질문(P-NP·호지·BSD·양밀스)을 형식화해 장부를 검사.</small></div>
      </section>

      {!토큰있음 ? (
        <section className={s.인증}>
          <h3>번호계좌</h3>
          <p className={s.안내}>이름을 받지 않습니다. 계좌는 식별번호(CH-판정-…) 하나로만 구별되고, 존재 증명은 Merkle 포함증명으로 합니다.</p>
          <div className={s.줄}>
            <button className={s.주버튼} onClick={개설}>번호계좌 개설</button>
            <button className={s.버튼} onClick={로그인}>로그인</button>
          </div>
        </section>
      ) : (
        <section className={s.대시}>
          <div className={s.계좌머리}>
            <div><span className={s.라벨}>번호계좌</span><b className={s.번호}>{계좌?.계좌번호 || (나정보 ? "로그인됨" : "…")}</b></div>
            <button className={s.링크} onClick={로그아웃}>로그아웃</button>
          </div>
          {나정보 && (
            <>
              <div className={s.잔액줄}>
                {Object.entries(나정보.잔액 || {}).map(([t, v]) => (<div key={t} className={s.잔액칸}><span>{t}</span><b>{Number(v).toLocaleString()}</b></div>))}
                {Object.keys(나정보.잔액 || {}).length === 0 && <span className={s.비었음}>잔액 없음 — 예금으로 시작</span>}
              </div>
              <div className={s.크레딧}>크레딧 <b>{나정보.신용사용}</b> / {나정보.신용한도} CHF · 게임 포인트 <b>{나정보.포인트}</b> <small>(결제 수수료 면제 쿠폰 50)</small></div>
              <div className={s.루트}>장부 루트 <code>{(나정보.장부루트 || "").slice(0, 24)}…</code> <small>(Merkle 커밋)</small></div>
              <결제패널 작업={작업} />
            </>
          )}
        </section>
      )}

      {/* 환율 + 무결성 */}
      <section className={s.아래}>
        <div className={s.패널}>
          <h4>환율 <span className={s.뱃지} style={{ background: 일관색 + "22", color: 일관색 }}>{환율 ? "일관 " + 환율.일관 : "…"}</span></h4>
          <p className={s.작은}>CHF 기준. 결제는 환율 사이클이 판정기 '증명'일 때만 체결됩니다.</p>
          {환율 && <div className={s.환율표}>{Object.entries(환율.대CHF).map(([k, v]) => <span key={k}>{k} <b>{v}</b></span>)}</div>}
        </div>
        <div className={s.패널}>
          <h4>무결성 — 밀레니엄 4질문</h4>
          {무결성 ? (
            <ul className={s.무결성목록}>
              {무결성.항목.map((p) => (<li key={p.질문}><span className={p.참 ? s.참 : s.거짓}>{p.참 ? "참" : "거짓"}</span> <b>{p.질문}</b> <small>{p.해석}</small></li>))}
            </ul>
          ) : <p className={s.작은}>백엔드 미연결 — 아래 WASM 자가검사만 표시</p>}
          {xml상태 && (
            <p className={s.wasm}>WASM XML 파서: 정상 장부 {xml상태.정상.well ? `well-formed(${xml상태.정상.elems}요소)` : "거부"} · 깨진 XML {xml상태.깨짐.well ? "통과(?)" : "거부"}</p>
          )}
        </div>
      </section>

      {/* 백엔드 주소(프록시/ VPN) */}
      <section className={s.설정}>
        <label>백엔드 API <small>(리버스 프록시의 /api, 또는 VPN 뒤 주소)</small></label>
        <div className={s.줄}>
          <input className={s.입력} value={api} onChange={(e) => api놓기(e.target.value)} spellCheck={false} />
          <button className={s.버튼} onClick={API저장}>저장</button>
        </div>
      </section>

      {알림 && <div className={s.알림}>{알림}</div>}
    </div>
  );
}

function 결제패널({ 작업 }) {
  const [통화, 통화놓기] = useState("USD");
  const [지불, 지불놓기] = useState("CHF");
  const [금액, 금액놓기] = useState(100);
  const [면제, 면제놓기] = useState(true);
  return (
    <div className={s.결제}>
      <div className={s.결제줄}>
        <select value={통화} onChange={(e) => 통화놓기(e.target.value)}>{통화들.map((t) => <option key={t}>{t}</option>)}</select>
        <input type="number" value={금액} onChange={(e) => 금액놓기(e.target.value)} />
        <button className={s.버튼} onClick={() => 작업(() => 은.예금(통화, Number(금액) || 0), "예금")}>예금</button>
        <button className={s.버튼} onClick={() => 작업(() => 은.출금(통화, Number(금액) || 0), "출금")}>출금</button>
      </div>
      <div className={s.결제줄}>
        <span className={s.소라벨}>현금 결제</span>
        <select value={지불} onChange={(e) => 지불놓기(e.target.value)} title="지불 통화">{통화들.map((t) => <option key={t}>{t}</option>)}</select>
        <span className={s.화살}>→</span>
        <select value={통화} onChange={(e) => 통화놓기(e.target.value)} title="받는 통화">{통화들.map((t) => <option key={t}>{t}</option>)}</select>
        <label className={s.체크}><input type="checkbox" checked={면제} onChange={(e) => 면제놓기(e.target.checked)} /> 포인트 면제</label>
        <button className={s.주버튼} onClick={() => 작업(() => 은.현금결제(지불, 통화, Number(금액) || 0, 면제), "현금결제")}>결제</button>
      </div>
      <div className={s.결제줄}>
        <span className={s.소라벨}>크레딧 결제</span>
        <button className={s.버튼} onClick={() => 작업(() => 은.크레딧결제(통화, Number(금액) || 0), "크레딧결제")}>크레딧으로</button>
        <button className={s.버튼} onClick={() => 작업(() => 은.상환(Number(금액) || 0), "상환")}>CHF 상환</button>
      </div>
    </div>
  );
}
