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
            <Link href="/game/">게임 판정기</Link>
            <Link href="/play/">미니게임</Link>
            <Link href="/collection/">도감</Link>
            <Link href="/finance/">판정코인</Link>
            <a href="https://github.com/oracleproblemsolver/final" target="_blank" rel="noreferrer">GitHub</a>
          </nav>
        </header>
        <main className="wrap">{children}</main>
        <footer className="foot">
          <p>해석이지 증명이 아니다 · 기준은 ‘정답’ 이 아니라 ‘의도한 식’</p>
          <p className="dim">정적 생성(SSG) · 판정 데이터는 빌드 타임 주입 · 디자인 패턴은 프론트단에서</p>
        </footer>
      </body>
    </html>
  );
}
