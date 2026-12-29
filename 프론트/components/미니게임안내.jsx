"use client";
// 코드 분할 + SSR 끔: WebGL 컴포넌트는 브라우저에서만 로드한다 (dynamic import, 최적화).
import dynamic from "next/dynamic";
const 미니게임 = dynamic(() => import("@/components/미니게임"), { ssr: false, loading: () => <p style={{ textAlign: "center", color: "#64748b" }}>불러오는 중…</p> });
export default function 미니게임안내() {
  return (
    <>
      <section className="hero" style={{ paddingBottom: 8 }}>
        <h1 style={{ fontSize: 34 }}>구간에 가두기</h1>
        <p>떠다니는 <b>참값</b>을 구간 [L, U] 에 가두고 <b>판정</b>하라. 안이면 참, 밖이면 거짓(반례), 경계면 미결 — 판정틀 그대로다.</p>
        <p className="sub">배경은 달빛 구간계: 달이 0점, 별(잔상)이 그 둘레를 순환한다. WebGL 로 그린다.</p>
      </section>
      <section className="sec" style={{ marginTop: 20 }}>
        <미니게임 />
      </section>
    </>
  );
}
