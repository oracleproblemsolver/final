"use client";
// 게시판 — 서버가 다시 계산해 통과한 항목이 많은 글일수록 위에 뜬다. 글 목록 · 글 보기 · 글쓰기가 한 화면(/board/?n=글번호).
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import * as 뱅 from "@/lib/은행";
import { 지켜봄, 됨 } from "@/lib/세션";
import { 실험이름, 실험길 } from "@/lib/게시이름";
import s from "./도구.module.css";
import b from "./게시판.module.css";
const 날 = (t) => new Date(Number(t)).toLocaleDateString("ko-KR", { month: "short", day: "numeric" }), 메달 = ["🥇", "🥈", "🥉"], 끊김 = { 말: "서버에 연결할 수 없습니다. 잠시 뒤 다시 해 주세요." };
const 안 = async (일) => { try { return await 일(); } catch { return 끊김; } };
const 길로 = (n) => { history.pushState(null, "", n ? `/board/?n=${n}` : "/board/"); window.scrollTo(0, 0); };
const 실험표 = ({ 실험 }) => <div className={b.표들}>{실험.map((x) => <Link key={x.열쇠} href={실험길(x.열쇠)} className={b.표}><span>{실험이름(x.열쇠)}</span><b>{x.통과.toLocaleString()}<small>/{x.전체.toLocaleString()}</small></b></Link>)}</div>;

function 쓰기판({ 내, 고칠, 끝 }) {
  const 쓸 = 내.시험.filter((x) => !x.글 || x.글 === 고칠?.번호), 옛 = 고칠?.실험.filter((x) => !쓸.some((y) => y.열쇠 === x.열쇠)) || [], 다 = [...쓸, ...옛];
  const [고른, 고른놓기] = useState(() => 다.map((x) => x.열쇠)), [말, 말놓기] = useState(""), [바쁨, 바쁨놓기] = useState(false);
  const 점수 = 다.filter((x) => 고른.includes(x.열쇠)).reduce((n, x) => n + Math.min(100, x.통과), 0);
  async function 보냄(e) { e.preventDefault(); const d = new FormData(e.currentTarget); 바쁨놓기(true); const r = await 안(() => 뱅.글쓰기(고칠?.번호 || "", d.get("제목"), d.get("본문"), 고른.join(","))); 바쁨놓기(false); if (됨(r)) 끝(r.번호); else 말놓기(r.말); }
  if (!다.length) return <section className={s.판}><h2>먼저 실험을 하나 통과시키세요</h2><p>컨텐츠에 들어가 내 파일을 올리고 <b>연산</b>을 누른 뒤, <b>서버에서 검증하고 확인서 받기</b>를 누르면 통과한 항목이 여기에 쌓입니다. 예시 파일은 세지 않습니다.</p><p className={s.바로}><Link href="/">파일 검증</Link><Link href="/lab/">계산 실험</Link><Link href="/ref/">참조 범위</Link><Link href="/robot/">로봇 판별</Link></p><p><button className={s.버튼} onClick={() => 끝(null)}>목록으로</button></p></section>;
  return (
    <section className={s.판}><h2>{고칠 ? "글 고치기" : "글쓰기"}</h2>
      <form onSubmit={보냄}>
        <div className={s.줄}><label style={{ flexBasis: "100%" }}>제목<input name="제목" maxLength={60} required defaultValue={고칠?.제목} /></label><label style={{ flexBasis: "100%" }}>본문 (1,000자까지)<textarea name="본문" rows={7} maxLength={1000} defaultValue={고칠?.본문} placeholder="어떤 자료로 무엇을 확인했는지 적어 주세요. 이름 · 전화번호 같은 개인정보는 적지 마세요." /></label></div>
        <h3 style={{ marginTop: 16 }}>붙일 실험</h3><div className={b.고르기}>{다.map((x) => <label key={x.열쇠}><input type="checkbox" checked={고른.includes(x.열쇠)} onChange={(e) => 고른놓기(e.target.checked ? [...고른, x.열쇠] : 고른.filter((k) => k !== x.열쇠))} /><span>{실험이름(x.열쇠)}</span><b>{x.통과.toLocaleString()}/{x.전체.toLocaleString()}</b></label>)}</div>
        <p className={s.작게}>이 글의 점수 <b className={s.경}>{점수.toLocaleString()}</b> · 실험 하나에 100개까지 셉니다.</p>
        {말 && <p className={s.오류} role="alert">{말}</p>}
        <div className={s.줄}><button className={`${s.버튼} ${s.켜짐}`} disabled={바쁨 || !고른.length}>{바쁨 ? "올리는 중…" : 고칠 ? "고치기" : "올리기"}</button><button type="button" className={s.버튼} onClick={() => 끝(고칠?.번호 || null)}>그만두기</button></div>
      </form></section>
  );
}

