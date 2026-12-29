// 파일검증 — 표의 한 열을 기준 [하한, 상한] 으로 판정하고 수치(여유·통과율·평균·표준편차·Cp·Cpk)를 낸다.
//   참: 하한 < 값 < 상한   거짓: 벗어남   미결: 경계에 걸침   기각: 숫자가 아니거나 기준이 잘못됨
export class 파일검증 {
  // ── 전역상수 ──
  static 허용 = 1e-9;
  static 별명 = {
    값: ["값", "측정값", "측정", "결과", "value", "q", "measure", "y"],
    하한: ["하한", "최소", "아래", "low", "l", "min", "lower", "lsl"],
    상한: ["상한", "최대", "위", "high", "u", "max", "upper", "usl"],
  };
  static 순번이름 = /^(id|no|index|idx|번호|순번|순서|연번|줄|시각|시간|날짜|일자|일시|연도|년도|date|time|timestamp|year)\.?$/i;
  static 기준들 = { 파일: "파일의 하한·상한 열", 직접: "직접 입력", 사분위: "자동: 튀는 값 찾기(사분위)", 삼시그마: "자동: 평균 ± 3σ" };

  // ── 매개변수 ──
  constructor(표) { this.표 = 표; }

  // 빈칸은 0 이 아니라 '숫자 아님' 이다
  static 수(글) { const t = String(글 ?? "").trim().replace(/,/g, "").replace(/%$/, ""); return t === "" ? NaN : Number(t); }

  // ── 비교 ──
  static 판정(q, l, u) {
    if (![q, l, u].every(Number.isFinite) || l > u) return "기각";
    if (Math.abs(q - l) <= 파일검증.허용 || Math.abs(q - u) <= 파일검증.허용) return "미결";
    return q < l || q > u ? "거짓" : "참";
  }

  // ── 종속변수 ──
  열(이름) { const h = this.표.머리.map((x) => x.trim().toLowerCase()); for (const c of 파일검증.별명[이름]) { const i = h.indexOf(c); if (i >= 0) return i; } return -1; }
  숫자열들() {
    const { 머리, 행 } = this.표;
    return 머리.map((_, i) => i).filter((i) => { let 찬 = 0, 숫 = 0; for (const r of 행) if ((r[i] ?? "") !== "") { 찬++; if (Number.isFinite(파일검증.수(r[i]))) 숫++; } return 숫 > 0 && 숫 >= 찬 / 2; });
  }
  추천() {
    const 숫 = this.숫자열들(), l = this.열("하한"), u = this.열("상한");
    if (!숫.length) throw new Error("숫자가 들어 있는 열을 찾지 못했습니다.");
    const q = this.열("값"), 순번 = (i) => 파일검증.순번이름.test(this.표.머리[i].trim()) || (this.표.행.length > 2 && this.표.행.every((r, k) => 파일검증.수(r[i]) === 파일검증.수(this.표.행[0][i]) + k));
    const 값열 = 숫.includes(q) ? q : 숫.find((i) => i !== l && i !== u && !순번(i)) ?? 숫.find((i) => i !== l && i !== u) ?? 숫[0];
    return { 값열, 기준: l >= 0 && u >= 0 ? "파일" : "사분위", 하한열: l, 상한열: u, 하한: "", 상한: "" };
  }
  static 통계(값들) {
    const v = 값들.filter(Number.isFinite).sort((a, b) => a - b), n = v.length;
    if (!n) return { 개수: 0 };
    const 자리 = (p) => { const x = (n - 1) * p, i = Math.floor(x); return v[i] + (x - i) * ((v[i + 1] ?? v[i]) - v[i]); };
    let 평균 = 0, 제곱 = 0; v.forEach((x, i) => { const d = x - 평균; 평균 += d / (i + 1); 제곱 += d * (x - 평균); });
    return { 개수: n, 평균, 표준편차: n > 1 ? Math.sqrt(제곱 / (n - 1)) : 0, 최소: v[0], 최대: v[n - 1], 중앙값: 자리(0.5), 일사: 자리(0.25), 삼사: 자리(0.75) };
  }
  공통기준(설정, 통) {
    if (설정.기준 === "직접") {
      const l = 파일검증.수(설정.하한), u = 파일검증.수(설정.상한);
      if (!Number.isFinite(l) || !Number.isFinite(u)) throw new Error("하한과 상한을 숫자로 넣어 주세요.");
      if (l > u) throw new Error("하한이 상한보다 큽니다.");
      return [l, u];
    }
    if (!(통.표준편차 > 0)) throw new Error("값이 모두 같거나 하나뿐이라 자동 기준을 만들 수 없습니다. 기준을 직접 넣어 주세요.");
    if (설정.기준 === "삼시그마") return [통.평균 - 3 * 통.표준편차, 통.평균 + 3 * 통.표준편차];
    const 폭 = 통.삼사 - 통.일사; return [통.일사 - 1.5 * 폭, 통.삼사 + 1.5 * 폭];
  }

