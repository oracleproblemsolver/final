"use client";
import dynamic from "next/dynamic";
const 도감 = dynamic(() => import("@/components/도감"), { ssr: false, loading: () => <p style={{ textAlign: "center", color: "#64748b" }}>불러오는 중…</p> });
export default function 도감안내() {
  return (
    <>
      <section className="hero" style={{ paddingBottom: 8 }}>
        <h1 style={{ fontSize: 34 }}>판정 도감</h1>
        <p>AR 레이더에서 포획한 참·거짓·미결 신호가 쌓인다. 앱(네이티브)과 브라우저가 같은 저장소를 본다.</p>
      </section>
      <section className="sec" style={{ marginTop: 18 }}><도감 /></section>
    </>
  );
}
