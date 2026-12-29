// 랜딩 — 쉬운 말로. 세 기능(데이터 판별 · 미니게임 · 입출금통장)만 안내한다.
import Link from "next/link";

const 기능 = [
  { 길: "/data/", 아이콘: "✓/✗", 제목: "데이터 참·거짓 판별", 본문: "CSV 파일을 올리면 각 줄의 값이 정해 둔 범위 안에 있는지 검사해 참·거짓·미결로 가려 줍니다." },
  { 길: "/play/", 아이콘: "🎮", 제목: "미니게임", 본문: "값을 범위 안에 가두면 점수를 얻는 간단한 게임. 넓게/좁게 맞추며 참·거짓·미결을 익혀 보세요." },
  { 길: "/finance/", 아이콘: "💳", 제목: "입출금통장", 본문: "번호로만 열리는 간단한 통장. 입금·출금하고 거래 내역을 확인합니다. 이름 같은 개인정보는 받지 않습니다." },
];

export default function 홈() {
  return (
    <>
      <section className="hero">
        <h1>값이 범위 안에 있나?<br />참·거짓으로 가려 줍니다</h1>
        <p>어떤 값이 정해 둔 기준 범위를 지키는지 검사하는 웹입니다. 데이터로 확인하고, 게임으로 익히고, 간단한 통장도 써 볼 수 있어요.</p>
        <div className="cta">
          <Link className="btn primary" href="/data/">데이터 올려 보기</Link>
          <Link className="btn ghost" href="/play/">미니게임</Link>
          <a className="btn ghost" href="https://github.com/oracleproblemsolver/final" target="_blank" rel="noreferrer">GitHub</a>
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
