// XML 무결성 파서(WebAssembly) — 개인정보가 아니라 '구조'를 바이트로 검사(DB 없음).
// xml.wasm 을 base64 로 임베드해 정적 배포에서도 경로 문제 없이 브라우저/Node 공용으로 돈다.
const WASM_B64 = "AGFzbQEAAAABBwFgAn9/AX8DAgEABQMBAAEHDwIDbWVtAgAFY2hlY2sAAArLAQHIAQEGfyAAIQJBACEEQQAhBUEAIQYCQANAIAIgACABak8NASACLQAAIQMgA0E8RgRAIAYEQEF/DwtBASEGIAJBAWotAAAhByAHQS9GBEAgBEEBayEEBSAHQT9HIAdBIUdxBEAgBEEBaiEEIAVBAWohBQsLIARBf0gEQEF/DwsLIANBPkYEQCAGRQRAQX8PCyACQQFrLQAAQS9GBEAgBEEBayEEC0EAIQYLIAJBAWohAgwACwsgBEEARwRAQX8PCyAGBEBBfw8LIAUL";
let _ex = null;
function 바이트() {
  if (typeof atob === "function") { const s = atob(WASM_B64); const b = new Uint8Array(s.length); for (let i=0;i<s.length;i++) b[i]=s.charCodeAt(i); return b; }
  return Uint8Array.from(Buffer.from(WASM_B64, "base64"));
}
async function 적재() { if (_ex) return _ex; const { instance } = await WebAssembly.instantiate(바이트(), {}); _ex = instance.exports; return _ex; }
// check(xml) → { well, elems }
export async function 검사(xml) {
  const ex = await 적재();
  const buf = new TextEncoder().encode(xml);
  new Uint8Array(ex.mem.buffer).set(buf, 0);
  const n = ex.check(0, buf.length);
  return { well: n >= 0, elems: n < 0 ? 0 : n };
}
export default { 검사 };
