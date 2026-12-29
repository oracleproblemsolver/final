// 랜딩 (서버 컴포넌트, 정적 생성) — 소개카드(팩토리)·단계트리(컴포지트)·요약(퍼사드)을 조립한다.
import Link from "next/link";
import { 소개카드 } from "@/components/카드";
import 단계트리 from "@/components/단계트리";
import { 요약 } from "@/lib/데이터";

const 갈래 = [
  { 아이콘: "∫", 제목: "수치해석", 본문: "수렴차수·오차 분해로 재고 다중 나머지로 부동소수점 한계를 넘는다." },
  { 아이콘: "⊗", 제목: "선형대수", 본문: "전달행렬·고윳값·프레드홀름 행렬식으로 구조를 읽는다." },
  { 아이콘: "∏", 제목: "산술 텐서 기하", 본문: "높이·곱공식·아델로 비선형을 선형으로 매핑한다." },
  { 아이콘: "◆", 제목: "대수기하", 제목짧: true, 본문: "나머지·극·divisor 로 각 부분을 정확한 대수 대상으로 드러낸다." },
];

export default function 홈() {
  const q = 요약();
  return (
    <>
      <section className="hero">
        <h1>계산이 주장을 지키는가,<br />참·거짓·미결로 가린다</h1>
        <p>답을 구하는 솔버가 아니라, 남이 구한 결과가 <b>의도한 식·계약을 구간 L ≤ Q ≤ U 안에서 지키는지</b> 판별하는 검증기입니다.</p>
        <p className="sub">기준은 ‘정답’ 이 아니라 ‘의도한 식’ — 참해를 몰라도 판정이 섭니다.</p>
        <div className="cta">
          <Link className="btn primary" href="/play/">미니게임 하기</Link>
          <Link className="btn ghost" href="/game/">게임 판정기 보기</Link>
          <a className="btn ghost" href="https://github.com/oracleproblemsolver/final" target="_blank" rel="noreferrer">GitHub</a>
        </div>
      </section>

      <section className="sec">
        <h2>무엇을 판별하나 — 3치 불린</h2>
        <p className="lead">부등식 L ≤ Q ≤ U 를 불린으로 평가한다. 2치가 아니라 3치다.</p>
        <div className="stats">
          <div className="stat 참"><b>참</b><span>구간 안 · 증명 · 통과</span></div>
          <div className="stat 거짓"><b>거짓</b><span>벗어남 · 반례</span></div>
          <div className="stat 미결"><b>미결</b><span>경계 걸침</span></div>
          <div className="stat"><b>기각</b><span>입력 오류</span></div>
        </div>
      </section>

      <section className="sec">
        <h2>판정 4단 구조</h2>
        <p className="lead">전역상수 → 매개변수 → 비교 → 종속변수 → return. 실패는 except 로.</p>
        <단계트리 />
      </section>

      <section className="sec">
        <h2>네 갈래 해석 (관점)</h2>
        <p className="lead">한 대상을 네 관점으로 읽는다 — 해석이지 증명이 아니다.</p>
        <div className="grid c4">
          {갈래.map((g) => <소개카드 key={g.제목} 아이콘={g.아이콘} 제목={g.제목}>{g.본문}</소개카드>)}
        </div>
      </section>

      <section className="sec">
        <h2>게임 판정기 — 코드를 판정 대상으로</h2>
        <p className="lead">메이플풍 게임 코드가 주장한 식·계약을 지키는지 판정한다. 대상 {q.전체}개 · 참 {q.참} · 거짓 {q.거짓} · 경향 {q.경향}.</p>
        <Link className="btn primary" href="/game/">결과 보러 가기 →</Link>
      </section>
    </>
  );
}
