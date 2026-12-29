"use client";
// 코드 분할 + SSR 끔: WebGL/three 모드 셸을 브라우저에서만 로드한다 (dynamic import, 최적화).
import dynamic from "next/dynamic";
const 게임셸 = dynamic(() => import("@/components/게임셸"), { ssr: false, loading: () => <p style={{ textAlign: "center", color: "#64748b" }}>불러오는 중…</p> });
export default function 미니게임안내() {
  return (
    <>
      <section className="hero" style={{ paddingBottom: 8 }}>
        <h1 style={{ fontSize: 34 }}>달빛 구간계 — 미니게임</h1>
        <p>판정자가 되어 세계의 주장을 <b>참·거짓·미결</b>로 가린다. 세 모드가 스토리의 세 장면과 이어진다.</p>
        <p className="sub">달이 0점, 별(잔상)이 그 둘레를 순환하는 세계. WebGL·three.js 로 그린다.</p>
      </section>
      <section className="sec" style={{ marginTop: 18 }}>
        <게임셸 />
      </section>
    </>
  );
}
