// 전자쌍의 교류 = 결합. 전기음성도 차(ΔEN)를 판정틀 구간(L ≤ Q ≤ U)으로 분류.
// 표준 경계: 비극성<0.5, 극성 0.5~1.7, 이온 ≥1.7. 금속+금속은 금속결합.
import { 기호맵, 원소맵 } from "./원소.js";

export const 구간 = [
  { 유형: "비극성 공유결합", 하한: 0.0, 상한: 0.5, 설명: "전자쌍을 거의 대등하게 공유. 교류가 균형." },
  { 유형: "극성 공유결합",   하한: 0.5, 상한: 1.7, 설명: "전자쌍이 한쪽으로 치우쳐 부분전하(δ) 발생." },
  { 유형: "이온결합",        하한: 1.7, 상한: 4.0, 설명: "전자가 사실상 이동해 양이온·음이온 형성." },
];
const 금속류 = new Set(["알칼리금속","알칼리토금속","전이금속","전이후금속","란타넘족","악티늄족"]);
export function 금속인가(e){ return !!e && 금속류.has(e.분류); }

// 두 원소 → 판정 결과(참/거짓 아닌 분류 + 판정틀 메타)
export function 결합판정(a, b){
  const A = typeof a === "string" ? 기호맵[a] : a;
  const B = typeof b === "string" ? 기호맵[b] : b;
  if(!A || !B) return null;
  if(A.전기음성도==null || B.전기음성도==null){
    return { A, B, delta:null, 유형:"미결", 설명:"전기음성도가 정의되지 않아 판정 보류(미결).", 금속결합:false };
  }
  const d = Math.round(Math.abs(A.전기음성도 - B.전기음성도)*1000)/1000;
  const 금속결합 = 금속인가(A) && 금속인가(B);
  let 유형, 설명;
  if(금속결합){ 유형="금속결합"; 설명="두 금속의 자유전자 바다 — ΔEN 구간 밖의 특수 교류."; }
  else { const s = 구간.find(s=> d>=s.하한 && d<s.상한) || 구간[구간.length-1]; 유형=s.유형; 설명=s.설명; }
  const 이온율 = Math.round((1 - Math.exp(-0.25*d*d))*1000)/10; // Pauling 근사(%)
  return { A, B, delta:d, 유형, 설명, 금속결합, 이온율,
    더큰쪽: A.전기음성도>=B.전기음성도 ? A.기호 : B.기호 };
}

// 흔히 결합하는 원소(의미 있는 쌍만): EN 보유 & (Z≤56 또는 상용 중금속)
export const 결합원소 = Object.values(원소맵)
  .filter(e=> e.전기음성도!=null && (e.z<=56 || [74,78,79,80,82,83].includes(e.z)))
  .sort((a,b)=>a.z-b.z);

export function 쌍들(){
  const xs = 결합원소, out=[];
  for(let i=0;i<xs.length;i++) for(let j=i+1;j<xs.length;j++)
    out.push({ slug:`${xs[i].기호}-${xs[j].기호}`, a:xs[i].기호, b:xs[j].기호 });
  return out;
}
