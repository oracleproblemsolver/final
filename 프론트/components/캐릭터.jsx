// 판정자 캐릭터 — 2D 모드(가두기·넘침)에 얹는 SVG 아바타. 후드 로브 + 빛나는 눈 + 양손의 [ ] 괄호.
//   크기·표정(기분: 기본/참/거짓/미결)만 받는다. 애니메이션은 CSS 로.
import s from "./캐릭터.module.css";

const 눈색 = { 기본: "#67e8f9", 참: "#4ade80", 거짓: "#f87171", 미결: "#fde047" };

export default function 캐릭터({ 기분 = "기본", 크기 = 96 }) {
  const c = 눈색[기분] || 눈색.기본;
  return (
    <svg className={s.나} width={크기} height={크기 * 1.3} viewBox="0 0 90 120" aria-label="판정자 캐릭터">
      <defs>
        <radialGradient id="글로우" cx="50%" cy="40%" r="60%">
          <stop offset="0%" stopColor={c} stopOpacity="0.5" />
          <stop offset="100%" stopColor={c} stopOpacity="0" />
        </radialGradient>
        <linearGradient id="로브" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#3b3f6b" />
          <stop offset="100%" stopColor="#1e2143" />
        </linearGradient>
      </defs>
      <ellipse cx="45" cy="52" rx="42" ry="42" fill="url(#글로우)" />
      {/* 양손 괄호 */}
      <g className={s.왼손} stroke={c} strokeWidth="4" fill="none" strokeLinecap="round">
        <path d="M20 62 h-7 v20 h7" />
      </g>
      <g className={s.오른손} stroke={c} strokeWidth="4" fill="none" strokeLinecap="round">
        <path d="M70 62 h7 v20 h-7" />
      </g>
      {/* 로브 */}
      <path d="M45 40 C25 40 20 60 22 100 L68 100 C70 60 65 40 45 40 Z" fill="url(#로브)" stroke="#4b4f80" strokeWidth="1.5" />
      {/* 후드 */}
      <path d="M45 18 C28 18 24 38 30 50 C34 42 56 42 60 50 C66 38 62 18 45 18 Z" fill="#2a2d55" stroke="#4b4f80" strokeWidth="1.5" />
      {/* 얼굴 그림자 + 눈 */}
      <ellipse cx="45" cy="44" rx="15" ry="12" fill="#10132b" />
      <circle className={s.눈} cx="39" cy="44" r="3.1" fill={c} />
      <circle className={s.눈} cx="51" cy="44" r="3.1" fill={c} />
    </svg>
  );
}
