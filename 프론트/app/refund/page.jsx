import Link from "next/link";
import 판매자표시 from "@/components/판매자표시";
import { 환불줄 } from "@/components/환불표";
import s from "@/components/도구.module.css";
export const metadata = { title: "환불 규정 — 판정틀" };
export default function Refund() {
  return <><header className="chead" data-tone="주황"><span className="cicon" aria-hidden="true">↩️</span><div><h1>환불 규정</h1><p>크레딧과 요금제를 산 뒤 돌려받는 기준과 방법입니다.</p></div></header>
    <div className={s.틀}>
      <section className={s.판}><h2>얼마를 돌려받나</h2><div className={s.표틀}><table><thead><tr><th>언제</th><th>크레딧</th><th>요금제</th></tr></thead><tbody>{환불줄.map((r) => <tr key={r[0]}>{r.map((x, i) => (i ? <td key={i}>{x}</td> : <th key={i} scope="row" style={{ textAlign: "left", fontWeight: 600 }}>{x}</th>))}</tr>)}</tbody></table></div>
        <p>남은 크레딧만큼은 <b>낸 돈 × 남은 개수 ÷ 받은 개수</b>입니다. 보너스로 더 받은 크레딧도 받은 개수에 넣습니다. 여러 번 샀으면 먼저 산 크레딧부터 쓴 것으로 봅니다.</p>
        <p>요금제는 결제한 날을 첫날로 셉니다. 그 달 실행이 무료 한도(30회) 안이면 안 쓴 것으로 봅니다. 같은 요금제를 이어 샀으면 나중에 산 것부터 신청합니다. 1원 아래는 버립니다.</p></section>
      <section className={s.판}><h2>예</h2><ul><li>600 크레딧을 5,000원에 사고 150개를 쓴 뒤 3일째에 신청하면 5,000 × 450 ÷ 600 = <b>3,750원</b></li><li>같은 상태로 20일째에 신청하면 3,750원에서 10%를 뺀 <b>3,375원</b></li><li>한 번도 안 쓰고 5일째에 신청하면 <b>5,000원 전액</b></li></ul></section>
      <section className={s.판}><h2>신청하는 방법</h2><ol><li>결제한 아이디로 로그인합니다.</li><li><Link href="/credit/">크레딧 화면</Link>의 <b>결제 내역</b>에서 <b>환불 신청</b>을 누릅니다. 돌려받을 금액이 먼저 나옵니다.</li><li>신청한 날부터 <b>영업일 3일 안에</b> 결제한 수단으로 돌려드립니다. 카드사에 따라 명세서에 보이기까지 며칠 더 걸릴 수 있습니다.</li></ol><p>신청하면 돌려받을 몫의 크레딧이나 요금제 기간이 바로 빠지고, 처리되기 전에는 신청을 거둘 수 있습니다. 로그인할 수 없으면 아래 연락처로 알려 주세요.</p></section>
      <section className={s.판}><h2>전액 돌려받는 경우</h2><p>설명과 다르거나 판매자 잘못으로 쓸 수 없었으면, 쓴 양과 상관없이 산 날부터 3개월 안, 그 사실을 안 날부터 30일 안에 알려 주세요. 뺀 금액 없이 돌려드립니다. 이중 결제도 전액 돌려드립니다.</p><p>미성년자가 법정대리인의 동의 없이 결제했으면 본인이나 법정대리인이 취소할 수 있습니다.</p></section>
      <section className={s.판}><h2>환불하지 않는 것</h2><p>무료 실행 횟수, 모의 결제로 받은 크레딧, 이미 쓰거나 다른 회원에게 보낸 크레딧, 다른 회원에게 받거나 산 크레딧은 이 사이트가 돈으로 환불하지 않습니다. 크레딧을 현금으로 바꾸는 출금은 없습니다.</p><p>회원이 파는 <Link href="/sell/">직접 판매</Link> 상품은 그 판매자가 페이앱에서 환불합니다. 이 사이트는 중개자이며 거래 당사자가 아닙니다. <Link href="/trade/">경매장</Link>에서 산 것은 받았다고 누르기 전이면 “문제 있음”을 누르세요. 끝난 거래는 판 회원에게 환불을 요청할 수 있고, 환불되면 낸 크레딧이 수수료까지 돌아옵니다. 현금으로 산 크레딧은 판 회원이 페이앱에서 돈을 환불합니다.</p></section>
      <section className={s.판}><h2>판매자와 연락처</h2><판매자표시 길게 /><p className={s.작게} style={{ marginTop: 14 }}>이 규정보다 법이 소비자에게 유리하면 법을 따릅니다. 다툼이 있으면 1372 소비자상담센터에서 상담받을 수 있습니다. 2026년 12월 30일부터 적용합니다.</p></section>
    </div></>;
}