function 글판({ 번호, 나, 목록으로, 고치기 }) {
  const [g, 놓기] = useState(null), [말, 말놓기] = useState(""), [바쁨, 바쁨놓기] = useState(false);
  const 새로 = useCallback(async () => { const r = await 안(() => 뱅.글보기(번호)); if (됨(r)) 놓기(r); else { 놓기(null); 말놓기(r.말); } }, [번호]);
  useEffect(() => { 새로(); }, [새로, 나]);
  const 함 = async (일, 뒤) => { 바쁨놓기(true); const r = await 안(일); 말놓기(r.말); 바쁨놓기(false); if (됨(r)) { if (뒤) 뒤(); else await 새로(); } return 됨(r); };
  const 폼 = (일) => async (e) => { e.preventDefault(); const f = e.currentTarget, d = new FormData(f); if (await 함(() => 일(d))) f.reset(); };
  return (
    <>
      <p><button className={s.버튼} onClick={목록으로}>← 목록</button></p>
      {말 && <p className={s.알림} role="status">{말}</p>}
      {!g ? !말 && <p>불러오는 중…</p> : <>
        <section className={s.판}>
          {g.가림 && <p className={s.오류}>신고가 모여 다른 사람에게는 보이지 않는 글입니다. 운영자가 확인하면 다시 보입니다.</p>}
          <p className={s.작게}>{g.순위 > 0 && <b className={s.경}>{g.순위}위</b>} · {g.별명} · {날(g.때)}</p><h2 className={b.큰제목}>{g.제목}</h2>
          <div className={s.칸들}><div className={s.칸}><span>통과한 항목</span><b className={s.참}>{g.점수.toLocaleString()}</b></div><div className={s.칸}><span>실험</span><b>{g.실험수}</b></div><div className={s.칸}><span>받은 응원</span><b>{g.응원.toLocaleString()} 크레딧</b></div></div>
          {g.본문 && <p className={b.본문}>{g.본문}</p>}
          <h3>서버가 확인한 실험</h3><실험표 실험={g.실험} />
          <div className={s.줄}>
            {g.내글 && <button className={s.버튼} onClick={() => 고치기(g)}>고치기 · 실험 더 붙이기</button>}
            {(g.내글 || g.운영자) && <button className={s.버튼} disabled={바쁨} onClick={() => confirm("이 글과 댓글을 지울까요?") && 함(() => 뱅.글지움(번호), 목록으로)}>지우기</button>}
            {나 !== null && !g.내글 && <button className={s.버튼} disabled={바쁨} onClick={() => confirm("이 글을 신고할까요? 세 명이 신고하면 가려집니다.") && 함(() => 뱅.글신고(번호))}>신고</button>}
          </div>
          {나 !== null && !g.내글 && <form className={s.줄} onSubmit={폼((d) => 뱅.글응원(번호, Math.floor(+d.get("값"))))}><label style={{ maxWidth: 180 }}>응원 크레딧<input name="값" type="number" min={2} max={100000} defaultValue={10} required /></label><button className={`${s.버튼} ${s.켜짐}`} disabled={바쁨}>응원하기</button><span className={s.작게}>1%(최소 1)를 뺀 나머지가 글쓴이에게 갑니다. 순위는 바뀌지 않습니다.</span></form>}
        </section>
        <section className={s.판}><h2>댓글 {g.댓글}</h2>
          {g.댓글들.map((d) => <div key={d.번호} className={b.댓글}><p className={s.작게}><b>{d.별명}</b>{d.글쓴이 && " · 글쓴이"} · {날(d.때)} {d.지울수 && <button className={b.작은} disabled={바쁨} onClick={() => 함(() => 뱅.댓글지움(d.번호))}>지우기</button>}</p><p>{d.본문}</p></div>)}
          {나 === null ? <p className={s.작게}>댓글을 달려면 로그인하세요.</p> : <form className={s.줄} onSubmit={폼((d) => 뱅.댓글쓰기(번호, d.get("본문")))}><label style={{ flex: "4 1 220px" }}>댓글<input name="본문" maxLength={300} required /></label><button className={s.버튼} disabled={바쁨}>달기</button></form>}
        </section>
      </>}
    </>
  );
}

