// 난제계산 — 난제 자체를 증명하지 않는다. 각 난제와 맞닿은, 유한 번에 셀 수 있는 값을 실제로 계산해 구간으로 판정한다.
export class 난제계산 {
  // ── 리만: 임계선 위에서 Z(t) 의 부호가 바뀌는 곳을 센다 (T ≤ 100) ──
  static θ(t) { return (t / 2) * Math.log(t / (2 * Math.PI)) - t / 2 - Math.PI / 8 + 1 / (48 * t) + 7 / (5760 * t ** 3); }
  static 제타준비(T) {
    const n = Math.ceil(0.9 * T) + 24, d = []; let 항 = 1 / n, 합 = 0;
    for (let i = 0; i <= n; i++) { 합 += 항; d.push(n * 합); 항 *= (4 * (n + i) * (n - i)) / ((2 * i + 1) * (2 * i + 2)); }
    return Array.from({ length: n }, (_, k) => [((k % 2 ? -1 : 1) * (1 - d[k] / d[n])) / Math.sqrt(k + 1), Math.log(k + 1)]);   // Borwein 가속
  }
  static Z(t, 무게) {
    let a = 0, b = 0; for (const [w, l] of 무게) { a += w * Math.cos(t * l); b -= w * Math.sin(t * l); }
    const c = 1 - Math.SQRT2 * Math.cos(t * Math.LN2), e = Math.SQRT2 * Math.sin(t * Math.LN2), m = c * c + e * e;
    const x = (a * c + b * e) / m, y = (b * c - a * e) / m, h = 난제계산.θ(t); return x * Math.cos(h) - y * Math.sin(h);
  }
  static 리만(T) {
    if (!(T >= 15 && T <= 100)) throw new Error("높이 T 는 15 이상 100 이하로 넣어 주세요.");
    const w = 난제계산.제타준비(T), 영점 = [], Z = (t) => 난제계산.Z(t, w); let 전 = 10, 전값 = Z(10);
    for (let i = 1; 전 < T; i++) {
      const t = Math.min(10 + i * 0.05, T), z = Z(t);
      if (전값 * z < 0) { let a = 전, b = t, A = 전값; for (let k = 0; k < 40; k++) { const m = (a + b) / 2, M = Z(m); if (A * M <= 0) b = m; else { a = m; A = M; } } 영점.push((a + b) / 2); }
      전 = t; 전값 = z;
    }
    const 예상 = 난제계산.θ(T) / Math.PI + 1, 차 = 영점.length - 예상;
    return { 영점, 예상, 차, 판정: Math.abs(차) < 1 ? "참" : "거짓" };
  }

  // ── BSD: 유한체 위 점의 개수. 하세 부등식 |p+1−N| ≤ 2√p ──
  static 소수들(X) { const c = new Uint8Array(X + 1), r = []; for (let i = 2; i <= X; i++) if (!c[i]) { r.push(i); for (let j = i * i; j <= X; j += i) c[j] = 1; } return r; }
  static 점개수(a, b, p) {
    const 근 = new Uint8Array(p), m = (x) => ((x % p) + p) % p; for (let y = 0; y < p; y++) 근[(y * y) % p]++;
    let N = 1; for (let x = 0; x < p; x++) N += 근[m(m(x * x) * x + m(a) * x + m(b))]; return N;
  }
  static 타원곡선(a, b, X) {
    if (![a, b, X].every(Number.isInteger) || Math.abs(a) > 1000 || Math.abs(b) > 1000) throw new Error("a, b 는 −1000 이상 1000 이하의 정수로 넣어 주세요.");
    if (X < 5 || X > 3000) throw new Error("소수 한계는 5 이상 3000 이하로 넣어 주세요.");
    const D = 4 * a ** 3 + 27 * b ** 2; if (D === 0) throw new Error("4a³+27b²=0 이라 타원곡선이 아닙니다.");
    let 곱 = 1, 벗어남 = 0, 최대비 = 0, 센 = 0, 마지막 = null;
    for (const p of 난제계산.소수들(X)) {
      if (p < 5 || D % p === 0) continue;
      const N = 난제계산.점개수(a, b, p), 비 = Math.abs(p + 1 - N) / (2 * Math.sqrt(p)); 센++; 곱 *= N / p; 마지막 = { p, N }; 최대비 = Math.max(최대비, 비); if (비 > 1) 벗어남++;
    }
    if (!센) throw new Error("셀 수 있는 소수가 없습니다. 한계를 키워 주세요.");
    return { 센, 벗어남, 최대비, 곱, 마지막, 판정: 벗어남 ? "거짓" : "참" };
  }

