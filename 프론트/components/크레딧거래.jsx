"use client";
// 크레딧거래 — 보내기 · 상품 사고팔기 · 출금. 원장은 서버(금융/구독장부.java)에만 있고 수수료 1% 는 운영자에게 간다.
import { useCallback, useEffect, useState } from "react";
import * as 뱅 from "@/lib/은행";
import { 지켜봄, 됨 } from "@/lib/세션";
import s from "./도구.module.css";
const 떼 = (v) => Math.max(1, Math.ceil(v / 100)), 날 = (t) => new Date(t).toLocaleString("ko-KR", { hour12: false });

export default function 크레딧거래() {
  const [번호, 번호놓기] = useState(null), [v, 놓기] = useState(null), [말, 말놓기] = useState(""), [바쁨, 바쁨놓기] = useState(false), [찾, 찾놓기] = useState(""), [본, 본놓기] = useState(null), [값, 값놓기] = useState("");
  const 새로 = useCallback(async () => { try { const r = await 뱅.내구독(); 놓기(됨(r) ? r : null); if (!됨(r)) 말놓기("로그인이 만료됐습니다. 다시 로그인하세요."); } catch { 말놓기("서버에 연결할 수 없습니다. 잠시 뒤 다시 해 주세요."); } }, []);
  const 보기 = useCallback(async (n) => { const id = String(n).trim().split(/[?&]i=/).pop(); if (!id) return; try { const r = await 뱅.크레딧상품보기(id); 본놓기(됨(r) ? { ...r, 번호: id, 값: Number(r.값) } : null); if (!됨(r)) 말놓기(r.말); } catch { 말놓기("서버에 연결할 수 없습니다."); } }, []);
  useEffect(() => { const i = new URLSearchParams(location.search).get("i"); if (i) { 찾놓기(i); 보기(i); } }, [보기]);
  useEffect(() => 지켜봄((n) => { 번호놓기(n); 놓기(null); if (n !== null) 새로(); }), [새로]);
  const 함 = async (일) => { if (바쁨) return false; 바쁨놓기(true); 말놓기("처리 중…"); let r; try { r = await 일(); } catch { r = { 말: "서버에 연결할 수 없습니다. 기록을 보고 처리됐는지 확인하세요." }; } await 새로(); 말놓기(r.말); 바쁨놓기(false); return 됨(r); };
  const 폼 = (일) => async (e) => { e.preventDefault(); const f = e.currentTarget, d = new FormData(f); if (await 함(() => 일(d))) { f.reset(); 값놓기(""); } };
  const 복사 = async (p) => { const u = `${location.origin}/trade/?i=${p.상품번호}`; try { await navigator.clipboard.writeText(u); 말놓기("구매 링크를 복사했습니다."); } catch { 말놓기(u); } };
  const n = Math.floor(Number(값)) || 0, 모의 = !v || v.결제 === "모의", 막 = v && !v.거래;
  return (
    <div className={s.틀}>
      {(모의 || 막) && <p className={s.알림}>{막 ? "크레딧 거래는 아직 열리지 않았습니다." : <>지금 크레딧은 <b>모의</b>입니다. 거래 · 수수료 · 출금이 모두 서버 원장에 기록되지만 실제 돈은 움직이지 않습니다.</>}</p>}
      {말 && <p className={s.알림} role="status">{말}</p>}
      {번호 === null ? <section className={s.판}><h2>로그인이 필요합니다</h2><p>오른쪽 위에서 로그인하거나 계좌를 만드세요. 이름이나 연락처는 받지 않습니다.</p></section> : v && <>
        <section className={s.판}><h2>내 크레딧</h2><p className={s.큰}><b className={s.경}>{v.크레딧.toLocaleString()}</b><span>내 계좌번호 <b style={{ fontSize: 16, userSelect: "all" }}>{번호}</b></span></p></section>
        <div className={s.셋} style={{ marginBottom: 16 }}>
          <section className={s.판}><h2>보내기</h2><form onSubmit={폼((d) => 뱅.크레딧보내기(d.get("받는"), Math.floor(+d.get("값"))))}><div className={s.줄}><label style={{ flexBasis: "100%" }}>받는 계좌번호<input name="받는" placeholder="CH-판정-…" required /></label><label>크레딧<input name="값" type="number" min={2} max={100000} value={값} onChange={(e) => 값놓기(e.target.value)} required /></label></div><p className={s.작게}>{n >= 2 ? `받는 사람 ${(n - 떼(n)).toLocaleString()} · 수수료 ${떼(n).toLocaleString()}` : "수수료 1% (최소 1)를 뺀 나머지가 갑니다."}</p><p><button className={`${s.버튼} ${s.켜짐}`} disabled={바쁨 || 막}>보내기</button></p></form></section>
          <section className={s.판}><h2>출금</h2><form onSubmit={폼((d) => 뱅.크레딧출금(Math.floor(+d.get("값"))))}><div className={s.줄}><label>크레딧<input name="값" type="number" min={1} max={100000} required /></label></div><p className={s.작게}>1크레딧 = 10원. {모의 ? "모의 출금이라 기록만 남고 돈은 나가지 않습니다." : "현금 출금은 등록이 필요한 업무라 닫혀 있습니다."}</p><p><button className={s.버튼} disabled={바쁨 || !모의}>출금</button></p></form></section>
        </div>
        <section className={s.판}><h2>내 상품 팔기</h2><form className={s.줄} onSubmit={폼((d) => 뱅.크레딧상품올림(d.get("이름"), Math.floor(+d.get("값"))))}><label style={{ flex: "3 1 200px" }}>이름<input name="이름" maxLength={60} required /></label><label>값 (크레딧)<input name="값" type="number" min={2} max={100000} required /></label><button className={s.버튼} disabled={바쁨 || 막}>올리기</button></form>
          {v.상품.length > 0 && <div className={s.표틀}><table><thead><tr><th>이름</th><th>값</th><th></th></tr></thead><tbody>{v.상품.map((p) => <tr key={p.상품번호}><td>{p.이름}</td><td>{p.값.toLocaleString()}</td><td><button className={s.버튼} onClick={() => 복사(p)}>구매 링크 복사</button> <button className={s.버튼} disabled={바쁨} onClick={() => 함(() => 뱅.크레딧상품내림(p.상품번호))}>내리기</button></td></tr>)}</tbody></table></div>}</section>
      </>}
      <section className={s.판}><h2>상품 사기</h2><form className={s.줄} onSubmit={(e) => { e.preventDefault(); 말놓기(""); 보기(찾); }}><label style={{ flex: "3 1 200px" }}>상품번호 또는 구매 링크<input value={찾} onChange={(e) => 찾놓기(e.target.value)} placeholder="c-…" required /></label><button className={s.버튼}>찾기</button></form>
        {본 && <div className={s.칸} style={{ marginTop: 12 }}><span>상품</span><b>{본.이름}</b><p>{본.값.toLocaleString()} 크레딧</p>{번호 === null ? <p className={s.작게}>사려면 로그인하세요.</p> : <button className={`${s.버튼} ${s.켜짐}`} disabled={바쁨 || 막} onClick={() => confirm(`'${본.이름}'을(를) ${본.값} 크레딧에 살까요?`) && 함(() => 뱅.크레딧상품사기(본.번호, 본.값))}>사기</button>}</div>}
        <p className={s.작게}>이 사이트는 거래를 중개할 뿐 당사자가 아닙니다. 상품과 환불 책임은 판매자에게 있습니다.</p></section>
      {v?.기록.length > 0 && <section className={s.판}><h2>기록</h2><div className={s.표틀}><table><thead><tr><th>때</th><th>내용</th><th>변화</th><th>잔액</th></tr></thead><tbody>{v.기록.map((r, i) => <tr key={i}><td>{날(r.때)}</td><td>{r.사유}</td><td className={r.변화 > 0 ? s.참 : s.거짓}>{r.변화 > 0 ? "+" : ""}{r.변화}</td><td>{r.잔액}</td></tr>)}</tbody></table></div></section>}
    </div>
  );
}
