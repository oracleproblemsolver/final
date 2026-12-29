import Link from "next/link";
import { 변환목록, 변환맵 } from "@/lib/변환";
import 변환기 from "@/components/변환기";
import s from "@/components/참조.module.css";
export function generateStaticParams() { return 변환목록.map((c)=>({ slug:c.slug })); }
export function generateMetadata({ params }) { const c=변환맵[params.slug]; return { title: c?`${c.from} → ${c.to} 변환 — 판정틀`:"단위 변환" }; }
export default function ConvertDetail({ params }) {
  const c = 변환맵[params.slug]; if(!c) return null;
  return (
    <div className={s.상세}>
      <Link href="/convert/" className={s.목록링크}>← 단위 변환기</Link>
      <span className={s.분류뱃지}>{c.분류}</span>
      <h1>{c.from} ↔ {c.to}</h1>
      <p className={s.설명}>{c.설명}. 값을 넣으면 바로 변환되고, ⇄ 로 방향을 바꿀 수 있습니다.</p>
      <변환기 from={c.from} to={c.to} factor={c.factor} offset={c.offset} />
    </div>
  );
}
