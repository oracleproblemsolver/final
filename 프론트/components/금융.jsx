"use client";
// 입출금통장 — 번호로만 열리는 간단한 통장. 입금·출금하고 내역을 본다. 이름 등 개인정보는 받지 않는다.
// 브라우저에 저장(localStorage). 외부 서버·DB 없이 바로 쓴다.
import { useEffect, useState } from "react";
import { 저장, 불러, 진동 } from "@/lib/브릿지";
import s from "./금융.module.css";

const 키 = "입출금통장";
const 원 = (n) => n.toLocaleString("ko-KR");

function 새번호() {
  let t = ""; for (let i = 0; i < 3; i++) t += Math.floor(1000 + Math.random() * 9000);
  return t.replace(/(\d{4})(\d{4})(\d{4})/, "$1-$2-$3");
}

export default function 금융() {
  const [통장, 통장놓기] = useState(null);
  const [금액, 금액놓기] = useState("");
  const [알림, 알림놓기] = useState("");

  useEffect(() => { 통장놓기(불러(키, null)); }, []);
  function 저장하기(t) { 통장놓기({ ...t }); 저장(키, t); }

  function 개설() { const t = { 번호: 새번호(), 잔액: 0, 내역: [] }; 저장하기(t); 진동(40); 알림놓기("통장이 만들어졌어요. 번호 " + t.번호); }
  function 해지() { if (!confirm("이 통장을 삭제할까요? 되돌릴 수 없습니다.")) return; 저장(키, null); 통장놓기(null); 알림놓기("통장을 삭제했어요."); }

  function 거래(종류) {
    const v = Math.floor(Number(금액));
    if (!v || v <= 0) return 알림놓기("금액을 올바로 입력하세요.");
    if (종류 === "출금" && v > 통장.잔액) return 알림놓기("잔액이 부족합니다.");
    const 잔액 = 통장.잔액 + (종류 === "입금" ? v : -v);
    const 내역 = [{ 종류, 금액: v, 잔액, 때: new Date().toLocaleString("ko-KR", { hour12: false }) }, ...통장.내역].slice(0, 100);
    저장하기({ ...통장, 잔액, 내역 }); 금액놓기(""); 진동(40);
    알림놓기(`${종류} ${원(v)}원 완료 · 잔액 ${원(잔액)}원`);
  }

  if (통장 === undefined) return null;

  return (
    <div className={s.틀}>
      <header className={s.머리}>
        <h1>입출금통장</h1>
        <p>번호 하나로 여는 간단한 통장이에요. 이름 같은 개인정보는 받지 않습니다.</p>
      </header>

      {!통장 ? (
        <section className={s.빈통장}>
          <p>아직 통장이 없어요.</p>
          <button className={s.주버튼} onClick={개설}>통장 만들기</button>
        </section>
      ) : (
        <>
          <section className={s.통장}>
            <div className={s.통장머리}>
              <span className={s.라벨}>통장 번호</span>
              <b className={s.번호}>{통장.번호}</b>
            </div>
            <div className={s.잔액}>
              <span>잔액</span>
              <b>{원(통장.잔액)} <small>원</small></b>
            </div>
            <div className={s.입력줄}>
              <input className={s.입력} type="number" inputMode="numeric" placeholder="금액 (원)" value={금액} onChange={(e) => 금액놓기(e.target.value)} />
              <button className={s.입금} onClick={() => 거래("입금")}>입금</button>
              <button className={s.출금} onClick={() => 거래("출금")}>출금</button>
            </div>
            <div className={s.빠른}>
              {[10000, 50000, 100000].map((v) => <button key={v} onClick={() => 금액놓기(String(v))}>+{원(v)}</button>)}
            </div>
          </section>

          <section className={s.내역틀}>
            <h2>거래 내역</h2>
            {통장.내역.length === 0 ? (
              <p className={s.빈내역}>아직 거래가 없어요.</p>
            ) : (
              <ul className={s.내역}>
                {통장.내역.map((h, i) => (
                  <li key={i}>
                    <span className={h.종류 === "입금" ? s.입금태그 : s.출금태그}>{h.종류}</span>
                    <span className={s.금액}>{h.종류 === "입금" ? "+" : "−"}{원(h.금액)}원</span>
                    <span className={s.잔액작게}>잔액 {원(h.잔액)}원</span>
                    <span className={s.때}>{h.때}</span>
                  </li>
                ))}
              </ul>
            )}
            <button className={s.해지} onClick={해지}>통장 삭제</button>
          </section>
        </>
      )}

      {알림 && <div className={s.알림}>{알림}</div>}
    </div>
  );
}
