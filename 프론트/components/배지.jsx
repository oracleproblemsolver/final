// [디자인 패턴] 전략 + 플라이웨이트의 소비자. 판정 값을 받아 공유 표현으로 배지를 그린다.
import { memo } from "react";
import { 표현 } from "@/lib/전략";
import s from "./배지.module.css";

function 배지원본({ 판정 }) {
  const t = 표현(판정);
  return <span className={`${s.배지} ${s[t.종류]}`} title={t.설명}>{t.라벨}</span>;
}

// 최적화: 같은 판정이면 다시 그리지 않는다
export default memo(배지원본);
