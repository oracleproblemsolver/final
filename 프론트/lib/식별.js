// 식별 — 번호 하나로 계좌를 구별. 백엔드 식별.java 를 브라우저로 포팅.
//  Merkle 포함증명(확인은 싸다. 위조가 어려운 까닭은 SHA-256) + 곡선점(BSD 해석: y²=x³+7 mod p).
import { sha256hex } from "@/lib/sha256";
export { 루트, 경로, 확인 } from "@/lib/머클";

export function 새번호() {
  const b = crypto.getRandomValues(new Uint8Array(5));
  return "CH-판정-" + [...b].map((x) => x.toString(16).padStart(2, "0").toUpperCase()).join("");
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
