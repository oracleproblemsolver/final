"use client";
// 구독판 — 이번 달 사용량 · 크레딧 충전 · 요금제. 웹/구독.py 를 옮긴 것이고 결제는 모의다.
import { useCallback, useEffect, useState } from "react";
import { 구독 } from "@/lib/구독";
import { 구독자 } from "@/lib/내구독";
import { 지켜봄 } from "@/lib/세션";
import Link from "next/link";
import { use판매자 } from "./판매자표시";
import { 환불줄 } from "./환불표";
import s from "./도구.module.css";
const 원 = (n) => n.toLocaleString("ko-KR") + "원", 날 = (t) => new Date(t).toLocaleString("ko-KR", { hour12: false });

export default function 구독판() {
  const 파는 = use판매자()?.판매자, [v, 놓기] = useState(null), [산, 산놓기] = useState(null), [말, 말놓기] = useState("");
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
      <p className={s.작게} style={{ marginBottom: 14 }}>연산을 한 번 누르면 실행 1회입니다. 파일 크기나 줄 수는 상관없습니다. 달마다 요금제 한도까지는 그냥 쓰고, 넘으면 1회에 1크레딧씩 씁니다.</p>
      {!진짜 && <p className={s.오류} style={{ background: "#fffbeb", borderColor: "#fde68a", color: "#92400e", marginBottom: 16 }}>지금은 <b>모의 결제</b>입니다. 실제 돈이 나가지 않고 가격은 예시입니다. {v.서버 ? "로그인한 계좌의 서버 원장에 기록됩니다." : "로그인하지 않아 이 브라우저에만 기록됩니다."}</p>}
      <section className={s.판}><h2>이번 달</h2>
        <div className={s.칸들}>{칸("요금제", v.요금제)}{칸("남은 실행", `${남음.toLocaleString()} / ${v.한도.월실행.toLocaleString()}`, 남음 ? "" : s.거짓)}{칸("크레딧", v.크레딧.toLocaleString(), s.경)}</div>
        {v.구독 && <p>{v.구독.요금제} 요금제, {날(v.구독.끝)}까지 {v.구독.상태 === "해지예정" ? <>쓰고 끝납니다. <button className={s.버튼} onClick={() => 함(() => 구독자.해지(true), "해지를 취소했습니다.")}>해지 취소</button></> : <button className={s.버튼} onClick={() => 함(() => 구독자.해지(false), "해지했습니다. 남은 기간은 그대로 씁니다.")}>해지</button>}</p>}
        {말 && <p role="status"><b>{말}</b></p>}
      </section>
      {산 && <section className={s.판} style={{ borderColor: "#4f46e5" }}><h2>{진짜 ? "결제" : "모의 결제 확인"}</h2><p>{상품} · <b>{원(산.금액)}</b>{진짜 ? ". 페이앱 결제창으로 이동합니다." : ". 실제로 돈이 나가지 않습니다."}</p>
        {진짜 ? <form className={s.줄} onSubmit={진짜결제}><label>휴대폰 번호<input name="폰" type="tel" autoComplete="tel" required /></label><p style={{ flexBasis: "100%", margin: 0 }}>{환불줄[0][0]} <b>{환불줄[0][1]}</b> 환불, 그 뒤에는 남은 만큼 환불합니다. 자동으로 다시 결제되지 않습니다.{파는 && <> 판매자: {파는.상호} ({파는.전화})</>}</p><label style={{ flexBasis: "100%", flexDirection: "row", alignItems: "center", gap: 8 }}><input name="동의" type="checkbox" required style={{ width: "auto" }} /><span><Link href="/terms/" target="_blank">이용약관</Link>과 <Link href="/refund/" target="_blank">환불 규정</Link>을 확인했고 동의합니다.</span></label><button className={`${s.버튼} ${s.켜짐}`}>결제하기</button><button type="button" className={s.버튼} onClick={() => 산놓기(null)}>그만두기</button></form>
          : <div className={s.줄}><button className={`${s.버튼} ${s.켜짐}`} onClick={() => 함(() => 구독자.승인(산), `${상품} 처리됐습니다.`)}>모의 결제하기</button><button className={s.버튼} onClick={() => 산놓기(null)}>그만두기</button></div>}</section>}
      <section className={s.판}><h2>크레딧 충전</h2><div className={s.갈래}>{Object.entries(구독.크레딧팩들).map(([k, p]) => 단(k, `${p.크레딧.toLocaleString()} 크레딧`, p.설명, 원(p.가격), () => 사기("크레딧", k)))}</div></section>
      <section className={s.판}><h2>요금제</h2><div className={s.갈래}>{Object.entries(구독.요금제들).map(([k, p]) => 단(k, `월 ${p.월실행.toLocaleString()}회`, `${p.설명} · 게시판 글 ${p.글수}개 · 파일 크기 제한 없음`, p.가격 ? 원(p.가격) + " / 30일" : "무료", p.가격 ? () => 사기("요금제", k) : null, v.요금제 === k))}</div></section>
      {v.수수료 && <section className={s.판}><h2>내 수수료 (운영자만 보임)</h2><p style={{ margin: 0 }}><b style={{ fontSize: 26, color: "#4338ca" }}>{v.수수료.쌓인.toLocaleString()} 크레딧</b>{v.수수료.원 > 0 && <> = 약 {v.수수료.원.toLocaleString()}원</>}</p>
        <p><button className={`${s.버튼} ${s.켜짐}`} disabled={v.수수료.원 < 1} onClick={() => confirm(`수수료 ${v.수수료.쌓인.toLocaleString()} 크레딧을 매출 ${v.수수료.원.toLocaleString()}원으로 바꿀까요? 크레딧은 없어집니다.`) && 함(() => 구독자.수수료현금(v.수수료.쌓인, v.수수료.원), "현금 매출로 바꿨습니다.")}>현금 매출로 바꾸기</button></p>
        <p className={s.작게}>지금까지 바꾼 것: {v.수수료.바꾼.toLocaleString()} 크레딧, {v.수수료.바꾼원.toLocaleString()}원. 이 돈은 손님이 크레딧을 살 때 이미 내 페이앱으로 들어온 돈이라 새로 입금되지는 않습니다. 바꾸면 그만큼은 더 해 줄 일이 없는 내 돈이 됩니다. 값은 실제로 판 크레딧의 평균이고, 페이앱 수수료와 세금을 빼기 전입니다.</p></section>}
      {v.운영자 && <section className={s.판} style={{ borderColor: v.환불요청들.length ? "#dc2626" : undefined }}><h2>환불 요청 {v.환불요청들.length}건 (운영자만 보임)</h2>{v.환불요청들.length ? <><p><a href="https://seller.payapp.kr" target="_blank" rel="noreferrer">페이앱 판매자 관리</a>에서 같은 때 · 같은 금액의 결제를 찾아 <b>환불할 금액만큼 취소</b>하세요. 영업일 3일 안에 해야 합니다. 취소하면 여기서 저절로 사라집니다.</p><div className={s.표틀}><table><thead><tr><th>신청</th><th>결제한 때</th><th>상품</th><th>낸 돈</th><th>환불할 금액</th><th></th></tr></thead><tbody>{v.환불요청들.map((r) => <tr key={r.주문번호}><td>{날(r.신청때)}</td><td>{날(r.결제때)}</td><td>{r.이름}</td><td>{원(r.금액)}</td><td><b>{원(r.환불액)}</b>{r.환불액 === r.금액 ? " (전액)" : " (일부)"}</td><td><button className={s.버튼} onClick={() => confirm("페이앱 취소가 안 돼서 이 금액을 따로 송금했을 때만 누르세요. 송금을 마쳤나요?") && 함(() => 구독자.환불완료(r.주문번호), "환불을 끝낸 것으로 표시했습니다.")}>따로 송금함</button></td></tr>)}</tbody></table></div></> : <p className={s.작게}>처리할 환불이 없습니다.</p>}</section>}
      {진짜 && <section className={s.판}><h2>결제 내역</h2>{v.결제들?.length ? <div className={s.표틀}><table><thead><tr><th>때</th><th>상품</th><th>낸 돈</th><th>상태</th><th>환불</th></tr></thead><tbody>{v.결제들.map((r) => <tr key={r.주문번호}><td>{날(r.때)}</td><td>{r.이름}</td><td>{원(r.금액)}</td><td>{{ 완료: "결제됨", 환불요청: "환불 처리 중", 환불됨: "환불됨", 취소: "취소됨", 실패: "실패" }[r.상태] || r.상태}</td><td>{r.상태 === "완료" ? (r.환불액 > 0 ? <button className={s.버튼} onClick={() => confirm(`${r.이름}: ${원(r.환불액)}을 환불받습니다. 남은 몫은 바로 빠집니다. 신청할까요?`) && 함(() => 구독자.환불신청(r.주문번호, r.환불액), "환불을 신청했습니다. 영업일 3일 안에 결제한 수단으로 돌려드립니다.")}>환불 신청 ({원(r.환불액)})</button> : <span className={s.작게}>남은 것 없음</span>) : r.상태 === "환불요청" ? <>{원(r.환불액)} <button className={s.버튼} onClick={() => 함(() => 구독자.환불취소(r.주문번호), "환불 신청을 거뒀습니다.")}>거두기</button></> : r.환불액 > 0 ? 원(r.환불액) : ""}</td></tr>)}</tbody></table></div> : <p className={s.작게}>아직 없습니다.</p>}<p className={s.작게} style={{ marginTop: 10 }}><Link href="/refund/">환불 규정</Link></p></section>}
      <section className={s.판}><h2>크레딧 기록</h2>{v.기록.length ? <div className={s.표틀}><table><thead><tr><th>때</th><th>내용</th><th>변화</th><th>잔액</th></tr></thead><tbody>{v.기록.map((r, i) => <tr key={i}><td>{날(r.때)}</td><td>{r.사유}</td><td className={r.변화 > 0 ? s.참 : s.거짓}>{r.변화 > 0 ? "+" : ""}{r.변화}</td><td>{r.잔액}</td></tr>)}</tbody></table></div> : <p className={s.작게}>아직 없습니다.</p>}</section>
    </div>
  );
}
