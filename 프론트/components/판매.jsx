"use client";
// 판매 — 판매자가 자기 페이앱 계정으로 직접 받는다. 로그인 전에도 설명은 그대로 보인다.
import { useCallback, useEffect, useState } from "react";
import * as 뱅 from "@/lib/은행";
import { 지켜봄, 됨 } from "@/lib/세션";
import s from "./판매.module.css";
const 원 = (n) => Number(n).toLocaleString("ko-KR") + "원";

export default function 판매() {
  const [번호, 번호놓기] = useState(null), [내역, 내역놓기] = useState(null), [말, 말놓기] = useState("");
  const 새로 = useCallback(async () => { try { const r = await 뱅.판매내역(); if (됨(r)) 내역놓기(r); else { 내역놓기(null); 말놓기("로그인이 만료됐습니다. 오른쪽 위에서 다시 로그인하세요."); } } catch { 말놓기("서버에 연결할 수 없습니다."); } }, []);
  useEffect(() => 지켜봄((n) => { 번호놓기(n); 내역놓기(null); 말놓기(""); if (n !== null) 새로(); }), [새로]);
  const 함 = (일, 지움) => async (e) => { e.preventDefault(); const 폼 = e.currentTarget, r = await 일(new FormData(폼)).catch(() => ({ 말: "서버에 연결할 수 없습니다." })); if (됨(r) || 지움) 폼.reset(); await 새로(); 말놓기(r.말); };
  async function 복사(p) { const u = location.origin + "/buy/" + p.상품번호; try { await navigator.clipboard.writeText(u); 말놓기("복사했습니다: " + u); } catch { 말놓기(u); } }
  async function 내림(p) { if (!confirm(`'${p.이름}' 상품을 내릴까요?`)) return; const r = await 뱅.상품내림(p.상품번호); await 새로(); 말놓기(r.말); }
  return (
    <div className={s.틀}>
      <h1>직접 판매</h1>
      <p>상품을 올리면 구매 링크가 생깁니다. 대금은 페이앱이 판매자 계좌로 바로 정산하고, 이 사이트는 돈을 맡지 않습니다.</p>
      <p><b>판매 수수료 1%</b>는 판매자의 크레딧에서 나갑니다(10원 = 1크레딧, 최소 1). 1만 원짜리가 팔리면 10크레딧이고, 판매가 취소되면 돌려줍니다. 크레딧 결제가 모의인 동안에는 받지 않습니다.</p>
      <ol className={s.순서}><li><a href="https://www.payapp.kr/" target="_blank" rel="noreferrer">페이앱</a>에 판매자로 가입합니다. 사업자가 아니어도 됩니다.</li><li>오른쪽 위에서 로그인하고 페이앱 연동 정보를 넣습니다.</li><li>상품을 올리고 구매 링크를 보냅니다.</li></ol>
      {말 && <p className={s.말} role="status">{말}</p>}
      {번호 !== null && 내역 && (
        <>
          <section><h2>내 페이앱 {내역.아이디 && <small>{내역.아이디} 연결됨</small>}</h2>
            <form className={s.폼} onSubmit={함((f) => 뱅.판매자등록(f.get("아이디").trim(), f.get("키").trim(), f.get("값").trim()), true)}>
              <label>페이앱 아이디<input name="아이디" required /></label><label>연동 KEY<input name="키" type="password" autoComplete="off" required /></label><label>연동 VALUE<input name="값" type="password" autoComplete="off" required /></label><button>연결</button>
              <p className={s.작게}>페이앱 판매자 관리 사이트의 설정 &gt; 연동 정보에 있습니다. 원문은 저장하지 않고 확인용 지문만 남깁니다.</p>
            </form></section>
          {내역.아이디 && <section><h2>상품 올리기</h2><form className={s.폼} onSubmit={함((f) => 뱅.상품등록(f.get("이름"), Math.floor(+f.get("가격"))))}><label>이름<input name="이름" maxLength={60} required /></label><label>가격<input name="가격" type="number" min={1000} max={1000000} placeholder="1,000 ~ 1,000,000" required /></label><button>올리기</button></form></section>}
          <section><h2>내 상품</h2>{내역.상품.length ? <ul className={s.목록}>{내역.상품.map((p) => <li key={p.상품번호}><span>{p.이름} · {원(p.가격)}</span><button onClick={() => 복사(p)}>구매 링크 복사</button><button onClick={() => 내림(p)}>내리기</button></li>)}</ul> : <p className={s.작게}>아직 없습니다.</p>}</section>
          <section><h2>주문</h2>{내역.주문.length ? <ul className={s.목록}>{내역.주문.map((o, i) => <li key={i}><span>{new Date(o.때).toLocaleString("ko-KR")} · {o.이름} · {원(o.가격)}</span><b>{o.상태}</b></li>)}</ul> : <p className={s.작게}>아직 없습니다.</p>}</section>
        </>
      )}
      <p className={s.작게}>이 사이트는 통신판매중개자이며 거래 당사자가 아닙니다. 상품 · 배송 · 환불 책임은 판매자에게 있고, 환불은 판매자가 페이앱에서 처리합니다.</p>
    </div>
  );
}
