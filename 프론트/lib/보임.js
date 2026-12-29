// 숫자를 읽기 좋게: 큰 값은 쉼표, 작은 값은 유효숫자
export const 숫 = (x, n = 4) => (x == null || !Number.isFinite(x) ? "—" : x !== 0 && (Math.abs(x) >= 1e12 || Math.abs(x) < 1e-4) ? x.toExponential(n - 1) : Number(x.toPrecision(Math.max(n, Math.min(15, Math.ceil(Math.log10(Math.abs(x) || 1)))))).toLocaleString("ko-KR", { maximumFractionDigits: 8 }));
export const 퍼 = (x, n = 1) => (Number.isFinite(x) ? x.toFixed(n) + "%" : "—");
