// [디자인 패턴] 템플릿 메서드(Template Method) — 모든 페이지가 공유하는 골격(헤더·본문·푸터).
//   패턴들/행동22_템플릿메서드.py 의 프론트판. 페이지는 본문(children)만 끼운다.
import Link from "next/link";
import "./globals.css";

export const metadata = {
  title: "판정틀 — 참·거짓·미결을 가리는 검증기",
  description: "계산이 주장한 식을 구간 안에서 지키는가를 판별하는 웹서비스. 모아둔 디자인 패턴을 프론트단에서 쓴다.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="ko">
      <body>
        <header className="nav">
          <Link href="/" className="brand">판정틀</Link>
          <nav className="navlinks">
            <Link href="/">소개</Link>
            <Link href="/data/">데이터 판별</Link>
            <Link href="/check/">즉석 판별</Link>
            <Link href="/verifier/">판정기</Link>
            <Link href="/gamecheck/">게임 판정</Link>
            <Link href="/play/">미니게임</Link>
            <Link href="/finance/">입출금통장</Link>
            <Link href="/collection/">기록</Link>
            <Link href="/how/">원리</Link>
            <a href="https://github.com/oracleproblemsolver/final" target="_blank" rel="noreferrer">GitHub</a>
          </nav>
        </header>
        <main className="wrap">{children}</main>
        <footer className="foot">
          <p>값이 기준 구간 안에 있으면 참, 벗어나면 거짓, 경계면 미결</p>
          <p className="dim">자세한 원리와 구조는 <a href="https://github.com/oracleproblemsolver/final" target="_blank" rel="noreferrer">GitHub README</a> 에 있습니다 · 정적 사이트(SSG)</p>
        </footer>
      </body>
    </html>
  );
}
