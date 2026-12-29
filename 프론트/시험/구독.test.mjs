import test from "node:test";
import assert from "node:assert/strict";
import { 구독 } from "../lib/구독.js";
const 새 = (때 = new Date(2026, 11, 30).getTime()) => { let 칸 = null; const 시 = { 때 }; const g = new 구독({ 읽기: () => (칸 ? JSON.parse(칸) : null), 쓰기: (v) => { 칸 = JSON.stringify(v); }, 지금: () => 시.때 }); return { g, 시 }; };
const 다씀 = (g) => { for (let i = 0; i < 30; i++) g.실행하기(10, "시험"); };

test("팩 주문 → 모의 충전: 잔액만 늘고 요금제는 그대로", () => {
  const { g } = 새(), o = g.크레딧주문("중형"); assert.equal(o.금액, 5000); const r = g.승인("모의키", o.주문번호, 5000); assert.equal(r.크레딧, 600); assert.equal(r.요금제, "무료");
  assert.throws(() => g.승인("모의키", o.주문번호, 5000), /이미 처리/); assert.throws(() => g.크레딧주문("없음"));
});
test("금액을 바꾼 승인은 거부하고 주문을 실패로 막는다", () => {
  const { g } = 새(), o = g.크레딧주문("소형"); assert.throws(() => g.승인("k", o.주문번호, 1), /금액/); assert.equal(g.내구독().결제[0].상태, "실패"); assert.equal(g.내구독().크레딧, 0); assert.throws(() => g.승인("k", o.주문번호, 1000), /이미 처리/);
});
test("월 한도를 넘으면 크레딧으로 실행되고 실행비용만큼 준다", () => {
  const { g } = 새(); 다씀(g); const o = g.크레딧주문("소형"); g.승인("k", o.주문번호, 1000); assert.equal(g.실행하기(450, "a.csv").쓴크레딧, 3); assert.equal(g.내구독().크레딧, 97); assert.equal(g.내구독().기록[0].변화, -3);
});
test("크레딧도 없으면 막고, 다음 달에는 다시 열린다", () => {
  const { g, 시 } = 새(); 다씀(g); assert.throws(() => g.확인(10), /다 썼습니다/); assert.throws(() => g.실행하기(10, "x")); assert.equal(g.내구독().사용.실행, 30); 시.때 = new Date(2027, 0, 2).getTime(); assert.equal(g.실행하기(10, "x").쓴크레딧, 0);
});
test("구독: 한도가 늘고, 같은 요금제는 이어 붙고, 30일 뒤 무료로", () => {
  const { g, 시 } = 새(); 다씀(g); let o = g.주문("프로"); g.승인("k", o.주문번호, 9900); assert.equal(g.내구독().한도.월실행, 1000); g.실행하기(10, "x");
  const 끝 = g.내구독().구독.끝; o = g.주문("프로"); g.승인("k", o.주문번호, 9900); assert.equal(g.내구독().구독.끝, 끝 + 구독.기간); g.해지(); assert.equal(g.내구독().구독.상태, "해지예정"); g.해지취소(); assert.equal(g.내구독().구독.상태, "활성");
  시.때 += 61 * 86400000; assert.equal(g.내구독().요금제, "무료"); assert.throws(() => g.주문("무료"));
});
test("파일 크기 한도와 깨진 저장값", () => {
  const { g } = 새(); assert.throws(() => g.파일확인(3 * 1024 * 1024), /2MB/); g.파일확인(1024); const h = new 구독({ 읽기: () => ({ 원장: "x" }), 쓰기: () => {}, 지금: () => 0 }); assert.equal(h.내구독().크레딧, 0);
});
