#!/usr/bin/env node
// 열쇠 나눔 — 주열쇠를 3-of-5 로 쪼개 서로 다른 곳에 둔다. AWS 소유자의 CloudShell 에서만 돈다 (deploy.sh 와 owner.sh keys 가 부른다).
//   조각 1 DynamoDB · 조각 2 SSM Parameter Store(암호화) · 조각 3 Lambda 설정 — 서버가 켜질 때 모으는 셋.
//   조각 4 SSM 의 다른 이름(암호화) · 조각 5 비공개 S3 — 되살릴 때만 쓰는 둘. 서버는 못 읽는다. 어느 한 서비스가 통째로 새도 많아야 둘이라 열쇠가 안 나온다.
//   조각과 열쇠는 화면에 찍지 않는다. 바꾸는 일은 Lambda 설정의 묶음 번호 하나로 한 번에 넘어가고, 확인된 뒤에만 옛것을 지운다.
import { execFileSync } from 'node:child_process';
import { createHmac, randomBytes } from 'node:crypto';
import { createRequire } from 'node:module';
import fs from 'node:fs';
import { dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
const N = 'pangjeong-bank', HERE = dirname(fileURLToPath(import.meta.url)), FILES = [1, 2].map(i => `${HERE}/recovery-${i}.txt`), 금고 = createRequire(import.meta.url)(HERE + '/vault.js');
// 넘길 값은 나만 읽는 임시 파일로 준다 (명령줄에 남지 않고, 끝나면 바로 지운다)
const aws = (args, input) => { const d = input && fs.mkdtempSync('/tmp/keys-'); try { if (d) fs.writeFileSync(d + '/in', JSON.stringify(input), { mode: 0o600 }); const o = execFileSync('aws', [...args, '--output', 'json', ...(d ? ['--cli-input-json', `file://${d}/in`] : [])], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 1 << 26 }).trim(); return o ? JSON.parse(o) : {}; } finally { if (d) fs.rmSync(d, { recursive: true, force: true }); } };
const wait = () => execFileSync('aws', ['lambda', 'wait', 'function-updated-v2', '--function-name', N]), 쉼 = ms => new Promise(r => setTimeout(r, ms));
const 설정 = () => aws(['lambda', 'get-function-configuration', '--function-name', N]).Environment?.Variables || {};
const 바꿈 = (v) => { const e = 설정(); if (v) e.KEYSHARE = v; else delete e.KEYSHARE; aws(['lambda', 'update-function-configuration'], { FunctionName: N, Environment: { Variables: e } }); wait(); };
const 지문 = (k) => createHmac('sha256', k).update('지문').digest('hex').slice(0, 24), 이름 = (gen) => `/${N}/keyshare/${gen}`;
const 줄 = (pk) => aws(['dynamodb', 'get-item'], { TableName: N, Key: { pk: { S: pk } }, ConsistentRead: true }).Item;
const 지움 = (gen) => { aws(['dynamodb', 'delete-item'], { TableName: N, Key: { pk: { S: 'keyshare#' + gen } } }); try { aws(['ssm', 'delete-parameter', '--name', 이름(gen)]); } catch (e) { if (!/ParameterNotFound/.test(e.stderr)) throw e; } };
const 부름 = (...args) => { const f = `/tmp/keys-${process.pid}.json`; try { aws(['lambda', 'invoke', '--function-name', N, '--cli-binary-format', 'raw-in-base64-out', '--payload', JSON.stringify({ cmd: 'keys', args }), f]); const r = JSON.parse(fs.readFileSync(f, 'utf8')); return typeof r === 'string' ? r : '실패: ' + r?.errorMessage; } finally { fs.rmSync(f, { force: true }); } };
const 뒷이름 = (gen) => `/${N}/recovery/${gen}`, 통 = () => `${N}-keys-${aws(['sts', 'get-caller-identity']).Account}`, 없음 = /ParameterNotFound|NoSuchKey|NoSuchBucket|Not Found|\(404\)/, 없으면 = (f) => { try { return f(); } catch (e) { if (없음.test(e.stderr || '')) return null; throw e; } };
const 꺼냄 = (b, gen) => 없으면(() => { const d = fs.mkdtempSync('/tmp/keys-'); try { aws(['s3api', 'get-object', '--bucket', b, '--key', gen, d + '/o']); return fs.readFileSync(d + '/o', 'utf8'); } finally { fs.rmSync(d, { recursive: true, force: true }); } });
const 보관것 = (gen) => 없으면(() => aws(['ssm', 'get-parameter', '--name', 뒷이름(gen), '--with-decryption']).Parameter.Value);
/** 복구 조각 둘을 아마존 안의 다른 두 곳에 넣고, 다시 읽어 같은지 본 뒤 여기 파일을 지운다. */
function 보관(옛) {
  if (!FILES.every(f => fs.existsSync(f))) { const gen = (설정().KEYSHARE || '').split(':')[0]; if (gen && 보관것(gen) && 꺼냄(통(), gen)) return console.log('복구 조각 둘은 이미 아마존에 있습니다 (SSM · S3).'); 멈춤('복구 조각 파일이 없습니다. 먼저 배포가 끝나야 합니다.'); }
  const 글 = FILES.map(f => fs.readFileSync(f, 'utf8')), 뜻 = 글.map(t => /([0-9a-f]{12}):([0-9a-f]{66}):([0-9a-f]{24})/.exec(t)), gen = 뜻[0]?.[1]; if (!gen || gen !== 뜻[1]?.[1] || gen !== (설정().KEYSHARE || '').split(':')[0]) 멈춤('복구 조각이 지금 열쇠의 것이 아닙니다. 지우지 않고 멈췄습니다.');
  const b = 통(); if (없으면(() => (aws(['s3api', 'head-bucket', '--bucket', b]), 1)) === null) aws(['s3api', 'create-bucket', '--bucket', b, '--create-bucket-configuration', 'LocationConstraint=' + (process.env.AWS_DEFAULT_REGION || 'ap-southeast-2')]);
  aws(['s3api', 'put-public-access-block', '--bucket', b, '--public-access-block-configuration', 'BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true']);
  aws(['ssm', 'put-parameter'], { Name: 뒷이름(gen), Type: 'SecureString', Value: 글[0], Overwrite: true }); aws(['s3api', 'put-object', '--bucket', b, '--key', gen, '--body', FILES[1]]);
  if (보관것(gen)?.trim() !== 글[0].trim() || 꺼냄(b, gen)?.trim() !== 글[1].trim()) 멈춤('넣은 조각을 다시 읽으니 다릅니다. 여기 파일은 그대로 두었습니다. 다시 실행하세요.');
  FILES.forEach(f => fs.rmSync(f, { force: true })); if (옛) { 없으면(() => aws(['ssm', 'delete-parameter', '--name', 뒷이름(옛)])); 없으면(() => aws(['s3api', 'delete-object', '--bucket', b, '--key', 옛])); }
  console.log('복구 조각 둘을 아마존에 넣었습니다 (SSM · S3). 여기 남은 파일은 지웠습니다.');
}
const 멈춤 = (말) => { console.error(말); process.exit(1); };

