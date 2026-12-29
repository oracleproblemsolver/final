"use client";
// 보안 데모는 난수로 번호와 조각을 만들어 빌드 때와 브라우저의 값이 다르므로 브라우저에서만 그린다.
import dynamic from "next/dynamic";
export default dynamic(() => import("@/components/보안"), { ssr: false, loading: () => <p style={{ textAlign: "center", color: "#64748b" }}>불러오는 중…</p> });
