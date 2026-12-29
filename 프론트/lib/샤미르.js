// 샤미르 키 공유 (GF256) — 백엔드 금고(금고.js)와 같은 스킴을 브라우저로. 비밀을 조각내 k개로만 복원.
function 곱(a, b) { let p = 0; for (let i = 0; i < 8; i++) { if (b & 1) p ^= a; const hi = a & 0x80; a = (a << 1) & 0xff; if (hi) a ^= 0x1b; b >>= 1; } return p & 0xff; }
function 역(a) { let r = 1; for (let i = 0; i < 254; i++) r = 곱(r, a); return r; }
export function 나눔(비밀, k, n) {
  const shares = Array.from({ length: n }, (_, i) => { const s = new Uint8Array(비밀.length + 1); s[0] = i + 1; return s; });
  for (let b = 0; b < 비밀.length; b++) {
    const coef = [비밀[b]]; for (let i = 1; i < k; i++) coef.push(Math.floor(Math.random() * 256));
    for (const s of shares) { let x = s[0], y = 0, xp = 1; for (let i = 0; i < k; i++) { y ^= 곱(coef[i], xp); xp = 곱(xp, x); } s[b + 1] = y; }
  }
  return shares;
}
export function 복원(shares) {
  const len = shares[0].length - 1, out = new Uint8Array(len), m = shares.length;
  for (let b = 0; b < len; b++) { let acc = 0;
    for (let i = 0; i < m; i++) { const xi = shares[i][0], yi = shares[i][b + 1]; let num = 1, den = 1;
      for (let j = 0; j < m; j++) if (j !== i) { const xj = shares[j][0]; num = 곱(num, xj); den = 곱(den, xi ^ xj); }
      acc ^= 곱(yi, 곱(num, 역(den))); }
    out[b] = acc; }
  return out;
}
export const hex = (u8) => [...u8].map((x) => x.toString(16).padStart(2, "0")).join("");
