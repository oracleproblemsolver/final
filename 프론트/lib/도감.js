// 도감 — 포획한 신호 수집(참·거짓·미결). 브릿지 저장소에 담아 앱/브라우저가 함께 본다.
import { 불러, 저장 } from "@/lib/브릿지";
const 키 = "판정도감";
export function 도감불러() { return 불러(키, { 참: 0, 거짓: 0, 미결: 0, 기록: [] }); }
export function 도감추가(종류, 메타 = {}) {
  const d = 도감불러(); d[종류] = (d[종류] || 0) + 1;
  d.기록 = [{ 종류, 때: Date.now(), ...메타 }, ...(d.기록 || [])].slice(0, 100);
  저장(키, d); return d;
}
export function 도감초기화() { const d = { 참: 0, 거짓: 0, 미결: 0, 기록: [] }; 저장(키, d); return d; }
