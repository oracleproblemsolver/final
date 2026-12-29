// 게시이름 — 서버가 남긴 실험 열쇠(lib/통과셈.js)를 화면 이름과 주소로 바꾼다.
import { 실험들 } from "./실험";
const 표 = { 일반: ["파일 검증", "/"], 참조: ["참조 범위", "/ref/"], 로봇: ["로봇 판별", "/robot/"], 난제: ["난제 계산", "/problems/"], 성장: ["게임 성장", "/gamecheck/"], 수수료: ["수수료 검증", "/finance/"], 사이클: ["환율 사이클", "/verifier/"] };
const 찾 = (k) => { const x = k.startsWith("실험:") && 실험들.find((e) => e.slug === k.slice(3)); return x ? [x.이름, `/lab/${x.slug}/`] : 표[k] || [k, "/"]; };
export const 실험이름 = (k) => 찾(k)[0];
export const 실험길 = (k) => 찾(k)[1];