/** 열쇠를 새 조각으로 나눠 다섯 곳에 놓고, 서버가 되살리는 것을 본 뒤 장부를 잠근다. */
async function 놓기(key, 옛) {
  const gen = randomBytes(6).toString('hex'), s = 금고.나눔(key, 3, 5).map(b => b.toString('hex')), fp = 지문(key);
  if (지문(금고.복원([s[0], s[3], s[4]].map(h => Buffer.from(h, 'hex')))) !== fp) 멈춤('나눈 조각이 맞지 않아 멈췄습니다. 바뀐 것은 없습니다.');
  aws(['dynamodb', 'put-item'], { TableName: N, Item: { pk: { S: 'keyshare#' + gen }, share: { S: s[0] }, fp: { S: fp } } });
  aws(['ssm', 'put-parameter'], { Name: 이름(gen), Type: 'SecureString', Value: s[1] });
  FILES.forEach((f, i) => fs.writeFileSync(f, `판정뱅크 복구 조각 ${i + 1}/2. 남에게 보여 주지 마세요. 두 조각을 서로 다른 곳에 두세요.\n${gen}:${s[3 + i]}:${fp}\n`, { mode: 0o600 }));
  바꿈(`${gen}:${s[2]}:0`);
  let 말 = ''; for (let i = 0; i < 8; i++) { 말 = 부름('lock'); if (말 === '잠김') break; await 쉼(+process.env.WAIT_MS || 6000); }   // 새 권한이 퍼지는 데 몇 초 걸린다
  if (말 !== '잠김') { if (옛 === 'vault' && /missing|AccessDenied|not authorized|match|setting/.test(말)) { 바꿈(''); 지움(gen); FILES.forEach(f => fs.rmSync(f, { force: true })); 멈춤(`서버가 조각을 모으지 못해 전으로 되돌렸습니다 (${말}).`); } 멈춤(`장부를 잠그지 못했습니다 (${말}). 다시 실행하세요. 옛 열쇠는 그대로 있습니다.`); }
  바꿈(`${gen}:${s[2]}:1`); 말 = 부름(); if (!말.includes('장부 잠김')) 멈춤(`확인하지 못했습니다 (${말}). 옛 열쇠는 그대로 있습니다. 다시 실행하세요.`);
  if (옛 === 'vault') aws(['dynamodb', 'delete-item'], { TableName: N, Key: { pk: { S: 'vault' } } }); else if (옛) 지움(옛);
  console.log(말); 보관(옛 === 'vault' ? '' : 옛);
}
const 알림 = () => { if (FILES.every(f => fs.existsSync(f))) 보관(''); };

