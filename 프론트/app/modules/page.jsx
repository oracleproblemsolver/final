import Link from "next/link";
import { 모듈들 } from "@/lib/모듈데이터";
import s from "@/components/카탈로그.module.css";
export const metadata = { title: "모듈 — 저장소 구성 · 판정틀" };
export default function Modules() {
  return (
    <div className={s.틀}>
      <header className={s.머리}><h1>모듈</h1><p>9개 저장소를 모은 모노레포의 구성. 얼굴(프론트·앱)부터 엔진(검증기·틀), 응용(로봇·게임), 바탕(연구·보안)까지.</p></header>
      <div className={s.격자}>
        {모듈들.map((m) => (
          <Link key={m.slug} href={`/modules/${m.slug}/`} className={s.칸}>
            <span className={s.태그}>{m.갈래}</span><b>{m.이름}</b><span>{m.설명.slice(0, 60)}…</span>
          </Link>
        ))}
      </div>
    </div>
  );
}
