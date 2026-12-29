#!/usr/bin/env node
// 금고 (Node.js) — 주열쇠를 통째로 두지 않는다. 샤미르 k-of-n 조각으로 나눠(키 공유) 파일에 보관하고,
//   서명할 때만 조각 k 개를 모아 되살린다. 서버를 통째로 가져가도 조각 없이는 못 연다 (보안/금고.py 스킴을 Node 로).
//   저장은 XML 파일(DB 없음). CLI: 초기화 | 서명 <문자열> | 나눔 <hex> <k> <n>
"use strict";
const fs = require("fs"), path = require("path"), crypto = require("crypto");
const 뿌리 = __dirname, 조각폴더 = path.join(뿌리, "조각"), 설정 = path.join(뿌리, "금고.xml");

// ── GF(256), AES 기약다항식 0x11b (Java 비밀나눔.java 와 동일) ──
function 곱(a, b) { let p = 0; for (let i = 0; i < 8; i++) { if (b & 1) p ^= a; const hi = a & 0x80; a = (a << 1) & 0xff; if (hi) a ^= 0x1b; b >>= 1; } return p & 0xff; }
function 역(a) { let r = 1; for (let i = 0; i < 254; i++) r = 곱(r, a); return r; }
function 나눔(secret, k, n) {
  const shares = Array.from({ length: n }, (_, i) => Buffer.alloc(secret.length + 1).fill(0, 0, 1).map((v, j) => j === 0 ? i + 1 : v));
  for (let b = 0; b < secret.length; b++) {
    const coef = [secret[b]]; for (let i = 1; i < k; i++) coef.push(crypto.randomInt(256));
    for (const s of shares) { let x = s[0], y = 0, xp = 1; for (let i = 0; i < k; i++) { y ^= 곱(coef[i], xp); xp = 곱(xp, x); } s[b + 1] = y; }
  }
  return shares;
}
function 복원(shares) {
  const len = shares[0].length - 1, out = Buffer.alloc(len), m = shares.length;
  for (let b = 0; b < len; b++) { let acc = 0;
    for (let i = 0; i < m; i++) { const xi = shares[i][0], yi = shares[i][b + 1]; let num = 1, den = 1;
      for (let j = 0; j < m; j++) if (j !== i) { const xj = shares[j][0]; num = 곱(num, xj); den = 곱(den, xi ^ xj); }
      acc ^= 곱(yi, 곱(num, 역(den))); }
    out[b] = acc; }
  return out;
}

function 초기화() {
  fs.mkdirSync(조각폴더, { recursive: true });
  const key = crypto.randomBytes(32), [k, n] = [3, 5], shares = 나눔(key, k, n);
  shares.forEach((s, i) => fs.writeFileSync(path.join(조각폴더, `조각${i + 1}.hex`), s.toString("hex")));
  // 설정은 XML 로 (키는 저장하지 않는다 — 조각만)
  fs.writeFileSync(설정, `<금고 k="${k}" n="${n}" 만든때="${Date.now()}">\n  <설명>주열쇠는 저장하지 않음. 조각 ${n}개 중 ${k}개로 되살림.</설명>\n</금고>\n`);
  return { k, n };
}
function 설정읽기() { const x = fs.readFileSync(설정, "utf8"); const k = +(/k="(\d+)"/.exec(x)[1]); return k; }
function 되살림() { const k = 설정읽기(); const picks = []; for (let i = 1; i <= k; i++) picks.push(Buffer.from(fs.readFileSync(path.join(조각폴더, `조각${i}.hex`), "utf8"), "hex")); return 복원(picks); }
function 서명(data) { return crypto.createHmac("sha256", 되살림()).update(data, "utf8").digest("hex"); }

if (require.main === module) {
  const [cmd, ...a] = process.argv.slice(2);
  if (cmd === "초기화") { const r = 초기화(); process.stdout.write(JSON.stringify(r)); }
  else if (cmd === "서명") { if (!fs.existsSync(설정)) 초기화(); process.stdout.write(서명(a[0] || "")); }
  else if (cmd === "나눔") { const s = 나눔(Buffer.from(a[0], "hex"), +a[1], +a[2]); process.stdout.write(JSON.stringify(s.map(x => x.toString("hex")))); }
  else if (cmd === "복원") { const shares = JSON.parse(a[0]).map(h => Buffer.from(h, "hex")); process.stdout.write(복원(shares).toString("hex")); }
  else { process.stderr.write("사용: 초기화 | 서명 <문자열> | 나눔 <hex> <k> <n> | 복원 <조각hex배열>\n"); process.exit(2); }
}
module.exports = { 나눔, 복원, 서명, 초기화, 곱 };
