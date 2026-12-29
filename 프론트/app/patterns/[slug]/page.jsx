import Link from "next/link";
import { 패턴들, 패턴맵 } from "@/lib/패턴데이터";
import s from "@/components/카탈로그.module.css";
export function generateStaticParams() { return 패턴들.map((p) => ({ slug: p.slug })); }
export function generateMetadata({ params }) { const p = 패턴맵[params.slug]; return { title: p ? `${p.이름} — 디자인 패턴 · 판정틀` : "패턴" }; }
export default function PatternDetail({ params }) {
  const p = 패턴맵[params.slug]; if (!p) return null;
  return (
    <div className={s.상세}>
      <Link href="/patterns/" className={s.목록링크}>← 디자인 패턴 27개</Link>
      <header className={s.상세머리}>
        <span className={s.분류뱃지}>{p.번호} · {p.분류} 패턴</span>
        <h1>{p.이름}</h1>
      </header>
      <div className={s.본문}>{p.의도}</div>
      <div className={s.줄}><b>판정틀 구현</b><code>{p.구현}</code></div>
      <div className={s.줄}><b>채우는 칸</b><span>{p.칸 === "—" ? "틀의 기능으로 구현(칸 아님)" : p.칸}</span></div>
      <div className={s.줄}><b>소스</b><code>패턴들/{p.분류}{p.번호}_{p.이름.replace(/ /g,"")}.py</code></div>
    </div>
  );
}
