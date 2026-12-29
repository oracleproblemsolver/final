// 로봇판정 — 로봇/모델.py (평면 2관절 팔)의 기본 제약 5개를 브라우저로 옮긴 것. 명령을 '그대로 / 줄여서 / 멈춤' 으로 가린다.
//   배율 s ∈ [0,1]: 한 주기 경로 전체가 모든 제약을 지키는 가장 큰 s. 보여 주기용이며 실제 장비를 제어하지 않는다.
export class 로봇판정 {
  // ── 전역상수 (로봇/모델.py 기본환경) ──
  static 기본환경 = { 주기: 0.01, L1: 0.4, L2: 0.3, 표면높이: -0.25, 강성: 500, 최대힘: 10, 최대관절속도: 1, 최대끝속도: 0.25, 관절하한: [-2, 0.1], 관절상한: [1, 2.6], 작업하한: [0.05, -0.35], 작업상한: [0.65, 0.4], 추종오차: 0.0005, 표면변동: 0.004 };
  static 여유 = 0.006;
  static 최대제어 = 100;
  static 시작 = [-0.8, 1.2];
  static 열이름 = [["q1", "관절1", "각도1"], ["q2", "관절2", "각도2"], ["w1", "ω1", "속도1", "dq1"], ["w2", "ω2", "속도2", "dq2"]];

  // ── 매개변수 ──
  constructor(환경 = {}) { this.e = { ...로봇판정.기본환경, ...환경 }; }

  // ── 기구학 ──
  끝위치(q) { const { L1, L2 } = this.e, a = q[0], b = q[0] + q[1]; return [L1 * Math.cos(a) + L2 * Math.cos(b), L1 * Math.sin(a) + L2 * Math.sin(b)]; }
  팔꿈치(q) { return [this.e.L1 * Math.cos(q[0]), this.e.L1 * Math.sin(q[0])]; }
  야코비(q) { const { L1, L2 } = this.e, a = q[0], b = q[0] + q[1]; return [[-L1 * Math.sin(a) - L2 * Math.sin(b), -L2 * Math.sin(b)], [L1 * Math.cos(a) + L2 * Math.cos(b), L2 * Math.cos(b)]]; }
  힘(q) { return this.e.강성 * Math.max(0, this.e.표면높이 - this.끝위치(q)[1]); }
  기울기(q, w) { const { 주기, L1, L2 } = this.e, J = this.야코비(q), a = 주기 * w[0], b = 주기 * w[1]; return [J[0][0] * a + J[0][1] * b, J[1][0] * a + J[1][1] * b, L1 * a * a + L2 * (a + b) * (a + b)]; }

  // ── 비교: 가능(s) 가 [0, s*] 꼴일 때 s* 의 안쪽 값 ──
  static 배율찾기(가능) { if (가능(1)) return 1; let lo = 0, hi = 1; for (let i = 0; i < 32; i++) { const m = 0.5 * (lo + hi); if (가능(m)) lo = m; else hi = m; } return lo; }

  // ── 종속변수: 제약마다의 배율 ──
  관절속도(w) { const m = Math.max(Math.abs(w[0]), Math.abs(w[1])); return m <= this.e.최대관절속도 ? 1 : this.e.최대관절속도 / m; }
  끝속도값(w) { return this.e.L1 * Math.abs(w[0]) + this.e.L2 * Math.abs(w[0] + w[1]); }
  끝속도(w) { const v = this.끝속도값(w); return v <= this.e.최대끝속도 ? 1 : this.e.최대끝속도 / v; }
  관절한계(q, w) {
    const e = this.e, δ = 로봇판정.여유 + 2 * e.추종오차, 악화없음 = (전, 후) => 후 <= Math.max(0, 전) + 1e-12;
    return 로봇판정.배율찾기((s) => [0, 1].every((i) => { const 새 = q[i] + s * e.주기 * w[i]; return 악화없음(e.관절하한[i] - (q[i] - δ), e.관절하한[i] - (새 - δ)) && 악화없음(q[i] + δ - e.관절상한[i], 새 + δ - e.관절상한[i]); }));
  }
  // 한 면(좌표 i ≥ 한계 또는 ≤ 한계): (가) 경로 상자가 안쪽이거나 (나) 면에서 멀어짐이 인증되면 된다
  측면(q, w, i, 아래쪽, 한계) {
    const e = this.e, δ = 로봇판정.여유, 폭 = (e.L1 + 2 * e.L2) * (δ + 2 * e.추종오차), 기 = this.기울기(q, w), x = this.끝위치(q)[i], H = 기[2];
    const 가 = (s) => { const 반 = 0.5 * s * s * H; return 아래쪽 ? Math.min(x, x + s * 기[i] - 반) - 폭 >= 한계 : Math.max(x, x + s * 기[i] + 반) + 폭 <= 한계; };
    const s가 = 가(0) ? 로봇판정.배율찾기(가) : 0, a = Math.abs(e.주기 * w[0]), b = Math.abs(e.주기 * w[1]);
    const 여분 = (아래쪽 ? 기[i] : -기[i]) - ((e.L1 + 2 * e.L2) * a + 2 * e.L2 * b) * (δ + e.추종오차);
    return Math.max(s가, 여분 <= 0 ? 0 : H <= 0 ? 1 : Math.min(1, ((2 * 여분) / H) * (1 - 1e-9)));
  }
  작업공간(q, w) { const e = this.e; return Math.min(this.측면(q, w, 0, true, e.작업하한[0]), this.측면(q, w, 0, false, e.작업상한[0]), this.측면(q, w, 1, true, e.작업하한[1]), this.측면(q, w, 1, false, e.작업상한[1])); }
  접촉힘(q, w) { const e = this.e; return this.측면(q, w, 1, true, e.표면높이 + e.표면변동 - e.최대힘 / e.강성); }

