// 코드판정 — 사용자가 쓴 함수를 '정답' 이 아니라 지켜야 할 식(명세)으로 판정한다. 사례를 만들고, 답마다 구간 안인지 보고, 가장 단순한 반례를 고른다.
import { 파일검증 } from "./파일검증.js";
import { 자료전략 } from "./코드선택.js";
const 정확합 = 자료전략.정확합, 유한 = Number.isFinite;
// 씨앗을 정한 난수 — 같은 코드에는 늘 같은 판정
export class 난수 { constructor(s = 7) { this.s = s; } 다음() { let t = (this.s = (this.s + 0x6d2b79f5) | 0); t = Math.imul(t ^ (t >>> 15), 1 | t); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; } 사이(a, b) { return a + (b - a) * this.다음(); } 정수(a, b) { return Math.floor(this.사이(a, b + 1)); } }
const 모든열 = (알, n) => { let r = [[]]; const 답 = [[]]; for (let k = 0; k < n; k++) { r = r.flatMap((x) => 알.map((y) => [...x, y])); 답.push(...r); } return 답; };
const 참 = (오차 = 0) => ({ 참: true, 오차 }), 거짓 = (까닭, 오차 = null) => ({ 참: false, 까닭, 오차 });
const 구간 = (q, l, u, 이름 = "답") => (typeof q !== "number" || !유한(q) ? 거짓(`${이름}이 유한한 숫자가 아닙니다`) : q < l ? 거짓(`${이름} ${q} 이(가) 하한 ${l} 보다 작습니다`, l - q) : q > u ? 거짓(`${이름} ${q} 이(가) 상한 ${u} 보다 큽니다`, q - u) : null);

