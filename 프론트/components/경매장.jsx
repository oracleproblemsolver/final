"use client";
// 경매장 — 크레딧 ↔ 물건 · 도움 · 현금. 크레딧은 서버(금융/경매장.java)가 맡아 두고, 받았다고 해야 넘어간다.
import { useCallback, useEffect, useState } from "react";
import * as 뱅 from "@/lib/은행";
import { 됨 } from "@/lib/세션";
import s from "./도구.module.css";
const 수 = (n) => Number(n).toLocaleString("ko-KR"), 날 = (t) => new Date(t).toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });
const 남음 = (t) => { const m = Math.max(0, Math.round((t - Date.now()) / 60000)); return m >= 1440 ? `${Math.floor(m / 1440)}일 ${Math.floor(m % 1440 / 60)}시간` : m >= 60 ? `${Math.floor(m / 60)}시간 ${m % 60}분` : `${m}분`; };
const 갈래 = { 팔기: "팔아요 (크레딧을 받음)", 경매: "경매 (가장 높게 부른 사람에게)", 구함: "구해요 (크레딧을 줌)", 현금: "크레딧을 현금으로 팔기" };
const 상태말 = { 열림: "올라와 있음", 맡김: "크레딧을 맡아 둠", 보류: "확인하느라 멈춤", 분쟁: "다툼 · 운영자 확인 중", 결제중: "결제 기다리는 중", 완료: "끝남", 되돌림: "되돌림", 내림: "내림", 취소확인: "결제 취소 확인 중" };

