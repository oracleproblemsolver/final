// 식별 — 개인정보 없이 번호계좌를 구별. 백엔드 식별.java 를 브라우저로 포팅.
//  Merkle 포함증명(P-NP 해석: 확인은 싸고 위조는 어렵다) + 곡선점(BSD 해석: y²=x³+7 mod p).
import { sha256hex } from "@/lib/sha256";

export function 새번호() {
  const b = crypto.getRandomValues(new Uint8Array(5));
  return "CH-판정-" + [...b].map((x) => x.toString(16).padStart(2, "0").toUpperCase()).join("");
}
const 잎 = (id) => sha256hex("잎|" + id);
const 마디 = (a, b) => sha256hex(a + "|" + b);

export function 루트(ids) {
  if (!ids.length) return sha256hex("빈장부");
  let 층 = [...ids].sort().map(잎);
  while (층.length > 1) {
    const 다음 = [];
    for (let i = 0; i < 층.length; i += 2) 다음.push(마디(층[i], i + 1 < 층.length ? 층[i + 1] : 층[i]));
    층 = 다음;
  }
  return 층[0];
}
export function 경로(ids, 대상) {
  const 정렬 = [...ids].sort(); let idx = 정렬.indexOf(대상); const 길 = [];
  if (idx < 0) return 길;
  let 층 = 정렬.map(잎);
  while (층.length > 1) {
    const 다음 = [];
    for (let i = 0; i < 층.length; i += 2) 다음.push(마디(층[i], i + 1 < 층.length ? 층[i + 1] : 층[i]));
    const 형제 = idx % 2 === 0 ? Math.min(idx + 1, 층.length - 1) : idx - 1;
    길.push([층[형제], idx % 2 === 0]); idx = idx >> 1; 층 = 다음;
  }
  return 길;
}
export function 확인(대상, 길, 루트값) {
  let 누적 = 잎(대상);
  for (const [형제, 내가왼쪽] of 길) 누적 = 내가왼쪽 ? 마디(누적, 형제) : 마디(형제, 누적);
  return 누적 === 루트값;
}

// 곡선점 (BigInt) : y² = x³ + 7 (mod P), P = 2^31-1 (≡3 mod 4)
const P = 2147483647n;
const mod = (a) => ((a % P) + P) % P;
function 거듭(a, e) { let r = 1n; a = mod(a); while (e > 0n) { if (e & 1n) r = mod(r * a); a = mod(a * a); e >>= 1n; } return r; }
export function 곡선점(id) {
  const h = sha256hex("곡선|" + id);
  let x = mod(BigInt("0x" + h.slice(0, 12)));
  for (let t = 0n; t < 1024n; t++) {
    const xx = mod(x + t), rhs = mod(xx * xx % P * xx + 7n);
    if (거듭(rhs, (P - 1n) / 2n) === 1n) {
      const y = 거듭(rhs, (P + 1n) / 4n);
      if (mod(y * y) === rhs) { const yy = y < P - y ? y : P - y; return [xx.toString(), yy.toString()]; }
    }
  }
  return [x.toString(), "-1"];
}
