import Link from "next/link";
import { 참조범위, 범위맵 } from "@/lib/참조범위";
import 범위판별 from "@/components/범위판별";
import s from "@/components/참조.module.css";
export function generateStaticParams() { return 참조범위.map((r)=>({ slug:r.slug })); }
export function generateMetadata({ params }) { const r=범위맵[params.slug]; return { title: r?`${r.이름} 정상 범위 — 판정틀`:"참조 범위" }; }
export default function RefDetail({ params }) {
  const r = 범위맵[params.slug]; if(!r) return null;
  return (
    <div className={s.상세}>
      <Link href="/ref/" className={s.목록링크}>← 참조 범위 라이브러리</Link>
      <span className={s.분류뱃지}>{r.분류}</span>
      <h1>{r.이름}</h1>
      <p className={s.설명}>{r.설명}</p>
      <범위판별 이름={r.이름} 하한={r.하한} 상한={r.상한} 단위={r.단위} />
      {r.건강 && <p className={s.경고}>⚠ 일반 참고용 정보이며 의료 조언이 아닙니다. 수치가 걱정되면 의료진과 상담하세요.</p>}
      <p className={s.링크줄}>파일 없이 다른 값을 즉석에서 보려면 <Link href="/check/">즉석 판별</Link> · 여러 줄은 <Link href="/data/">데이터 판별</Link>.</p>
    </div>
  );
}
