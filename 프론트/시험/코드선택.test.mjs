import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { 전략표, 자료전략 } from "../lib/코드선택.js";
const 뿌리 = new URL("../../", import.meta.url).pathname, 결과 = JSON.parse(fs.readFileSync(new URL("../data/코드선택.json", import.meta.url)));
const 열 = (n, f) => Array.from({ length: n }, (_, i) => f(i)); let 씨 = 3; const 난 = () => { 씨 = (씨 + 0x6d2b79f5) | 0; let t = Math.imul(씨 ^ (씨 >>> 15), 1 | 씨); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296 - 0.5; };
const 자료 = {
  직선회귀: [열(40, (i) => 10 + 0.3 * i + 난())], 로그회귀: [열(40, (i) => 3 * 1.08 ** i * (1 + 0.02 * 난()))], 구간판정: [열(40, () => 5 + 난())],
  점화식예측: [(() => { let x = 0; return 열(300, () => (x = 4 + 0.6 * x + 난())); })()], 정확합: [[1e16, 1, 1, 1, -1e16, 3, 5, 2, 4]],
  고유축소: (() => { const a = 열(80, 난); return [a, { a, b: a.map((x) => 2 * x + 0.05 * 난()), c: a.map((x) => -x + 0.05 * 난()) }]; })(),
};
test("난제: 레포 생성기가 고른 전략과 같다", () => { for (const r of 결과) { assert.equal(전략표.고르기(r.주제, r.경향), r.전략.이름); assert.equal(전략표.고르기(r.주제, r.경향.map((x) => ({ ...x, 판정: "어긋남", 추정: 0 }))), "기록만"); assert.ok(r.시험.통과); } });
test("자료마다 맞는 전략을 고른다", () => { for (const [이름, [v, c]] of Object.entries(자료)) assert.equal(new 자료전략(v, c || { x: v }).고르기().이름, 이름, 이름); });
test("만든 파이썬 코드가 레포의 코드판정(스타일 · 자기 시험)을 통과한다", () => {
  const 묶 = []; for (const [이름, [v, c]] of Object.entries(자료)) for (const 기준 of [null, [-100, 1e6]]) 묶.push(new 자료전략(v, c || { x: v }, 기준).만들기(이름)); 묶.push(new 자료전략(열(20, (i) => -2 * (i + 1) ** 2.5), {}).만들기("로그회귀"));
  const f = path.join(os.tmpdir(), `선택_${process.pid}.json`); fs.writeFileSync(f, JSON.stringify(묶));
  const p = spawnSync("python3", ["-c", `import json,sys; sys.path.insert(0, ${JSON.stringify(뿌리)}); from 생성.판정 import 코드판정\nfor x in json.load(open(sys.argv[1])):\n  s=코드판정().스타일(x['코드']); t=코드판정().시험(x['코드'],x['시험'])\n  if not(s['통과'] and t['통과']): print(x['이름'],s,t); sys.exit(1)\nprint('ok')`, f], { encoding: "utf8", env: { ...process.env, PYTHONUTF8: "1" } }); fs.unlinkSync(f);
  assert.equal(p.stdout.trim(), "ok", p.stdout + p.stderr);
});
