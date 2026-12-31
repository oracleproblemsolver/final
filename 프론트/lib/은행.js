// 판정뱅크 클라이언트 — 결제 백엔드(서버.java) REST 호출. 토큰은 브릿지 저장(앱·웹 공용).
// 기본 베이스는 같은 출처의 /api (nginx 리버스 프록시 뒤). 백엔드 주소를 바꿀 수 있다(VPN 등).
import { 저장, 불러 } from "@/lib/브릿지";

const 번호키 = "판정뱅크_번호", 만료키 = "판정뱅크_만료";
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
  try { const 답 = JSON.parse(글); if (t && opt.인증 !== false && 답.말 === "로그인 필요" && 토큰() === t) 만료(); return 답; } catch { return { 성공: false, 말: "응답 파싱 실패: " + 글.slice(0, 80) }; }
}

// 서버가 모르는 토큰이면 로그인이 풀린 것이다. 지워야 로그인 칸이 다시 나온다.
function 만료() { 로그아웃(); 저장(번호키, null); 저장(만료키, true); if (typeof window !== "undefined") window.dispatchEvent(new Event("판정세션")); }
export const 만료됐나 = () => !!불러(만료키, false);
export const 만료지움 = () => 저장(만료키, null);

export const 가입    = (아이디, 비번, 이메일, 동의) => 호출("/가입", { method: "POST", 몸: { 아이디, 비번, 이메일, 동의: String(!!동의) }, 인증: false });
export const 로그인  = (아이디, 비번) => 호출("/로그인", { method: "POST", 몸: { 아이디, 비번 }, 인증: false });   // 옛 계좌번호도 받는다
export const 비번재설정 = (아이디, 코드, 비번) => 호출("/비번재설정", { method: "POST", 몸: { 아이디, 코드, 비번 }, 인증: false });
export const 아이디설정 = (비번, 아이디, 이메일, 동의) => 호출("/아이디설정", { method: "POST", 몸: { 비번, 아이디, 이메일, 동의: String(!!동의) } });
export const 내계정  = () => 호출("/내계정");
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
export const 서버로그아웃 = () => 호출("/로그아웃", { method: "POST", 몸: {} });
export const 내구독  = () => 호출("/내구독");
export const 실행    = (줄수, 이름) => 호출("/실행", { method: "POST", 몸: { 줄수, 이름 } });
export const 구독주문 = (종류, 대상, 휴대폰) => 호출("/구독주문", { method: "POST", 몸: { 종류, 대상, 휴대폰 } });
export const 구독승인 = (주문번호, 금액) => 호출("/구독승인", { method: "POST", 몸: { 주문번호, 금액 } });
export const 구독해지 = (취소) => 호출("/구독해지", { method: "POST", 몸: { 취소: String(!!취소) } });
export const 서버검증 = (키, 매개, 이름, 자료) => 호출("/서버검증", { method: "POST", 몸: { 키, 매개, 이름, 자료 } });
export const 확인서확인 = (지문, 요약, 때, 서명) => 호출("/확인서확인", { method: "POST", 몸: { 지문, 요약, 때, 서명 }, 인증: false });
export const 크레딧보내기 = (받는, 값) => 호출("/크레딧보내기", { method: "POST", 몸: { 받는, 값 } });
export const 크레딧출금 = (값) => 호출("/크레딧출금", { method: "POST", 몸: { 값 } });
export const 크레딧상품올림 = (이름, 값) => 호출("/크레딧상품올림", { method: "POST", 몸: { 이름, 값 } });
export const 크레딧상품내림 = (상품번호) => 호출("/크레딧상품내림", { method: "POST", 몸: { 상품번호 } });
export const 크레딧상품보기 = (상품번호) => 호출("/크레딧상품보기", { method: "POST", 몸: { 상품번호 }, 인증: false });
export const 크레딧상품사기 = (상품번호, 값) => 호출("/크레딧상품사기", { method: "POST", 몸: { 상품번호, 값 } });
// 게시판 — 읽기는 로그인 없이도 된다. 손님 = 참이면 토큰을 보내지 않아 서버가 잠깐 담아 둔 목록을 받는다
export const 게시판 = (정렬, 쪽, 손님) => 호출("/게시판", { method: "POST", 몸: { 정렬, 쪽 }, 인증: !손님 });
export const 글보기 = (번호) => 호출("/글보기", { method: "POST", 몸: { 번호 } });
export const 내게시 = () => 호출("/내게시");
export const 글쓰기 = (번호, 제목, 본문, 실험) => 호출("/글쓰기", { method: "POST", 몸: { 번호, 제목, 본문, 실험 } });
export const 글지움 = (번호) => 호출("/글지움", { method: "POST", 몸: { 번호 } });
export const 글신고 = (번호) => 호출("/글신고", { method: "POST", 몸: { 번호 } });
export const 글응원 = (번호, 값) => 호출("/글응원", { method: "POST", 몸: { 번호, 값 } });
export const 댓글쓰기 = (번호, 본문) => 호출("/댓글쓰기", { method: "POST", 몸: { 번호, 본문 } });
export const 댓글지움 = (번호) => 호출("/댓글지움", { method: "POST", 몸: { 번호 } });
export const 별명짓기 = (이름) => 호출("/별명", { method: "POST", 몸: { 이름 } });
// 환불과 판매자 정보
export const 환불신청 = (주문번호, 환불액) => 호출("/환불신청", { method: "POST", 몸: { 주문번호, 환불액 } });
export const 환불취소 = (주문번호) => 호출("/환불취소", { method: "POST", 몸: { 주문번호 } });
export const 환불완료 = (주문번호) => 호출("/환불완료", { method: "POST", 몸: { 주문번호 } });
export const 판매자정보 = () => 호출("/판매자정보", { 인증: false });
export const 크레딧돌려주기 = (거래번호) => 호출("/크레딧돌려주기", { method: "POST", 몸: { 거래번호 } });
export const 크레딧환불요청 = (거래번호) => 호출("/크레딧환불요청", { method: "POST", 몸: { 거래번호 } });
// 경매장 — 크레딧 ↔ 물건 · 도움 · 현금
export const 경매장 = (번호) => 호출("/경매장", { method: "POST", 몸: { 번호: 번호 || "" } });
export const 경매올리기 = (몸) => 호출("/경매올리기", { method: "POST", 몸 });
export const 경매수락 = (번호) => 호출("/경매수락", { method: "POST", 몸: { 번호 } });
export const 경매입찰 = (번호, 값) => 호출("/경매입찰", { method: "POST", 몸: { 번호, 값 } });
export const 경매현금 = (번호, 휴대폰) => 호출("/경매현금", { method: "POST", 몸: { 번호, 휴대폰 } });
export const 경매일 = (번호, 일) => 호출("/경매일", { method: "POST", 몸: { 번호, 일 } });
export const 경매판단 = (번호, 결정) => 호출("/경매판단", { method: "POST", 몸: { 번호, 결정 } });
export const 경매말 = (번호, 말) => 호출("/경매말", { method: "POST", 몸: { 번호, 말 } });
export const 수수료현금 = (값, 원) => 호출("/수수료현금", { method: "POST", 몸: { 값, 원 } });
// 관리 — 운영 계좌가 아니면 서버가 '없는 주소' 라고 답한다
export const 관리 = () => 호출("/관리", { method: "POST", 몸: {} });
export const 관리회원 = (찾기) => 호출("/관리회원", { method: "POST", 몸: { 찾기 } });
export const 관리재설정 = (아이디, 비번) => 호출("/관리재설정", { method: "POST", 몸: { 아이디, 비번 } });
export const 관리글 = (번호, 일) => 호출("/관리글", { method: "POST", 몸: { 번호, 일 } });