  // ── 양–밀스: 2차원 격자 SU(2) 는 정확히 풀린다. 간극 = L·ln(I₁(β)/I₂(β)) ──
  static 베셀비(β) { const 합 = (n) => { let 항 = 1, s = 1; for (let k = 1; k < 400; k++) { 항 *= (β * β) / 4 / (k * (k + n)); s += 항; if (항 < s * 1e-17) break; } return s; }; return ((β / 4) * 합(2)) / 합(1); }
  static 양밀스(β, L) {
    if (!(β > 0 && β <= 100)) throw new Error("β 는 0 보다 크고 100 이하로 넣어 주세요.");
    if (!(Number.isInteger(L) && L >= 1 && L <= 1000)) throw new Error("둘레 L 은 1 이상 1000 이하의 정수로 넣어 주세요.");
    const 비 = 난제계산.베셀비(β), 간극 = -L * Math.log(비); return { 비, 간극, 판정: 간극 > 0 ? "참" : "거짓" };
  }

  // ── 나비에–스톡스의 1차원 장난감: 버거스 방정식 uₜ+uuₓ=νuₓₓ, 에너지가 처음 값을 넘지 않는가 ──
  static 유체(ν, T) {
    if (!(ν >= 0.02 && ν <= 1)) throw new Error("점성 ν 는 0.02 이상 1 이하로 넣어 주세요.");
    if (!(T > 0 && T <= 10)) throw new Error("시간 T 는 0 보다 크고 10 이하로 넣어 주세요.");
    const n = 128, h = (2 * Math.PI) / n, 걸음 = Math.ceil(T / Math.min((0.2 * h * h) / ν, 0.3 * h)), dt = T / 걸음;
    let u = Float64Array.from({ length: n }, (_, i) => Math.sin(i * h)); const E = (v) => (v.reduce((s, x) => s + x * x, 0) * h) / 2;
    const f = (v) => v.map((x, i) => { const l = v[(i + n - 1) % n], r = v[(i + 1) % n]; return -(r * r - l * l + x * (r - l)) / (6 * h) + (ν * (r - 2 * x + l)) / (h * h); });
    const 더 = (v, k, c) => v.map((x, i) => x + c * k[i]); const 기울기 = (v) => v.reduce((m, x, i) => Math.max(m, Math.abs(v[(i + 1) % n] - x) / h), 0);
    const 처음 = E(u); let 최대E = 처음, 최대기울기 = 기울기(u);
    for (let s = 0; s < 걸음; s++) { const a = f(u), b = f(더(u, a, dt / 2)), c = f(더(u, b, dt / 2)), d = f(더(u, c, dt)); u = u.map((x, i) => x + (dt / 6) * (a[i] + 2 * b[i] + 2 * c[i] + d[i])); 최대E = Math.max(최대E, E(u)); 최대기울기 = Math.max(최대기울기, 기울기(u)); }
    const 끝 = E(u); return { 처음, 끝, 최대기울기, 걸음, 판정: Number.isFinite(끝) && 최대E <= 처음 * (1 + 1e-9) ? "참" : "거짓" };
  }

  // ── 호지: P³ 안의 매끄러운 차수 d 곡면의 호지 수. 뇌터 공식 (K²+χ)/12 = 1+h²⁰ 으로 맞춰 본다 ──
  static 호지(d) {
    if (!(Number.isInteger(d) && d >= 1 && d <= 100)) throw new Error("차수 d 는 1 이상 100 이하의 정수로 넣어 주세요.");
    const 오일러 = d ** 3 - 4 * d ** 2 + 6 * d, h20 = ((d - 1) * (d - 2) * (d - 3)) / 6, h11 = 오일러 - 2 - 2 * h20, 뇌터 = (d * (d - 4) ** 2 + 오일러) / 12;
    return { 오일러, h20, h11, 뇌터, 판정: 뇌터 === 1 + h20 && h11 >= 1 ? "참" : "거짓" };
  }
}