export const 명세들 = [
  { 키: "판정", 이름: "구간 판정", 식: "하한 < 값 < 상한 ⇒ 참, 경계 ⇒ 미결, 밖 ⇒ 거짓", 인자: "값, 하한, 상한", 돌려줌: '"참" · "거짓" · "미결"',
    시작: `// 값이 구간 안이면 "참", 경계면 "미결", 밖이면 "거짓"\nfunction 풀이(값, 하한, 상한) {\n  if (값 === 하한 || 값 === 상한) return "미결";\n  return 값 > 하한 && 값 < 상한 ? "참" : "거짓";\n}`,
    틀린: `// 흔한 실수: 경계를 참으로 본다\nfunction 풀이(값, 하한, 상한) {\n  return 값 >= 하한 && 값 <= 상한 ? "참" : "거짓";\n}`,
    사례: () => { const r = []; for (let q = -4; q <= 4; q++) for (let l = -3; l <= 3; l++) for (let u = l; u <= 3; u++) r.push([q, l, u]); const R = new 난수(); for (let i = 0; i < 2000; i++) { const l = R.사이(-1e3, 1e3), u = l + R.사이(0, 1e3); r.push([R.사이(l - 500, u + 500), l, u]); } return r; },
    맞나: ([q, l, u], 답) => { const 맞 = 파일검증.판정(q, l, u); return 답 === 맞 ? 참() : 거짓(`맞는 판정은 ${맞}`); } },
  { 키: "정렬", 이름: "정렬", 식: "출력은 입력의 재배열이고 xᵢ ≤ xᵢ₊₁", 인자: "목록", 돌려줌: "오름차순 목록",
    시작: `// 숫자 목록을 작은 것부터\nfunction 풀이(목록) {\n  return [...목록].sort((a, b) => a - b);\n}`, 틀린: `// 흔한 실수: 비교 함수를 빼먹으면 글자 순서로 정렬된다 (10 < 9)\nfunction 풀이(목록) {\n  return [...목록].sort();\n}`,
    사례: () => { const r = 모든열([-1, 0, 2, 10], 5).map((x) => [x]), R = new 난수(); for (let i = 0; i < 400; i++) r.push([Array.from({ length: R.정수(6, 60) }, () => (R.다음() < 0.3 ? R.정수(-5, 5) : R.사이(-1e6, 1e6)))]); return r; },
    맞나: ([x], y) => { if (!Array.isArray(y) || y.length !== x.length) return 거짓("길이가 다릅니다"); const s = [...x].sort((a, b) => a - b); let 틀 = 0; for (let i = 0; i < s.length; i++) if (s[i] !== y[i]) 틀++; return 틀 ? 거짓(`맞는 답은 ${JSON.stringify(s.slice(0, 8))}`, 틀) : 참(); } },
  { 키: "합", 이름: "합", 식: "|ŝ − s| ≤ 2u·Σ|xᵢ|  (u = 2⁻⁵³)", 인자: "목록", 돌려줌: "정확한 합에 가까운 수",
    시작: `// 보정합(노이마이어): 잃어버린 꼬리를 따로 모은다\nfunction 풀이(목록) {\n  let 합 = 0, 꼬리 = 0;\n  for (const x of 목록) {\n    const t = 합 + x;\n    꼬리 += Math.abs(합) >= Math.abs(x) ? (합 - t) + x : (x - t) + 합;\n    합 = t;\n  }\n  return 합 + 꼬리;\n}`,
    틀린: `// 차례대로 더하면 오차가 쌓인다\nfunction 풀이(목록) {\n  let 합 = 0;\n  for (const x of 목록) 합 += x;\n  return 합;\n}`,
    사례: () => { const r = [[[]], [[0.1, 0.2, 0.3]], [[1e16, 1, 1, -1e16]]], R = new 난수(); for (let i = 0; i < 500; i++) { const n = R.정수(1, 400), g = R.정수(0, 6); r.push([Array.from({ length: n }, () => R.사이(-1, 1) * 10 ** R.사이(-g, g))]); } return r; },
    맞나: ([x], y) => { const s = 정확합(x), 폭 = 2 ** -52 * 정확합(x.map(Math.abs)), 오차 = Math.abs(y - s); return 구간(y, s - 폭, s + 폭, "합") || 참(오차); } },
  { 키: "중앙값", 이름: "가중 중앙값", 식: "정직한 지분 > 1/2 ⇒ 정직한 최솟값 ≤ 답 ≤ 정직한 최댓값", 인자: "값들, 지분들", 돌려줌: "집계한 값 하나",
    시작: `// 지분을 절반까지 쌓았을 때의 값\nfunction 풀이(값들, 지분들) {\n  const 차례 = 값들.map((x, i) => [x, 지분들[i]]).sort((a, b) => a[0] - b[0]);\n  const 전체 = 지분들.reduce((s, w) => s + w, 0);\n  let 쌓임 = 0;\n  for (const [x, w] of 차례) {\n    쌓임 += w;\n    if (쌓임 * 2 >= 전체) return x;\n  }\n}`,
    틀린: `// 평균은 거짓 보고 하나에도 끌려간다\nfunction 풀이(값들, 지분들) {\n  let 합 = 0, 전체 = 0;\n  값들.forEach((x, i) => { 합 += x * 지분들[i]; 전체 += 지분들[i]; });\n  return 합 / 전체;\n}`,
    사례: () => { const r = [], R = new 난수(), 정직 = []; for (let i = 0; i < 1500; i++) { const n = R.정수(1, 9), 값 = Array.from({ length: n }, () => Math.round(R.사이(95, 105) * 100) / 100), 지 = Array.from({ length: n }, () => R.정수(1, 9)), 전 = 지.reduce((a, b) => a + b, 0), 참말 = Array(n).fill(true); let 거 = 0; for (let k = 0; k < n; k++) if ((거 + 지[k]) * 2 < 전 && R.다음() < 0.6) { 거 += 지[k]; 참말[k] = false; 값[k] = R.다음() < 0.5 ? 1e6 : -1e6; } const h = 값.filter((_, k) => 참말[k]); r.push([값, 지]); 정직.push([Math.min(...h), Math.max(...h)]); } r.곁 = 정직; return r; },
    맞나: (_, y, 곁) => 구간(y, 곁[0] - 1e-9, 곁[1] + 1e-9, "집계값") || 참(Math.abs(y - (곁[0] + 곁[1]) / 2)) },
  { 키: "지수", 이름: "지수함수", 식: "|f(x) − eˣ| ≤ 10⁻¹²·eˣ,  −20 ≤ x ≤ 20", 인자: "x", 돌려줌: "eˣ (Math.exp · Math.pow 없이)",
    시작: `// x 를 반으로 줄여 급수를 더하고, 다시 제곱한다\nfunction 풀이(x) {\n  const k = Math.max(0, Math.ceil(Math.log2(Math.abs(x) + 1e-300)) + 1);\n  const y = x / 2 ** k;\n  let 항 = 1, 합 = 1;\n  for (let n = 1; n < 25; n++) { 항 *= y / n; 합 += 항; }\n  for (let i = 0; i < k; i++) 합 *= 합;\n  return 합;\n}`,
    틀린: `// 급수를 그대로 더하면 x 가 음수로 클 때 큰 수끼리 빼며 자릿수를 잃는다\nfunction 풀이(x) {\n  let 항 = 1, 합 = 1;\n  for (let n = 1; n < 120; n++) { 항 *= x / n; 합 += 항; }\n  return 합;\n}`,
    사례: () => { const r = []; for (let i = -400; i <= 400; i++) r.push([i / 20]); return r; }, 맞나: ([x], y) => { const e = Math.exp(x); return 구간(y, e * (1 - 1e-12), e * (1 + 1e-12), "f(x)") || 참(Math.abs(y / e - 1)); }, 금지: /Math\s*(\.|\[)|\*\*/, 봐줌: /Math\.(max|min|abs|ceil|floor|log2|round|sign|trunc)\b|2\s*\*\*\s*k/g, 금지말: "Math.exp · Math.pow 같은 답을 주는 함수는 쓸 수 없습니다" },
  { 키: "파일", 이름: "내 사례 파일", 식: "줄마다 하한 ≤ 풀이(입력…) ≤ 상한", 인자: "파일의 입력 열을 차례대로", 돌려줌: "숫자", 파일: true,
    시작: `// 예: 섭씨를 화씨로\nfunction 풀이(섭씨) {\n  return 섭씨 * 1.8 + 32;\n}`, 틀린: `// 흔한 실수: 32 를 먼저 더한다\nfunction 풀이(섭씨) {\n  return (섭씨 + 32) * 1.8;\n}`,
    예시: "섭씨,하한,상한\n" + Array.from({ length: 21 }, (_, i) => { const c = -40 + 7 * i, f = c * 1.8 + 32; return `${c},${(f - 0.05).toFixed(2)},${(f + 0.05).toFixed(2)}`; }).join("\n") },
];

export class 코드판정 {
  // ── 매개변수: 명세와 (파일이면) 표 ──
  constructor(명세, 표 = null) {
    this.명세 = 명세;
    if (!명세.파일) { this.사례들 = 명세.사례(); this.곁 = this.사례들.곁; return; }
    if (!표) throw new Error("사례 파일을 먼저 올려 주세요."); const 검 = new 파일검증(표), l = 검.열("하한"), u = 검.열("상한"); if (l < 0 || u < 0) throw new Error("사례 파일에 하한, 상한 열이 필요합니다.");
    const 입 = 표.머리.map((_, i) => i).filter((i) => i !== l && i !== u), 수 = (x) => { const v = 파일검증.수(x); return 유한(v) ? v : String(x ?? ""); };
    this.곁 = 표.행.map((r) => [파일검증.수(r[l]), 파일검증.수(r[u])]); if (this.곁.some(([a, b]) => !(a <= b))) throw new Error("하한, 상한이 숫자가 아니거나 뒤집힌 줄이 있습니다."); this.사례들 = 표.행.map((r) => 입.map((i) => 수(r[i])));
  }
  // ── 비교: 돌리기 전에 막을 것 ──
  미리(코드) { const m = this.명세; if (m.금지 && m.금지.test(코드.replace(/\/\/.*|\/\*[\s\S]*?\*\//g, "").replace(m.봐줌, ""))) throw new Error(m.금지말 + "."); }
  // ── 답들 → 판정 ──
  맺기(답들) {
    const m = this.명세, 줄 = this.사례들.map((사례, i) => { const a = 답들[i]; if (!a) return null; if (a.오류) return { i, 사례, 값: a.오류, 참: false, 까닭: "실행 오류: " + a.오류, 오차: null }; return { i, 사례, 값: a.값, ...(m.파일 ? 구간(a.값, this.곁[i][0] - 1e-9, this.곁[i][1] + 1e-9) || 참(Math.abs(a.값 - (this.곁[i][0] + this.곁[i][1]) / 2)) : m.맞나(사례, a.값, this.곁?.[i])) }; }).filter(Boolean);
    const 틀 = 줄.filter((x) => !x.참), 무게 = (x) => JSON.stringify(x.사례).length; 틀.sort((a, b) => 무게(a) - 무게(b));
    return { 전체: this.사례들.length, 돈: 줄.length, 통과: 줄.length - 틀.length, 반례: 틀.slice(0, 20), 틀린수: 틀.length, 오차들: 줄.map((x) => x.오차).filter((x) => x != null && 유한(x)), 판정: 틀.length ? "반례" : 줄.length < this.사례들.length ? "미결" : "통과" };
  }
  // ── 실행: 따로 떨어진 일꾼에서, 시간이 넘으면 끊는다 ──
  static 돌리기(코드, 사례들, 제한 = 6000) {
    return new Promise((ok) => { const w = new Worker("/runner.js"), 답들 = []; const 끝 = (오류) => { clearTimeout(t); w.terminate(); ok({ 답들, 오류 }); }, t = setTimeout(() => 끝(`${제한 / 1000}초 안에 끝나지 않아 멈췄습니다. 끝나지 않는 반복이 있는지 보세요.`), 제한); w.onmessage = (e) => { if (e.data.답들) 답들.push(...e.data.답들); if (e.data.끝) 끝(e.data.오류); }; w.onerror = () => 끝("코드를 실행할 수 없습니다."); w.postMessage({ 코드, 사례들 }); });
  }
}
