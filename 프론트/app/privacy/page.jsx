import 판매자표시 from "@/components/판매자표시";
import s from "@/components/도구.module.css";
export const metadata = { title: "개인정보 처리방침 — 판정틀" };
const 표 = [
  ["비밀번호", "로그인", "되돌릴 수 없게 바꾼 값만 저장", "계좌가 있는 동안"],
  ["휴대폰 번호 (결제할 때)", "페이앱 결제창을 여는 데", "페이앱에 건네고 이 서버에는 저장하지 않음", "저장하지 않음"],
  ["접속 주소(IP)", "계좌 · 댓글 도배와 비밀번호 추측을 막는 데", "바꾼 값으로 횟수만 셈", "제한이 풀릴 때까지"],
  ["결제 · 환불 기록", "지급과 환불", "주문번호 · 금액 · 때 · 상태. 카드번호는 받지 않음", "5년 (전자상거래법)"],
  ["올린 파일", "계산", "브라우저 안에서 계산. 서버 검증을 누르면 계산한 뒤 바로 버리고 지문과 개수만 남김", "저장하지 않음"],
  ["게시글 · 댓글 · 별명", "게시판에 보이는 데", "쓴 그대로 공개. 계좌번호는 공개하지 않음", "지울 때까지"],
];
export default function Privacy() {
  return <><header className="chead" data-tone="주황"><span className="cicon" aria-hidden="true">🔏</span><div><h1>개인정보 처리방침</h1><p>무엇을 받고, 어디에 쓰고, 언제 지우는지입니다. 이름과 이메일은 받지 않습니다.</p></div></header>
    <div className={s.틀}>
      <section className={s.판}><h2>받는 것</h2><div className={s.표틀}><table><thead><tr><th>무엇</th><th>왜</th><th>어떻게</th><th>언제까지</th></tr></thead><tbody>{표.map((r) => <tr key={r[0]}>{r.map((x, i) => <td key={i} style={{ whiteSpace: "normal" }}>{i ? x : <b>{x}</b>}</td>)}</tr>)}</tbody></table></div></section>
      <section className={s.판}><h2>맡기는 곳</h2><p><b>페이앱(결제)</b>: 결제할 때 휴대폰 번호, 상품 이름, 금액, 주문번호를 받습니다. 카드 정보는 페이앱이 직접 받습니다.</p><p><b>Amazon Web Services(서버)</b>: 위 기록을 호주 시드니에 있는 서버에 둡니다.</p></section>
      <section className={s.판}><h2>브라우저에 남는 것</h2><p>로그인 토큰, 고친 코드, 로그인하지 않았을 때의 횟수와 기록은 이 브라우저에만 있습니다. 브라우저의 사이트 데이터를 지우면 사라집니다. 광고나 방문 추적 쿠키는 쓰지 않습니다.</p></section>
      <section className={s.판}><h2>보고 고치고 지우려면</h2><p>글과 댓글은 게시판에서 직접 지울 수 있습니다. 계좌나 다른 기록을 보거나 지우려면 아래 연락처로 계좌번호와 함께 알려 주세요. 법으로 보관해야 하는 결제 기록은 그 기간이 지난 뒤 지웁니다.</p><판매자표시 길게 /><p className={s.작게} style={{ marginTop: 14 }}>2026년 12월 30일부터 적용합니다.</p></section>
    </div></>;
}
