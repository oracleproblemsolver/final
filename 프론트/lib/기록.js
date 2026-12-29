// 활동 기록 — 데이터 판별·게임·통장 활동을 브라우저에 쌓아 '기록(도감)'에서 모아 본다.
import { 저장, 불러 } from "@/lib/브릿지";
const 키 = "판정기록";
export function 기록목록() { return 불러(키, []); }
export function 기록추가(항목) {
  const 목록 = [{ ...항목, 때: new Date().toLocaleString("ko-KR", { hour12: false }) }, ...기록목록()].slice(0, 200);
  저장(키, 목록); return 목록;
}
export function 기록비우기() { 저장(키, []); return []; }
export function 통계() {
  const m = 기록목록();
  const 데이터 = m.filter((x) => x.종류 === "데이터");
  const 참 = 데이터.reduce((s, x) => s + (x.참 || 0), 0);
  const 거짓 = 데이터.reduce((s, x) => s + (x.거짓 || 0), 0);
  const 미결 = 데이터.reduce((s, x) => s + (x.미결 || 0), 0);
  return { 전체: m.length, 데이터판별: 데이터.length, 참, 거짓, 미결, 게임: m.filter((x) => x.종류 === "게임").length };
}
