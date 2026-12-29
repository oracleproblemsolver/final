import Link from "next/link";
import { 용어들, 용어분류 } from "@/lib/용어";
import s from "@/components/참조.module.css";
export const metadata = { title: "용어집 — 판정틀" };
export default function Glossary() {
  return (
    <div className={s.틀}>
      <header className={s.머리}><h1>용어집</h1><p>판정틀·수학·컴퓨팅·보안 용어를 짧게 풀어 둔 곳. 처음 보는 말이 나오면 여기서 확인하세요.</p></header>
      {용어분류.map((분류)=>(
        <div key={분류} className={s.그룹}>
          <h2>{분류}</h2>
          <div className={s.격자}>
            {용어들.filter((t)=>t.분류===분류).map((t)=>(
              <Link key={t.slug} href={`/glossary/${t.slug}/`} className={s.칸}><b>{t.용어}</b><span>{t.뜻.slice(0,36)}…</span></Link>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
