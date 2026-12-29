// 시세 판정(프론트 미러) — 저장소의 블록체인 판정기(오라클 검증기) feeds 층과 같은 발상.
//   삼각 사이클 X/Y·Y/Z·X/Z 의 환율 곱이 1(허용 오차 안)이면 증명, 아니면 반례. 없으면 미결.
//   ※ 권위 판정은 Java 금융층이 Rust 검증기를 불러 수행한다. 여기선 화면용 미러.
export function 파싱(글) {
  const r = {};
  for (const ln of (글 || "").trim().split(/\n+/)) {
    const m = ln.trim().match(/^([A-Za-z]+)\/([A-Za-z]+)\s+([\d.]+)$/);
    if (m) r[m[1].toUpperCase() + "/" + m[2].toUpperCase()] = parseFloat(m[3]);
  }
  return r;
}
export function 시세판정(글, tolBp = 10) {
  const r = 파싱(글); const 통화 = [...new Set(Object.keys(r).flatMap((k) => k.split("/")))];
  for (let i = 0; i < 통화.length; i++) for (let j = 0; j < 통화.length; j++) for (let k = 0; k < 통화.length; k++) {
    const X = 통화[i], Y = 통화[j], Z = 통화[k]; if (new Set([X, Y, Z]).size < 3) continue;
    const xy = r[`${X}/${Y}`], yz = r[`${Y}/${Z}`], xz = r[`${X}/${Z}`];
    if (xy && yz && xz) {
      const 곱 = (xy * yz) / xz;                 // = 1 이면 일관
      const 벗 = Math.abs(곱 - 1);
      return { 판정: 벗 <= tolBp / 10000 ? "증명" : "반례", 곱, 경로: `${X}→${Y}→${Z}→${X}`, 설명: `환율 곱 ${곱.toFixed(4)} (허용 ${tolBp}bp)` };
    }
  }
  return { 판정: "미결", 곱: null, 경로: "", 설명: "사이클을 이루는 피드가 부족 (미결)" };
}
