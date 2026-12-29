// 30초마다 재생성되는 인증코드 (TOTP, RFC 6238 방식) — 식별번호 검증용.
// DB(XML)·NoSQL·SQL 없이, 식별번호별 비밀을 노드 키스토어(금고)에 두고, 검증은 '지금 30초 창'의 코드로 한다.
// 백엔드 SHA-256 과 같은 해시(lib/sha256) 위에 HMAC-SHA256 을 올려, 브라우저·Node 어디서나 같은 코드가 나온다.
import { sha256hex } from "./sha256.js";

const 블록 = 64;        // SHA-256 블록 바이트
const 주기 = 30;        // 코드 재생성 간격(초)
const 자릿수 = 6;       // 코드 길이

function 글자바이트(s) { return new TextEncoder().encode(s); }
function 헥스바이트(hex) { const u = new Uint8Array(hex.length / 2); for (let i = 0; i < u.length; i++) u[i] = parseInt(hex.substr(i * 2, 2), 16); return u; }

// HMAC-SHA256(key, msg) → 32바이트. sha256hex 가 Uint8Array 를 받으므로 바이트로 다룬다.
function hmac(키바이트, 메시지바이트) {
  let k = 키바이트.length > 블록 ? 헥스바이트(sha256hex(키바이트)) : 키바이트;
  const K = new Uint8Array(블록); K.set(k);
  const i판 = new Uint8Array(블록), o판 = new Uint8Array(블록);
  for (let n = 0; n < 블록; n++) { i판[n] = K[n] ^ 0x36; o판[n] = K[n] ^ 0x5c; }
  const 안 = new Uint8Array(블록 + 메시지바이트.length); 안.set(i판); 안.set(메시지바이트, 블록);
  const 안해시 = 헥스바이트(sha256hex(안));
  const 밖 = new Uint8Array(블록 + 안해시.length); 밖.set(o판); 밖.set(안해시, 블록);
  return 헥스바이트(sha256hex(밖));
}

// 식별번호+비밀 → 이 창(30초)의 열쇠. 식별번호마다 비밀이 다르면 코드도 다르다.
function 열쇠(식별번호, 비밀) { return 글자바이트(`${식별번호}:${비밀}`); }

// 8바이트 빅엔디언 카운터 T = floor(unix초 / 주기)
function 카운터바이트(창) {
  const b = new Uint8Array(8);
  let v = Math.floor(창);
  for (let i = 7; i >= 0; i--) { b[i] = v & 0xff; v = Math.floor(v / 256); }
  return b;
}

// 한 창의 코드(문자열, 자릿수 고정). 동적 절단(RFC 4226).
export function 코드만들기(식별번호, 비밀, 시각초 = Date.now() / 1000) {
  const 창 = Math.floor(시각초 / 주기);
  const h = hmac(열쇠(식별번호, 비밀), 카운터바이트(창));
  const off = h[h.length - 1] & 0x0f;
  const bin = ((h[off] & 0x7f) << 24) | (h[off + 1] << 16) | (h[off + 2] << 8) | h[off + 3];
  return String(bin % 10 ** 자릿수).padStart(자릿수, "0");
}

// 현재 창까지 몇 초 남았나(진행 표시용)
export function 남은초(시각초 = Date.now() / 1000) { return 주기 - Math.floor(시각초) % 주기; }

// 상수시간 비교(타이밍 누출 방지)
function 같음(a, b) { if (a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; }

// 검증: 지금 창과 ±허용창(시계오차) 안에서 코드가 맞으면 참.
export function 검증(식별번호, 비밀, 코드, 시각초 = Date.now() / 1000, 허용창 = 1) {
  if (typeof 코드 !== "string" || 코드.length !== 자릿수) return false;
  for (let w = -허용창; w <= 허용창; w++) {
    if (같음(코드만들기(식별번호, 비밀, 시각초 + w * 주기), 코드)) return true;
  }
  return false;
}

export const 설정 = { 주기, 자릿수 };
