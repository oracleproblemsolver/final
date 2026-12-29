// 서버검증 일꾼 — 올라온 파일 하나를 화면과 같은 계산(프론트/lib/일괄.js)으로 판정하고 끝난다. 시간·메모리 한도는 index.mjs 가 건다.
import { parentPort, workerData as w } from 'node:worker_threads';
import { 파일읽기 } from './파일읽기.js';
import { 일괄 } from './일괄.js';
import { 통과셈 } from './통과셈.js';
파일읽기.최대풀림 = 40 * 1024 * 1024;
try { const 표 = await 파일읽기.읽기(w.bytes, w.이름), r = 일괄.돌리기(w.키, 표, w.매개); parentPort.postMessage({ 줄수: 표.행.length, 셈: r.셈, 요약: r.요약, 실패: r.실패, ...통과셈.세기(w.키, w.매개, 표, r) }); }
catch (e) { parentPort.postMessage({ 오류: String(e?.message || '파일을 처리할 수 없습니다.').slice(0, 200) }); }
