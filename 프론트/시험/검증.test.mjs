// 화면·DB 없이 계산만 확인한다:  node --test 시험/
import test from "node:test";
import assert from "node:assert/strict";
import zlib from "node:zlib";
import { 파일읽기 } from "../lib/파일읽기.js";
import { 파일검증 } from "../lib/파일검증.js";
import { 난제계산 } from "../lib/난제계산.js";
import { 성장계산 } from "../lib/성장계산.js";

const 글 = (s) => new TextEncoder().encode(s);
const 가까움 = (a, b, e = 1e-6) => assert.ok(Math.abs(a - b) <= e, `${a} ≠ ${b}`);
const 표 = async (s, n = "a.csv") => 파일읽기.읽기(글(s), n);

test("CSV: 따옴표 안 쉼표·줄바꿈·BOM", async () => {
  const t = await 표('\ufeff이름,값\n"가,나","1,234.5"\n"줄\n바꿈","2"\n');
  assert.deepEqual(t.머리, ["이름", "값"]); assert.deepEqual(t.행, [["가,나", "1,234.5"], ["줄\n바꿈", "2"]]);
  assert.equal(파일검증.수("1,234.5"), 1234.5);
});
test("CSV: 한국 엑셀의 EUC-KR 과 세미콜론", async () => {
  const t = await 파일읽기.읽기(Uint8Array.from([0xb0, 0xaa, 0x3b, 0xb0, 0xaa, 0x0a, 0x31, 0x3b, 0x32]), "k.csv");
  assert.deepEqual(t.머리, ["값", "값"]); assert.deepEqual(t.행, [["1", "2"]]);
});
test("머리글 없는 숫자 파일은 첫 줄도 데이터", async () => {
  const t = await 표("1,2\n3,4\n"); assert.deepEqual(t.머리, ["1열", "2열"]); assert.equal(t.행.length, 2); assert.equal(t.첫줄, 1);
});
test("JSON 배열", async () => {
  const t = await 표('[{"값":1,"b":2},{"값":3}]', "a.json"); assert.deepEqual(t.머리, ["값", "b"]); assert.deepEqual(t.행, [["1", "2"], ["3", ""]]);
});
test("빈 파일·깨진 JSON·모르는 형식은 오류로 알린다", async () => {
  await assert.rejects(표("")); await assert.rejects(표("{", "a.json")); await assert.rejects(표("x", "a.pdf"));
});

// 시험용 xlsx 를 직접 묶는다 (중앙 디렉터리만 정확하면 된다)
function 묶기(files) {
  const L = [], C = []; let off = 0;
  for (const [n, s] of Object.entries(files)) {
    const nb = Buffer.from(n), d = zlib.deflateRawSync(Buffer.from(s));
    const l = Buffer.alloc(30); l.writeUInt32LE(0x04034b50, 0); l.writeUInt16LE(8, 8); l.writeUInt32LE(d.length, 18); l.writeUInt16LE(nb.length, 26);
    const c = Buffer.alloc(46); c.writeUInt32LE(0x02014b50, 0); c.writeUInt16LE(8, 10); c.writeUInt32LE(d.length, 20); c.writeUInt32LE(s.length, 24); c.writeUInt16LE(nb.length, 28); c.writeUInt32LE(off, 42);
    L.push(l, nb, d); C.push(c, nb); off += 30 + nb.length + d.length;
  }
  const cd = Buffer.concat(C), e = Buffer.alloc(22); e.writeUInt32LE(0x06054b50, 0); e.writeUInt16LE(C.length / 2, 10); e.writeUInt32LE(cd.length, 12); e.writeUInt32LE(off, 16);
  return new Uint8Array(Buffer.concat([...L, cd, e]));
}
test("엑셀 .xlsx: 공유 문자열·빈칸·첫 시트", async () => {
  const x = 묶기({
    "xl/workbook.xml": '<workbook><sheets><sheet name="측정" sheetId="1" r:id="rId3"/></sheets></workbook>',
    "xl/_rels/workbook.xml.rels": '<Relationships><Relationship Target="worksheets/sheet7.xml" Id="rId3"/></Relationships>',
    "xl/sharedStrings.xml": '<sst><si><t>값</t></si><si><r><t>하</t></r><r><t>한</t></r></si></sst>',
    "xl/worksheets/sheet7.xml": '<worksheet><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="s"><v>1</v></c></row><row r="2"><c r="A2"><v>3.5</v></c><c r="B2" s="1"/><c r="C2"><f>1+1</f><v>2</v></c></row></sheetData></worksheet>',
  });
  const t = await 파일읽기.읽기(x, "a.xlsx");
  assert.deepEqual(t.머리, ["값", "2열", "하한"]); assert.deepEqual(t.행, [["3.5", "", "2"]]); assert.equal(t.시트, "측정");
});

