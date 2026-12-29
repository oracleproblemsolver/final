import Link from "next/link";
import { 실험들 } from "@/lib/실험";
import s from "@/components/참조.module.css";
export const metadata = { title: "계산 실험 — 판정틀" };
export default function Lab() {
  return <div className={s.틀}><header className={s.머리}><h1>계산 실험</h1><p>하나를 골라 들어가 파일을 올리고 연산을 누르면, 그 계산의 수치와 네 관점의 경향성이 나옵니다.</p></header>
    <div className={s.격자}>{실험들.map((x) => <Link key={x.slug} href={`/lab/${x.slug}/`} className={s.칸}><b>{x.이름}</b><span>{x.분류}</span></Link>)}</div></div>;
}
