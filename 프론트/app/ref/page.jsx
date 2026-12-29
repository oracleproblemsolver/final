import Link from "next/link";
import { 참조범위, 분류목록 } from "@/lib/참조범위";
import s from "@/components/참조.module.css";
export const metadata = { title: "참조 범위 라이브러리 — 판정틀" };
export default function Ref() {
  return (
    <div className={s.틀}>
      <header className={s.머리}><h1>참조 범위 라이브러리</h1><p>체온·혈압·실내 습도·조리 온도까지 — “정상 범위”를 모아 둔 곳. 항목을 열면 값을 넣어 바로 참·거짓·미결로 판별합니다.</p></header>
      {분류목록.map((분류) => (
        <div key={분류} className={s.그룹}>
          <h2>{분류}</h2>
          <div className={s.격자}>
            {참조범위.filter((r)=>r.분류===분류).map((r)=>(
              <Link key={r.slug} href={`/ref/${r.slug}/`} className={s.칸}><b>{r.이름}</b><span>{r.하한}–{r.상한} {r.단위}</span></Link>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
