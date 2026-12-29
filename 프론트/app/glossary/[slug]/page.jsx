import Link from "next/link";
import { 용어들, 용어맵 } from "@/lib/용어";
import s from "@/components/참조.module.css";
export function generateStaticParams() { return 용어들.map((t)=>({ slug:t.slug })); }
export function generateMetadata({ params }) { const t=용어맵[params.slug]; return { title: t?`${t.용어} — 용어집 · 판정틀`:"용어" }; }
export default function Term({ params }) {
  const t = 용어맵[params.slug]; if(!t) return null;
  return (
    <div className={s.상세}>
      <Link href="/glossary/" className={s.목록링크}>← 용어집</Link>
      <span className={s.분류뱃지}>{t.분류}</span>
      <h1>{t.용어}</h1>
      <p className={s.설명}>{t.뜻}</p>
    </div>
  );
}
