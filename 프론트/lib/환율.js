// 환율 — CHF 기준 다통화. 백엔드 환율.java 와 같은 표.
export const 대CHF = { CHF: 1.0, USD: 0.88, EUR: 0.95, GBP: 1.12, JPY: 0.0058, KRW: 0.00066 };
export const 통화들 = Object.keys(대CHF);
export const 환율값 = (from, to) => 대CHF[from] / 대CHF[to];
export const 변환 = (from, to, 금액) => Math.round(금액 * 환율값(from, to));