export default function 경매장({ 틱, 모의, 바뀜 }) {
  const [v, 놓기] = useState(null), [말, 말놓기] = useState(""), [바쁨, 바쁨놓기] = useState(false), [꼴, 꼴놓기] = useState("팔기"), [부름, 부름놓기] = useState({}), [살것, 살것놓기] = useState(null);
  const 새로 = useCallback(async () => { try { const r = await 뱅.경매장(new URLSearchParams(location.search).get("x")); if (됨(r)) 놓기(r); } catch { 말놓기("경매장을 불러오지 못했습니다."); } }, []);
  useEffect(() => { 새로(); const t = setInterval(() => { if (document.visibilityState === "visible") 새로(); }, 60000); return () => clearInterval(t); }, [새로, 틱]);
  if (!v) return <section className={s.판}><h2>경매장</h2><p role="status">{말 || "불러오는 중…"}</p></section>;
  const 함 = async (일) => { if (바쁨) return null; 바쁨놓기(true); 말놓기("처리 중…"); let r; try { r = await 일(); } catch { r = { 말: "서버에 연결할 수 없습니다. 내 거래를 보고 처리됐는지 확인하세요." }; } await Promise.all([새로(), 바뀜()]); 말놓기(r.말); 바쁨놓기(false); return 됨(r) ? r : null; };
  const 올림 = async (e) => { e.preventDefault(); const f = e.currentTarget, d = new FormData(f), n = (k) => Math.floor(+d.get(k)) || 0; if (await 함(() => 뱅.경매올리기({ 종류: 꼴 === "현금" ? "현금" : "물건", 방향: 꼴 === "구함" ? "줌" : "받음", 값: n("값"), 원: n("원"), 대신: d.get("대신") || "", 날: 꼴 === "경매" ? n("날") : 0, 즉시: n("즉시") }))) f.reset(); };
  const 결제 = async (e) => { e.preventDefault(); const r = await 함(() => 뱅.경매현금(살것.번호, new FormData(e.currentTarget).get("폰"))); if (r) location.href = r.결제주소; };
  const 일 = (k, 이름, 물음, 켬) => <button key={이름} className={`${s.버튼} ${켬 ? s.켜짐 : ""}`} disabled={바쁨} onClick={() => (!물음 || confirm(물음)) && 함(() => 뱅.경매일(k.번호, 이름))}>{({ 받음: "받았어요", 보냈음: "보냈어요", 문제: "문제 있음", 돌려주기: "크레딧 돌려주기", 환불받음: "돈을 환불받았어요" })[이름] || 이름}</button>;
  const 교환 = (k) => k.종류 === "현금" ? <><b>{수(k.값)} 크레딧</b> ↔ <b>{수(k.원)}원</b></> : k.올린쪽 === "줌" ? <><b>{수(k.값)} 크레딧</b> ↔ {k.대신}</> : <>{k.대신} ↔ <b>{수(k.값)} 크레딧</b></>;
  const 입찰칸 = (k) => { const 값 = 부름[k.번호] ?? k.다음값; return <form className={s.줄} style={{ marginTop: 8 }} onSubmit={(e) => { e.preventDefault(); 함(() => 뱅.경매입찰(k.번호, Math.floor(+값))).then((r) => r && 부름놓기((x) => ({ ...x, [k.번호]: undefined }))); }}><label>입찰 ({수(k.다음값)}부터)<input type="number" min={k.다음값} max={100000} value={값} onChange={(e) => 부름놓기({ ...부름, [k.번호]: e.target.value })} required /></label><button className={s.버튼} disabled={바쁨}>입찰</button>{k.즉시 > 0 && <button type="button" className={`${s.버튼} ${s.켜짐}`} disabled={바쁨} onClick={() => confirm(`${수(k.즉시)} 크레딧에 바로 살까요?`) && 함(() => 뱅.경매입찰(k.번호, k.즉시))}>{수(k.즉시)}에 바로 사기</button>}</form>; };
  const 하기 = (k) => k.마감 > 0 ? 입찰칸(k) : k.종류 === "현금" ? <button className={`${s.버튼} ${s.켜짐}`} style={{ marginTop: 10 }} disabled={바쁨} onClick={() => { 말놓기(""); 살것놓기(k); }}>현금으로 사기</button> : <button className={`${s.버튼} ${s.켜짐}`} style={{ marginTop: 10 }} disabled={바쁨} onClick={() => confirm(k.올린쪽 === "줌" ? `'${k.대신}'을(를) 해 주고 ${수(k.값 - k.떼)} 크레딧을 받을까요?` : `${수(k.값)} 크레딧을 내고 '${k.대신}'을(를) 받을까요?`) && 함(() => 뱅.경매수락(k.번호))}>{k.올린쪽 === "줌" ? "내가 해 줄게요" : "사기"}</button>;
  const 내일 = (k) => {
    if (k.상태 === "열림") return k.마감 > 0 && k.나 === "줌" ? <>지금 내가 가장 높음{입찰칸(k)}</> : k.마감 > 0 && k.입찰 > 0 ? null : 일(k, "내리기", "내릴까요?");
    if (k.종류 === "현금") return k.상태 === "취소확인" && k.나 === "받음" ? 일(k, "환불받음", "돈을 정말 돌려받았나요? 누르면 크레딧이 판 사람에게 돌아갑니다.", true) : null;
    if (k.나 === "줌") return k.상태 === "맡김" ? <>{일(k, "받음", "받은 것이 맞나요? 누르면 크레딧이 넘어갑니다.", true)} {일(k, "문제")} {k.취소됨 && 일(k, "취소", "취소하고 크레딧을 돌려받을까요?")}</> : k.상태 === "분쟁" ? 일(k, "받음", "받은 것이 맞나요? 누르면 크레딧이 넘어갑니다.") : null;
    return ["맡김", "분쟁", "보류"].includes(k.상태) ? <>{k.상태 === "맡김" && !k.보낸때 && 일(k, "보냈음", null, true)} {일(k, "돌려주기", "거래를 그만두고 크레딧을 돌려줄까요?")}</> : null;
  };
  const 말칸 = (k) => { const 온 = k.나 === "줌" ? k.받는말 : k.주는말, 내말 = k.나 === "줌" ? k.주는말 : k.받는말, 됨 = k.종류 === "물건" && ["맡김", "보류", "분쟁"].includes(k.상태); return <>{온 && <p style={{ margin: "6px 0 0", whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}><b>상대:</b> {온}</p>}{내말 && <p className={s.작게} style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>나: {내말}</p>}{됨 && <details style={{ marginTop: 6 }}><summary>상대에게 말 남기기</summary><form onSubmit={(e) => { e.preventDefault(); const f = e.currentTarget; 함(() => 뱅.경매말(k.번호, new FormData(f).get("말"))).then((r) => r && f.reset()); }}><textarea name="말" rows={3} maxLength={500} placeholder="자료 링크나 받을 방법. 둘만 보고, 다툼이 나면 운영자도 봅니다." required /><button className={s.버튼} disabled={바쁨}>전하기</button></form></details>}</>; };
  const 판단 = (k, 결정, 글) => <button key={결정} className={s.버튼} disabled={바쁨} onClick={() => confirm(`${글}?`) && 함(() => 뱅.경매판단(k.번호, 결정))}>{글}</button>;
  return <>
    {말 && <p className={s.알림} role="status">{말}</p>}
    {v.운영자 && v.살필.length > 0 && <section className={s.판} style={{ borderColor: "#dc2626" }}><h2>확인할 거래 {v.살필.length}건 (운영자만 보임)</h2><div className={s.갈래}>{v.살필.map((k) => <div key={k.번호} className={s.갈}><span>{상태말[k.상태]} · 규칙 {k.점수}점{k.AI > 0 && ` · AI ${k.AI}점`}</span><p style={{ fontSize: 15, color: "#0f172a" }}>{교환(k)}</p><p>{k.까닭 || "수상한 점 없음"}</p>{k.주는말 && <p>크레딧을 낸 쪽: {k.주는말}</p>}{k.받는말 && <p>크레딧을 받을 쪽: {k.받는말}</p>}<p style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>{k.상태 === "보류" && 판단(k, "통과", "이어 가게 하기")}{k.상태 === "분쟁" && 판단(k, "넘김", "크레딧 넘기기")}{k.상태 === "취소확인" && 판단(k, "넘김", "산 사람이 그대로 갖기")}{판단(k, "되돌림", "되돌리기")}</p></div>)}</div></section>}
    {v.물릴.map((m, i) => <p key={i} className={s.오류} style={{ margin: "0 0 16px" }}>{m.내가낸돈 ? `${수(m.크레딧)} 크레딧은 다른 사람이 먼저 샀습니다. 낸 ${수(m.원)}원은 판 사람이 페이앱에서 환불해야 합니다. 안 해 주면 이용약관 아래 연락처로 알려 주세요.` : `이미 팔린 뒤에 ${수(m.원)}원이 더 들어왔습니다 (${날(m.때)}). 페이앱에서 그 결제를 취소해 주세요.`}</p>)}
    <section className={s.판}><h2>경매장</h2><p className={s.작게}>사면 크레딧을 이 사이트가 맡아 두고, 받았다고 눌러야 판 사람에게 갑니다. 수상한 움직임은 규칙과 AI가 찾아 멈춥니다.</p>
      {살것 && <form className={s.줄} onSubmit={결제} style={{ padding: 14, border: "1px solid #4f46e5", borderRadius: 12 }}><p style={{ flexBasis: "100%", margin: 0 }}><b>{수(살것.원)}원</b>을 판 회원의 페이앱으로 바로 냅니다. 수수료를 뺀 <b>{수(살것.값 - 살것.떼)} 크레딧</b>을 받습니다. 이 크레딧은 이 사이트가 돈으로 환불하지 않습니다.</p><label>휴대폰 번호<input name="폰" type="tel" autoComplete="tel" required /></label><button className={`${s.버튼} ${s.켜짐}`} disabled={바쁨}>결제하기</button><button type="button" className={s.버튼} onClick={() => 살것놓기(null)}>그만두기</button></form>}
      {v.열린.length ? <div className={s.갈래}>{v.열린.map((k) => <div key={k.번호} className={s.갈}><span>{k.마감 > 0 ? `경매 · 입찰 ${k.입찰}번 · ${남음(k.마감)} 남음` : k.종류 === "현금" ? "크레딧 ↔ 현금" : k.올린쪽 === "줌" ? "구해요" : "팔아요"}</span><p style={{ fontSize: 16, color: "#0f172a", overflowWrap: "anywhere" }}>{교환(k)}</p>{k.종류 === "현금" && <p>1크레딧에 {(k.원 / k.값).toFixed(1)}원</p>}{하기(k)}</div>)}</div> : <p>아직 올라온 것이 없습니다. 먼저 올려 보세요.</p>}</section>
    <section className={s.판}><h2>올리기</h2><form className={s.줄} onSubmit={올림}>
      <label style={{ flex: "1 1 220px" }}>종류<select value={꼴} onChange={(e) => 꼴놓기(e.target.value)}>{Object.entries(갈래).filter(([k]) => k !== "현금" || v.현금).map(([k, 이름]) => <option key={k} value={k}>{이름}</option>)}</select></label>
      {꼴 !== "현금" && <label style={{ flex: "3 1 240px" }}>{꼴 === "구함" ? "무엇을 받고 싶나요" : "무엇을 주나요"}<input name="대신" maxLength={100} placeholder="예: 파이썬 코드 한 개 고쳐 주기" required /></label>}
      <label>{꼴 === "경매" ? "시작 값 (크레딧)" : "크레딧"}<input name="값" type="number" min={2} max={꼴 === "현금" ? Math.min(3000, v.묵은) : 100000} required /></label>
      {꼴 === "현금" && <label>받을 돈 (원)<input name="원" type="number" min={1000} max={30000} required /></label>}
      {꼴 === "경매" && <><label>바로 사는 값 (없으면 비움)<input name="즉시" type="number" min={3} max={100000} /></label><label>며칠 동안<input name="날" type="number" min={1} max={7} defaultValue={3} required /></label></>}
      <button className={s.버튼} disabled={바쁨 || !v.거래}>올리기</button></form>
      <p className={s.작게}>{꼴 === "현금" ? <>들어온 지 7일이 지난 크레딧만 됩니다 (지금 {수(v.묵은)}개). 1크레딧에 5~10원, 하루 3,000개까지입니다. 돈은 내 페이앱으로 바로 들어옵니다.{!v.페이앱 && <> 먼저 <a href="/sell/">직접 판매</a> 화면에서 페이앱을 연결하세요.</>}</> : 꼴 === "경매" ? "더 높게 부른 사람이 나오면 앞사람의 크레딧은 바로 돌아갑니다. 끝나기 5분 안에 입찰이 오면 5분 늘어납니다." : "거래가 시작되면 아래 내 거래에서 상대에게 링크나 받을 방법을 남길 수 있습니다. 둘만 봅니다."}{!v.현금 && !모의 && " 크레딧 ↔ 현금 거래는 아직 열리지 않았습니다."}</p></section>
    {v.내것.length > 0 && <section className={s.판}><h2>내 거래</h2><div className={s.표틀}><table><thead><tr><th>거래</th><th>상태</th><th>할 일</th></tr></thead><tbody>{v.내것.map((k) => <tr key={k.번호}><td className={s.글}>{교환(k)}<br /><small>{날(k.때)}{k.나 === "줌" && k.상태 !== "열림" && " · 내가 크레딧을 냄"}{k.나 === "받음" && k.상태 !== "열림" && ` · 받을 크레딧 ${수(k.값 - k.떼)}`}</small>{말칸(k)}</td><td>{상태말[k.상태]}{k.상태 === "열림" && k.마감 > 0 && <><br /><small>입찰 {k.입찰}번 · {남음(k.마감)} 남음</small></>}{k.상태 === "맡김" && k.보낸때 > 0 && <><br /><small>보냈다고 함 {날(k.보낸때)}. 14일 뒤 저절로 넘어감</small></>}</td><td>{내일(k)}</td></tr>)}</tbody></table></div></section>}
  </>;
}
