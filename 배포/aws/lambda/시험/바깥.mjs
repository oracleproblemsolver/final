// 장부 바깥 기록 시험 — 옛 장부를 통째로 되돌리거나 잔액을 고치면 거래가 멈추는가. 가짜 AWS(파일 하나)만 쓴다.  APP_ROOT=<꾸러미> node 시험/바깥.mjs
import fs from 'node:fs'; import zlib from 'node:zlib';
fs.rmSync('/tmp/keytest', { recursive: true, force: true }); fs.mkdirSync('/tmp/keytest', { recursive: true }); const 표 = new URL('./파일표.mjs', import.meta.url).href;
Object.assign(process.env, { DDB_MODULE: 표, SSM_MODULE: 표, TABLE: 'pangjeong-bank', WORK: '/tmp/keytest/w' }); const { 읽, 쓰 } = await import(표), m = await import(new URL('../index.mjs', import.meta.url));
let 좋 = 0, 모두 = 0; const 검 = (말, c, x) => { 모두++; if (c) 좋++; console.log((c ? '[통과] ' : '[실패] ') + 말 + (c ? '' : ' ' + JSON.stringify(x)?.slice(0, 400))); };
const 웹 = async (p, b, t, ip = '1.1.1.1') => { const r = await m.handler({ rawPath: encodeURI('/api/' + p), requestContext: { domainName: 'x', http: { method: b ? 'POST' : 'GET', sourceIp: ip } }, headers: t ? { authorization: 'Bearer ' + t } : {}, body: b && JSON.stringify(b) }); return [r.statusCode, JSON.parse(r.body)]; };
const 장부고침 = async (f) => { await m._test.stop(); const s = 읽(), i = s.db.state, x = JSON.parse(zlib.gunzipSync(Buffer.from(i.gz.B, 'base64'))); x['구독.xml'] = f(x['구독.xml']); i.gz.B = zlib.gzipSync(JSON.stringify(x)).toString('base64'); 쓰(s); };
const 가입 = async (n) => (await 웹('가입', { 아이디: n, 비번: 'pw-for-test-1', 이메일: 't@example.com', 동의: 'true' }))[1]; const 갑 = await 가입('tester_1'), 을 = await 가입('tester_2'), 운 = await 가입('tester_3'); for (const u of [갑, 을]) await 웹('실행', { 줄수: 1, 이름: 'a' }, u.토큰);
const 보 = (v = 10) => 웹('크레딧보내기', { 받는: 을.계좌번호, 값: v }, 갑.토큰), 잔 = async () => (await 웹('내구독', undefined, 갑.토큰))[1].크레딧, 봄 = async () => (await 웹('무결성'))[1];
{ const s = 읽(); s.막힘 = 1; 쓰(s); } process.env.OPERATOR = 운.계좌번호; process.env.TRADE = '1';
await 장부고침((x) => x.replace(/  <사슬[^>]*\/>\n/g, '').replace(new RegExp(`(계좌="${갑.계좌번호}"[^>]*? 크레딧=")0`), '$11000'));   // 사슬이 없던 옛 장부에 실제 크레딧 1000
let r = await 보(); 검('권한이 없어도 거래는 되고, 바깥 기록은 꺼짐으로 보임', r[0] === 200 && await 잔() === 990 && (await 봄()).바깥 === '꺼짐' && (await 봄()).전부참, [r, await 봄()]);
{ const s = 읽(); delete s.막힘; 쓰(s); } r = await m.handler({ cmd: 'integrity' }); 검('권한을 넣으면 켜짐', r.split('\n').length === 5 && r.split('\n').every(l => l.startsWith('맞음')) && /^\d+:\d+:[0-9a-f]{64}$/.test(읽().ssm['/pangjeong-bank/anchor']), r);
await m._test.stop(); const 옛 = JSON.stringify(읽().db); await 보(); await 보(); 검('거래할 때마다 바깥 기록도 나아감', await 잔() === 970 && (await 봄()).바깥 === '맞음'); const 적힌 = 읽().ssm['/pangjeong-bank/anchor'];
await m._test.stop(); { const s = 읽(); s.db = JSON.parse(옛); 쓰(s); } r = await 보(); 검('옛 장부를 통째로 되돌리면 보내기가 멈춤', r[0] === 503 && await 잔() === 990 && (await 봄()).바깥 === '어긋남', [r, await 봄()]);
검('경매 · 환불 · 수수료 전환도 멈추고, 보기와 로그인은 됨', (await 웹('경매올리기', { 종류: '물건' }, 갑.토큰))[0] === 503 && (await 웹('환불신청', { 주문번호: 'a' }, 갑.토큰))[0] === 503 && (await 웹('수수료현금', { 값: 1 }, 운.토큰))[0] === 503 && (await 웹('로그인', { 아이디: 'tester_1', 비번: 'pw-for-test-1' }))[0] === 200);
for (let i = 0; i < 8; i++) 갑.토큰 = (await 웹('로그인', { 아이디: 'tester_1', 비번: 'pw-for-test-1' }))[1].토큰; await m._test.stop(); r = await 보(); 검('판 번호가 다시 커져도 사슬이 달라 계속 멈춤, 바깥 기록은 안 덮임', r[0] === 503 && 읽().ssm['/pangjeong-bank/anchor'] === 적힌, r);
검('관리자에게 보임', (await 웹('관리', {}, 운.토큰))[1].바깥 === '어긋남'); r = await m.handler({ cmd: 'integrity' }); 검('확인만 해서는 안 풀림', r.includes('어긋남') && (await 보())[0] === 503, r);
r = await m.handler({ cmd: 'integrity', args: ['확인'] }); 검('소유자가 확인하면 풀림', !r.includes('어긋남') && (await 보())[0] === 200 && await 잔() === 980, r); await m._test.stop(); 검('다시 켜도 맞음', (await 보())[0] === 200 && (await 봄()).바깥 === '맞음' && (await 봄()).전부참);
await 장부고침((x) => x.replace(new RegExp(`(계좌="${갑.계좌번호}"[^>]*? 크레딧=")970`), '$19970')); r = await 보(); 검('잔액만 고치면 사슬이 잡음', r[0] === 400 && /확인하는 중/.test(r[1].말) && (await 봄()).전부참 === false, [r, await 봄()]);
await m._test.stop(); console.log(`== ${좋}/${모두} 통과 ==`); process.exit(좋 === 모두 ? 0 : 1);
