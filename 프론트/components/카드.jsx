// [디자인 패턴] 팩토리 메서드(Factory) + 데코레이터(Decorator)
//   판정 '종류' 에 따라 알맞은 카드를 만들어 준다(팩토리). 강조가 필요하면 테두리 장식을 덧입힌다(데코레이터).
//   패턴들/생성01_팩토리메서드.py · 패턴들/구조09_데코레이터.py 의 프론트판.
import 배지 from "@/components/배지";
import s from "./카드.module.css";

// 데코레이터: 거짓(반례) 카드는 왼쪽 띠로 강조해서 눈에 띄게 한다
function 장식(종류, base) {
  return 종류 === "거짓" ? `${base} ${s.강조}` : base;
}

// 팩토리: 판정 행 하나 → 카드 한 장
export function 판정카드({ 행 }) {
  return (
    <article className={장식(행.종류, s.카드)}>
      <header className={s.머리}>
        <h3 className={s.항목}>{행.항목}</h3>
        <배지 판정={행.판정} />
      </header>
      <p className={s.대상}>{행.대상}</p>
      <p className={s.설명}>{행.설명}</p>
    </article>
  );
}

// 팩토리: 일반 소개 카드(아이콘 + 제목 + 본문)
export function 소개카드({ 아이콘, 제목, children }) {
  return (
    <article className={s.카드}>
      <div className={s.아이콘} aria-hidden="true">{아이콘}</div>
      <h3 className={s.항목}>{제목}</h3>
      <p className={s.설명}>{children}</p>
    </article>
  );
}
