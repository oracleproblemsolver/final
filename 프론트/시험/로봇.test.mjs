import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { 로봇판정 } from "../lib/로봇판정.js";
const 표본 = JSON.parse(fs.readFileSync(new URL("./로봇표본.json", import.meta.url)));
const R = new 로봇판정(), 가까움 = (a, b, e = 1e-12) => assert.ok(Math.abs(a - b) <= e * Math.max(1, Math.abs(b)), `${a} ≠ ${b}`);

test("파이썬 원본(로봇/모델.py)과 300개 표본에서 같은 값", () => {
  for (const x of 표본) {
    const r = R.판정(x.q, x.w); 가까움(r.끝[0], x.끝[0]); 가까움(r.끝[1], x.끝[1]); 가까움(r.힘, x.힘, 1e-10);
    Object.values(r.배율들).forEach((s, i) => 가까움(s, x.배율[i], 1e-9)); R.역기구학(x.q, x.w).forEach((v, i) => 가까움(v, x.역[i], 1e-9));
  }
});
test("판정 이름: 그대로 · 줄여서 · 멈춤", () => {
  assert.equal(R.판정([-0.8, 1.2], [0, 0]).판정, "그대로"); assert.equal(R.판정([-0.8, 1.2], [3, 0]).판정, "줄여서");
  assert.equal(R.판정([1.0, 0.5], [0.5, 0]).판정, "멈춤"); assert.ok(R.판정([1.0, 0.5], [0.5, 0]).사유.includes("관절한계"));
});
test("숫자가 아니거나 관절이 돌 수 없는 값은 거부", () => { assert.equal(R.판정([NaN, 1], [0, 0]).판정, "거부"); assert.equal(R.판정([0, 1], [1e9, 0]).판정, "거부"); });
test("표면 아래 5cm 목표: 안전 계층이 있으면 힘 한계를 지키고, 없으면 넘는다", () => {
  const 있 = R.시뮬([0.4, -0.3], 600, true), 없 = R.시뮬([0.4, -0.3], 600, false);
  assert.ok(있.최대힘 <= 10 && 있.위반 === 0, JSON.stringify([있.최대힘, 있.위반])); assert.ok(없.최대힘 > 10 && 없.위반 > 0);
});
test("안전한 목표에는 도착한다", () => { const r = R.시뮬([0.45, 0.1], 800, true); assert.ok(r.남은거리 < 0.005, r.남은거리); assert.equal(r.위반, 0); });
test("로그 표: 줄마다 판정하고 숫자 아닌 줄은 거부", () => {
  const r = R.로그({ 머리: ["q1", "q2", "w1", "w2"], 행: [["-0.8", "1.2", "0", "0"], ["-0.8", "1.2", "3", "0"], ["x", "1", "0", "0"]], 첫줄: 2 });
  assert.deepEqual([r.그대로, r.줄여서, r.멈춤, r.거부], [1, 1, 0, 1]); assert.throws(() => R.로그({ 머리: ["a"], 행: [["1"]], 첫줄: 2 }));
});
