"use client";
// 판정뱅크(브라우저) — 가입 없는 연습용 통장·식별번호·다통화 결제. 백엔드 은행.java 와 같은 모델을 localStorage 로.
// 개인정보 없이 번호계좌로만. 라이브 서버(AWS)에 백엔드를 올리면 같은 기능이 서버에서 돈다.
import { useEffect, useState } from "react";
import * as 뱅 from "@/lib/은행로컬";
import { 진동 } from "@/lib/브릿지";
import s from "./금융.module.css";

const { 통화들 } = 뱅;
const 원 = (n) => Number(n).toLocaleString("ko-KR");

export default function 금융() {
  const [계좌, 계좌놓기] = useState(null);
  const [탭, 탭놓기] = useState("통장");
  const [알림, 알림놓기] = useState("");

  // 연습용 통장은 가입 없이 바로 열린다. 비밀번호는 쓰지 않으므로 난수로 채운다.
  function 새통장() { return 뱅.회원가입(crypto.randomUUID()).계좌; }
  useEffect(() => { 계좌놓기(뱅.계좌불러() || 새통장()); }, []);
  function 반영(r, 말) { if (r.오류) return 알림놓기("✗ " + r.오류); 계좌놓기({ ...r.계좌 }); 진동(40); if (말) 알림놓기(말); }
  function 다시() { if (!confirm("연습용 통장을 비우고 처음부터 다시 할까요?")) return; 뱅.해지(); 계좌놓기(새통장()); 알림놓기("새 통장으로 시작합니다"); }

  if (!계좌) return null;
  return (
    <div className={s.틀}>
      <header className={s.머리}><h1>판정뱅크</h1><p><b>판정뱅크는 이 판정 시스템의 신뢰도를 높이기 위해 만들었습니다.</b> 1원만 틀려도 드러나는 환율·수수료·장부에 같은 판정 방식을 걸어, 계산이 맞는지 누구나 직접 확인할 수 있게 한 곳입니다.</p><p>여기는 가입 없이 쓰는 <b>연습용 통장</b>입니다. 진짜 돈이나 외화가 아니고 이 브라우저에만 저장됩니다. 오른쪽 위 로그인과는 별개예요.</p></header>
      <div className={s.계좌줄}>
        <div><span className={s.라벨}>번호계좌</span><b className={s.번호}>{계좌.번호}</b></div>
      </div>
      <div className={s.탭들}>
        {["통장", "외화·코인 사기", "결제", "식별"].map((t) => <button key={t} className={탭 === t ? s.탭on : s.탭} onClick={() => 탭놓기(t)}>{t}</button>)}
      </div>

      {탭 === "통장" && <통장 계좌={계좌} 반영={반영} />}
      {탭 === "외화·코인 사기" && <외화 계좌={계좌} 반영={반영} />}
      {탭 === "결제" && <결제 계좌={계좌} 반영={반영} />}
      {탭 === "식별" && <식별 />}

      <button className={s.해지} onClick={다시}>처음부터 다시</button>
      {알림 && <div className={s.알림}>{알림}</div>}
    </div>
  );
}

function 통장({ 계좌, 반영 }) {
  const [통화, 통화놓기] = useState("CHF");
  const [금액, 금액놓기] = useState("");
  const v = Math.floor(Number(금액)) || 0;
  return (
    <section>
      <div className={s.잔액줄}>
        {통화들.map((t) => <div key={t} className={s.잔액칸}><span>{t}</span><b>{원(계좌.잔액[t] || 0)}</b></div>)}
      </div>
      <div className={s.입력줄}>
        <select value={통화} onChange={(e) => 통화놓기(e.target.value)}>{통화들.map((t) => <option key={t}>{t}</option>)}</select>
        <input type="number" placeholder="금액" value={금액} onChange={(e) => 금액놓기(e.target.value)} />
        <button className={s.입금} onClick={() => 반영(뱅.예금(통화, v), `예금 ${원(v)} ${통화}`)}>입금</button>
        <button className={s.출금} onClick={() => 반영(뱅.출금(통화, v), `출금 ${원(v)} ${통화}`)}>출금</button>
      </div>
      <div className={s.빠른}>{[10000, 50000, 100000].map((n) => <button key={n} onClick={() => 금액놓기(String(v + n))}>+{원(n)}</button>)}</div>
      <내역 계좌={계좌} />
    </section>
  );
}

function 외화({ 계좌, 반영 }) {
  const [내는, 내는놓기] = useState("KRW");
  const [사는, 사는놓기] = useState("USD");
  const [금액, 금액놓기] = useState("100");
  const v = Math.floor(Number(금액)) || 0, 견적 = v > 0 && 내는 !== 사는 ? 뱅.외화견적(내는, 사는, v) : null;
  return (
    <section>
      <div className={s.잔액줄}>{통화들.map((t) => <div key={t} className={s.잔액칸}><span>{t}</span><b>{원(계좌.잔액[t] || 0)}</b></div>)}</div>
      <div className={s.결제블록}>
        <div className={s.결제제목}>외화·코인 사기 <small>달러 · 엔 · 유로 · 파운드 · 프랑 · 연습 코인(PCN), 고정된 예시 환율</small></div>
        <div className={s.결제줄}>
          <input type="number" min={1} value={금액} aria-label="살 금액" onChange={(e) => 금액놓기(e.target.value)} />
          <select value={사는} aria-label="살 통화" onChange={(e) => 사는놓기(e.target.value)}>{통화들.map((t) => <option key={t}>{t}</option>)}</select>
          <span className={s.화살}>를</span>
          <select value={내는} aria-label="낼 통화" onChange={(e) => 내는놓기(e.target.value)}>{통화들.map((t) => <option key={t}>{t}</option>)}</select>
          <span className={s.소}>로 사기</span>
        </div>
        {견적 && <p>값 {원(견적.값)} + 수수료 1% {원(견적.수수료)} = <b>{원(견적.값 + 견적.수수료)} {내는}</b></p>}
        <button className={s.주버튼} disabled={!견적} onClick={() => 반영(뱅.외화사기(내는, 사는, v), `${원(v)} ${사는} 샀습니다 (수수료 ${원(견적.수수료)} ${내는})`)}>사기</button>
      </div>
      <p>{내는} 잔액이 모자라면 '통장'에서 먼저 입금하세요. PCN 은 실제 가치가 없는 연습용 숫자입니다(1 PCN = 1,000원). 진짜 외화 매매는 환전업 등록, 진짜 코인 매매는 가상자산사업자 신고가 필요해 제공하지 않습니다.</p>
      <내역 계좌={계좌} />
    </section>
  );
}

