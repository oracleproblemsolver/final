import test from "node:test";
import assert from "node:assert/strict";
import { 경향 } from "../lib/경향.js";
const 가까움 = (a, b, e = 1e-6) => assert.ok(Math.abs(a - b) <= e, `${a} ≠ ${b}`);
// 씨앗을 정한 난수 (늘 같은 결과)
function 난수(s) { return () => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function 정규(r) { return () => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r()); }
const 열 = (n, f) => Array.from({ length: n }, (_, i) => f(i));

test("회귀는 틀/통계.py 와 같은 값", () => {
  const r = 경향.회귀([1, 2, 3, 4, 5], [2.1, 3.9, 6.2, 7.8, 10.1]); 가까움(r.기울기, 1.99); 가까움(r.하한, 1.8001, 1e-3); 가까움(r.상한, 2.1799, 1e-3);
});
test("수치해석: 오르는 값과 상한을 넘는 예상 줄", () => {
  const r = 경향.수치해석(열(20, (i) => 10 + i), [0, 50]); assert.equal(r.방향, "오름"); 가까움(r.기울기.기울기, 1); assert.equal(r.닿음.줄수, 21); assert.equal(r.닿음.쪽, "상한");
  assert.equal(경향.수치해석(열(20, (i) => 10 + (i % 2)), null).방향, "뚜렷하지 않음"); assert.equal(경향.수치해석([1, 2], null).방향, "아직 모름");
});
test("산술 텐서 기하: 지수는 로그에서, 다항은 로그–로그에서 직선", () => {
  const e = 경향.산술텐서(열(40, (i) => 3 * 1.065 ** (i + 1))); assert.equal(e.모양, "지수"); 가까움(e.성장률, 0.065, 1e-9); assert.equal(e.방향, "오름");
  const p = 경향.산술텐서(열(40, (i) => 15 * (i + 1) ** 2.6)); assert.equal(p.모양, "다항"); 가까움(p.차수, 2.6, 1e-9);
  assert.equal(경향.산술텐서([1, -2, 3, 4, 5, 6]).방향, "아직 모름");
});
test("산술 텐서 기하: p 자리 — 5 단위로 몰린 값", () => {
  const r = 난수(3), 글 = 열(200, () => String(5 * Math.floor(r() * 1000) + 5)); const q = 경향.소수자리(글); assert.ok(q.find((x) => x.p === 5).몰림); assert.ok(!q.find((x) => x.p === 3).몰림);
});
test("선형대수: 같이 움직이는 열과 독립인 열", () => {
  const g = 정규(난수(7)), a = 열(200, g); const 같이 = 경향.선형대수({ a, b: a.map((x) => 2 * x + 0.1 * g()), c: 열(200, g) });
  assert.equal(같이.방향, "같이 움직임"); assert.deepEqual([같이.짝.가, 같이.짝.나], ["a", "b"]); 가까움(같이.고윳값.reduce((s, x) => s + x, 0), 3, 1e-9);
  const 따로 = 경향.선형대수({ a: 열(200, g), b: 열(200, g), c: 열(200, g) }); assert.equal(따로.방향, "뚜렷하지 않음");
});
test("선형대수: 열이 하나면 지연행렬로 본다", () => {
  const r = 경향.선형대수({ x: 열(60, (i) => Math.sin(i / 5)) }); assert.equal(r.방식, "지연"); assert.equal(r.방향, "같이 움직임");
  assert.equal(경향.선형대수({ x: 열(12, () => 1) }).방향, "아직 모름");
});
test("대수기하: 극이 단위원 안이면 고정점으로 모인다", () => {
  const g = 정규(난수(11)); let x = 0; const s = 열(400, () => (x = 5 + 0.5 * x + g())); const r = 경향.대수기하(s, [0, 20]); assert.equal(r.방향, "안정"); 가까움(r.고정점, 10, 0.6); assert.equal(r.고정점판정, "참");
});
test("대수기하: 극 1.065 는 발산, 극 1 은 경계", () => {
  const r = 경향.대수기하(열(40, (i) => 1.065 ** i), null); 가까움(r.극.기울기, 1.065, 1e-6); assert.equal(r.방향, "발산"); assert.equal(경향.대수기하(열(40, (i) => i), null).방향, "경계");
});
test("대수기하: 주기 12 는 복소수 극으로 나온다", () => { const r = 경향.대수기하(열(120, (i) => Math.cos((2 * Math.PI * i) / 12)), null); 가까움(r.주기, 12, 0.2); });
test("잡음에서 거짓 경향은 드물다 (회귀·고윳값 각 5% 근처)", () => {
  const g = 정규(난수(5)); let 회 = 0, 고 = 0; for (let k = 0; k < 400; k++) { if (경향.수치해석(열(50, g), null).방향 !== "뚜렷하지 않음") 회++; if (경향.선형대수({ a: 열(50, g), b: 열(50, g), c: 열(50, g) }).방향 === "같이 움직임") 고++; }
  assert.ok(회 / 400 < 0.09, `회귀 ${회 / 400}`); assert.ok(고 / 400 < 0.09, `고윳값 ${고 / 400}`);
});
