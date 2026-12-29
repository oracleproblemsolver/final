// [디자인 패턴] 컴포지트(Composite)
//   판정 4단 구조는 '묶음(핵심 알고리즘) → 잎(각 단계)' 의 트리다. 잎이든 묶음이든 같은 방식으로 그린다.
//   패턴들/구조08_컴포지트.py 의 프론트판.
import s from "./단계트리.module.css";

// 트리 데이터 (묶음은 자식을 가진다 — 컴포지트)
const 뿌리 = {
  제목: "판정 4단 구조 — 핵심 알고리즘",
  자식: [
    { 번호: "①", 제목: "전역상수 · default", 칸: "for 미분연산자", 설명: "점화식 R(z·h) 를 넣는다 — 연산자는 안 바뀌고 대상만 바뀐다" },
    { 번호: "②", 제목: "매개변수 · 초기조건", 칸: "if 독립시행", 설명: "적분구간 [0, N·h] 를 낳는다 (분포 · 허용 마스크)" },
    { 번호: "③", 제목: "비교 · 비교자료형", 칸: "L ≤ Q ≤ U", 설명: "참값을 부등식 구간으로 비교 (불린 평가)" },
    { 번호: "④", 제목: "종속변수 · 상속", 칸: "try → return", 설명: "Σ 가중 · Re Rᴺ 집계 → 판정 값 하나" },
    { 번호: "⊗", 제목: "except · 판정예외", 칸: "기각", 설명: "입력 · 설정 거부 — 실패도 '값' 으로 돌려준다", 예외: true },
  ],
};

function 잎({ 노드 }) {
  return (
    <li className={`${s.잎} ${노드.예외 ? s.예외 : ""}`}>
      <span className={s.번호}>{노드.번호}</span>
      <div className={s.본문}>
        <div className={s.줄}><b className={s.제목}>{노드.제목}</b><code className={s.칸}>{노드.칸}</code></div>
        <p className={s.설명}>{노드.설명}</p>
      </div>
    </li>
  );
}

export default function 단계트리() {
  return (
    <div className={s.틀}>
      <ol className={s.목록}>
        {뿌리.자식.map((n) => <잎 key={n.번호} 노드={n} />)}
      </ol>
      <p className={s.끝}>전역상수 → 매개변수 → 비교 → 종속변수 → return · 실패는 except 로</p>
    </div>
  );
}
