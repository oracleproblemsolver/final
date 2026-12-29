// 경향 — 올린 값의 흐름을 네 갈래로 읽는다 (정의는 README 「같이 쓰는 뜻」 · 틀/통계.py · 연구/텐서 를 따른다).
//   수치해석: 회귀 기울기   산술 텐서 기하: 높이(로그) 매핑과 p 자리   선형대수: 편 뒤의 고유분해   대수기하: 점화식의 극(특성다항식의 영점)
//   경향은 증명이 아니다. 줄 순서가 시간·순번일 때만 뜻이 있다.
export class 경향 {
  // ── 전역상수 ──
  static T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.16, 2.145, 2.131, 2.12, 2.11, 2.101, 2.093, 2.086, 2.08, 2.074, 2.069, 2.064, 2.06, 2.056, 2.052, 2.048, 2.045, 2.042];
  static 최소표본 = 6;
  static 고유최소 = 10;
  static 최대열 = 8;
  static 모름 = "아직 모름";
  static 흐림 = "뚜렷하지 않음";

  // ── 종속변수: 최소제곱 y = a + b·x 와 b 의 95% 구간 ──
  static 회귀(xs, ys) {
    const n = xs.length; if (n < 3) return null;
    const 평 = (v) => v.reduce((s, x) => s + x, 0) / n, mx = 평(xs), my = 평(ys); let sxx = 0, sxy = 0, syy = 0;
    for (let i = 0; i < n; i++) { const a = xs[i] - mx, b = ys[i] - my; sxx += a * a; sxy += a * b; syy += b * b; }
    if (!(sxx > 0)) return null;
    const b = sxy / sxx, a = my - b * mx; let 잔 = 0; for (let i = 0; i < n; i++) 잔 += (ys[i] - a - b * xs[i]) ** 2;
    const t = 경향.T95[n - 3] ?? 1.96, 폭 = t * Math.sqrt(잔 / (n - 2) / sxx) + 1e-10 * Math.max(Math.abs(b), Math.sqrt(syy / sxx));
    return { 기울기: b, 절편: a, 하한: b - 폭, 상한: b + 폭, 결정계수: syy > 0 ? 1 - 잔 / syy : 1, 표본: n };
  }
  static 부호(r) { return r.하한 > 0 ? "오름" : r.상한 < 0 ? "내림" : 경향.흐림; }

  // 수치해석: 한 줄에 얼마씩 움직이나, 이대로면 몇 줄 뒤에 기준에 닿나
  static 수치해석(값, 기준) {
    if (값.length < 경향.최소표본) return { 방향: 경향.모름, 까닭: `값이 ${경향.최소표본}개 이상 필요합니다` };
    const r = 경향.회귀(값.map((_, i) => i + 1), 값), 방향 = 경향.부호(r); let 닿음 = null;
    if (기준 && 방향 !== 경향.흐림) {
      const 지금 = r.절편 + r.기울기 * 값.length, 끝 = r.기울기 > 0 ? 기준[1] : 기준[0], k = (끝 - 지금) / r.기울기;
      if (k > 0 && k <= 값.length * 10) 닿음 = { 쪽: r.기울기 > 0 ? "상한" : "하한", 줄수: Math.max(1, Math.ceil(k - 1e-9)) };
    }
    return { 방향, 기울기: r, 닿음 };
  }

  // 산술 텐서 기하 ①: 높이 log|x| 로 매핑해 곱을 합으로 편다. 지수는 (k, log x), 다항은 (log k, log x) 에서 직선
  static 산술텐서(값) {
    if (값.length < 경향.최소표본) return { 방향: 경향.모름, 까닭: `값이 ${경향.최소표본}개 이상 필요합니다` };
    if (!값.every((x) => x > 0) && !값.every((x) => x < 0)) return { 방향: 경향.모름, 까닭: "0 이 있거나 부호가 섞여 높이(로그)를 잴 수 없습니다" };
    const h = 값.map((x) => Math.log(Math.abs(x))), 지 = 경향.회귀(h.map((_, i) => i + 1), h), 다 = 경향.회귀(h.map((_, i) => Math.log(i + 1)), h);
    const 지수꼴 = 지.결정계수 >= 다.결정계수, r = 지수꼴 ? 지 : 다;
    return { 방향: 경향.부호(r), 모양: 지수꼴 ? "지수" : "다항", 성장률: Math.expm1(지.기울기), 성장하한: Math.expm1(지.하한), 성장상한: Math.expm1(지.상한), 차수: 다.기울기, 차수하한: 다.하한, 차수상한: 다.상한, 결정계수: r.결정계수 };
  }
  // 산술 텐서 기하 ②: 유한 자리 |x|_p — 소수점을 없앤 정수가 p 로 나뉘는 비율이 1/p 인가 (반올림·눈금 습관이 보인다)
  static 소수자리(글들) {
    const 깨 = 글들.map((s) => String(s).trim().replace(/,/g, "")).filter((s) => /^[+-]?\d+(\.\d+)?$/.test(s) && Number(s) !== 0); if (깨.length < 30) return [];
    const d = 깨.reduce((a, s) => Math.max(a, Math.min(12, (s.split(".")[1] || "").length)), 0);
    const 정수 = 깨.map((s) => { const [a, b = ""] = s.replace(/^[+-]/, "").split("."); return BigInt(a + b.slice(0, d).padEnd(d, "0")); });
    return [2, 3, 5].map((p) => { const 비율 = 정수.filter((m) => m % BigInt(p) === 0n).length / 정수.length, z = (비율 - 1 / p) / Math.sqrt(((1 / p) * (1 - 1 / p)) / 정수.length); return { p, 비율, 이론: 1 / p, 몰림: Math.abs(z) > 2.4 }; });   // 셋을 같이 보므로 2.4
  }

  // 대칭행렬의 고유분해 (야코비 회전)
  static 고유(행렬) {
    const n = 행렬.length, a = 행렬.map((r) => [...r]);
    for (let 돌 = 0; 돌 < 60; 돌++) {
      let 밖 = 0; for (let p = 0; p < n; p++) for (let q = p + 1; q < n; q++) 밖 += a[p][q] ** 2; if (밖 < 1e-22) break;
      for (let p = 0; p < n; p++) for (let q = p + 1; q < n; q++) {
        if (Math.abs(a[p][q]) < 1e-300) continue;
        const w = (a[q][q] - a[p][p]) / (2 * a[p][q]), t = (w >= 0 ? 1 : -1) / (Math.abs(w) + Math.sqrt(w * w + 1)), c = 1 / Math.sqrt(t * t + 1), s = t * c;
        for (let k = 0; k < n; k++) { const x = a[k][p], y = a[k][q]; a[k][p] = c * x - s * y; a[k][q] = s * x + c * y; }
        for (let k = 0; k < n; k++) { const x = a[p][k], y = a[q][k]; a[p][k] = c * x - s * y; a[q][k] = s * x + c * y; }
      }
    }
    return a.map((r, i) => Math.max(0, r[i])).sort((x, y) => y - x);
  }
  // 선형대수: 상관행렬 R = Σ λₖuₖuₖᵀ. 가장 큰 λ 가 '서로 무관할 때의 95% 한계'(트레이시–위덤)를 넘나
  static 선형대수(열들) {
    const 표준 = (v) => { const m = v.reduce((s, x) => s + x, 0) / v.length, e = Math.sqrt(v.reduce((s, x) => s + (x - m) ** 2, 0)); return e > 1e-12 * Math.abs(m) * Math.sqrt(v.length) && e > 0 ? v.map((x) => (x - m) / e) : null; };
    let 이름 = [], z = []; for (const [k, v] of Object.entries(열들)) { const s = 표준(v); if (s && z.length < 경향.최대열) { 이름.push(k); z.push(s); } }
    if (!z.length) return { 방향: 경향.모름, 까닭: "값이 모두 같습니다" };
    let 방식 = "열"; if (z.length === 1) { 방식 = "지연"; const v = 열들[이름[0]], n = v.length - 2; z = [0, 1, 2].map((d) => (n > 2 ? 표준(v.slice(d, d + n)) : null)); 이름 = ["지금", "1줄 뒤", "2줄 뒤"]; if (z.some((x) => !x)) return { 방향: 경향.모름, 까닭: "값이 모자랍니다" }; }
    const n = z[0].length, p = z.length, 필요 = Math.max(경향.고유최소, p + 2); if (n < 필요) return { 방향: 경향.모름, 까닭: `줄이 ${필요 + (방식 === "지연" ? 2 : 0)}개 이상 필요합니다` };
    const R = z.map((a) => z.map((b) => a.reduce((s, x, i) => s + x * b[i], 0))), λ = 경향.고유(R);
    const s = Math.sqrt(n - 1) + Math.sqrt(p), 한계 = (s * s + 0.98 * s * Math.cbrt(1 / Math.sqrt(n - 1) + 1 / Math.sqrt(p))) / n; let 짝 = null;
    for (let i = 0; i < p; i++) for (let j = i + 1; j < p; j++) if (!짝 || Math.abs(R[i][j]) > Math.abs(짝.상관)) 짝 = { 가: 이름[i], 나: 이름[j], 상관: R[i][j] };
    return { 방향: λ[0] > 한계 ? "같이 움직임" : 경향.흐림, 방식, 이름, 고윳값: λ, 한계, 몫: λ[0] / p, 실효차원: 1 / λ.reduce((a, x) => a + (x / p) ** 2, 0), 짝 };
  }

  // 대수기하: x[k+1] = c + λ·x[k] 의 극 λ. |λ| < 1 이면 고정점 c/(1−λ) 로 모이고, > 1 이면 발산
  static 대수기하(값, 기준) {
    if (값.length < 경향.최소표본 + 1) return { 방향: 경향.모름, 까닭: `값이 ${경향.최소표본 + 1}개 이상 필요합니다` };
    const r = 경향.회귀(값.slice(0, -1), 값.slice(1)); if (!r) return { 방향: 경향.모름, 까닭: "값이 모두 같습니다" };
    const 방향 = r.하한 > 1 || r.상한 < -1 ? "발산" : r.하한 > -1 && r.상한 < 1 ? "안정" : "경계";
    const 고정점 = 방향 === "안정" ? r.절편 / (1 - r.기울기) : null;
    return { 방향, 극: r, 고정점, 고정점판정: 고정점 != null && 기준 ? (고정점 >= 기준[0] && 고정점 <= 기준[1] ? "참" : "거짓") : null, ...경향.두극(값) };
  }
  // 특성다항식 x² − φ₁x − φ₂ 의 두 영점 (복소수면 도는 주기가 나온다)
  static 두극(값) {
    const n = 값.length, m = 값.reduce((s, x) => s + x, 0) / n, v = 값.map((x) => x - m); let a = 0, b = 0, c = 0, d = 0, e = 0;
    for (let k = 2; k < n; k++) { a += v[k - 1] ** 2; b += v[k - 1] * v[k - 2]; c += v[k - 2] ** 2; d += v[k] * v[k - 1]; e += v[k] * v[k - 2]; }
    const D = a * c - b * b; if (!(D > 1e-12 * a * c)) return { 극들: null, 주기: null };
    const f = (d * c - e * b) / D, g = (e * a - d * b) / D, 판 = f * f + 4 * g;
    if (판 >= 0) return { 극들: [(f + Math.sqrt(판)) / 2, (f - Math.sqrt(판)) / 2].map((x) => ({ 실: x, 허: 0, 크기: Math.abs(x) })), 주기: null };
    const 크기 = Math.sqrt(-g), 각 = Math.acos(Math.max(-1, Math.min(1, f / 2 / 크기))); return { 극들: [1, -1].map((s) => ({ 실: f / 2, 허: (s * Math.sqrt(-판)) / 2, 크기 })), 주기: 크기 > 0.7 ? (2 * Math.PI) / 각 : null };
  }
}
