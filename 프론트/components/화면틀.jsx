"use client";
// 화면틀 — 컨텐츠 화면은 머리(아이콘 · 이름 · 설명) → 파일 올리기 · 연산 → 내용 순서. 상세 화면은 내용 → 파일 올리기.
import { usePathname } from "next/navigation";
import { 찾기 } from "@/lib/컨텐츠";
import 올림칸 from "./올림칸";
import 쓰임표 from "./쓰임표";
export default function 화면틀({ children }) {
  const 길 = usePathname() || "/", m = 찾기(길);
  if (!m) return <>{children}<div style={{ marginTop: 28 }}><올림칸 /></div></>;
  return <><header className="chead" data-tone={m.결}><span className="cicon" aria-hidden="true">{m.아이콘}</span><div><small>{m.묶음}</small><h1>{m.이름}</h1><p>{m.말}</p>{m.수식 && <p className="cform">{m.수식}</p>}</div></header><쓰임표 길={길.endsWith("/") ? 길 : 길 + "/"} /><올림칸 />{children}</>;
}