test("줄마다 하한·상한이 있는 파일: 판정과 여유", async () => {
  const r = new 파일검증(await 표("값,하한,상한\n5,0,10\n12,0,10\n10,0,10\n,0,10\nabc,0,10\n5,9,1")).판정하기({ 값열: 0, 기준: "파일", 하한열: 1, 상한열: 2 });
  assert.deepEqual([r.참, r.거짓, r.미결, r.기각], [1, 1, 1, 3]);
  assert.equal(r.줄들[0].여유, 5); assert.equal(r.줄들[1].여유, -2); assert.equal(r.줄들[1].줄, 3); assert.equal(r.줄들[1].위치, 120);
  가까움(r.통과율, 100 / 3); assert.equal(r.최악.줄, 3); assert.equal(r.요약, "거짓");
});
test("통계와 공정능력", async () => {
  const r = new 파일검증(await 표("x\n9.8\n10\n10.2")).판정하기({ 값열: 0, 기준: "직접", 하한: 9, 상한: 11 });
  가까움(r.통계.평균, 10); 가까움(r.통계.표준편차, 0.2); 가까움(r.통계.중앙값, 10); 가까움(r.Cp, 2 / 1.2); 가까움(r.Cpk, 1 / 0.6);
  const 치우침 = new 파일검증(await 표("x\n9.8\n10\n10.2")).판정하기({ 값열: 0, 기준: "직접", 하한: 9.8 - 0.4, 상한: 12 });
  가까움(치우침.Cpk, 0.6 / 0.6);
});
test("기준이 없으면 사분위로 튀는 값을 찾는다", async () => {
  const v = new 파일검증(await 표("이름,x\na,10\nb,11\nc,12\nd,11\ne,10\nf,99")); const 추천 = v.추천();
  assert.equal(추천.값열, 1); assert.equal(추천.기준, "사분위");
  const r = v.판정하기(추천); assert.equal(r.거짓, 1); assert.equal(r.최악.값, 99);
});
test("시각·순번 열은 검사할 값으로 고르지 않는다", async () => {
  assert.equal(new 파일검증(await 표("시각,두께\n1,10\n2,11")).추천().값열, 1); assert.equal(new 파일검증(await 표("k,두께\n5,10\n6,11\n7,9")).추천().값열, 1); assert.equal(new 파일검증(await 표("x\n1\n2\n3")).추천().값열, 0);
});
test("모든 값이 같으면 통계 기준으로 판정할 수 없다고 알린다", async () => {
  assert.throws(() => new 파일검증({ 머리: ["x"], 행: [["3"], ["3"]], 첫줄: 2 }).판정하기({ 값열: 0, 기준: "삼시그마" }));
});
test("기준값이 비었거나 뒤집히면 오류", async () => {
  const v = new 파일검증(await 표("x\n1\n2")); assert.throws(() => v.판정하기({ 값열: 0, 기준: "직접", 하한: "", 상한: 3 })); assert.throws(() => v.판정하기({ 값열: 0, 기준: "직접", 하한: 5, 상한: 3 }));
});
test("파일 상태: 빈칸·겹친 줄·칸 수", async () => {
  const c = new 파일검증(await 표("a,b\n1,2\n1,2\n,3\n4")).상태(); assert.deepEqual([c.줄수, c.열수, c.빈칸, c.겹침, c.칸안맞음], [4, 2, 2, 1, 1]);
});
test("결과 CSV: 수식으로 시작하는 글자는 막는다", async () => {
  const v = new 파일검증(await 표('이름,x\n"=1+1",5\n"a,b",50')); const r = v.판정하기({ 값열: 1, 기준: "직접", 하한: 0, 상한: 10 });
  const s = v.내보내기(r); assert.ok(s.includes("'=1+1,5,0,10,참,5")); assert.ok(s.includes('"a,b",50,0,10,거짓,-40'));
});

test("리만: 알려진 영점과 개수", () => {
  const r = 난제계산.리만(50); assert.equal(r.영점.length, 10); 가까움(r.영점[0], 14.134725, 1e-5); 가까움(r.영점[9], 49.773832, 1e-5); assert.equal(r.판정, "참");
  assert.equal(난제계산.리만(100).영점.length, 29);
});
test("타원곡선: y²=x³+7 mod 5·7·11 직접 센 값, 하세 부등식", () => {
  assert.equal(난제계산.점개수(0, 7, 5), 6); assert.equal(난제계산.점개수(0, 7, 11), 12);
  const r = 난제계산.타원곡선(-1, 0, 500); assert.equal(r.벗어남, 0); assert.ok(r.최대비 <= 1); assert.equal(r.판정, "참");
  assert.throws(() => 난제계산.타원곡선(0, 0, 100));
});
test("양–밀스 2차원 SU(2): I₂/I₁", () => {
  const r = 난제계산.양밀스(2, 1); 가까움(r.간극, Math.log(1.5906368546 / 0.6889484477), 1e-8); assert.equal(r.판정, "참");
});
test("버거스: 에너지가 늘지 않는다", () => {
  const r = 난제계산.유체(0.1, 2); 가까움(r.처음, Math.PI / 2, 1e-9); assert.ok(r.끝 < r.처음 && r.끝 > 0); assert.equal(r.판정, "참");
});
test("호지: P³ 안의 차수 d 곡면", () => {
  const k3 = 난제계산.호지(4); assert.deepEqual([k3.오일러, k3.h20, k3.h11], [24, 1, 20]);
  const 삼차 = 난제계산.호지(3); assert.deepEqual([삼차.오일러, 삼차.h20, 삼차.h11], [9, 0, 7]); assert.equal(난제계산.호지(1).h11, 1); assert.equal(난제계산.호지(5).h11, 45);
});

test("성장 곡선: 파이썬 판정과 같은 넘침 레벨", () => {
  const r = new 성장계산().돌리기(600); assert.equal(r.int32, 165); assert.equal(r.int53, 407); assert.equal(r.판정, "참"); assert.ok(r.하한 <= r.합 && r.합 <= r.상한);
});
test("성장 곡선: 넘치지 않는 모양", () => { const r = new 성장계산({ 지수: 1, 율: 0 }).돌리기(50); assert.equal(r.int32, null); assert.equal(r.합, 15 * 49 * 50 / 2); });
