// 데이터 참·거짓 판별 — CSV 한 줄씩 '값이 [하한, 상한] 안에 있나'를 본다.
//   참: 하한 ≤ 값 ≤ 상한 (경계 제외)   거짓: 값 < 하한 또는 값 > 상한   미결: 값이 경계에 걸림
// 외부 서버·DB 없이 브라우저에서 바로 돈다.
const 별명 = {
  값: ["값", "value", "q", "측정", "결과", "measure", "y"],
  하한: ["하한", "low", "l", "min", "lower", "아래"],
  상한: ["상한", "high", "u", "max", "upper", "위"],
};
function 열찾기(머리, 후보) { const h = 머리.map((x) => x.trim().toLowerCase()); for (const c of 후보) { const i = h.indexOf(c.toLowerCase()); if (i >= 0) return i; } return -1; }

export function CSV파싱(글) {
  const 줄 = 글.replace(/\r/g, "").split("\n").filter((l) => l.trim() !== "");
  if (줄.length === 0) return { 머리: [], 행: [] };
  const 구분 = 줄[0].includes("\t") ? "\t" : ",";
  const 머리 = 줄[0].split(구분).map((s) => s.trim());
  const 행 = 줄.slice(1).map((l) => l.split(구분).map((s) => s.trim()));
  return { 머리, 행 };
}

export function 판별하기(글, 허용 = 1e-9) {
  const { 머리, 행 } = CSV파싱(글);
  const iQ = 열찾기(머리, 별명.값), iL = 열찾기(머리, 별명.하한), iU = 열찾기(머리, 별명.상한);
  if (iQ < 0 || iL < 0 || iU < 0)
    return { 오류: "열을 찾지 못했습니다. 머리글에 값·하한·상한(또는 value·low·high)이 필요합니다.", 머리 };
  const 결과 = [];
  let 참 = 0, 거짓 = 0, 미결 = 0, 기각 = 0;
  행.forEach((r, idx) => {
    const q = Number(r[iQ]), l = Number(r[iL]), u = Number(r[iU]);
    if (![q, l, u].every(Number.isFinite) || l > u) { 기각++; 결과.push({ 줄: idx + 2, 값: r[iQ], 하한: r[iL], 상한: r[iU], 판정: "기각" }); return; }
    let 판정;
    if (Math.abs(q - l) <= 허용 || Math.abs(q - u) <= 허용) { 판정 = "미결"; 미결++; }
    else if (q < l || q > u) { 판정 = "거짓"; 거짓++; }
    else { 판정 = "참"; 참++; }
    결과.push({ 줄: idx + 2, 값: q, 하한: l, 상한: u, 판정 });
  });
  const 전체 = 행.length;
  const 요약판정 = 거짓 > 0 ? "거짓" : 미결 > 0 ? "미결" : 참 > 0 ? "참" : "기각";
  return { 머리, 결과, 참, 거짓, 미결, 기각, 전체, 요약판정 };
}

export const 예시CSV = `값,하한,상한
3.14,3.0,3.3
9.81,9.7,9.9
42,0,40
7.0,7.0,10.0
2.5,3.0,4.0
100,90,110`;
