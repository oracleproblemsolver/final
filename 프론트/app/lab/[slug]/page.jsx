import Link from "next/link";
import { 실험들, 실험맵 } from "@/lib/실험";
import 올림칸 from "@/components/올림칸";
import s from "@/components/참조.module.css";
export function generateStaticParams() { return 실험들.map((x) => ({ slug: x.slug })); }
export function generateMetadata({ params }) { return { title: `${실험맵[params.slug]?.이름 || "계산 실험"} — 판정틀` }; }
export default function LabOne({ params }) {
  const x = 실험맵[params.slug]; if (!x) return null;
  return <><Link href="/lab/" className={s.목록링크}>← 계산 실험 모두 보기</Link>    <올림칸 실험={{ slug: x.slug, 제목: `${x.이름} 연산`, 열말: x.받음 || x.열.map((c) => c[0] + (c[2] ? "(선택)" : "")).join(", "), 예시: x.예시, 판정뜻: x.판정뜻 || null }} /></>;
}