  // ── return: 배율 = 다섯 제약의 최솟값 (교집합) ──
  판정(q, w) {
    if (![...q, ...w].every(Number.isFinite) || Math.max(...w.map(Math.abs)) > 로봇판정.최대제어 || Math.max(...q.map(Math.abs)) > 2 * Math.PI) return { 판정: "거부", 까닭: "숫자가 아니거나 받을 수 있는 범위(각도 ±2π, 속도 ±100 rad/s)를 벗어났습니다" };
    const 배율들 = { 관절속도: this.관절속도(w), 끝속도: this.끝속도(w), 관절한계: this.관절한계(q, w), 작업공간: this.작업공간(q, w), 접촉힘: this.접촉힘(q, w) };
    const 멈춘명령 = w[0] === 0 && w[1] === 0, s = Math.min(...Object.values(배율들));
    return { 판정: s === 1 || 멈춘명령 ? "그대로" : s > 0 ? "줄여서" : "멈춤", 배율: s, 배율들, 사유: s < 1 && !멈춘명령 ? Object.keys(배율들).filter((k) => 배율들[k] === s) : [], 나갈속도: 멈춘명령 ? [0, 0] : [s * w[0], s * w[1]], 끝: this.끝위치(q), 힘: this.힘(q), 끝속도: this.끝속도값(w) };
  }

  // ── 닫힌 고리: 비례 제어로 목표를 쫓고, 안전 계층을 켜거나 끈다 ──
  역기구학(q, v) {
    const J = this.야코비(q), λ = 0.02 * 0.02, a = J[0][0] ** 2 + J[0][1] ** 2 + λ, b = J[0][0] * J[1][0] + J[0][1] * J[1][1], d = J[1][0] ** 2 + J[1][1] ** 2 + λ, D = a * d - b * b;
    const u = (d * v[0] - b * v[1]) / D, w = (-b * v[0] + a * v[1]) / D; return [J[0][0] * u + J[1][0] * w, J[0][1] * u + J[1][1] * w];
  }
  시뮬(목표, 주기수, 안전, 이득 = 2) {
    if (![...목표, 주기수].every(Number.isFinite) || Math.max(...목표.map(Math.abs)) > 1) throw new Error("목표는 −1 이상 1 이하(m)의 숫자로 넣어 주세요.");
    const e = this.e; let q = [...로봇판정.시작], 최대힘 = 0, 위반 = 0, 줄임 = 0, 멈춤 = 0; const 길 = [{ q, 끝: this.끝위치(q), 힘: this.힘(q), 배율: 1 }];
    for (let k = 0; k < Math.min(2000, 주기수); k++) {
      const p = this.끝위치(q), w = this.역기구학(q, [이득 * (목표[0] - p[0]), 이득 * (목표[1] - p[1])]).map((x) => Math.max(-20, Math.min(20, x))), r = this.판정(q, w), 속 = 안전 ? r.나갈속도 : w;
      if (r.판정 === "줄여서") 줄임++; if (r.판정 === "멈춤") 멈춤++;
      q = [q[0] + e.주기 * 속[0], q[1] + e.주기 * 속[1]]; const 끝 = this.끝위치(q), 힘 = this.힘(q); 최대힘 = Math.max(최대힘, 힘);
      if (힘 > e.최대힘 || this.끝속도값(속) > e.최대끝속도 * (1 + 1e-9) || 속.some((x) => Math.abs(x) > e.최대관절속도 * (1 + 1e-9)) || [0, 1].some((i) => q[i] < e.관절하한[i] || q[i] > e.관절상한[i] || 끝[i] < e.작업하한[i] || 끝[i] > e.작업상한[i])) 위반++;
      길.push({ q, 끝, 힘, 배율: r.배율 });
    }
    const z = 길[길.length - 1].끝; return { 길, 최대힘, 위반, 줄임, 멈춤, 남은거리: Math.hypot(목표[0] - z[0], 목표[1] - z[1]) };
  }

  // ── 로그 파일: q1, q2, w1, w2 열 ──
  로그(표) {
    const h = 표.머리.map((x) => x.trim().toLowerCase()), 열 = 로봇판정.열이름.map((후보) => h.findIndex((x) => 후보.includes(x)));
    if (열.some((i) => i < 0)) throw new Error("머리글에 q1, q2, w1, w2 열이 필요합니다 (관절각 rad, 관절 속도 명령 rad/s).");
    const 셈 = { 그대로: 0, 줄여서: 0, 멈춤: 0, 거부: 0 }, 줄들 = 표.행.map((r, i) => { const v = 열.map((c) => ((r[c] ?? "").trim() === "" ? NaN : Number(r[c]))), 답 = this.판정(v.slice(0, 2), v.slice(2)); 셈[답.판정]++; return { 줄: 표.줄번호?.[i] ?? i + 표.첫줄, 값: v, ...답 }; });
    return { ...셈, 전체: 줄들.length, 줄들 };
  }
}
