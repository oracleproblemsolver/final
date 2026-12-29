import Link from "next/link";
import s from "@/components/문서.module.css";
export const metadata = { title: "문서 — 판정틀" };
const 묶음 = [
  { 제목: "판별 도구", 항목: [
    { 길: "/data/", 이름: "파일 검증", 설명: "줄별 판정과 관점별 경향성" },
    { 길: "/robot/", 이름: "로봇 판별", 설명: "명령을 그대로·줄여서·멈춤으로" },
    { 길: "/strategy/", 이름: "코드 선택 전략", 설명: "경향을 읽고 유리한 코드를 고름" },
    { 길: "/lab/", 이름: "계산 실험", 설명: "README 의 계산을 파일로 돌림" },
    { 길: "/exchange/", 이름: "환율 계산기", 설명: "다통화 환산 + 사이클 일관" },
  ]},
  { 제목: "백엔드 결과", 항목: [
    { 길: "/verifier/", 이름: "판정기 결과", 설명: "오라클 검증기 7레이어 실판정" },
    { 길: "/gamecheck/", 이름: "게임 판정", 설명: "게임 코드가 식을 지키는지" },
    { 길: "/security/", 이름: "보안", 설명: "샤미르·Merkle 라이브 데모" },
  ]},
  { 제목: "서비스", 항목: [
    { 길: "/finance/", 이름: "판정뱅크", 설명: "번호계좌·결제·식별" },
    { 길: "/play/", 이름: "미니게임", 설명: "값을 범위에 가두기" },
    { 길: "/collection/", 이름: "기록", 설명: "활동·판정 분포 통계" },
  ]},
  { 제목: "코드 둘러보기", 항목: [
    { 길: "/patterns/", 이름: "디자인 패턴 27", 설명: "GoF 23 + 동시성 4, 칸 매핑" },
    { 길: "/modules/", 이름: "모듈", 설명: "저장소 구성(로봇·연구·검증기…)" },
    { 길: "/problems/", 이름: "밀레니엄 난제", 설명: "네 갈래 해석" },
  ]},
  { 제목: "알아보기", 항목: [
    { 길: "/how/", 이름: "원리", 설명: "어떻게 판별하나 + 알고리즘" },
    { 길: "/problems/", 이름: "밀레니엄 난제", 설명: "네 갈래 해석" },
    { 길: "/faq/", 이름: "FAQ", 설명: "자주 묻는 질문" },
  ]},
];
export default function Docs() {
  return (
    <div className={s.틀}>
      <header className={s.머리}><h1>문서</h1><p>판정틀의 모든 화면과 개념을 한곳에. 뭘 하는 웹인지 빠르게 둘러보세요.</p></header>
      {묶음.map((g) => (
        <div key={g.제목} className={s.묶음}>
          <h2>{g.제목}</h2>
          <div className={s.격자}>
            {g.항목.map((it) => <Link key={it.길} href={it.길} className={s.링크}><b>{it.이름}</b><span>{it.설명}</span></Link>)}
          </div>
        </div>
      ))}
      <div className={s.깃}>
        <h2>코드와 상세 설계</h2>
        <p>9개 저장소를 모은 모노레포 · Java 백엔드 · Rust 검증기 · 연구 노트까지 전부 공개.</p>
        <a className={s.깃버튼} href="https://github.com/oracleproblemsolver/final" target="_blank" rel="noreferrer">GitHub 저장소 →</a>
      </div>
    </div>
  );
}
