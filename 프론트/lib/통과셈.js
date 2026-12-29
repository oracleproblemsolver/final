// 통과셈 — 게시판 순위에 쓰는 '통과한 항목' 수. 겹친 줄은 하나로 세고, 예시 파일의 줄은 세지 않는다. 서버(Lambda)에서만 돈다.
import { 예시들 } from "./일괄안내.js";
import { 실험들 } from "./실험.js";
export class 통과셈 {
  // ── 전역상수: 통과로 보는 판정 · 순위에 들어가는 계산 ──
  static 통과말 = new Set(["참", "그대로"]);
  static 이름들 = { 일반: "일반", 참조: "참조", 참조하나: "참조", 로봇: "로봇", 난제: "난제", 성장: "성장", 수수료: "수수료", 사이클: "사이클" };
  static 열쇠 = (키, 매개) => (키 === "실험" ? `실험:${매개}` : 통과셈.이름들[키] || "");
  static 줄글 = (칸들) => JSON.stringify(칸들.map((x) => { const t = String(x ?? "").trim(), n = Number(t); return t !== "" && Number.isFinite(n) ? n : t; }));
  static 예시줄 = null;
  static 예시준비() { return (통과셈.예시줄 ??= new Set([...예시들(), ...실험들.map((x) => x.예시)].filter(Boolean).flatMap((t) => t.split(/\r?\n/).slice(1).map((l) => 통과셈.줄글(l.split(",")))))); }

  // ── 매개변수(키, 매개, 표, 답) → 비교(판정이 있나, 예시인가) → return ──
  static 세기(키, 매개, 표, 답) {
    const 열쇠 = 통과셈.열쇠(키, 매개), 곳 = 답.머리.indexOf("판정"); if (!열쇠 || 곳 < 0) return { 열쇠: "", 통과: 0, 전체: 0, 예시: false };
    const 예 = 통과셈.예시준비(), 겹 = 표.행.filter((r) => 예.has(통과셈.줄글(r))).length; if (겹 * 2 > 표.행.length) return { 열쇠, 통과: 0, 전체: 0, 예시: true };
    const 번호 = ["줄", "번호"].includes(답.머리[0]) ? 1 : 0, 본 = new Map(); 답.행.forEach((r, i) => { const 원 = 답.행.length === 표.행.length ? 표.행[i] : null; if (원 && 예.has(통과셈.줄글(원))) return; 본.set(통과셈.줄글(r.slice(번호)), 통과셈.통과말.has(r[곳])); });
    return { 열쇠, 통과: [...본.values()].filter(Boolean).length, 전체: 본.size, 예시: false };
  }
}
