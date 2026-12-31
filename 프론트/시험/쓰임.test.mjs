import test from "node:test";
import assert from "node:assert/strict";
import { 쓰임 } from "../lib/쓰임.js";
import { 묶음들 } from "../lib/컨텐츠.js";
test("모든 컨텐츠에 넣는 것 · 하는 일 · 나오는 것이 적혀 있다", () => {
  const 길들 = ["/", ...묶음들.flatMap((g) => g.것.map((x) => x[0]))];
  for (const p of 길들) assert.ok(쓰임[p]?.length >= 3 && 쓰임[p].every((x) => x.trim().length > 1), p);
  assert.deepEqual(Object.keys(쓰임).sort(), [...길들].sort());
});
