// Runs the unmodified Java server inside Lambda; ledger XML persists in DynamoDB, locked with a key that is never stored whole.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import { normalize } from 'node:path';
import net from 'node:net';
import zlib from 'node:zlib';
import { createCipheriv, createDecipheriv, createHash, createHmac, hkdfSync, randomBytes } from 'node:crypto';
import { Worker } from 'node:worker_threads';
import { createRequire } from 'node:module';
const { DynamoDBClient, GetItemCommand, PutItemCommand, TransactWriteItemsCommand, UpdateItemCommand } = await import(process.env.DDB_MODULE || '@aws-sdk/client-dynamodb');
const db = new DynamoDBClient({}), T = process.env.TABLE, ROOT = process.env.APP_ROOT || '/var/task', W = process.env.WORK || '/tmp/bank';
const PORT = 8099, DATA = W + '/금융/data', FILES = ['장부.xml', '수익.xml', '로그인제한.xml', '예금전표.xml', '직판.xml', '구독.xml', '횟수제한.xml', '경매장.xml'], BOARD = '게시판.xml', VAULT = W + '/vault';
const MAX_GBS = 300000, MAX_REQ = 800000, GB = (+process.env.AWS_LAMBDA_FUNCTION_MEMORY_SIZE || 1024) / 1024;
let child = null, ver = -1, saved = '', board = { v: 0, x: '' }, vaultReady = false, lock = null, mustLock = false, pend = { n: 0, ms: 0 }, lastFlush = 0;

