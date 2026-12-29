// 코드 일꾼 — 판정기에 쓴 코드를 화면과 떨어진 곳에서 돌린다. 이 파일은 자기만의 CSP 로 내려가 망(fetch·소켓)과 다른 스크립트를 쓸 수 없다.
"use strict";
onmessage = (e) => {
  let f; try { f = new Function(e.data.코드 + "\n;return typeof 풀이 === 'function' ? 풀이 : null;")(); } catch (x) { return postMessage({ 끝: true, 오류: String(x).slice(0, 300) }); }
  if (!f) return postMessage({ 끝: true, 오류: "이름이 '풀이' 인 함수가 필요합니다." });
  const 모음 = []; const 보냄 = () => { if (모음.length) postMessage({ 답들: 모음.splice(0) }); };
  for (const 사례 of e.data.사례들) { let 답; try { const v = f(...structuredClone(사례)); structuredClone(v); 답 = { 값: v }; } catch (x) { 답 = { 오류: String(x).slice(0, 200) }; } 모음.push(답); if (모음.length >= 200) 보냄(); }
  보냄(); postMessage({ 끝: true });
};
