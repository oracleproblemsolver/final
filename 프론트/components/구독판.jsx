"use client";
// 구독판 — 이번 달 사용량 · 크레딧 충전 · 요금제. 웹/구독.py 를 옮긴 것이고 결제는 모의다.
import { useCallback, useEffect, useState } from "react";
import { 구독 } from "@/lib/구독";
import { 구독자 } from "@/lib/내구독";
import { 지켜봄 } from "@/lib/세션";
import s from "./도구.module.css";
const 원 = (n) => n.toLocaleString("ko-KR") + "원", 날 = (t) => new Date(t).toLocaleString("ko-KR", { hour12: false });

export default function 구독판() {
  const [v, 놓기] = useState(null), [산, 산놓기] = useState(null), [말, 말놓기] = useState("");
  const 새로 = useCallback(async () => { try { 놓기(await 구독자.보기()); } catch (e) { 놓기(null); 말놓기(e.message); } }, []);
  useEffect(() => 지켜봄(() => { 말놓기(""); 산놓기(null); 새로(); }), [새로]);
  const 함 = async (일, 글) => { 말놓기("처리 중…"); try { await 일(); 말놓기(글); } catch (e) { 말놓기(e.message); } 산놓기(null); 새로(); };
  if (!v) return <p role="status">{말 || "불러오는 중…"}</p>;
  const 진짜 = v.결제 === "페이앱", 사기 = async (종류, 대상) => { try { if (진짜) { 산놓기({ 종류, 대상, 금액: (종류 === "크레딧" ? 구독.크레딧팩들 : 구독.요금제들)[대상].가격 }); } else 산놓기(await 구독자.주문(종류, 대상)); 말놓기(""); } catch (e) { 말놓기(e.message); } };
  const 상품 = 산 && (산.종류 === "크레딧" ? `크레딧 ${구독.크레딧팩들[산.대상].크레딧.toLocaleString()}개 (${산.대상})` : `${산.대상} 요금제 30일`);
  async function 진짜결제(e) { e.preventDefault(); const 폰 = new FormData(e.currentTarget).get("폰"); 말놓기("결제창으로 이동 중…"); try { const o = await 구독자.주문(산.종류, 산.대상, 폰); location.href = o.결제주소; } catch (x) { 말놓기(x.message); } }
  const 칸 = (a, b, c) => <div className={s.칸}><span>{a}</span><b className={c}>{b}</b></div>;
  const 남음 = Math.max(0, v.한도.월실행 - v.사용.실행);
  const 단 = (이름, 값, 설명, 가격, 주문, 지금) => <div key={이름} className={s.갈}><span>{이름}</span><b>{값}</b><p style={{ marginTop: 0 }}>{설명}</p><p style={{ fontSize: 16, color: "#0f172a", fontWeight: 700 }}>{가격}</p>{주문 && <button className={`${s.버튼} ${s.켜짐}`} style={{ marginTop: 8 }} onClick={주문}>{지금 ? "30일 연장" : "사기"}</button>}</div>;
  return (
    <div className={s.틀}>
      <h1 style={{ margin: "0 0 4px" }}>크레딧과 요금제</h1>
      <p className={s.작게} style={{ marginBottom: 14 }}>파일 하나를 검증하면 실행 1회입니다. 달마다 요금제 한도까지는 그냥 쓰고, 넘으면 크레딧을 씁니다. 한도를 넘은 실행은 기본 1크레딧에 200줄마다 1크레딧이 더 듭니다. 크레딧은 이 사이트의 기능에만 쓰며, 다른 사람에게 보내거나 현금으로 바꿀 수 없습니다.</p>
      {!진짜 && <p className={s.오류} style={{ background: "#fffbeb", borderColor: "#fde68a", color: "#92400e", marginBottom: 16 }}>지금은 <b>모의 결제</b>입니다. 실제 돈이 나가지 않고 가격은 예시입니다. {v.서버 ? "로그인한 계좌의 서버 원장에 기록됩니다." : "로그인하지 않아 이 브라우저에만 기록됩니다."}</p>}
      <section className={s.판}><h2>이번 달</h2>
        <div className={s.칸들}>{칸("요금제", v.요금제)}{칸("남은 실행", `${남음.toLocaleString()} / ${v.한도.월실행.toLocaleString()}`, 남음 ? "" : s.거짓)}{칸("크레딧", v.크레딧.toLocaleString(), s.경)}{칸("파일 하나 크기", v.한도.파일MB + "MB")}</div>
        {v.구독 && <p>{v.구독.요금제} 요금제, {날(v.구독.끝)}까지 {v.구독.상태 === "해지예정" ? <>쓰고 끝납니다. <button className={s.버튼} onClick={() => 함(() => 구독자.해지(true), "해지를 취소했습니다.")}>해지 취소</button></> : <button className={s.버튼} onClick={() => 함(() => 구독자.해지(false), "해지했습니다. 남은 기간은 그대로 씁니다.")}>해지</button>}</p>}
        {말 && <p role="status"><b>{말}</b></p>}
      </section>
      {산 && <section className={s.판} style={{ borderColor: "#4f46e5" }}><h2>{진짜 ? "결제" : "모의 결제 확인"}</h2><p>{상품} · <b>{원(산.금액)}</b>{진짜 ? ". 페이앱 결제창으로 이동합니다." : ". 실제로 돈이 나가지 않습니다."}</p>
        {진짜 ? <form className={s.줄} onSubmit={진짜결제}><label>휴대폰 번호<input name="폰" type="tel" autoComplete="tel" required /></label><button className={`${s.버튼} ${s.켜짐}`}>결제하기</button><button type="button" className={s.버튼} onClick={() => 산놓기(null)}>그만두기</button></form>
          : <div className={s.줄}><button className={`${s.버튼} ${s.켜짐}`} onClick={() => 함(() => 구독자.승인(산), `${상품} 처리됐습니다.`)}>모의 결제하기</button><button className={s.버튼} onClick={() => 산놓기(null)}>그만두기</button></div>}</section>}
      <section className={s.판}><h2>크레딧 충전</h2><div className={s.갈래}>{Object.entries(구독.크레딧팩들).map(([k, p]) => 단(k, `${p.크레딧.toLocaleString()} 크레딧`, p.설명, 원(p.가격), () => 사기("크레딧", k)))}</div></section>
      <section className={s.판}><h2>요금제</h2><div className={s.갈래}>{Object.entries(구독.요금제들).map(([k, p]) => 단(k, `월 ${p.월실행.toLocaleString()}회`, `${p.설명} · 파일 하나 ${p.파일MB}MB`, p.가격 ? 원(p.가격) + " / 30일" : "무료", p.가격 ? () => 사기("요금제", k) : null, v.요금제 === k))}</div></section>
      <section className={s.판}><h2>크레딧 기록</h2>{v.기록.length ? <div className={s.표틀}><table><thead><tr><th>때</th><th>내용</th><th>변화</th><th>잔액</th></tr></thead><tbody>{v.기록.map((r, i) => <tr key={i}><td>{날(r.때)}</td><td>{r.사유}</td><td className={r.변화 > 0 ? s.참 : s.거짓}>{r.변화 > 0 ? "+" : ""}{r.변화}</td><td>{r.잔액}</td></tr>)}</tbody></table></div> : <p className={s.작게}>아직 없습니다.</p>}</section>
    </div>
  );
}
