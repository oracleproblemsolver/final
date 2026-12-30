// 화면 묶기: node pack-web.mjs <web 폴더>. 서로 거의 같은 결합 판정 화면(1,711개)을 첫 원소마다 한 뭉치로 눌러 꾸러미를 줄인다. index.mjs 의 page() 가 푼다.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
const W = process.argv[2], D = W + '/bond', out = W + '/_pack'; fs.mkdirSync(out, { recursive: true });
const groups = new Map();
for (const d of fs.readdirSync(D, { withFileTypes: true })) {
  if (!d.isDirectory()) continue; const m = /^([A-Za-z]+)-[A-Za-z]+$/.exec(d.name); if (!m) continue; const g = groups.get(m[1]) || {}; groups.set(m[1], g);
  for (const f of fs.readdirSync(path.join(D, d.name))) g[`/bond/${d.name}/${f}`] = fs.readFileSync(path.join(D, d.name, f), 'utf8');
}
for (const [k, g] of groups) { const b = Buffer.from(JSON.stringify(g)); fs.writeFileSync(`${out}/bond-${k}.br`, zlib.brotliCompressSync(b, { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 9, [zlib.constants.BROTLI_PARAM_LGWIN]: 24, [zlib.constants.BROTLI_PARAM_SIZE_HINT]: b.length } })); }
for (const g of groups.values()) for (const p of Object.keys(g)) fs.rmSync(path.dirname(W + p), { recursive: true, force: true });
for (const f of fs.existsSync(W + '/py') ? fs.readdirSync(W + '/py') : []) if (fs.existsSync(`${W}/py/${f}.gz`)) fs.rmSync(`${W}/py/${f}`);   // 눌러 둔 것만 싣는다
console.log('packed', groups.size, 'groups');