  판정하기(설정) {
    const { 행, 첫줄, 줄번호 } = this.표, 수 = 파일검증.수;
    const 값들 = 행.map((r) => 수(r[설정.값열])), 통 = 파일검증.통계(값들);
    if (!통.개수) throw new Error("고른 열에 숫자가 없습니다.");
    if (설정.기준 === "파일" && !(설정.하한열 >= 0 && 설정.상한열 >= 0)) throw new Error("파일에 하한·상한 열이 없습니다. 다른 기준을 골라 주세요.");
    // 파일의 기준이 줄마다 모두 같으면 하나의 공통 기준으로 본다 (Cp·Cpk 와 경향 예상에 쓴다)
    const 기준들 = 설정.기준 === "파일" ? 행.map((r) => [수(r[설정.하한열]), 수(r[설정.상한열])]) : null, 첫 = 기준들?.[0];
    const 공통 = !기준들 ? this.공통기준(설정, 통) : 첫[0] <= 첫[1] && 기준들.every((b) => b[0] === 첫[0] && b[1] === 첫[1]) ? 첫 : null;
    const 셈 = { 참: 0, 거짓: 0, 미결: 0, 기각: 0 }; let 최악 = null;
    const 줄들 = 행.map((r, i) => {
      const q = 값들[i], [l, u] = 공통 || [수(r[설정.하한열]), 수(r[설정.상한열])], 판 = 파일검증.판정(q, l, u); 셈[판]++;
      const 됨 = 판 !== "기각", 여유 = 됨 ? Math.min(q - l, u - q) : null;
      const 줄 = { 번호: i, 줄: 줄번호?.[i] ?? i + 첫줄, 원문: r[설정.값열] ?? "", 값: q, 하한: l, 상한: u, 판정: 판, 여유, 위치: 됨 && u > l ? ((q - l) / (u - l)) * 100 : null };
      if (됨 && (!최악 || 여유 < 최악.여유)) 최악 = 줄;
      return 줄;
    });
    const 잰 = 행.length - 셈.기각, σ = 통.표준편차, 능력 = 공통 && σ > 0 && ["직접", "파일"].includes(설정.기준);
    return {
      ...셈, 전체: 행.length, 값열: 설정.값열, 줄들, 최악, 통계: 통, 공통, 통과율: 잰 ? (셈.참 / 잰) * 100 : 0,
      Cp: 능력 ? (공통[1] - 공통[0]) / (6 * σ) : null, Cpk: 능력 ? Math.min(통.평균 - 공통[0], 공통[1] - 통.평균) / (3 * σ) : null,
      요약: 셈.거짓 ? "거짓" : 셈.미결 ? "미결" : 셈.참 ? "참" : "기각",
    };
  }

  상태() {
    const { 머리, 행 } = this.표, 본 = new Set(); let 빈칸 = 0, 겹침 = 0, 칸안맞음 = 0;
    for (const r of 행) { for (let i = 0; i < 머리.length; i++) if ((r[i] ?? "") === "") 빈칸++; if (r.length !== 머리.length) 칸안맞음++; const k = JSON.stringify(r); if (본.has(k)) 겹침++; else 본.add(k); }
    return { 줄수: 행.length, 열수: 머리.length, 빈칸, 겹침, 칸안맞음 };
  }

  // 엑셀이 수식으로 실행하지 않게 =,+,-,@ 로 시작하는 글자는 ' 를 붙인다 (숫자는 그대로)
  static 표글(줄들) {
    const 칸 = (x) => { let t = typeof x === "number" ? (Number.isFinite(x) ? String(+x.toPrecision(12)) : "") : String(x ?? ""); if (/^[=+\-@\t]/.test(t) && !Number.isFinite(파일검증.수(t))) t = "'" + t; return /[",\r\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
    return "\ufeff" + 줄들.map((r) => r.map(칸).join(",")).join("\r\n");
  }
  내보내기(결과) {
    const { 머리, 행 } = this.표;
    return 파일검증.표글([[...머리, "적용 하한", "적용 상한", "판정", "여유"], ...결과.줄들.map((r) => [...머리.map((_, i) => 행[r.번호][i]), r.하한, r.상한, r.판정, r.여유])]);
  }
}
