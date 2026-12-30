"use client";
// 판매자표시 — 실제 결제를 켠 서버에서만 상호 · 대표자 · 주소 · 연락처를 보인다. 값은 git 이 아니라 서버 설정(owner.sh operator)에 있다.
import { useEffect, useState } from "react";
import * as 뱅 from "@/lib/은행";
let 받음 = null;
export const 판매자 = () => (받음 ??= 뱅.판매자정보().then((r) => (r?.성공 === true ? r : null)).catch(() => { 받음 = null; return null; }));
export function use판매자() { const [v, 놓기] = useState(null); useEffect(() => { let 산 = true; 판매자().then((r) => 산 && 놓기(r)); return () => { 산 = false; }; }, []); return v; }
export default function 판매자표시({ 길게 }) {
  const p = use판매자()?.판매자; if (!p) return 길게 ? <p>아직 실제 결제를 열지 않아 판매자 정보가 없습니다. 지금의 결제는 모의입니다.</p> : null;
  const 줄 = [["상호", p.상호], ["대표자", p.대표자], ["사업자등록번호", p.사업자등록번호], ["통신판매업 신고", p.통신판매업], ["주소", p.주소], ["전화", p.전화], ["이메일", p.이메일], ["호스팅", "Amazon Web Services"]].filter(([, v]) => v);
  return 길게 ? <dl style={{ display: "grid", gridTemplateColumns: "max-content 1fr", gap: "6px 18px", margin: 0 }}>{줄.map(([k, v]) => <div key={k} style={{ display: "contents" }}><dt style={{ color: "#64748b" }}>{k}</dt><dd style={{ margin: 0, overflowWrap: "anywhere" }}>{v}</dd></div>)}</dl>
    : <p className="dim" style={{ lineHeight: 1.8 }}>{줄.map(([k, v]) => `${k} ${v}`).join(" · ")}</p>;
}
