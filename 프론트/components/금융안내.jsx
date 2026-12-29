"use client";
import dynamic from "next/dynamic";
const 금융 = dynamic(() => import("@/components/금융"), { ssr: false, loading: () => <p style={{ textAlign: "center", color: "#64748b" }}>불러오는 중…</p> });
export default function 금융안내() {
  return (
    <>
      <section className="hero" style={{ paddingBottom: 8 }}>
        <h1 style={{ fontSize: 34 }}>판정코인</h1>
        <p>일반 블록체인이 아니라 <b>블록체인 판정기</b>로 체결한다. 시세가 <b>증명</b>(차익·조작 없음)일 때만 거래가 성립한다.</p>
        <p className="sub">게임(AR 레이더)에서 번 판정 포인트는 <b>수수료 면제 쿠폰</b>이 된다. 권위 판정은 Java 금융층이 Rust 검증기를 부른다.</p>
      </section>
      <section className="sec" style={{ marginTop: 18 }}><금융 /></section>
    </>
  );
}
