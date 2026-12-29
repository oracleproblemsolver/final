// Runs the unmodified Java server inside Lambda; ledger XML and vault shares persist in DynamoDB.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import { normalize } from 'node:path';
import net from 'node:net';
import zlib from 'node:zlib';
import { createRequire } from 'node:module';
const { DynamoDBClient, GetItemCommand, PutItemCommand, UpdateItemCommand } = await import(process.env.DDB_MODULE || '@aws-sdk/client-dynamodb');
const db = new DynamoDBClient({}), T = process.env.TABLE, ROOT = process.env.APP_ROOT || '/var/task', W = process.env.WORK || '/tmp/bank';
const PORT = 8099, DATA = W + '/금융/data', FILES = ['장부.xml', '수익.xml', '로그인제한.xml', '예금전표.xml', '직판.xml'], VAULT = W + '/vault';
const MAX_GBS = 300000, MAX_REQ = 800000, GB = (+process.env.AWS_LAMBDA_FUNCTION_MEMORY_SIZE || 1024) / 1024;
let child = null, ver = -1, saved = '', vaultReady = false, pend = { n: 0, ms: 0 }, lastFlush = 0;

const readAll = () => JSON.stringify(Object.fromEntries(FILES.filter(f => fs.existsSync(DATA + '/' + f)).map(f => [f, fs.readFileSync(DATA + '/' + f, 'utf8')])));
const parse = s => s.startsWith('{') ? JSON.parse(s) : { '장부.xml': s };   // the first deployment stored the ledger alone
async function vault() {
  if (vaultReady) return;
  fs.mkdirSync(VAULT + '/조각', { recursive: true });
  fs.copyFileSync(ROOT + '/vault.js', VAULT + '/vault.js');
  const files = ['금고.xml', ...[1, 2, 3, 4, 5].map(i => `조각/조각${i}.hex`)];
  const get = async () => (await db.send(new GetItemCommand({ TableName: T, Key: { pk: { S: 'vault' } }, ConsistentRead: true }))).Item;
  let it = await get();
  if (!it) {
    createRequire(import.meta.url)(VAULT + '/vault.js').초기화();
    const body = JSON.stringify(Object.fromEntries(files.map(f => [f, fs.readFileSync(VAULT + '/' + f, 'utf8')])));
    try { await db.send(new PutItemCommand({ TableName: T, Item: { pk: { S: 'vault' }, body: { S: body } }, ConditionExpression: 'attribute_not_exists(pk)' })); }
    catch (e) { if (e.name !== 'ConditionalCheckFailedException') throw e; }
    it = await get();
  }
  for (const [f, v] of Object.entries(JSON.parse(it.body.S))) fs.writeFileSync(VAULT + '/' + f, v);
  vaultReady = true;
}
async function stop() {
  const c = child; child = null; ver = -1;
  if (c && c.exitCode === null && c.signalCode === null) await new Promise(r => { c.once('exit', r); c.kill('SIGKILL'); });
}
const java = (args, out) => spawn(ROOT + '/jre/bin/java', ['-Xmx96m', '-XX:+UseSerialGC', '-XX:TieredStopAtLevel=1', '-Dsun.jnu.encoding=UTF-8', ...args],
    { cwd: W, stdio: ['ignore', out, 'inherit'], env: { PATH: process.env.PATH, LD_LIBRARY_PATH: process.env.LD_LIBRARY_PATH || '', LC_ALL: 'C.UTF-8', LANG: 'C.UTF-8',
      '판정틀_바인드': '127.0.0.1', '판정틀_금고': VAULT + '/vault.js', '판정틀_오라클': ROOT + '/oracle-verifier' } });
