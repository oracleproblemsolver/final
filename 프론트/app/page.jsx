// 랜딩 — 쉬운 말로. 기능 페이지들을 카드로 안내한다.
import Link from "next/link";

const 기능 = [
  { 길: "/data/", 아이콘: "📄", 제목: "데이터 참·거짓 판별", 본문: "CSV 파일을 올리면 각 줄의 값이 범위 안에 있는지 검사해 참·거짓·미결로 가려 줍니다." },
  { 길: "/check/", 아이콘: "🎯", 제목: "즉석 판별", 본문: "파일 없이 값 하나와 범위를 넣으면 바로 판정. 슬라이더로 실시간으로 확인해요." },
  { 길: "/exchange/", 아이콘: "💱", 제목: "환율 계산기", 본문: "CHF 기준 다통화 환산. 판정뱅크 결제에 쓰는 환율표 + 사이클 일관 판정." },
  { 길: "/verifier/", 아이콘: "🧪", 제목: "판정기 결과", 본문: "백엔드 검증기가 수만 가지 경우로 ‘구현 전체’를 검사한 실제 판정. 빌드할 때 담깁니다." },
  { 길: "/gamecheck/", 아이콘: "👾", 제목: "게임 판정", 본문: "게임 코드가 주장한 식을 지키는지 백엔드가 가린 결과. 성장 곡선·합산·자료형 한계." },
  { 길: "/security/", 아이콘: "🔐", 제목: "보안", 본문: "샤미르 금고·Merkle 식별·scrypt. 백엔드 보안 모델을 브라우저에서 직접 돌려 봅니다." },
  { 길: "/finance/", 아이콘: "💳", 제목: "판정뱅크", 본문: "번호계좌 회원가입·다통화 환율 결제·크레딧·게임포인트 수수료 면제·식별번호 포함증명." },
  { 길: "/play/", 아이콘: "🎮", 제목: "미니게임", 본문: "움직이는 값을 범위 안에 가두면 점수. 좁게 맞출수록 고득점인 4가지 모드." },
  { 길: "/problems/", 아이콘: "🧮", 제목: "밀레니엄 난제", 본문: "난제를 네 갈래로 해석해 ‘구간 안에서 지키는가’로 바꿔 보는 연구 노트." },
];

export default function 홈() {
  return (
    <>
      <section className="hero">
        <h1>값이 범위 안에 있나?<br />참·거짓으로 가려 줍니다</h1>
        <p>어떤 값이 정해 둔 기준 범위를 지키는지 검사하는 웹입니다. 데이터로 확인하고, 직접 넣어 보고, 게임으로 익히고, 간단한 통장도 써 볼 수 있어요.</p>
        <div className="cta">
          <Link className="btn primary" href="/data/">데이터 올려 보기</Link>
          <Link className="btn ghost" href="/check/">즉석 판별</Link>
          <Link className="btn ghost" href="/how/">원리 보기</Link>
        </div>
      </section>

      <section className="sec">
        <div className="feat">
          {기능.map((f) => (
            <Link key={f.길} href={f.길} className="featcard">
              <span className="featicon">{f.아이콘}</span>
              <b>{f.제목}</b>
              <p>{f.본문}</p>
            </Link>
          ))}
        </div>
      </section>
    </>
  );
}
