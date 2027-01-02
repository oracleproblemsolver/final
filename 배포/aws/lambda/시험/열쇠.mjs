// 열쇠 나눔 시험 — 가짜 AWS(파일 하나)로 나누기 · 잠그기 · 훔치기 · 바꿔치기 · 되살리기를 돌린다.  APP_ROOT=<꾸러미> node 시험/열쇠.mjs
import { execFileSync, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import zlib from 'node:zlib';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
const 나 = fileURLToPath(import.meta.url), L = 나.replace(/시험\/열쇠\.mjs$/, ''), D = '/tmp/keytest', ROOT = process.env.APP_ROOT;
const { 읽, 쓰, F } = await import(L + '시험/파일표.mjs');
const 몫 = process.argv[2];
if (몫 === 'aws') {   // 가짜 aws 명령
  const a = process.argv.slice(3), 입 = a.includes('--cli-input-json') ? JSON.parse(fs.readFileSync(a[a.indexOf('--cli-input-json') + 1].slice(7), 'utf8')) : {}, 뒤 = (k) => a[a.indexOf(k) + 1], s = 읽(), 낸 = (o) => { 쓰(s); if (o) console.log(JSON.stringify(o)); process.exit(0); }, 틀 = (m) => { console.error(m); process.exit(254); };
  switch (a[0] + ' ' + a[1]) {
    case 'dynamodb get-item': { const i = s.db[입.Key.pk.S]; 낸(i && { Item: i }); } case 'dynamodb put-item': s.db[입.Item.pk.S] = 입.Item; 낸(); case 'dynamodb delete-item': delete s.db[입.Key.pk.S]; 낸();
    case 'ssm put-parameter': s.ssm[입.Name] = 입.Value; 낸({}); case 'ssm get-parameter': s.ssm[뒤('--name')] ? 낸({ Parameter: { Value: s.ssm[뒤('--name')] } }) : 틀('ParameterNotFound'); case 'ssm delete-parameter': s.ssm[뒤('--name')] ? (delete s.ssm[뒤('--name')], 낸()) : 틀('ParameterNotFound');
    case 'sts get-caller-identity': 낸({ Account: '111122223333' }); case 's3api head-bucket': s.통 === 뒤('--bucket') ? 낸() : 틀('An error occurred (404) Not Found'); case 's3api create-bucket': s.통 = 뒤('--bucket'); 낸({}); case 's3api put-public-access-block': s.막음 = 1; 낸();
    case 's3api put-object': (s.s3 ??= {})[뒤('--key')] = fs.readFileSync(뒤('--body'), 'utf8'); 낸({}); case 's3api delete-object': delete s.s3?.[뒤('--key')]; 낸(); case 's3api get-object': { const v = s.s3?.[뒤('--key')]; if (!v) 틀('(NoSuchKey)'); fs.writeFileSync(a[a.indexOf('--key') + 2], v); 낸({}); }
    case 's3api list-objects-v2': 낸({ Contents: Object.keys(s.s3 || {}).map(Key => ({ Key, LastModified: '2027' })) }); case 'lambda get-function-configuration': 낸({ Environment: { Variables: s.env } }); case 'lambda update-function-configuration': s.env = 입.Environment.Variables; 낸({}); case 'lambda wait': 낸();
    case 'lambda invoke': { const r = spawnSync(process.execPath, [나, 'run', 뒤('--payload')], { encoding: 'utf8', env: { ...process.env, ...s.env } }); fs.writeFileSync(a[a.indexOf('--payload') + 2], r.stdout.trim().split('\n').pop()); process.exit(0); }
  } 틀('모르는 명령 ' + a.join(' '));
}
if (몫 === 'run') {   // 새로 뜬 서버 하나
  Object.assign(process.env, { DDB_MODULE: L + '시험/파일표.mjs', SSM_MODULE: L + '시험/파일표.mjs', WORK: D + '/w' }); fs.rmSync(D + '/w', { recursive: true, force: true }); const m = await import(L + 'index.mjs'), e = JSON.parse(process.argv[3]);
  let r; try { r = e.http ? await m.handler({ rawPath: encodeURI(e.http), requestContext: { domainName: 'x', http: { method: 'POST', sourceIp: '1.1.1.1' } }, headers: e.t ? { authorization: 'Bearer ' + e.t } : {}, body: JSON.stringify(e.b || {}) }) : await m.handler(e); } catch (x) { r = { errorMessage: x.message }; } await m._test.stop(); console.log(JSON.stringify(r)); process.exit(0);
}
if (!몫) {
  let 좋 = 0, 모두 = 0; const 검 = (말, c, x) => { 모두++; if (c) 좋++; console.log((c ? '[통과] ' : '[실패] ') + 말 + (c ? '' : ' ' + JSON.stringify(x)?.slice(0, 300))); };
  fs.rmSync(D, { recursive: true, force: true }); fs.mkdirSync(D + '/bin', { recursive: true }); fs.writeFileSync(D + '/bin/aws', `#!/bin/bash\nexec ${process.execPath} ${JSON.stringify(나)} aws "$@"\n`, { mode: 0o755 }); for (const f of ['key-split.mjs']) fs.copyFileSync(L + f, D + '/' + f); fs.copyFileSync(ROOT + '/vault.js', D + '/vault.js');
  const env = { ...process.env, PATH: D + '/bin:' + process.env.PATH, WAIT_MS: '10' }, 도 = (...a) => { const r = spawnSync(process.execPath, [D + '/key-split.mjs', ...a], { encoding: 'utf8', env }); return { ok: r.status === 0, 글: r.stdout + r.stderr }; };
  const 서버 = (e) => JSON.parse(spawnSync(process.execPath, [나, 'run', JSON.stringify(e)], { encoding: 'utf8', env: { ...env, ...읽().env } }).stdout.trim().split('\n').pop()), 웹 = (http, b, t) => { const r = 서버({ http, b, t }); return [r.statusCode, JSON.parse(r.body)]; };
  const 금 = createRequire(import.meta.url)(ROOT + '/vault.js'), 풀 = (hs) => 금.복원(hs.map(h => Buffer.from(h, 'hex'))).toString('hex');
  쓰(읽()); const u = 웹('/api/가입', { 아이디: 'tester_1', 비번: 'pw-for-test-1', 이메일: 't@example.com', 동의: 'true' })[1], 옛 = JSON.parse(읽().db.vault.body.S), 열쇠 = 풀([1, 2, 3].map(i => 옛[`조각/조각${i}.hex`])); 웹('/api/서버검증', { 키: '일반', 이름: 'a.csv', 자료: Buffer.from('값,하한,상한\n5,0,10\n6.5,0,10').toString('base64') }, u.토큰); const 글 = 웹('/api/글쓰기', { 번호: '', 제목: '첫 글', 본문: '내용', 실험: '일반' }, u.토큰);
  검('시험용 글을 올림', 글[0] === 200 && !!읽().db.board, 글);
  검('나누기 전에는 표 하나로 열쇠도 장부도 다 읽힘 (고치려는 문제)', zlib.gunzipSync(Buffer.from(읽().db.state.gz.B, 'base64')).toString().includes(u.계좌번호));
  let r = 도('split'); 검('나누고 잠금', r.ok && r.글.includes('장부 잠김'), r.글); let s = 읽(); const [gen, 셋째, 잠] = s.env.KEYSHARE.split(':'), 첫째 = s.db['keyshare#' + gen].share.S, 둘째 = s.ssm[`/pangjeong-bank/keyshare/${gen}`], 복구글 = [s.ssm[`/pangjeong-bank/recovery/${gen}`], s.s3?.[gen]], 복구 = 복구글.map(t => /:([0-9a-f]{66}):/.exec(t)[1]);
  검('복구 조각은 서로 다른 두 곳에, 여기 파일은 지워짐', 복구[0] !== 복구[1] && s.막음 === 1 && !fs.existsSync(D + '/recovery-1.txt') && !fs.existsSync(D + '/recovery-2.txt'));
  검('SSM 전체가 새도, S3 가 새도 열쇠가 안 나옴 (한 서비스에 많아야 둘)', 풀([둘째, 복구[0]]) !== 열쇠 && Object.keys(s.ssm).filter(k => !k.endsWith('/anchor')).length === 2 && Object.keys(s.s3).length === 1);
  검('옛 열쇠 묶음은 지워지고, 조각은 화면에 안 찍힘', !s.db.vault && 잠 === '1' && ![첫째, 둘째, 셋째, ...복구, 열쇠].some(x => r.글.includes(x)));
  검('같은 열쇠를 이어 씀: 어느 셋을 모아도 되살아남', [[첫째, 둘째, 셋째], [첫째, ...복구], [둘째, 셋째, 복구[0]]].every(x => 풀(x) === 열쇠)); 검('둘로는 못 되살림', [[첫째, 둘째], [둘째, 셋째], [첫째, 셋째], 복구].every(x => 풀(x) !== 열쇠));
  검('표를 통째로 훔쳐도 계좌 · 글 · 해시가 안 보임', !JSON.stringify(s.db).includes(열쇠) && Object.values(s.db).filter(i => i.gz).every(i => { const b = Buffer.from(i.gz.B, 'base64'); try { zlib.gunzipSync(b); return false; } catch { return b.subarray(0, 4).toString() === 'PJL1'; } }));
  검('사이트는 그대로 돌아감', 웹('/api/로그인', { 계좌번호: u.계좌번호, 비번: 'pw-for-test-1' })[0] === 200 && 웹('/api/게시판', {})[1].글.length === 1 && 웹('/api/서버검증', { 키: '일반', 이름: 'a.csv', 자료: Buffer.from('값,하한,상한\n5,0,10').toString('base64') }, u.토큰)[1].서명?.length === 64);
  const 두고 = JSON.stringify(읽()), 바꾸고 = (f) => { const x = JSON.parse(두고); f(x); 쓰(x); const z = 서버({ http: '/api/로그인', b: { 계좌번호: u.계좌번호, 비번: 'pw-for-test-1' } }).statusCode; fs.writeFileSync(F, 두고); return z === 503; };
  검('장부를 한 바이트 고치면 안 열림', 바꾸고(x => { const b = Buffer.from(x.db.state.gz.B, 'base64'); b[60] ^= 1; x.db.state.gz.B = b.toString('base64'); })); 검('안 잠긴 가짜 장부를 끼워 넣으면 거부', 바꾸고(x => { x.db.state.gz.B = zlib.gzipSync('{"장부.xml":"<장부/>"}').toString('base64'); })); 검('판 번호만 바꿔도 안 열림', 바꾸고(x => { x.db.state.ver.N = '999'; }));
  검('조각 하나가 없거나 바뀌면 멈춤, 새 열쇠를 만들지 않음', 바꾸고(x => { x.ssm = {}; }) && 바꾸고(x => { x.db['keyshare#' + gen].share.S = 복구[0].replace(/.$/, c => c === '0' ? '1' : '0'); }) && 바꾸고(x => { delete x.env.KEYSHARE; })); r = 도('split'); 검('다시 돌려도 그대로', r.ok && 읽().env.KEYSHARE === s.env.KEYSHARE);
  { const x = 읽(); x.ssm = {}; delete x.env.KEYSHARE; 쓰(x); } r = 도('split'); 검('열쇠를 잃은 채 새로 나누기 거부', !r.ok && r.글.includes('restore')); 복구글.forEach((t, i) => fs.writeFileSync(D + '/' + 'ab'[i], t)); { const x = 읽(); x.ssm[`/pangjeong-bank/recovery/${gen}`] = 복구글[0]; 쓰(x); }
  검('복구 조각 하나로는 못 되살림', !도('restore', D + '/a').ok); r = 도('restore'); 검('서버 쪽 조각 둘을 잃어도 넣어 둔 복구 조각 둘로 되살림', r.ok && 웹('/api/로그인', { 계좌번호: u.계좌번호, 비번: 'pw-for-test-1' })[0] === 200, r.글); 검('되살린 뒤 옛 조각은 섞이지 않음', 읽().env.KEYSHARE.split(':')[0] !== gen && !읽().db['keyshare#' + gen] && !읽().s3[gen] && Object.keys(읽().s3).length === 1);
  { const x = 읽(), g = x.env.KEYSHARE.split(':')[0], 글 = [x.ssm[`/pangjeong-bank/recovery/${g}`], x.s3[g]]; delete x.ssm[`/pangjeong-bank/recovery/${g}`]; delete x.s3[g]; 쓰(x); 글.forEach((t, i) => fs.writeFileSync(`${D}/recovery-${i + 1}.txt`, t)); r = 도('aws'); const y = 읽(); 검('넣다가 막혔던 것을 다시 실행하면 이어서 넣음', r.ok && y.ssm[`/pangjeong-bank/recovery/${g}`] === 글[0] && y.s3[g] === 글[1] && !fs.existsSync(D + '/recovery-1.txt'), r.글); }
  r = 도('aws'); 검('이미 넣었으면 그대로', r.ok && r.글.includes('이미'), r.글);
  // 권한이 없어 못 모으면 되돌린다
  쓰({ db: {}, ssm: {}, env: { TABLE: 'pangjeong-bank' } }); 웹('/api/가입', { 아이디: 'tester_1', 비번: 'pw-for-test-1', 이메일: 't@example.com', 동의: 'true' }); fs.writeFileSync(D + '/bin/aws', `#!/bin/bash\nif [ "$1 $2" = "ssm put-parameter" ]; then exit 0; fi\nexec ${process.execPath} ${JSON.stringify(나)} aws "$@"\n`, { mode: 0o755 }); r = 도('split'); 검('조각을 못 모으면 전 상태로 되돌리고 사이트는 계속 돎', !r.ok && !읽().env.KEYSHARE && !!읽().db.vault && 웹('/api/가입', { 아이디: 'tester_2', 비번: 'pw-for-test-2', 이메일: 't@example.com', 동의: 'true' })[0] === 200, r.글);
  console.log(`== ${좋}/${모두} 통과 ==`); fs.rmSync(D, { recursive: true, force: true }); process.exit(좋 === 모두 ? 0 : 1);
}
