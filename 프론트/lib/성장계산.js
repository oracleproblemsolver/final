// 성장계산 — 게임/누적틀.py 의 성장 곡선 판정을 브라우저에서 같은 식으로 돌린다 (앞 다항, 뒤 지수).
export class 성장계산 {
  // ── 전역상수 ──
  static 기본구조 = { 기본: 15, 지수: 2.6, 경계: 100, 율: 0.065 };
  static int32 = 2n ** 31n - 1n;
  static int53 = 2n ** 53n;

  // ── 매개변수 ──
  constructor(구조 = {}) { this.g = { ...성장계산.기본구조, ...구조 }; }

  // ── 종속변수 ──
  곡선(x) { const { 기본, 지수, 경계, 율 } = this.g; return x <= 경계 ? 기본 * x ** 지수 : 기본 * 경계 ** 지수 * (1 + 율) ** (x - 경계); }
  적분(a, b) {
    const { 기본, 지수, 경계, 율 } = this.g, 끝 = Math.min(b, 경계), 앞 = Math.max(a, 경계);
    const 다항 = a < 끝 ? (기본 * (끝 ** (지수 + 1) - a ** (지수 + 1))) / (지수 + 1) : 0, 높이 = 기본 * 경계 ** 지수;
    return 다항 + (앞 < b ? (율 > 0 ? (높이 * ((1 + 율) ** (b - 경계) - (1 + 율) ** (앞 - 경계))) / Math.log1p(율) : 높이 * (b - 앞)) : 0);
  }
  돌리기(L) {
    const { 기본, 지수, 경계, 율 } = this.g;
    if (!(Number.isInteger(L) && L >= 2 && L <= 600)) throw new Error("레벨은 2 이상 600 이하의 정수로 넣어 주세요.");
    if (!(기본 > 0 && 기본 <= 1000 && 지수 >= 0 && 지수 <= 5 && 율 >= 0 && 율 <= 0.5 && 경계 >= 1)) throw new Error("기본 0~1000, 지수 0~5, 증가율 0~50% 안에서 넣어 주세요.");
    let 합 = 0n, int32 = null, int53 = null;
    for (let k = 1; k < L; k++) { 합 += BigInt(Math.round(this.곡선(k))); if (!int32 && 합 > 성장계산.int32) int32 = k + 1; if (!int53 && 합 > 성장계산.int53) int53 = k + 1; }
    const 하한 = this.적분(0, L - 1) - (L - 1) / 2, 상한 = this.적분(1, L) + (L - 1) / 2, 값 = Number(합);
    return { 합: 값, 정확: 합.toString(), 다음: Math.round(this.곡선(L)), 하한, 상한, int32, int53, 판정: 하한 <= 값 && 값 <= 상한 ? "참" : "거짓" };
  }
}
