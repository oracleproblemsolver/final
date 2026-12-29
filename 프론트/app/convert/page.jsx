import Link from "next/link";
import { 변환목록, 변환분류 } from "@/lib/변환";
import s from "@/components/참조.module.css";
export const metadata = { title: "단위 변환기 — 판정틀" };
export default function Convert() {
  return (
    <div className={s.틀}>
      <header className={s.머리}><h1>단위 변환기</h1><p>온도·길이·무게·부피·속도·압력·에너지… 자주 쓰는 단위 변환. 각 변환은 정확한 공식으로, 방향도 바꿀 수 있습니다.</p></header>
      {변환분류.map((분류)=>(
        <div key={분류} className={s.그룹}>
          <h2>{분류}</h2>
          <div className={s.격자}>
            {변환목록.filter((c)=>c.분류===분류).map((c)=>(
              <Link key={c.slug} href={`/convert/${c.slug}/`} className={s.칸}><b>{c.from} → {c.to}</b><span>{c.설명}</span></Link>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
