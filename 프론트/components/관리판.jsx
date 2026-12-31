"use client";
// 관리판 — 운영 계좌로 로그인했을 때만 채워진다. 자료는 모두 서버가 그 계좌인지 보고 준다 (은행.java 관리). 아니면 없는 페이지로 보인다.
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import * as 뱅 from "@/lib/은행";
import { 구독자 } from "@/lib/내구독";
import { 지켜봄, 됨 } from "@/lib/세션";
import s from "./도구.module.css";
const 원 = (n) => Number(n).toLocaleString("ko-KR") + "원", 수 = (n) => Number(n).toLocaleString("ko-KR"), 날 = (t) => (t ? new Date(t).toLocaleString("ko-KR", { hour12: false }) : "—");
export default function 관리판() {
  const [g, 놓기] = useState(undefined), [v, 구독놓기] = useState(null), [회원들, 회원놓기] = useState([]), [찾, 찾놓기] = useState(""), [말, 말놓기] = useState(""), [코드, 코드놓기] = useState(null), [바쁨, 바쁨놓기] = useState(false);
  const 새로 = useCallback(async () => { if (!뱅.토큰()) return 놓기(null); try { const r = await 뱅.관리(); if (!됨(r)) return 놓기(null); const [w, m] = await Promise.all([구독자.보기(), 뱅.관리회원("")]); 구독놓기(w); 회원놓기(m.회원들 || []); 놓기(r); } catch { 놓기(null); } }, []);
  useEffect(() => 지켜봄(() => 새로()), [새로]);
  if (g === undefined) return <p role="status">불러오는 중…</p>;
  if (!g || !v) return <div className={s.틀}><section className={s.판}><h1 style={{ fontSize: 24, margin: 0 }}>없는 페이지입니다</h1><p><Link href="/">처음으로</Link></p></section></div>;
  const 함 = async (일, 글) => { 바쁨놓기(true); 말놓기("처리 중…"); try { const r = await 일(); if (r && !됨(r)) throw new Error(r.말); 말놓기(글); } catch (e) { 말놓기(e.message || "서버에 연결할 수 없습니다."); } await 새로(); 바쁨놓기(false); };
  const 찾기 = async (e) => { e.preventDefault(); try { const r = await 뱅.관리회원(찾); 회원놓기(r.회원들 || []); } catch { 말놓기("서버에 연결할 수 없습니다."); } };
  const 재설정 = async (e) => { e.preventDefault(); const 폼 = e.currentTarget, 비번 = new FormData(폼).get("비번"); 바쁨놓기(true); let r; try { r = await 뱅.관리재설정(코드.아이디, 비번); } catch { r = { 말: "서버에 연결할 수 없습니다." }; } 폼.reset(); 바쁨놓기(false); 코드놓기({ ...코드, 됨: 됨(r), 글: r.말 }); };
  const 칸 = (이름, 값, 색) => <div className={s.칸}><span>{이름}</span><b className={색}>{값}</b></div>;
  return <div className={s.틀}>
    <h1 style={{ margin: "0 0 14px" }}>관리자</h1>{말 && <p className={s.알림} role="status">{말}</p>}
    <section className={s.판}><h2>한눈에</h2><div className={s.칸들}>{칸("판 돈 (환불 뺌)", 원(g.판돈), s.경)}{칸("회원", `${수(g.회원수)}명 (하루 +${수(g.새회원)})`)}{칸("회원들이 가진 크레딧", 수(g.도는크레딧))}{칸("환불 요청", 수(v.환불요청들.length), v.환불요청들.length ? s.거짓 : "")}{칸("확인할 거래", 수(g.살필수), g.살필수 ? s.거짓 : "")}{칸("볼 글", 수(g.글들.length), g.글들.length ? s.거짓 : "")}</div>
      <p className={s.작게}>판 돈은 페이앱 수수료와 세금을 빼기 전입니다. {g.살필수 > 0 && <Link href="/trade/">확인할 거래 {수(g.살필수)}건 보기</Link>}</p></section>
      {v.수수료 && <section className={s.판}><h2>내 수수료</h2><p style={{ margin: 0 }}><b style={{ fontSize: 26, color: "#4338ca" }}>{v.수수료.쌓인.toLocaleString()} 크레딧</b>{v.수수료.원 > 0 && <> = 약 {v.수수료.원.toLocaleString()}원</>}</p>
        <p><button className={`${s.버튼} ${s.켜짐}`} disabled={바쁨 || v.수수료.원 < 1} onClick={() => confirm(`수수료 ${v.수수료.쌓인.toLocaleString()} 크레딧을 매출 ${v.수수료.원.toLocaleString()}원으로 바꿀까요? 크레딧은 없어집니다.`) && 함(() => 구독자.수수료현금(v.수수료.쌓인, v.수수료.원), "현금 매출로 바꿨습니다.")}>현금 매출로 바꾸기</button></p>
        <p className={s.작게}>지금까지 바꾼 것: {v.수수료.바꾼.toLocaleString()} 크레딧, {v.수수료.바꾼원.toLocaleString()}원. 이 돈은 손님이 크레딧을 살 때 이미 내 페이앱으로 들어온 돈이라 새로 입금되지는 않습니다. 바꾸면 그만큼은 더 해 줄 일이 없는 내 돈이 됩니다. 값은 실제로 판 크레딧의 평균이고, 페이앱 수수료와 세금을 빼기 전입니다.</p></section>}
      {<section className={s.판} style={{ borderColor: v.환불요청들.length ? "#dc2626" : undefined }}><h2>환불 요청 {v.환불요청들.length}건</h2>{v.환불요청들.length ? <><p><a href="https://seller.payapp.kr" target="_blank" rel="noreferrer">페이앱 판매자 관리</a>에서 같은 때 · 같은 금액의 결제를 찾아 <b>환불할 금액만큼 취소</b>하세요. 영업일 3일 안에 해야 합니다. 취소하면 여기서 저절로 사라집니다.</p><div className={s.표틀}><table><thead><tr><th>신청</th><th>결제한 때</th><th>상품</th><th>낸 돈</th><th>환불할 금액</th><th></th></tr></thead><tbody>{v.환불요청들.map((r) => <tr key={r.주문번호}><td>{날(r.신청때)}</td><td>{날(r.결제때)}</td><td>{r.이름}</td><td>{원(r.금액)}</td><td><b>{원(r.환불액)}</b>{r.환불액 === r.금액 ? " (전액)" : " (일부)"}</td><td><button className={s.버튼} onClick={() => confirm("페이앱 취소가 안 돼서 이 금액을 따로 송금했을 때만 누르세요. 송금을 마쳤나요?") && 함(() => 구독자.환불완료(r.주문번호), "환불을 끝낸 것으로 표시했습니다.")}>따로 송금함</button></td></tr>)}</tbody></table></div></> : <p className={s.작게}>처리할 환불이 없습니다.</p>}</section>}
    <section className={s.판}><h2>회원</h2><form className={s.줄} onSubmit={찾기}><label style={{ flex: "2 1 240px" }}>아이디나 이메일 전체<input value={찾} onChange={(e) => 찾놓기(e.target.value)} maxLength={100} /></label><button className={s.버튼}>찾기</button></form>
      {회원들.length ? <div className={s.표틀}><table><thead><tr><th>아이디</th><th>이메일</th><th>크레딧</th><th>가입</th><th></th></tr></thead><tbody>{회원들.map((m) => <tr key={m.계좌번호}><td><b>{m.아이디 || "(아이디 없음)"}</b>{!m.아이디 && <><br /><small>{m.계좌번호}</small></>}</td><td>{m.이메일 || "—"}</td><td>{수(m.크레딧)}</td><td>{날(m.가입)}</td><td><button className={s.버튼} onClick={() => 코드놓기({ 아이디: m.계좌번호, 보임: m.아이디 || m.계좌번호 })}>비밀번호 재설정</button></td></tr>)}</tbody></table></div> : <p>찾는 회원이 없습니다.</p>}
      {코드 && <form className={s.줄} onSubmit={재설정} style={{ marginTop: 14, padding: 14, border: "1px solid #4f46e5", borderRadius: 12 }}><p style={{ flexBasis: "100%", margin: 0 }}><b>{코드.보임}</b> 회원에게 줄 일회용 코드를 만듭니다. 본인이 가입한 이메일로 물어 온 것이 맞을 때만 하세요.</p>{코드.됨 ? <pre style={{ flexBasis: "100%", margin: 0, whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{코드.글}{"\n"}위의 이메일로 보내 주세요. 다시 볼 수 없습니다.</pre> : <><label>내 비밀번호<input name="비번" type="password" required autoComplete="current-password" /></label><button className={`${s.버튼} ${s.켜짐}`} disabled={바쁨}>코드 만들기</button>{코드.글 && <p className={s.거짓} style={{ flexBasis: "100%", margin: 0 }}>{코드.글}</p>}</>}<button type="button" className={s.버튼} onClick={() => 코드놓기(null)}>닫기</button></form>}</section>
    <section className={s.판}><h2>신고됐거나 가려진 글</h2>{g.글들.length ? g.글들.map((x) => <div key={x.번호} style={{ padding: "12px 0", borderTop: "1px solid #e2e8f0" }}><b style={{ overflowWrap: "anywhere" }}>{x.제목}</b> <small>{x.상태 || "보임"} · 신고 {x.신고}</small><p style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", margin: "6px 0" }}>{x.본문}</p>{["확인", "가림", "지움"].map((일) => <button key={일} className={s.버튼} style={{ marginRight: 6 }} disabled={바쁨} onClick={() => (일 !== "지움" || confirm("이 글을 지울까요? 되돌릴 수 없습니다.")) && 함(() => 뱅.관리글(x.번호, 일), "처리했습니다.")}>{({ 확인: "문제 없음", 가림: "가리기", 지움: "지우기" })[일]}</button>)}</div>) : <p>없습니다.</p>}</section>
    <section className={s.판}><h2>최근 결제</h2>{g.주문들.length ? <div className={s.표틀}><table><thead><tr><th>때</th><th>상품</th><th>금액</th><th>상태</th></tr></thead><tbody>{g.주문들.map((o, i) => <tr key={i}><td>{날(o.때)}</td><td>{o.이름}</td><td>{원(o.금액)}</td><td>{o.상태}</td></tr>)}</tbody></table></div> : <p>아직 없습니다.</p>}</section>
  </div>;
}
