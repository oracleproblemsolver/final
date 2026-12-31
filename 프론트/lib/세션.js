// 세션 — 서버 계좌 로그인 상태를 모든 화면이 함께 본다. 토큰은 lib/은행.js 가 보관한다.
import { 저장, 불러 } from "@/lib/브릿지";
import * as 뱅 from "@/lib/은행";
const 번호키 = "판정뱅크_번호", 지난키 = "판정뱅크_지난번호", 알림 = "판정세션";
export const 됨 = (r) => String(r?.성공) === "true";
export const 지난번호 = () => 불러(지난키, "") || "";   // 이 브라우저에서 마지막으로 쓴 아이디. 비밀번호는 남기지 않는다
export const 현재 = () => (뱅.토큰() ? 불러(번호키, "") : null);
const 바꿈 = () => window.dispatchEvent(new Event(알림));
export function 지켜봄(f) { f(현재()); const g = () => f(현재()); window.addEventListener(알림, g); window.addEventListener("storage", g); return () => { window.removeEventListener(알림, g); window.removeEventListener("storage", g); }; }
export async function 들어감(일) {
  let r; try { r = await 일(); } catch { return { 성공: "false", 말: "서버에 연결할 수 없습니다. 잠시 뒤 다시 해 주세요." }; }
  if (됨(r)) { 뱅.토큰설정(r.토큰); 저장(번호키, r.계좌번호); 저장(지난키, r.아이디 || r.계좌번호); 뱅.만료지움(); 바꿈(); }
  return r;
}
export function 나감() { if (뱅.토큰()) 뱅.서버로그아웃().catch(() => {}); 뱅.로그아웃(); 저장(번호키, null); 바꿈(); }
