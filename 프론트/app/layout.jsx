// [디자인 패턴] 템플릿 메서드(Template Method) — 모든 페이지가 공유하는 골격(헤더·본문·푸터).
//   패턴들/행동22_템플릿메서드.py 의 프론트판. 페이지는 본문(children)만 끼운다.
import Link from "next/link";
import 판매자표시 from "@/components/판매자표시";
import 화면틀 from "@/components/화면틀";
import 로그인 from "@/components/로그인";
import "./globals.css";

export const metadata = {
  title: "판정틀 — 참·거짓·미결을 가리는 검증기",
  description: "계산이 주장한 식을 구간 안에서 지키는가를 판별하는 웹서비스. 모아둔 디자인 패턴을 프론트단에서 쓴다.",
};

// 스크립트를 하나라도 못 받으면 단추가 눌리지 않는 채로 멈춘다. 그때만 세 번까지 스스로 다시 연다 (로그인.jsx 가 켜졌다고 표시).
const 다시받기 = `(function(){var k="다시받기",n=0;try{n=+sessionStorage.getItem(k)||0}catch(e){n=3}function f(){if(window.__켜짐||n>=3||window.__다시)return;window.__다시=1;try{sessionStorage.setItem(k,n+1)}catch(e){return}setTimeout(function(){location.reload()},500*(n+1))}addEventListener("error",function(e){var t=e.target;if(t&&(t.tagName==="SCRIPT"||t.tagName==="LINK")&&String(t.src||t.href).indexOf("/_next/")>0)f()},true);addEventListener("load",function(){setTimeout(function(){if(window.__켜짐)try{sessionStorage.removeItem(k)}catch(e){}else f()},6000)})})()`;

export default function RootLayout({ children }) {
  return (
    <html lang="ko">
      <head><script dangerouslySetInnerHTML={{ __html: 다시받기 }} /></head>
      <body>
        <header className="nav">
          <Link href="/" className="brand">판정틀</Link>
          <nav className="navlinks">
            <Link href="/">파일 검증</Link>
            <Link href="/robot/">로봇 판별</Link>
            <Link href="/strategy/">코드 선택</Link>
            <Link href="/lab/">계산 실험</Link>
            <Link href="/problems/">난제 계산</Link>
            <Link href="/verifier/">판정기</Link>
            <Link href="/board/">게시판</Link><Link href="/finance/">판정뱅크</Link><Link href="/credit/">크레딧</Link><Link href="/trade/">경매장</Link>
            <Link href="/play/">미니게임</Link>
            <a href="https://github.com/oracleproblemsolver/final" target="_blank" rel="noreferrer">GitHub</a>
          </nav>
          <로그인 />
        </header>
        <main className="wrap"><화면틀>{children}</화면틀></main>
        <footer className="foot">
          <div className="sitemap">
            <div><b>판별 도구</b><Link href="/data/">파일 검증</Link><Link href="/robot/">로봇 판별</Link><Link href="/strategy/">코드 선택 전략</Link><Link href="/lab/">계산 실험</Link><Link href="/exchange/">환율 계산기</Link><Link href="/ref/">참조 범위</Link><Link href="/convert/">단위 변환</Link><Link href="/elements/">주기율표</Link><Link href="/bond/">결합 판정</Link></div>
            <div><b>백엔드 결과</b><Link href="/verifier/">판정기 결과</Link><Link href="/gamecheck/">게임 판정</Link><Link href="/security/">보안</Link><Link href="/cert/">확인서 진위 확인</Link></div>
            <div><b>서비스</b><Link href="/board/">통과 순위 게시판</Link><Link href="/credit/">크레딧과 요금제</Link><Link href="/trade/">크레딧 경매장</Link><Link href="/finance/">판정뱅크</Link><Link href="/sell/">직접 판매</Link><Link href="/revenue/">수익 구조</Link><Link href="/play/">미니게임</Link><Link href="/collection/">기록</Link></div>
            <div><b>알아보기</b><Link href="/how/">원리</Link><Link href="/problems/">난제 계산</Link><Link href="/patterns/">디자인 패턴 27</Link><Link href="/modules/">모듈</Link><Link href="/glossary/">용어집</Link><Link href="/faq/">FAQ</Link><Link href="/docs/">문서</Link></div>
          </div>
          <판매자표시 />
          <p style={{ margin: "6px 0" }}><Link href="/terms/">이용약관</Link> · <Link href="/refund/">환불 규정</Link> · <Link href="/privacy/"><b>개인정보 처리방침</b></Link></p>
          <p className="dim">값이 기준 구간 안에 있으면 참, 벗어나면 거짓, 경계면 미결 · 정적 사이트(SSG) · <a href="https://github.com/oracleproblemsolver/final" target="_blank" rel="noreferrer">GitHub</a></p>
        </footer>
      </body>
    </html>
  );
}
