"use client";
// 서버확인 — 파일을 서버로 보내 다시 계산하고, 서버가 서명한 확인서를 받는다. 누를 때만 보낸다.
import { useEffect, useState } from "react";
import Link from "next/link";
import * as 뱅 from "@/lib/은행";
import { 지켜봄, 됨 } from "@/lib/세션";
import s from "./도구.module.css";
const 육사 = (b) => { let t = ""; for (let i = 0; i < b.length; i += 32768) t += String.fromCharCode(...b.subarray(i, i + 32768)); return btoa(t); };
export default function 서버확인({ 키, 매개, 이름, 바이트, 끝나면 }) {
  const [번호, 번호놓기] = useState(null), [r, 놓기] = useState(null), [바쁨, 바쁨놓기] = useState(false);
  useEffect(() => 지켜봄(번호놓기), []); useEffect(() => 놓기(null), [바이트]);
  async function 하기() { 바쁨놓기(true); try { 놓기(바이트.length > 4 * 1048576 ? { 말: "서버 검증은 4MB 까지입니다 (AWS 요청 크기 제한). 브라우저 연산에는 크기 제한이 없습니다." } : await 뱅.서버검증(키, 매개 ?? null, 이름, 육사(바이트))); } catch { 놓기({ 말: "서버에 연결할 수 없습니다. 잠시 뒤 다시 해 주세요." }); } 바쁨놓기(false); 끝나면?.(); }
  const 글 = r && 됨(r) ? JSON.stringify({ 지문: r.지문, 요약: r.요약, 때: r.때, 서명: r.서명 }, null, 1) : "";
  function 받기() { const u = URL.createObjectURL(new Blob([글], { type: "application/json" })), a = document.createElement("a"); a.href = u; a.download = "확인서.json"; a.click(); setTimeout(() => URL.revokeObjectURL(u), 5000); }
  return (
    <div style={{ marginTop: 12 }}>
      {번호 === null ? <p className={s.작게}>오른쪽 위에서 로그인하면 서버가 다시 계산해 서명한 확인서를 받을 수 있습니다.</p>
        : <><button className={s.버튼} disabled={바쁨} onClick={하기}>{바쁨 ? "서버가 계산 중…" : "서버에서 검증하고 확인서 받기"}</button> <span className={s.작게}>누르면 이 파일을 서버로 보냅니다. 계산이 끝나면 파일은 버리고 지문과 판정 수만 서명합니다. 실행 1회를 씁니다.</span></>}
      {r && (됨(r) ? <div className={s.칸} style={{ marginTop: 10 }}><span>서버가 서명한 확인서 · {new Date(Number(r.때)).toLocaleString("ko-KR")}</span><b style={{ fontSize: 15 }}>{r.요약}</b><p className={s.작게} style={{ overflowWrap: "anywhere" }}>파일 지문 {r.지문}<br />서명 {r.서명}</p><p><button className={s.버튼} onClick={받기}>확인서 받기</button> <Link href="/cert/" style={{ textDecoration: "underline" }}>확인서 진위 확인</Link></p>{r.게시?.열쇠 && <p className={s.작게}>{r.게시.예시 ? "예시 파일이라 게시판 순위에는 세지 않습니다. 내 파일로 해 보세요." : r.게시.통과 > 0 ? <>서버가 통과로 확인한 항목 <b>{r.게시.통과.toLocaleString()}</b>개를 게시판에 붙일 수 있습니다. <Link href="/board/">게시판에 글쓰기</Link></> : "통과한 항목이 없어 게시판에는 붙일 수 없습니다."}</p>}</div> : <p className={s.오류} role="alert">{r.말}</p>)}
    </div>
  );
}