function 결제({ 계좌, 반영 }) {
  const [지불, 지불놓기] = useState("CHF");
  const [받는, 받는놓기] = useState("USD");
  const [금액, 금액놓기] = useState(100);
  const [면제, 면제놓기] = useState(true);
  const v = Math.floor(Number(금액)) || 0;
  function 현금() { const r = 뱅.현금결제(지불, 받는, v, 면제); 반영(r, r.오류 ? null : `현금 결제 ${원(v)} ${받는} (수수료 ${r.수수료}${r.면제됨 ? " · 포인트 면제" : ""})`); }
  return (
    <section>
      <div className={s.크레딧박스}>크레딧 사용 <b>{원(계좌.신용사용)}</b> / {원(계좌.신용한도)} CHF · 게임 포인트 <b>{계좌.포인트}</b>
        <button className={s.미니} onClick={() => 반영(뱅.포인트적립(50), "게임 포인트 +50")}>포인트 +50(데모)</button>
      </div>
      <div className={s.결제블록}>
        <div className={s.결제제목}>현금 결제 <small>환율로 환산해 지불 통화에서 빠짐</small></div>
        <div className={s.결제줄}>
          <select value={지불} onChange={(e) => 지불놓기(e.target.value)}>{통화들.map((t) => <option key={t}>{t}</option>)}</select>
          <span className={s.화살}>로</span>
          <input type="number" value={금액} onChange={(e) => 금액놓기(e.target.value)} />
          <select value={받는} onChange={(e) => 받는놓기(e.target.value)}>{통화들.map((t) => <option key={t}>{t}</option>)}</select>
          <span className={s.소} >지불</span>
        </div>
        <label className={s.체크}><input type="checkbox" checked={면제} onChange={(e) => 면제놓기(e.target.checked)} /> 게임 포인트로 수수료 면제(50점)</label>
        <button className={s.주버튼} onClick={현금}>현금 결제</button>
      </div>
      <div className={s.결제블록}>
        <div className={s.결제제목}>크레딧 결제 <small>한도 안에서 외상, 나중에 상환</small></div>
        <div className={s.결제줄}>
          <input type="number" value={금액} onChange={(e) => 금액놓기(e.target.value)} />
          <select value={받는} onChange={(e) => 받는놓기(e.target.value)}>{통화들.map((t) => <option key={t}>{t}</option>)}</select>
          <button className={s.버튼} onClick={() => 반영(뱅.크레딧결제(받는, v), `크레딧 ${원(v)} ${받는}`)}>크레딧으로</button>
          <button className={s.버튼} onClick={() => 반영(뱅.상환(v), `상환 ${원(v)} CHF`)}>CHF 상환</button>
        </div>
      </div>
      <내역 계좌={계좌} />
    </section>
  );
}

function 식별() {
  const [정보, 정보놓기] = useState(null);
  useEffect(() => { 정보놓기(뱅.식별정보()); }, []);
  if (!정보) return null;
  return (
    <section className={s.식별}>
      <p className={s.식별설명}>개인정보 대신 <b>식별번호</b> 하나로만 구별합니다. 내 번호가 장부에 있다는 걸 <b>포함증명</b>으로 보일 수 있어요(개인정보 없이).</p>
      <div className={s.식별칸}><span>내 식별번호</span><code>{정보.번호}</code></div>
      <div className={s.식별칸}><span>장부 루트 (Merkle)</span><code>{정보.루트.slice(0, 32)}…</code></div>
      <div className={s.식별칸}><span>포함증명</span><b className={정보.포함증명 ? s.참 : s.거짓}>{정보.포함증명 ? "참" : "거짓"}</b> <small>경로 {정보.경로길이}단계 · 장부 {정보.장부수}개</small></div>
      <div className={s.식별칸}><span>곡선점 (y²=x³+7)</span><code>({정보.곡선점[0]}, {정보.곡선점[1]})</code></div>
      <p className={s.식별꼬리}>포함증명은 장부 전체를 알아야 만들 수 있지만, 확인은 몇 단계면 됩니다. 백엔드 오라클 검증기가 이 Merkle·곡선 방식이 맞는지 따로 검증합니다.</p>
    </section>
  );
}

function 내역({ 계좌 }) {
  if (!계좌.내역?.length) return <p className={s.빈내역}>아직 거래가 없어요.</p>;
  return (
    <ul className={s.내역}>
      {계좌.내역.map((h, i) => (
        <li key={i}>
          <span className={s.종류}>{h.종류}</span>
          <span className={s.금액}>{원(h.금액)} {h.통화}{h.수수료 ? ` (+${h.수수료})` : ""}</span>
          {h.메모 && <span className={s.메모}>{h.메모}</span>}
          <span className={s.때}>{h.때}</span>
        </li>
      ))}
    </ul>
  );
}
