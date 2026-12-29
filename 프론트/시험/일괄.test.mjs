import test from "node:test";
import assert from "node:assert/strict";
import { 일괄 } from "../lib/일괄.js";
import { 안내 } from "../lib/일괄안내.js";
import { 파일읽기 } from "../lib/파일읽기.js";
const 표 = (s) => 파일읽기.읽기(new TextEncoder().encode(s), "a.csv"), 돌 = async (k, s, m) => 일괄.돌리기(k, await 표(s), m), 칸 = (r, 이름) => r.행.map((x) => x[r.머리.indexOf(이름)]);

test("모든 화면의 예시 파일이 실제로 계산된다", async () => {
  for (const p of ["/robot/", "/ref/", "/convert/", "/convert/sqm-pyeong/", "/exchange/", "/bond/", "/bond/Na-Cl/", "/elements/", "/elements/6/", "/problems/", "/gamecheck/", "/security/", "/finance/", "/verifier/", "/revenue/", "/sell/"]) { const a = 안내(p), r = await 돌(a.키, a.예시, a.매개); assert.equal(r.실패, 0, p); assert.ok(r.행.length >= 8 && r.경향열, p); }
  assert.equal(안내("/glossary/x/").키, "일반"); assert.equal(안내("/strategy/"), null); assert.equal(안내("/"), null); assert.equal(안내("/ref/body-temperature/").매개, "body-temperature");
});
test("값이 맞다", async () => {
  assert.deepEqual(칸(await 돌("참조", "항목,값\n체온,36.8\n체온,38.4"), "판정"), ["참", "거짓"]);
  const c = 칸(await 돌("변환", "값,에서,으로\n100,℃,℉\n212,℉,℃"), "결과"); assert.ok(Math.abs(c[0] - 212) < 1e-9 && Math.abs(c[1] - 100) < 1e-4);
  assert.deepEqual(칸(await 돌("결합", "원소1,원소2\nNa,Cl\nFe,Cu"), "유형"), ["이온결합", "금속결합"]);
  assert.deepEqual(칸(await 돌("수수료", "금액,수수료\n133333,1334\n20000,150"), "판정"), ["참", "거짓"]);
  assert.ok(Math.abs((await 돌("원소", "원소,개수\nC,6\nH,12\nO,6")).요약.find((x) => x.이름 === "질량").합 - 180.156) < 0.01);
  assert.deepEqual(칸(await 돌("참조하나", "x\n36.5\n39", "body-temperature"), "판정"), ["참", "거짓"]);
  assert.deepEqual(칸(await 돌("사이클", "에서,으로,환율\nUSD,CHF,0.88\nEUR,CHF,0.95\nUSD,EUR,0.9263"), "판정"), ["참"]);
  assert.deepEqual(칸(await 돌("사이클", "에서,으로,환율\nUSD,CHF,0.88\nEUR,CHF,0.95\nUSD,EUR,0.99"), "판정"), ["거짓"]);
  assert.deepEqual(칸(await 돌("로봇", "q1,q2,w1,w2\n-0.8,1.2,0,0"), "판정"), ["그대로"]);
});
test("틀린 줄은 까닭을 남기고 나머지는 계산한다", async () => { const r = await 돌("환율", "금액,에서,으로\n1,USD,KRW\n1,XXX,KRW\nx,USD,KRW"); assert.equal(r.실패, 2); assert.match(칸(r, "까닭")[1], /모르는 통화/); assert.match(칸(r, "까닭")[2], /숫자/); });
test("열이 없거나 모르는 계산이면 오류", async () => { await assert.rejects(돌("환율", "a,b\n1,2"), /금액/); await assert.rejects(돌("constructor", "a\n1"), /모르는/); await assert.rejects(돌("참조하나", "x\n1", "__proto__")); await assert.rejects(돌("변환하나", "x\n1", "없음")); });
test("지문: 한 글자만 바뀌어도 루트가 다르다", async () => { const a = await 돌("지문", "a\n1\n2"), b = await 돌("지문", "a\n1\n3"); assert.notEqual(a.말[0], b.말[0]); });
