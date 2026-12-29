import Link from "next/link";
import { 모듈들, 모듈맵 } from "@/lib/모듈데이터";
import s from "@/components/카탈로그.module.css";
export function generateStaticParams() { return 모듈들.map((m) => ({ slug: m.slug })); }
export function generateMetadata({ params }) { const m = 모듈맵[params.slug]; return { title: m ? `${m.이름} — 모듈 · 판정틀` : "모듈" }; }
export default function ModuleDetail({ params }) {
  const m = 모듈맵[params.slug]; if (!m) return null;
  return (
    <div className={s.상세}>
      <Link href="/modules/" className={s.목록링크}>← 모듈</Link>
      <header className={s.상세머리}><span className={s.분류뱃지}>{m.갈래}</span><h1>{m.이름}</h1></header>
      <div className={s.본문}>{m.설명}</div>
      <div className={s.줄}><b>폴더</b><code>{m.폴더}/</code></div>
      <div className={s.줄}><b>GitHub</b><span><a href={`https://github.com/oracleproblemsolver/final/tree/main/${m.폴더}`} target="_blank" rel="noreferrer">저장소에서 보기 →</a></span></div>
    </div>
  );
}
