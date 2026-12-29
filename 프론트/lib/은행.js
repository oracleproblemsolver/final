// 판정뱅크 클라이언트 — 결제 백엔드(서버.java) REST 호출. 토큰은 브릿지 저장(앱·웹 공용).
// 기본 베이스는 같은 출처의 /api (nginx 리버스 프록시 뒤). 백엔드 주소를 바꿀 수 있다(VPN 등).
import { 저장, 불러 } from "@/lib/브릿지";

const 베이스키 = "판정뱅크_API", 토큰키 = "판정뱅크_토큰";
export function API() { return 불러(베이스키, (typeof process !== "undefined" && process.env.NEXT_PUBLIC_판정뱅크_API) || "/api"); }
export function API설정(url) { 저장(베이스키, url); }
export function 토큰() { return 불러(토큰키, null); }
export function 토큰설정(t) { 저장(토큰키, t); }
export function 로그아웃() { 저장(토큰키, null); }

async function 호출(길, opt = {}) {
  const 머리 = { "Content-Type": "application/json", ...(opt.머리 || {}) };
  const t = 토큰(); if (t && opt.인증 !== false) 머리["Authorization"] = "Bearer " + t;
  const r = await fetch(API() + 길, { method: opt.method || "GET", headers: 머리, body: opt.몸 ? JSON.stringify(opt.몸) : undefined });
  const 글 = await r.text();
  try { return JSON.parse(글); } catch { return { 성공: false, 말: "응답 파싱 실패: " + 글.slice(0, 80) }; }
}

export const 개설   = (비번) => 호출("/개설", { method: "POST", 몸: { 비번 }, 인증: false });
export const 로그인  = (계좌번호, 비번) => 호출("/로그인", { method: "POST", 몸: { 계좌번호, 비번 }, 인증: false });
export const 나      = () => 호출("/나");
export const 예금    = (전표) => 호출("/예금", { method: "POST", 몸: { 전표 } });   // 소유자가 발행한 1회용 전표
export const 판매자등록 = (아이디, 연동키, 연동값) => 호출("/판매자등록", { method: "POST", 몸: { 아이디, 연동키, 연동값 } });
export const 상품등록 = (이름, 가격) => 호출("/상품등록", { method: "POST", 몸: { 이름, 가격 } });
export const 상품내림 = (상품번호) => 호출("/상품내림", { method: "POST", 몸: { 상품번호 } });
export const 판매내역 = () => 호출("/판매내역");
export const 출금    = (통화, 금액) => 호출("/출금", { method: "POST", 몸: { 통화, 금액 } });
export const 현금결제 = (지불통화, 받는통화, 받는금액, 면제) => 호출("/현금결제", { method: "POST", 몸: { 지불통화, 받는통화, 받는금액, 면제: String(!!면제) } });
export const 크레딧결제 = (받는통화, 받는금액) => 호출("/크레딧결제", { method: "POST", 몸: { 받는통화, 받는금액 } });
export const 상환    = (금액CHF) => 호출("/상환", { method: "POST", 몸: { 금액CHF } });
export const 환율조회 = () => 호출("/환율", { 인증: false });
export const 무결성조회 = () => 호출("/무결성", { 인증: false });
