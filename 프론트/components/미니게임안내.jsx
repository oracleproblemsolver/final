"use client";
// 코드 분할 + SSR 끔: WebGL/three 모드 셸을 브라우저에서만 로드한다 (dynamic import, 최적화).
import dynamic from "next/dynamic";
const 게임셸 = dynamic(() => import("@/components/게임셸"), { ssr: false, loading: () => <p style={{ textAlign: "center", color: "#64748b" }}>불러오는 중…</p> });
export default function 미니게임안내() {
  return (
    <>
      <section className="hero" style={{ paddingBottom: 8 }}>
        <h1 style={{ fontSize: 34 }}>미니게임</h1>
        <p>움직이는 값을 <b>범위 안에 가두면</b> 점수를 얻어요. 좁게 맞출수록 높은 점수!</p>
        <p className="sub">범위 안이면 참, 벗어나면 거짓, 경계에 걸치면 미결.</p>
      </section>
      <section className="sec" style={{ marginTop: 18 }}>
        <게임셸 />
      </section>
    </>
  );
}
