// 판정코인(프론트 미러) — 잔액·거래. 수수료는 1%, 게임 포인트(도감 포획×20)로 면제(쿠폰 50). 시세가 증명이어야 체결.
import { 불러, 저장 } from "@/lib/브릿지";
import { 도감불러 } from "@/lib/도감";
const 키 = "판정코인";
export function 코인불러() {
  let c = 불러(키, null);
  if (!c) { c = { 잔액: 1000, 거래들: [], 쓴쿠폰: 0, 주소: "나-" + Math.random().toString(36).slice(2, 8) }; 저장(키, c); }
  return c;
}
export function 포인트가용(c) { const d = 도감불러(); const 총 = (d.참 + d.거짓 + d.미결) * 20; return Math.max(0, 총 - c.쓴쿠폰 * 50); }
export function 수수료미리(c, 금액, 면제) { return (면제 && 포인트가용(c) >= 50) ? 0 : Math.max(1, Math.ceil(금액 * 0.01)); }
export function 송금(c, 받는이, 금액, 면제, 증명) {
  if (!증명) return { ok: false, 말: "시세가 증명이 아니라 체결 불가 (반례/미결)" };
  if (!(금액 > 0)) return { ok: false, 말: "금액을 입력하라" };
  const 포 = 포인트가용(c); const 수수료 = (면제 && 포 >= 50) ? 0 : Math.max(1, Math.ceil(금액 * 0.01));
  const 필요 = 금액 + 수수료; if (c.잔액 < 필요) return { ok: false, 말: "잔액 부족" };
  const 면제됨 = (수수료 === 0 && 면제 && 포 >= 50);
  c.잔액 -= 필요; if (면제됨) c.쓴쿠폰 += 1;
  c.거래들 = [{ 받는이, 금액, 수수료, 면제: 면제됨, 때: Date.now() }, ...c.거래들].slice(0, 50);
  저장(키, c); return { ok: true, 수수료, 면제됨 };
}
export function 초기화() { const c = { 잔액: 1000, 거래들: [], 쓴쿠폰: 0, 주소: "나-" + Math.random().toString(36).slice(2, 8) }; 저장(키, c); return c; }