process.on('uncaughtException', (e) => { console.error('멈췄습니다: ' + ((e.stderr || '').trim() || e.message) + '\n복구 조각 파일은 지우지 않았습니다. 이 글을 보내 주세요.'); process.exit(1); });
const [일, ...a] = process.argv.slice(2);
if (일 === 'split') {
  const [gen, share, 잠] = (설정().KEYSHARE || '').split(':');
  if (gen && 잠 === '1') { console.log(부름()); 알림(); }
  else if (gen) {   // 앞에서 잠그다 멈춘 것을 잇는다
    for (let i = 0; i < 8 && 부름('lock') !== '잠김'; i++) { if (i === 7) 멈춤('장부를 잠그지 못했습니다. 잠시 뒤 다시 하세요.'); await 쉼(+process.env.WAIT_MS || 6000); }
    바꿈(`${gen}:${share}:1`); const 말 = 부름(); if (!말.includes('장부 잠김')) 멈춤(말); if (줄('vault')) aws(['dynamodb', 'delete-item'], { TableName: N, Key: { pk: { S: 'vault' } } }); console.log(말); 알림();
  } else {
    const v = 줄('vault'); if (!v && 줄('state')) 멈춤('장부는 있는데 열쇠가 없습니다. owner.sh keys restore 로 되살리세요.');
    let key; if (v) { const b = JSON.parse(v.body.S); key = 금고.복원([1, 2, 3].map(i => Buffer.from(b[`조각/조각${i}.hex`], 'hex'))); } else key = randomBytes(32);   // 옛 열쇠를 그대로 써야 전에 낸 확인서가 계속 맞다
    await 놓기(key, v ? 'vault' : '');
  }
} else if (일 === 'aws') 보관('');
else if (일 === 'restore') {
  if (!a.length) {   // 파일을 안 주면 아마존에 넣어 둔 복구 조각을 꺼내 쓴다
    const b = 통(), gen = (설정().KEYSHARE || '').split(':')[0] || (aws(['s3api', 'list-objects-v2', '--bucket', b]).Contents || []).sort((x, y) => (x.LastModified < y.LastModified ? 1 : -1))[0]?.Key; if (!gen) 멈춤('아마존에 넣어 둔 복구 조각이 없습니다.');
    [보관것(gen), 꺼냄(b, gen)].forEach((t, i) => { if (t) { fs.writeFileSync(`${HERE}/꺼낸${i + 1}`, t, { mode: 0o600 }); a.push(`${HERE}/꺼낸${i + 1}`); } });
  }
  const 읽음 = a.map(f => /([0-9a-f]{12}):([0-9a-f]{66}):([0-9a-f]{24})/.exec(fs.readFileSync(f, 'utf8'))); if (!읽음.length || 읽음.some(m => !m) || new Set(읽음.map(m => m[1])).size !== 1) 멈춤('복구 조각 파일이 아니거나 서로 다른 때의 조각입니다.');
  const gen = 읽음[0][1], fp = 읽음[0][3], 모음 = new Map(), 넣 = (h) => { if (/^[0-9a-f]{66}$/.test(h || '')) 모음.set(h.slice(0, 2), h); }; 읽음.forEach(m => 넣(m[2]));
  const e = (설정().KEYSHARE || '').split(':'); if (e[0] === gen) 넣(e[1]); 넣(줄('keyshare#' + gen)?.share.S); try { 넣(aws(['ssm', 'get-parameter', '--name', 이름(gen), '--with-decryption']).Parameter.Value); } catch (x) { if (!/ParameterNotFound/.test(x.stderr)) throw x; }
  if (모음.size < 3) 멈춤(`조각이 ${모음.size}개뿐입니다. 3개가 있어야 합니다.`); const key = 금고.복원([...모음.values()].slice(0, 3).map(h => Buffer.from(h, 'hex'))); if (지문(key) !== fp) 멈춤('조각이 서로 맞지 않습니다.');
  await 놓기(key, gen); [1, 2].forEach(i => fs.rmSync(`${HERE}/꺼낸${i}`, { force: true }));
} else 멈춤('split | aws | restore [파일 파일]');