export default function 게시판() {
  const [나, 나놓기] = useState(null), [번호, 번호놓기] = useState(undefined), [쓰는, 쓰는놓기] = useState(null), [정렬, 정렬놓기] = useState("순위"), [쪽, 쪽놓기] = useState(1), [목, 목놓기] = useState(null), [내, 내놓기] = useState(null), [말, 말놓기] = useState("");
  useEffect(() => { const f = () => { 번호놓기(new URLSearchParams(location.search).get("n") || ""); 쓰는놓기(null); }; f(); window.addEventListener("popstate", f); return () => window.removeEventListener("popstate", f); }, []);
  useEffect(() => 지켜봄((n) => { 나놓기(n); if (n === null) { 내놓기(null); 쓰는놓기(null); } }), []);
  const 내새로 = useCallback(async () => { const r = await 안(뱅.내게시); 내놓기(됨(r) ? r : null); return 됨(r) ? r : null; }, []);
  const 목새로 = useCallback(async () => { const r = await 안(() => 뱅.게시판(정렬, 쪽)); if (됨(r)) { 목놓기(r); 말놓기(""); } else 말놓기(r.말); }, [정렬, 쪽]);
  useEffect(() => { if (번호 === "" && !쓰는) { 목새로(); if (나 !== null) 내새로(); } }, [번호, 쓰는, 나, 목새로, 내새로]);
  const 가기 = (n) => { 길로(n); 번호놓기(n || ""); 쓰는놓기(null); 말놓기(""); };
  async function 쓰기(고칠) { const r = await 내새로(); if (r) 쓰는놓기({ 고칠 }); else 말놓기("로그인이 만료됐습니다. 다시 로그인하세요."); }
  if (번호 === undefined) return <p>불러오는 중…</p>;
  if (쓰는 && 내) return <div className={s.틀}><쓰기판 내={내} 고칠={쓰는.고칠} 끝={가기} /></div>;
  if (번호) return <div className={s.틀}>{말 && <p className={s.알림} role="status">{말}</p>}<글판 key={번호} 번호={번호} 나={나} 목록으로={() => 가기(null)} 고치기={쓰기} /></div>;
  const 끝쪽 = 목 ? Math.max(1, Math.ceil(목.전체 / 목.쪽크기)) : 1;
  return (
    <div className={s.틀}>
      <section className={s.판}><h2>순위는 이렇게 정합니다</h2><p>내 파일로 실험하고 <b>서버 검증</b>을 받으면 통과한 항목이 쌓입니다. 글에 붙인 실험들의 <b>통과한 항목을 더한 값</b>이 클수록 위에 뜹니다.</p><p className={s.작게}>실험 하나에 100개까지 세고, 겹친 줄과 예시 파일은 세지 않습니다. 크레딧이나 요금제로 점수를 살 수는 없습니다. 서버는 계산이 맞는지를 확인할 뿐, 올린 자료가 사실인지는 확인하지 않습니다.</p>
        {나 === null ? <p className={s.알림} style={{ margin: "12px 0 0" }}>글을 쓰려면 오른쪽 위에서 로그인하거나 계좌를 만드세요. 계좌번호는 공개되지 않고 별명만 보입니다.</p>
          : 내 && <form className={s.줄} onSubmit={async (e) => { e.preventDefault(); const r = await 안(() => 뱅.별명짓기(new FormData(e.target).get("이름"))); await 목새로(); 내새로(); 말놓기(r.말); }}><label style={{ maxWidth: 200 }}>내 별명<input name="이름" key={내.별명} defaultValue={내.별명} maxLength={12} required /></label><button className={s.버튼}>별명 바꾸기</button><button type="button" className={`${s.버튼} ${s.켜짐}`} onClick={() => 쓰기(null)}>글쓰기</button><span className={s.작게}>내 글 {내.글.length}/{내.글한도}개{내.글한도 < 100 && <> · <Link href="/credit/">더 쓰기</Link></>}</span></form>}</section>
      {말 && <p className={s.알림} role="status">{말}</p>}
      <div className={s.줄} style={{ margin: "0 0 12px" }}>{["순위", "최신"].map((k) => <button key={k} className={`${s.버튼} ${정렬 === k ? s.켜짐 : ""}`} aria-pressed={정렬 === k} onClick={() => { 정렬놓기(k); 쪽놓기(1); }}>{k === "순위" ? "통과 많은 순" : "최신순"}</button>)}</div>
      {!목 ? !말 && <p>불러오는 중…</p> : 목.글.length === 0 ? <section className={s.판}><h2>아직 글이 없습니다</h2><p>첫 글을 올리면 맨 윗줄에 뜹니다.</p></section>
        : <글줄들 글={목.글} 가기={가기} />}
      {끝쪽 > 1 && <div className={s.줄}><button className={s.버튼} disabled={쪽 <= 1} onClick={() => 쪽놓기(쪽 - 1)}>이전</button><span>{쪽} / {끝쪽}</span><button className={s.버튼} disabled={쪽 >= 끝쪽} onClick={() => 쪽놓기(쪽 + 1)}>다음</button></div>}
    </div>
  );
}
export function 글줄들({ 글, 가기 }) {
  return <ol className={b.목록}>{글.map((g) => <li key={g.번호}><a className={`${b.글} ${g.순위 <= 3 ? b.윗줄 : ""}`} href={`/board/?n=${g.번호}`} onClick={가기 && ((e) => { if (e.metaKey || e.ctrlKey || e.shiftKey) return; e.preventDefault(); 가기(g.번호); })}><span className={b.등}>{메달[g.순위 - 1] || g.순위}</span><span className={b.가운데}><b>{g.제목}</b><small>{g.별명}{g.내글 && " (나)"} · 실험 {g.실험수} · 댓글 {g.댓글} · {날(g.때)}</small></span><span className={b.점}><b>{g.점수.toLocaleString()}</b><small>통과</small></span></a></li>)}</ol>;
}
