"use client";
// 윗글 — 메인에 게시판 맨 위 세 글을 보인다. 서버가 답하지 않으면 첫 글을 권하는 줄만 남는다.
import { useEffect, useState } from "react";
import Link from "next/link";
import * as 뱅 from "@/lib/은행";
import { 됨 } from "@/lib/세션";
import { 글줄들 } from "./게시판";
export default function 윗글() {
  const [글, 놓기] = useState([]);
  useEffect(() => { 뱅.게시판("순위", 1, true).then((r) => 됨(r) && 놓기(r.글.slice(0, 3))).catch(() => {}); }, []);
  return <section className="sec"><h2>🏆 통과 순위 게시판</h2>{글.length > 0 ? <글줄들 글={글} /> : <p>내 파일로 실험을 통과시켜 글을 올리면 이 자리에 뜹니다.</p>}<p style={{ marginTop: 12 }}><Link href="/board/" style={{ color: "#4338ca", textDecoration: "underline" }}>게시판 열기</Link></p></section>;
}
