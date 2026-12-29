import Link from "next/link";
import { 패턴들 } from "@/lib/패턴데이터";
import s from "@/components/카탈로그.module.css";
export const metadata = { title: "디자인 패턴 27개 — 판정틀" };
const 색 = { 생성:"#4338ca", 구조:"#0e7490", 행동:"#15803d", 동시성:"#b45309" };
export default function Patterns() {
  return (
    <div className={s.틀}>
      <header className={s.머리}><h1>디자인 패턴 27개</h1><p>GoF 23 + 동시성 4. 모두 판정틀의 ‘칸’을 채우거나 틀의 기능으로 구현했습니다 — 판정 로직은 건드리지 않고요. 패턴을 눌러 어느 칸에 어떻게 쓰였는지 보세요.</p></header>
      <div className={s.격자}>
        {패턴들.map((p) => (
          <Link key={p.slug} href={`/patterns/${p.slug}/`} className={s.칸}>
            <span className={s.태그} style={{ color: 색[p.분류] }}>{p.번호} · {p.분류}</span>
            <b>{p.이름}</b><span>{p.의도}</span>
          </Link>
        ))}
      </div>
    </div>
  );
}