const readAll = () => JSON.stringify(Object.fromEntries(FILES.filter(f => fs.existsSync(DATA + '/' + f)).map(f => [f, fs.readFileSync(DATA + '/' + f, 'utf8')])));
const readBoard = () => fs.existsSync(DATA + '/' + BOARD) ? fs.readFileSync(DATA + '/' + BOARD, 'utf8') : '';
const parse = s => s.startsWith('{') ? JSON.parse(s) : { '장부.xml': s };   // the first deployment stored the ledger alone
// The master key is split 3-of-5 (key-split.mjs). Three shares sit in three AWS services that a leak would have to hit separately: this table,
// SSM Parameter Store and this function's own settings. The owner keeps the other two offline. Fewer than three say nothing about the key.
async function gather() {
  const [gen, mine, locked] = process.env.KEYSHARE.split(':'); if (!/^[0-9a-f]{12}$/.test(gen)) throw new Error('key share setting');
  const { SSMClient, GetParameterCommand } = await import(process.env.SSM_MODULE || '@aws-sdk/client-ssm');
  const [d, p] = await Promise.all([db.send(new GetItemCommand({ TableName: T, Key: { pk: { S: 'keyshare#' + gen } }, ConsistentRead: true })), new SSMClient({}).send(new GetParameterCommand({ Name: `/${T}/keyshare/${gen}`, WithDecryption: true }))]);
  const shares = [d.Item?.share.S, p.Parameter?.Value, mine]; if (shares.some(s => !/^[0-9a-f]{66}$/.test(s || ''))) throw new Error('key share missing');
  const key = createRequire(import.meta.url)(ROOT + '/vault.js').복원(shares.map(s => Buffer.from(s, 'hex')));
  if (createHmac('sha256', key).update('지문').digest('hex').slice(0, 24) !== d.Item.fp.S) throw new Error('key shares do not match');
  shares.forEach((s, i) => fs.writeFileSync(`${VAULT}/조각/조각${i + 1}.hex`, s, { mode: 0o600 })); fs.writeFileSync(VAULT + '/금고.xml', '<금고 k="3" n="5"/>\n');
  lock = Buffer.from(hkdfSync('sha256', key, '', 'ledger-v1', 32)); key.fill(0); mustLock = locked === '1';
}
// Ledger and board are locked with AES-256-GCM; the item name and version are bound in, so a swapped or edited item does not open.
const LOCKED = Buffer.from('PJL1');
function seal(name, v, text) {
  const z = zlib.gzipSync(text); if (!lock) return z;
  const iv = randomBytes(12), c = createCipheriv('aes-256-gcm', lock, iv); c.setAAD(Buffer.from(name + '|' + v)); const x = Buffer.concat([c.update(z), c.final()]); return Buffer.concat([LOCKED, iv, c.getAuthTag(), x]);
}
function unseal(name, v, bytes) {
  let b = Buffer.from(bytes);
  if (b.subarray(0, 4).equals(LOCKED)) { if (!lock) throw new Error('ledger is locked and the key is missing'); const d = createDecipheriv('aes-256-gcm', lock, b.subarray(4, 16), { authTagLength: 16 }); d.setAAD(Buffer.from(name + '|' + v)); d.setAuthTag(b.subarray(16, 32)); b = Buffer.concat([d.update(b.subarray(32)), d.final()]); }
  else if (mustLock) throw new Error('unlocked ledger refused');
  return zlib.gunzipSync(b).toString('utf8');
}
async function vault() {
  if (vaultReady) return;
  fs.mkdirSync(VAULT + '/조각', { recursive: true, mode: 0o700 });
  fs.copyFileSync(ROOT + '/vault.js', VAULT + '/vault.js');
  if (process.env.KEYSHARE) { await gather(); vaultReady = true; return; }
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
// The chain inside the ledger shows edits, but not a whole older ledger put back in place. So the newest version and its last chain hash are
// also noted outside the database, in SSM. An older ledger, or one whose chain does not contain that hash, stops credit trades and refunds.
const MARK = `/${T}/anchor`, STOP = /^\/api\/(크레딧|경매(올리기|수락|입찰|현금|일|판단)|수수료현금|환불|글응원)/; let ssm = null, markOff = 0, marked = '', markAt = 0, alarm = false;
const tip = text => { const g = parse(text)['구독.xml'] || '', b = /<사슬 바탕번호="(\d+)" 바탕해시="([0-9a-f]{64})"/.exec(g); return b && new Map([[+b[1], b[2]], ...[...g.matchAll(/<사슬마디 번호="(\d+)" 해시="([0-9a-f]{64})"/g)].map(m => [+m[1], m[2]])]); };
async function mark(value) {   // no value: read. undefined = cannot tell, '' = nothing noted yet
  if (Date.now() < markOff) return; const c = new AbortController(), t = setTimeout(() => c.abort(), 2000);
  try {
    const { SSMClient, GetParameterCommand, PutParameterCommand } = await import(process.env.SSM_MODULE || '@aws-sdk/client-ssm'); ssm ??= new SSMClient({ maxAttempts: 1 });
    if (value === undefined) return (await ssm.send(new GetParameterCommand({ Name: MARK }), { abortSignal: c.signal })).Parameter.Value;
    await ssm.send(new PutParameterCommand({ Name: MARK, Value: value, Type: 'String', Overwrite: true }), { abortSignal: c.signal }); marked = value; markAt = Date.now(); return value;
  } catch (e) { if (value === undefined && e.name === 'ParameterNotFound') return ''; if (!/Throttl|TooMany|Abort|Timeout/.test(e.name)) { markOff = Date.now() + 600000; marked = ''; } return; } finally { clearTimeout(t); }
}
async function note(v, text, force = false) {
  const t = tip(text); if (!t || alarm && !force) return; const n = Math.max(...t.keys()), now = `${v}:${n}:${t.get(n)}`;
  if (force || marked.split(':').slice(1).join() !== now.split(':').slice(1).join() || Date.now() - markAt > 60000) await mark(now);
}
const outside = () => alarm ? '어긋남' : marked && Date.now() >= markOff ? '맞음' : '꺼짐';
const java = (args, out) => spawn(ROOT + '/jre/bin/java', ['-Xmx96m', '-XX:+UseSerialGC', '-XX:TieredStopAtLevel=1', '-Dsun.jnu.encoding=UTF-8', ...args],
    { cwd: W, stdio: ['ignore', out, 'inherit'], env: { PATH: process.env.PATH, LD_LIBRARY_PATH: process.env.LD_LIBRARY_PATH || '', LC_ALL: 'C.UTF-8', LANG: 'C.UTF-8',
      '판정틀_바인드': '127.0.0.1', '판정틀_금고': VAULT + '/vault.js', '판정틀_오라클': ROOT + '/oracle-verifier', ...(process.env.OPERATOR && { '판정틀_운영계좌': process.env.OPERATOR }), ...(process.env.TRADE === '1' && { '판정틀_거래허가': '1' }), ...(process.env.CASHTRADE === '1' && { '판정틀_현금거래': '1' }) } });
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
// The board lives in its own item, so everyday ledger writes stay small. Both items change in one transaction.
async function sync(tries = 3) {
  await vault();
  const it = (await db.send(new GetItemCommand({ TableName: T, Key: { pk: { S: 'state' } }, ConsistentRead: true }))).Item;
  const v = it ? +it.ver.N : 0;
  if (child && v === ver) return;
  const seen = await mark(), [mv, mn, mh] = (seen || '').split(':'); if (seen) { marked = seen; if (+mv > v) { const again = +((await db.send(new GetItemCommand({ TableName: T, Key: { pk: { S: 'state' } }, ConsistentRead: true }))).Item?.ver.N || 0); if (again !== v && tries > 1) return sync(tries - 1); } }
  const bv = +(it?.bver?.N || 0); let b = board;
  if (bv !== b.v) {
    if (!bv) b = { v: 0, x: '' };
    else { const r = (await db.send(new GetItemCommand({ TableName: T, Key: { pk: { S: 'board' } }, ConsistentRead: true }))).Item; if (+r?.ver.N !== bv) { if (tries > 1) return sync(tries - 1); throw new Error('board version'); } b = { v: bv, x: unseal('board', bv, r.gz.B) }; }
  }
  await stop(); board = b;
  fs.mkdirSync(DATA, { recursive: true });
  for (const f of [...FILES, BOARD]) fs.rmSync(DATA + '/' + f, { force: true });
  if (b.x) fs.writeFileSync(DATA + '/' + BOARD, b.x);
  if (it) for (const [f, x] of Object.entries(parse(unseal('state', v, it.gz.B)))) if (FILES.includes(f)) fs.writeFileSync(DATA + '/' + f, x);
  saved = readAll(); const t = tip(saved), was = alarm; if (seen) alarm = +mv > v || !t || +mn > Math.max(...t.keys()) || t.has(+mn) && t.get(+mn) !== mh;
  if (alarm && !was) console.error('ledger does not match the outside note'); await start(); ver = v; if (seen === '') await note(v, saved);
}
// true = stored (or unchanged), false = another instance stored first
async function commit(all = false) {
  const x = readAll(), bx = readBoard(), nb = bx !== board.x || all && !!bx; if (x === saved && !nb && !all) return true;
  const bv = board.v + (nb ? 1 : 0), put = { TableName: T, Item: { pk: { S: 'state' }, ver: { N: String(ver + 1) }, bver: { N: String(bv) }, gz: { B: seal('state', ver + 1, x) } },
      ConditionExpression: 'attribute_not_exists(pk) OR ver = :v', ExpressionAttributeValues: { ':v': { N: String(ver) } } };
  try {
    await db.send(nb ? new TransactWriteItemsCommand({ TransactItems: [{ Put: put }, { Put: { TableName: T, Item: { pk: { S: 'board' }, ver: { N: String(bv) }, gz: { B: seal('board', bv, bx) } } } }] }) : new PutItemCommand(put));
    ver++; saved = x; board = { v: bv, x: bx }; if (nb) lists.clear(); await note(ver, x); return true;
  } catch (e) { await stop(); if (['ConditionalCheckFailedException', 'TransactionConflictException'].includes(e.name) || e.name === 'TransactionCanceledException' && e.CancellationReasons?.some(r => /ConditionalCheckFailed|TransactionConflict/.test(r.Code))) return false; throw e; }
}
const call = (method, path, auth, body, ip, host, ai) => new Promise((ok, no) => {
  const h = { 'Content-Length': Buffer.byteLength(body) }; if (auth) h.Authorization = auth; if (ip) h['X-Real-IP'] = ip; if (host) h['X-Public-Host'] = host; if (ai) h['X-AI'] = String(ai);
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
// Trades whose rule score is unclear are shown to a small model on Amazon Bedrock, reached with this function's own role (no key).
// It gets numbers only, never names or account numbers, and can only raise suspicion. If it fails, the rules decide alone.
const AI_MODELS = ['amazon.nova-micro-v1:0', 'apac.amazon.nova-micro-v1:0', 'global.amazon.nova-2-lite-v1:0'], AI_MONTH = 1000, SCREEN = { '/api/크레딧보내기': 1, '/api/크레딧상품사기': 1, '/api/글응원': 1, '/api/경매수락': 1, '/api/경매입찰': 1, '/api/경매현금': 1 };
let bedrock = null, aiModel = 0, aiOff = 0;
async function askAI(facts) {
  const { BedrockRuntimeClient, ConverseCommand } = await import(process.env.AI_MODULE || '@aws-sdk/client-bedrock-runtime'); bedrock ??= new BedrockRuntimeClient({ maxAttempts: 1 });
  const text = 'You review trades of prepaid credits between members of a small website. Colluding accounts may pass credits around to turn card payments into cash (wash trading, circular transfers, several accounts run by one person). Ordinary trades between friends or repeat customers are fine.\nRate how suspicious this trade is from 0 (ordinary) to 100 (almost surely collusion). Answer with JSON only: {"score": <integer>}\nTrade facts: ' + facts;
  for (let i = aiModel; i < AI_MODELS.length; i++) {
    const c = new AbortController(), t = setTimeout(() => c.abort(), 4000);
    try {
      const r = await bedrock.send(new ConverseCommand({ modelId: AI_MODELS[i], messages: [{ role: 'user', content: [{ text }] }], inferenceConfig: { maxTokens: 60, temperature: 0 } }), { abortSignal: c.signal });
      aiModel = i; const m = /"score"\s*:\s*(\d{1,3})\b/.exec((r.output?.message?.content || []).map(x => x.text || '').join('')); if (!m || +m[1] > 100) throw new Error('unreadable answer'); return +m[1];
    } catch (e) { if (!/AccessDenied|Validation|ResourceNotFound/.test(e.name) || i === AI_MODELS.length - 1) throw e; } finally { clearTimeout(t); }
  }
}
async function screen(path, auth, body, ip) {
  if (!process.env.OPERATOR || process.env.TRADE !== '1' || Date.now() < aiOff) return 0;
  try {
    let q; try { q = JSON.parse(body); } catch { return 0; } if (!q || typeof q !== 'object') return 0;
    await sync(); const r = await call('POST', encodeURI('/api/거래살핌'), auth, JSON.stringify({ 번호: String(q.번호 ?? ''), 받는: String(q.받는 ?? ''), 상품번호: String(q.상품번호 ?? ''), 값: Math.floor(+q.값) || 0, 일: path.slice(5) }), ip); if (r.statusCode !== 200 || r.body === '{}') return 0;
    await db.send(new UpdateItemCommand({ TableName: T, Key: { pk: { S: 'usage#' + new Date().toISOString().slice(0, 7) } }, UpdateExpression: 'ADD ai :a', ConditionExpression: 'attribute_not_exists(ai) OR ai < :m', ExpressionAttributeValues: { ':a': { N: '1' }, ':m': { N: String(AI_MONTH) } } }));
    return await askAI(r.body);
  } catch (e) { console.error('ai', e.name, e.message); aiOff = Date.now() + 300000; return 0; }
}
// Uploaded files are judged in a separate thread with a time and memory limit, then dropped; only the fingerprint and counts are signed.
const MAX_FILE = 4 * 1024 * 1024;
const judge = job => new Promise((ok, no) => {
  const w = new Worker(ROOT + '/lib/worker.js', { workerData: job, resourceLimits: { maxOldGenerationSizeMb: 384 } }), t = setTimeout(() => end({ 오류: '계산이 너무 오래 걸립니다. 줄 수를 줄여 주세요.' }), +process.env.JUDGE_MS || 8000);
  const end = r => { clearTimeout(t); w.terminate(); ok(r); };
  w.once('message', end); w.once('error', () => end({ 오류: '파일을 처리할 수 없습니다.' }));
});
async function verify(ev, body) {
  const auth = ev.headers?.authorization, ip = ev.requestContext?.http?.sourceIp; let q; try { q = JSON.parse(body); } catch { return err(400, '요청을 읽을 수 없음'); }
  await sync(); const me = await call('GET', encodeURI('/api/내구독'), auth, '', ip); if (me.statusCode !== 200) return err(401, '로그인 필요');
  const bytes = Buffer.from(String(q.자료 || ''), 'base64'), 한도 = MAX_FILE;
  if (!bytes.length || bytes.length > 한도) return err(413, `서버 검증은 ${한도 / 1048576}MB 까지입니다 (AWS 요청 크기 제한). 브라우저 연산에는 크기 제한이 없습니다.`);
  const r = await judge({ 키: String(q.키), 매개: q.매개 == null ? undefined : String(q.매개), 이름: String(q.이름 || ''), bytes: new Uint8Array(bytes) }); if (r.오류) return err(400, r.오류);
  const 지문 = createHash('sha256').update(bytes).digest('hex'), 요약 = [q.키, q.매개, r.줄수 + '줄', ...Object.entries(r.셈).map(([k, n]) => k + n), ...(r.실패 ? ['계산 못 함' + r.실패] : [])].filter(Boolean).join(' · ').slice(0, 300);
  const c = await post('/api/확인서발급', auth, JSON.stringify({ 지문, 요약, 줄수: r.줄수, 열쇠: r.열쇠, 통과: r.통과, 전체: r.전체 }), ip); if (c.statusCode !== 200) return c;
  const { 때, 서명 } = JSON.parse(c.body); return { statusCode: 200, headers: { ...J, 'Cache-Control': 'no-store' }, body: JSON.stringify({ 성공: true, 지문, 요약, 때, 서명, 셈: r.셈, 합계: r.요약, 게시: { 열쇠: r.열쇠, 통과: r.통과, 전체: r.전체, 예시: r.예시 } }) };
}
async function post(path, auth, body, ip, host, method = 'POST', ai = 0) {
  for (let i = 0; i < 4; i++) {
    await sync(); if (alarm && STOP.test(path)) return err(503, '장부를 확인하는 중이라 크레딧 거래와 환불을 잠시 멈췄습니다.');
    let r; try { r = await call(method, encodeURI(path), auth, body, ip, host, ai); } catch (e) { await stop(); throw e; }
    if (await commit()) return { statusCode: r.statusCode, headers: { ...Object.fromEntries(Object.entries(r.headers).filter(([k]) => /^(content-type|access-control-)/.test(k))), 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'Strict-Transport-Security': HSTS }, body: r.statusCode === 200 && /^\/api\/(무결성|관리)$/.test(path) ? r.body.replace(/}$/, `,"바깥":"${outside()}"}`) : r.body };
  }
  return err(503, '잠시 뒤 다시 시도');
}
const HSTS = 'max-age=31536000';
const J = { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' };
const err = (c, m) => ({ statusCode: c, headers: J, body: JSON.stringify({ 성공: 'false', 말: m }) });
// The static front end (프론트/out) ships inside the package and never starts Java.
const WEB = ROOT + '/web', TYPE = { html: 'text/html', css: 'text/css', js: 'text/javascript', txt: 'text/plain', json: 'application/json', svg: 'image/svg+xml', mjs: 'text/javascript', wasm: 'application/wasm', zip: 'application/zip', py: 'text/plain' };
// Only our own scripts run: each inline script in the page is allowed by its hash, nothing else.
const policy = new Map();
function csp(p, raw) {
  if (!policy.has(p)) policy.set(p, "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'" + [...new Set([...raw.toString('utf8').matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => ` 'sha256-${createHash('sha256').update(m[1]).digest('base64')}'`))].join('')
    + "; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'");
  return policy.get(p);
}
// The code editor runs Python in a worker that may load only /py/ from this host and nothing else.
const pyCsp = ev => { const h = String(ev.headers?.host || ev.requestContext?.domainName || ''), at = /^[a-z0-9.-]+(:\d+)?$/.test(h) ? h + '/py/' : "'none'"; return `default-src 'none'; script-src ${at} 'unsafe-eval' 'wasm-unsafe-eval'; connect-src ${at}`; };
// Near-identical pages are packed by pack-web.mjs; the last few unpacked groups stay in memory.
const packs = new Map();
function page(path) {
  const m = /^\/bond\/([A-Za-z]+)-[A-Za-z]+\/(index\.html|index\.txt)$/.exec(path); if (!m) return null;
  if (!packs.has(m[1])) { const f = `${WEB}/_pack/bond-${m[1]}.br`; if (!fs.existsSync(f)) return null; if (packs.size >= 8) packs.delete(packs.keys().next().value); packs.set(m[1], JSON.parse(zlib.brotliDecompressSync(fs.readFileSync(f)).toString('utf8'))); }
  const g = packs.get(m[1]); return Object.hasOwn(g, path) ? Buffer.from(g[path]) : null;
}
function file(ev, p, cache, statusCode = 200, body = null) {
  const pre = !body && !fs.existsSync(p); if (pre) return { statusCode, headers: { 'Content-Type': TYPE[p.split('.').pop()], 'Content-Encoding': 'gzip', 'Cache-Control': cache, 'X-Content-Type-Options': 'nosniff', 'Strict-Transport-Security': HSTS }, isBase64Encoded: true, body: fs.readFileSync(p + '.gz').toString('base64') };
  const raw = body || fs.readFileSync(p), zip = !p.endsWith('.zip') && raw.length > 1024 && /\bgzip\b/.test(ev.headers?.['accept-encoding'] || '');
  return { statusCode, headers: { 'Content-Type': (TYPE[p.split('.').pop()] || 'application/octet-stream') + '; charset=utf-8', 'Cache-Control': cache, Vary: 'Accept-Encoding', 'Referrer-Policy': 'same-origin', 'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY', 'Strict-Transport-Security': HSTS, 'Permissions-Policy': 'camera=(self), geolocation=(self), microphone=(), payment=()', ...(p.endsWith('.html') && { 'Content-Security-Policy': csp(p, raw) }), ...(p === WEB + '/pyrun.mjs' && { 'Content-Security-Policy': pyCsp(ev) }), ...(p === WEB + '/runner.js' && { 'Content-Security-Policy': "default-src 'none'; script-src 'unsafe-eval'" }), ...(zip && { 'Content-Encoding': 'gzip' }) }, isBase64Encoded: true, body: (zip ? zlib.gzipSync(raw) : raw).toString('base64') };
}
function site(ev, path) {
  const p = normalize(WEB + path), is = f => fs.statSync(f, { throwIfNoEntry: false })?.isFile();
  if (p.startsWith(WEB + '/') && !p.includes('\0') && !p.startsWith(WEB + '/_pack')) {
    const q = p.slice(WEB.length), bond = /^\/bond\/[A-Za-z]+-[A-Za-z]+/.test(q) && (page(q.endsWith('/') ? q + 'index.html' : q) ? 1 : page(q + '/index.html') ? 2 : 0);
    if (bond === 1) { const f = q.endsWith('/') ? q + 'index.html' : q; return file(ev, WEB + f, 'public, max-age=300', 200, page(f)); }
    if (bond === 2) return { statusCode: 308, headers: { Location: encodeURI(q) + '/' }, body: '' };
    if (/^\/py\/[a-z._-]+$/.test(q) && is(p + '.gz')) return file(ev, p, 'public, max-age=86400');
    if (path.endsWith('/') && is(p + 'index.html')) return file(ev, p + 'index.html', 'public, max-age=300');
    if (is(p)) return file(ev, p, path.startsWith('/_next/static/') ? 'public, max-age=31536000, immutable' : path.startsWith('/py/') ? 'public, max-age=86400' : 'public, max-age=300');
    if (is(p + '/index.html')) return { statusCode: 308, headers: { Location: encodeURI(path) + '/' }, body: '' };
  }
  return file(ev, WEB + '/404.html', 'no-store', 404);
}
// Visitors who are not signed in share one short-lived copy of the board list; it never touches the database twice in 20 s.
const lists = new Map();
async function boardList(ev, body) {
  const auth = ev.headers?.authorization, ip = ev.requestContext?.http?.sourceIp; let q; try { q = JSON.parse(body); } catch { return err(400, '요청을 읽을 수 없음'); }
  const 정렬 = q?.정렬 === '최신' ? '최신' : '순위', 쪽 = Math.min(1000, Math.max(1, Math.floor(+q?.쪽) || 1)), key = 정렬 + 쪽, hit = lists.get(key);
  if (!auth && hit && Date.now() - hit.t < 20000) return hit.r;
  const r = await post('/api/게시판', auth, JSON.stringify({ 정렬, 쪽 }), ip);
  if (!auth && r.statusCode === 200) { if (lists.size > 50) lists.clear(); lists.set(key, { t: Date.now(), r }); } return r;
}
const seller = () => { try { const v = JSON.parse(process.env.SELLER || ''); return ['상호', '대표자', '주소', '전화', '이메일'].every(k => typeof v[k] === 'string' && v[k].trim()) ? v : null; } catch { return null; } };
async function route(ev) {
  const method = ev.requestContext?.http?.method || 'GET';
  let path; try { path = decodeURI(ev.rawPath || '/'); } catch { return err(400, '잘못된 주소'); }
  const get = method === 'GET' || method === 'HEAD';
  if (get && /^\/buy\/(p-[0-9a-f]{16}|done)$/.test(path)) return file(ev, ROOT + '/buy.html', 'no-store');
  if (get && path === '/pay') return { statusCode: 302, headers: { Location: '/sell/' }, body: '' };
  if (get && /^\/check\/?$/.test(path)) return { statusCode: 302, headers: { Location: '/strategy/' }, body: '' };
  if (get && !path.startsWith('/api')) return site(ev, path);
  if (path === '/hook/payapp') { if (method !== 'POST') return err(405, 'POST'); path = '/api/페이앱통보'; }
  else if (get && path === '/api/판매자정보') return { statusCode: 200, headers: { ...J, 'Cache-Control': 'public, max-age=300', 'X-Content-Type-Options': 'nosniff' }, body: JSON.stringify({ 성공: true, 실제: !!process.env.OPERATOR, 판매자: seller() }) };
  else if (!/^\/api\/(가입|아이디설정|비번재설정|내계정|관리|관리회원|관리재설정|관리글|로그인|나|예금|출금|현금결제|크레딧결제|상환|환율|무결성|판매자등록|상품등록|상품내림|상품보기|주문|주문상태|판매내역|로그아웃|내구독|실행|구독주문|구독승인|구독해지|환불신청|환불취소|환불완료|확인서확인|서버검증|크레딧보내기|크레딧돌려주기|수수료현금|크레딧환불요청|크레딧출금|크레딧상품올림|크레딧상품보기|크레딧상품내림|크레딧상품사기|경매장|경매올리기|경매수락|경매입찰|경매현금|경매일|경매말|경매판단|게시판|글보기|내게시|글쓰기|글지움|글신고|글응원|댓글쓰기|댓글지움|별명)$/.test(path))
    return path === '/api' || path === '/api/' ? { statusCode: 200, headers: { 'Content-Type': 'text/plain; charset=utf-8' }, body: '판정뱅크 백엔드 가동 중. /api/환율 · /api/무결성 등으로 호출하세요.\n' } : err(404, '없는 주소');
  if (method === 'OPTIONS') return { statusCode: 204, headers: { ...J, 'Access-Control-Allow-Headers': 'Authorization,Content-Type', 'Access-Control-Allow-Methods': 'GET,POST,OPTIONS' }, body: '' };
  const body = ev.isBase64Encoded ? Buffer.from(ev.body || '', 'base64').toString('utf8') : ev.body || '';
  if (path === '/api/서버검증') return method === 'POST' ? verify(ev, body) : err(405, 'POST');
  if (body.length > 16384) return err(413, '요청이 너무 큼');
  if (method !== 'POST' && !/^\/api\/(나|내계정|환율|무결성|판매내역|내구독|내게시)$/.test(path)) return err(405, 'POST');
  // Real payments stay closed until the owner has filled in who the seller is (owner.sh operator asks for it).
  if (path === '/api/구독주문' && process.env.OPERATOR && !seller()) return err(503, '판매자 정보를 등록하는 중이라 아직 결제할 수 없습니다.');
  if (path === '/api/게시판') return boardList(ev, body);
  const auth = ev.headers?.authorization, ip = ev.requestContext?.http?.sourceIp;
  return post(path, auth, body, ip, ev.requestContext?.domainName, method, SCREEN[path] && auth ? await screen(path, auth, body, ip) : 0);
}
// Owner tools: only a direct IAM-signed invoke has no requestContext; the public URL always adds one.
async function owner({ cmd, args = [] }) {
  if (cmd === 'ai') try { const n = await askAI('{"credits":500,"krw":0,"same_network":true,"reverse_credits_14d":450,"cycle_14d":true,"same_pair_7d":4,"senders_to_receiver_7d":5,"sender_bought_24h":600,"new_accounts":2,"rule_score":100}'); aiOff = 0; return `AI 켜짐 (${AI_MODELS[aiModel]}, 수상한 거래 보기에 ${n}점)`; } catch (e) { return `AI 안 됨 (${e.name}). 규칙 검사만으로 돌아갑니다.`; }
  if (cmd === 'keys') { await vault(); if (!lock) return '열쇠가 아직 한곳에 있습니다.'; if (args[0] === 'lock') { for (let i = 0; i < 5; i++) { await sync(); if (await commit(true)) return '잠김'; } return '잠시 뒤 다시'; } await sync(); return `조각 3개를 세 곳에서 모아 열쇠를 되살렸습니다. 장부 ${mustLock ? '잠김' : '잠그는 중'}.`; }
  const cls = { voucher: '전표발행', revenue: '수익조회', sales: '매출조회', board: '게시관리', check: '운영확인', reset: '재설정발급', admin: '관리자열쇠', integrity: '장부확인' }[cmd]; if (!cls) return '모르는 명령';
  if (cmd === 'integrity') { markOff = 0; await stop(); }
  await sync();
  const c = java(['-cp', ROOT + '/bank.jar', 'com.pangjeong.finance.' + cls, ...args.map(String)], 'pipe'); let o = ''; c.stdout.on('data', d => o += d);
  await new Promise(r => c.once('close', r));
  if (cmd === 'board' || cmd === 'reset' || cmd === 'admin') { if (!await commit()) return '잠시 뒤 다시'; await stop(); }   // the running server reloads the changed board
  if (cmd === 'integrity') { const ok = args[0] === '확인'; if (ok) { if (!await commit()) return '잠시 뒤 다시'; await stop(); await sync(); await note(ver, saved, true); alarm = !marked && alarm; } return o.trim() + '\n' + ({ 맞음: '맞음  ', 어긋남: '어긋남 ', 꺼짐: '꺼짐  ' })[outside()] + 'DB 바깥에 적어 둔 마지막 기록과 견주기'; }
  return o.trim();
}
export const handler = async ev => {
  if (!ev.requestContext) return owner(ev);
  const t = Date.now(); let r;
  try { r = await route(ev); } catch (e) { console.error(e.name, e.message); r = err(503, '잠시 뒤 다시 시도'); }
  await meter(Date.now() - t); return r;
};
export const _test = { stop };
