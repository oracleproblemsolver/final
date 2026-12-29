// 판정뱅크(브라우저) — 백엔드 은행.java 와 같은 모델을 localStorage 로. 회원가입·식별번호·다통화 결제.
import { sha256hex } from "@/lib/sha256";
import { 새번호, 루트, 경로, 확인, 곡선점 } from "@/lib/식별";
import { 대CHF as 고시, 통화들 as 고시통화 } from "@/lib/환율";
import { 저장, 불러 } from "@/lib/브릿지";

// 연습 코인 PCN: 1 PCN = 1,000원으로 고정한 숫자. 블록체인도 실제 가치도 없고 이 연습용 통장에서만 쓴다.
const 대CHF = { ...고시, PCN: 고시.KRW * 1000 };
export const 통화들 = [...고시통화, "PCN"];
const 변환 = (from, to, 금액) => Math.round((금액 * 대CHF[from]) / 대CHF[to]);

const 계좌키 = "뱅크_계좌", 장부키 = "뱅크_장부";
const 쿠폰값 = 50;
// 데모 장부(다른 번호계좌들) — 포함증명에 형제가 있도록
const 데모장부 = ["CH-판정-1A2B3C4D5E", "CH-판정-77FF2290AB", "CH-판정-9C0D5E1180", "CH-판정-55AA33CC11"];

export function 장부() { const l = 불러(장부키, null); return l || 데모장부.slice(); }
function 장부저장(l) { 저장(장부키, l); }
export function 계좌불러() { return 불러(계좌키, null); }
function 계좌저장(a) { 저장(계좌키, a); return a; }
const salt = () => [...crypto.getRandomValues(new Uint8Array(8))].map((x) => x.toString(16).padStart(2, "0")).join("");

export function 회원가입(비번) {
  if (!비번 || 비번.length < 8) return { 오류: "비밀번호는 8자 이상" };
  const s = salt(), 번호 = 새번호();
  const a = { 번호, salt: s, 비번해시: sha256hex(s + 비번), 잔액: {}, 신용한도: 5000, 신용사용: 0, 포인트: 0, 내역: [] };
  const l = 장부(); l.push(번호); 장부저장(l); 계좌저장(a);
  return { 계좌: a };
}
export function 로그인확인(비번) { const a = 계좌불러(); return a && sha256hex(a.salt + 비번) === a.비번해시; }

function 기록(a, 내용) { a.내역 = [{ ...내용, 때: new Date().toLocaleString("ko-KR", { hour12: false }) }, ...a.내역].slice(0, 100); }
const 잔 = (a, c) => a.잔액[c] || 0;

export function 예금(c, v) { const a = 계좌불러(); if (v <= 0) return { 오류: "금액 오류" }; a.잔액[c] = 잔(a, c) + v; 기록(a, { 종류: "예금", 통화: c, 금액: v }); 계좌저장(a); return { 계좌: a }; }
export function 출금(c, v) { const a = 계좌불러(); if (v <= 0) return { 오류: "금액 오류" }; if (잔(a, c) < v) return { 오류: "잔액 부족" }; a.잔액[c] -= v; 기록(a, { 종류: "출금", 통화: c, 금액: v }); 계좌저장(a); return { 계좌: a }; }

export function 현금결제(지불, 받는, 받는금액, 면제) {
  const a = 계좌불러(); if (받는금액 <= 0) return { 오류: "금액 오류" };
  const 지불액 = 변환(받는, 지불, 받는금액);
  const 면제가능 = 면제 && a.포인트 >= 쿠폰값;
  const 수수료 = 면제가능 ? 0 : Math.max(1, Math.ceil(지불액 * 0.01));
  if (잔(a, 지불) < 지불액 + 수수료) return { 오류: "잔액 부족" };
  if (면제가능) a.포인트 -= 쿠폰값;
  a.잔액[지불] = 잔(a, 지불) - (지불액 + 수수료);
  기록(a, { 종류: "현금결제", 통화: 지불, 금액: 지불액, 수수료, 메모: `${받는금액} ${받는}` });
  계좌저장(a); return { 계좌: a, 수수료, 면제됨: 면제가능 };
}
// 외화 사기 — 원화 등 다른 통화로 외화를 산다. 수수료 1%(최소 1)는 내는 통화에서 뺀다. 연습용이라 진짜 외화가 아니다.
export function 외화견적(내는, 사는, 살금액) { const 값 = 변환(사는, 내는, 살금액); return { 값, 수수료: Math.max(1, Math.ceil(값 * 0.01)) }; }
export function 외화사기(내는, 사는, 살금액) {
  const a = 계좌불러(); if (내는 === 사는) return { 오류: "서로 다른 통화를 고르세요" };
  const { 값, 수수료 } = 외화견적(내는, 사는, 살금액); if (!(살금액 > 0) || !(값 > 0)) return { 오류: "금액이 너무 작습니다" };
  if (잔(a, 내는) < 값 + 수수료) return { 오류: `${내는} 잔액 부족` };
  a.잔액[내는] = 잔(a, 내는) - 값 - 수수료; a.잔액[사는] = 잔(a, 사는) + 살금액;
  기록(a, { 종류: "외화구매", 통화: 내는, 금액: 값, 수수료, 메모: `${살금액} ${사는} 받음` }); 계좌저장(a); return { 계좌: a, 값, 수수료 };
}
export function 크레딧결제(받는, 받는금액) {
  const a = 계좌불러(); if (받는금액 <= 0) return { 오류: "금액 오류" };
  const 사용CHF = 변환(받는, "CHF", 받는금액);
  if (a.신용사용 + 사용CHF > a.신용한도) return { 오류: "크레딧 한도 초과" };
  a.신용사용 += 사용CHF; 기록(a, { 종류: "크레딧", 통화: "CHF", 금액: 사용CHF, 메모: `${받는금액} ${받는}` });
  계좌저장(a); return { 계좌: a };
}
export function 상환(금액CHF) {
  const a = 계좌불러(); if (금액CHF <= 0) return { 오류: "금액 오류" }; if (잔(a, "CHF") < 금액CHF) return { 오류: "CHF 잔액 부족" };
  const 갚음 = Math.min(금액CHF, a.신용사용); a.잔액.CHF = 잔(a, "CHF") - 갚음; a.신용사용 -= 갚음;
  기록(a, { 종류: "상환", 통화: "CHF", 금액: 갚음 }); 계좌저장(a); return { 계좌: a };
}
export function 포인트적립(v) { const a = 계좌불러(); a.포인트 += v; 계좌저장(a); return { 계좌: a }; }
export function 로그아웃() { 저장("뱅크_잠금", true); }
export function 해지() { 저장(계좌키, null); }

// 식별 정보 (개인정보 없이 번호계좌 구별)
export function 식별정보() {
  const a = 계좌불러(); if (!a) return null;
  const ids = 장부(); const r = 루트(ids); const 길 = 경로(ids, a.번호);
  return { 번호: a.번호, 루트: r, 포함증명: 확인(a.번호, 길, r), 경로길이: 길.length, 곡선점: 곡선점(a.번호), 장부수: ids.length };
}
