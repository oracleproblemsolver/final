"use client";
import dynamic from "next/dynamic";
const 금융 = dynamic(() => import("@/components/금융"), { ssr: false, loading: () => <p style={{ textAlign: "center", color: "#64748b" }}>불러오는 중…</p> });
export default function 금융안내() {
  return (
    <>
      <section className="sec" style={{ marginTop: 4 }}><금융 /></section>
    </>
  );
}