async function start() {
  const c = java(['-jar', ROOT + '/bank.jar', String(PORT)], 'ignore');
  child = c; c.once('exit', () => { if (child === c) { child = null; ver = -1; } });
  for (let i = 0; i < 400; i++) {
    if (child !== c) throw new Error('java exited');
    if (await new Promise(r => { const s = net.connect(PORT, '127.0.0.1', () => { s.destroy(); r(true); }); s.on('error', () => r(false)); })) return;
    await new Promise(r => setTimeout(r, 25));
  }
  throw new Error('java start timeout');
}
async function sync() {
  await vault();
  const it = (await db.send(new GetItemCommand({ TableName: T, Key: { pk: { S: 'state' } }, ConsistentRead: true }))).Item;
  const v = it ? +it.ver.N : 0;
  if (child && v === ver) return;
  await stop();
  fs.mkdirSync(DATA, { recursive: true });
  for (const f of FILES) fs.rmSync(DATA + '/' + f, { force: true });
  if (it) for (const [f, x] of Object.entries(parse(zlib.gunzipSync(Buffer.from(it.gz.B)).toString('utf8')))) if (FILES.includes(f)) fs.writeFileSync(DATA + '/' + f, x);
  saved = readAll(); await start(); ver = v;
}
// true = stored (or unchanged), false = another instance stored first
async function commit() {
  const x = readAll(); if (x === saved) return true;
  try {
    await db.send(new PutItemCommand({ TableName: T, Item: { pk: { S: 'state' }, ver: { N: String(ver + 1) }, gz: { B: zlib.gzipSync(x) } },
      ConditionExpression: 'attribute_not_exists(pk) OR ver = :v', ExpressionAttributeValues: { ':v': { N: String(ver) } } }));
    ver++; saved = x; return true;
  } catch (e) { await stop(); if (e.name === 'ConditionalCheckFailedException') return false; throw e; }
}
const call = (method, path, auth, body, ip, host) => new Promise((ok, no) => {
  const h = { 'Content-Length': Buffer.byteLength(body) }; if (auth) h.Authorization = auth; if (ip) h['X-Real-IP'] = ip; if (host) h['X-Public-Host'] = host;
  const q = http.request({ host: '127.0.0.1', port: PORT, method, path, headers: h, agent: false, timeout: 15000 }, r => {
    const b = []; r.on('data', d => b.push(d)); r.on('end', () => ok({ statusCode: r.statusCode, headers: r.headers, body: Buffer.concat(b).toString('utf8') })); r.on('error', no); });
  q.on('timeout', () => q.destroy(new Error('timeout'))); q.on('error', no); q.end(body);
});
// Free-tier guard: past the monthly budget the function sets its own concurrency to 0.
async function meter(ms) {
  pend.n++; pend.ms += ms;
  if (pend.n < 20 && Date.now() - lastFlush < 60000) return;
  const p = pend; pend = { n: 0, ms: 0 }; lastFlush = Date.now();
  try {
    const r = await db.send(new UpdateItemCommand({ TableName: T, Key: { pk: { S: 'usage#' + new Date().toISOString().slice(0, 7) } }, UpdateExpression: 'ADD n :n, ms :m',
      ExpressionAttributeValues: { ':n': { N: String(p.n) }, ':m': { N: String(Math.ceil(p.ms)) } }, ReturnValues: 'ALL_NEW' }));
    if (+r.Attributes.n.N > MAX_REQ || +r.Attributes.ms.N / 1000 * GB > MAX_GBS) {
      const { LambdaClient, PutFunctionConcurrencyCommand } = await import('@aws-sdk/client-lambda');
      await new LambdaClient({}).send(new PutFunctionConcurrencyCommand({ FunctionName: process.env.AWS_LAMBDA_FUNCTION_NAME, ReservedConcurrentExecutions: 0 }));
    }
  } catch (e) { pend.n += p.n; pend.ms += p.ms; console.error('meter', e.name); }
}
const J = { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' };
const err = (c, m) => ({ statusCode: c, headers: J, body: JSON.stringify({ 성공: 'false', 말: m }) });
// The static front end (프론트/out) ships inside the package and never starts Java.
const WEB = ROOT + '/web', TYPE = { html: 'text/html', css: 'text/css', js: 'text/javascript', txt: 'text/plain', json: 'application/json', svg: 'image/svg+xml' };
function file(ev, p, cache, statusCode = 200) {
  const raw = fs.readFileSync(p), zip = raw.length > 1024 && /\bgzip\b/.test(ev.headers?.['accept-encoding'] || '');
  return { statusCode, headers: { 'Content-Type': (TYPE[p.split('.').pop()] || 'application/octet-stream') + '; charset=utf-8', 'Cache-Control': cache, Vary: 'Accept-Encoding', 'Referrer-Policy': 'same-origin', 'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY', ...(zip && { 'Content-Encoding': 'gzip' }) }, isBase64Encoded: true, body: (zip ? zlib.gzipSync(raw) : raw).toString('base64') };
}
function site(ev, path) {
  const p = normalize(WEB + path), is = f => fs.statSync(f, { throwIfNoEntry: false })?.isFile();
  if (p.startsWith(WEB + '/') && !p.includes('\0')) {
    if (path.endsWith('/') && is(p + 'index.html')) return file(ev, p + 'index.html', 'public, max-age=300');
    if (is(p)) return file(ev, p, path.startsWith('/_next/static/') ? 'public, max-age=31536000, immutable' : 'public, max-age=300');
    if (is(p + '/index.html')) return { statusCode: 308, headers: { Location: encodeURI(path) + '/' }, body: '' };
  }
  return file(ev, WEB + '/404.html', 'no-store', 404);
}
async function route(ev) {
  const method = ev.requestContext?.http?.method || 'GET';
  let path; try { path = decodeURI(ev.rawPath || '/'); } catch { return err(400, '잘못된 주소'); }
  const get = method === 'GET' || method === 'HEAD';
  if (get && /^\/buy\/(p-[0-9a-f]{16}|done)$/.test(path)) return file(ev, ROOT + '/buy.html', 'no-store');
  if (get && path === '/pay') return { statusCode: 302, headers: { Location: '/sell/' }, body: '' };
  if (get && !path.startsWith('/api')) return site(ev, path);
  if (path === '/hook/payapp') { if (method !== 'POST') return err(405, 'POST'); path = '/api/페이앱통보'; }
  else if (!/^\/api\/(개설|로그인|나|예금|출금|현금결제|크레딧결제|상환|환율|무결성|판매자등록|상품등록|상품내림|상품보기|주문|주문상태|판매내역)$/.test(path))
    return path === '/api' || path === '/api/' ? { statusCode: 200, headers: { 'Content-Type': 'text/plain; charset=utf-8' }, body: '판정뱅크 백엔드 가동 중. /api/환율 · /api/무결성 등으로 호출하세요.\n' } : err(404, '없는 주소');
  if (method === 'OPTIONS') return { statusCode: 204, headers: { ...J, 'Access-Control-Allow-Headers': 'Authorization,Content-Type', 'Access-Control-Allow-Methods': 'GET,POST,OPTIONS' }, body: '' };
  const body = ev.isBase64Encoded ? Buffer.from(ev.body || '', 'base64').toString('utf8') : ev.body || '';
  if (body.length > 16384) return err(413, '요청이 너무 큼');
  for (let i = 0; i < 4; i++) {
    await sync();
    let r; try { r = await call(method, encodeURI(path), ev.headers?.authorization, body, ev.requestContext?.http?.sourceIp, ev.requestContext?.domainName); } catch (e) { await stop(); throw e; }
    if (await commit()) return { statusCode: r.statusCode, headers: Object.fromEntries(Object.entries(r.headers).filter(([k]) => /^(content-type|access-control-)/.test(k))), body: r.body };
  }
  return err(503, '잠시 뒤 다시 시도');
}
// Owner tools: only a direct IAM-signed invoke has no requestContext; the public URL always adds one.
async function owner({ cmd, args = [] }) {
  const cls = { voucher: '전표발행', revenue: '수익조회', sales: '매출조회' }[cmd]; if (!cls) return '모르는 명령';
  await sync();
  const c = java(['-cp', ROOT + '/bank.jar', 'com.pangjeong.finance.' + cls, ...args.map(String)], 'pipe'); let o = ''; c.stdout.on('data', d => o += d);
  await new Promise(r => c.once('close', r)); return o.trim();
}
export const handler = async ev => {
  if (!ev.requestContext) return owner(ev);
  const t = Date.now(); let r;
  try { r = await route(ev); } catch (e) { console.error(e.name, e.message); r = err(503, '잠시 뒤 다시 시도'); }
  await meter(Date.now() - t); return r;
};
export const _test = { stop };
