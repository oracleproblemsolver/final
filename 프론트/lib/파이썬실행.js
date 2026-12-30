// 파이썬실행 — 편집기의 코드를 브라우저 안의 파이썬에서 돌리고, 답을 화면이 쓸 꼴로 맺는다. 실행마다 새 일꾼을 써서 앞 실행이 뒤에 섞이지 않는다.
import { 파일검증 } from "./파일검증.js";
export class 파이썬실행 {
  // ── 전역상수 ──
  static 준비제한 = 90000; static 실행제한 = 15000; static 다음 = null;

  // ── 비교: 셀 실행인가 (고치지 않은 예시는 세지 않는다) ──
  static 세나({ 고침, 내자료 }) { return !!(고침 || 내자료); }

  // ── 종속변수 ──
  static 일꾼() {
    const w = new Worker("/pyrun.mjs", { type: "module" }), 일 = { w, 버림: false };
    일.준비 = new Promise((ok, no) => { const t = setTimeout(() => no(new Error("파이썬을 불러오지 못했습니다. 연결을 확인하고 다시 눌러 주세요.")), 파이썬실행.준비제한), 끝 = (f) => (v) => { clearTimeout(t); f(v); }; w.addEventListener("message", (e) => { if (e.data.준비) 끝(ok)(); if (e.data.못함) 끝(no)(new Error("파이썬을 불러오지 못했습니다: " + e.data.못함)); }); w.onerror = () => 끝(no)(new Error("파이썬을 불러오지 못했습니다. 새로고침한 뒤 다시 해 주세요.")); });
    일.준비.catch(() => { 일.버림 = true; w.terminate(); }); return 일;
  }
  static 미리() { if (!파이썬실행.다음 || 파이썬실행.다음.버림) 파이썬실행.다음 = 파이썬실행.일꾼(); return 파이썬실행.다음; }
  static async 돌리기(일감) {
    const 일 = 파이썬실행.미리(); 파이썬실행.다음 = null; await 일.준비;
    const r = await new Promise((ok) => { let t; const 끝 = (v) => { clearTimeout(t); 일.w.terminate(); ok(v); };
      const 멈춤 = () => 끝({ 답: { 시험: null, 결과: null, 예측: null, 오류: { 칸: null, 줄: null, 말: `${파이썬실행.실행제한 / 1000}초 안에 끝나지 않아 멈췄습니다. 끝나지 않는 반복이 있는지 보세요.` } }, 나온: "" });
      t = setTimeout(멈춤, 파이썬실행.준비제한); 일.w.addEventListener("message", (e) => { if (e.data.시작) { clearTimeout(t); t = setTimeout(멈춤, 파이썬실행.실행제한); } if (e.data.끝) 끝(e.data); }); 일.w.postMessage(일감); });
    파이썬실행.미리(); return 파이썬실행.맺기(r, 일감.값);
  }

  // ── return: 판정 · 시험 셈 · 예측 오차 ──
  static 맺기({ 답, 나온 }, 값) {
    const 시험 = 답.시험, 맞음 = 시험 ? 시험.filter(Boolean).length : 0, 판정 = 답.오류 ? "오류" : !시험 || !시험.length ? "미결" : 맞음 === 시험.length ? "통과" : "반례";
    return { 판정, 시험, 맞음, 오류: 답.오류, 나온, 결과: 답.결과?.filter((x) => x != null) || [], 오차: 파이썬실행.오차(답.예측, 값) };
  }
  static 오차(예측, 값) {
    if (!예측 || !값?.length || 예측.length !== 값.length) return null; const 짝 = 값.map((x, i) => [x, 예측[i]]).filter(([x, y]) => Number.isFinite(x) && y != null && Number.isFinite(y)); if (짝.length < 2) return null;
    const 남 = 짝.map(([x, y]) => x - y), 평 = 짝.reduce((s, [x]) => s + x, 0) / 짝.length, 흩 = 짝.reduce((s, [x]) => s + (x - 평) ** 2, 0), 잔 = 남.reduce((s, x) => s + x * x, 0), 절 = 남.map(Math.abs), t = 파일검증.통계(절);
    return { 남, 평균: t.평균, 최대: t.최대, 결정계수: 흩 > 0 ? 1 - 잔 / 흩 : null, 개수: 짝.length };
  }
}
