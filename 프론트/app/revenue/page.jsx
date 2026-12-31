import Link from "next/link";
import 수수료계산기 from "@/components/수수료계산기";
import s from "@/components/참조.module.css";
export const metadata = { title: "수익 구조 — 판정틀" };
const 수익원 = [
  { 원천: "판매 수수료 1%", 방식: "상품이 팔리면 판매액의 1% 만큼 판매자의 크레딧을 차감 (10원 = 1크레딧). 취소되면 돌려줌", 귀속: "판매자가 크레딧을 살 때 운영자의 매출이 됨. 상품 대금은 만지지 않음" },
  { 원천: "사용량 크레딧·요금제", 방식: "월 실행 한도를 넘으면 크레딧을 충전해 더 검증. 100개 1,000원부터 (가격은 예시)", 귀속: "지금은 모의 결제. 실제로 받으려면 결제사 키와 서버 원장 연결이 필요함" },
  { 원천: "크레딧 거래 · 경매장 1%", 방식: "거래가 끝날 때 크레딧의 1% (최소 1). 환불되면 돌려줌", 귀속: "운영자 크레딧으로 쌓이고, 크레딧 화면에서 현금 매출로 바꿈. 돈은 크레딧을 팔 때 이미 들어와 있음" },
  { 원천: "게시판", 방식: "글 수 한도가 요금제마다 다름 (무료 2 · 프로 20 · 팀 100). 글쓴이에게 보내는 응원 크레딧의 1%", 귀속: "요금제와 크레딧 판매로 이어짐. 순위는 팔지 않음." },
  { 원천: "직접 판매 (실제 돈)", 방식: "구매자가 페이앱으로 결제하고, 대금은 판매자 계좌로 바로 정산", 귀속: "운영자는 페이앱 리셀러 마진만 받음. 사업자 등록과 리셀러 계약이 끝나야 시작됨" },
  { 원천: "판정뱅크 수수료 (연습)", 방식: "결제·외화 사기 금액의 1% (최소 1). 게임 포인트 50 이면 결제 수수료 면제", 귀속: "계산이 맞는지 확인하는 용도. 실제 수입이 아님" },
  { 원천: "크레딧 (연습)", 방식: "한도 안에서 먼저 쓰고 CHF 로 갚음. 이자 0", 귀속: "실제 대출 상품이 아님" },
];
export default function Revenue(){
  return (<div className={s.상세}>
    <p className={s.설명}>운영자의 수익은 <b>크레딧과 요금제 판매</b>, 그리고 크레딧으로 받는 <b>판매 수수료 1%</b>입니다. 상품 대금은 페이앱이 판매자에게 바로 정산하고 이 사이트는 맡지 않습니다. 크레딧끼리 사고팔 때도 1%가 운영자에게 갑니다.
      판정뱅크는 수익이 아니라 이 판정 시스템의 신뢰도를 높이기 위해 둔 곳입니다.</p>
    <수수료계산기 />
    <table style={{width:"100%",borderCollapse:"collapse",fontSize:".92rem",margin:"1rem 0"}}>
      <thead><tr style={{textAlign:"left",borderBottom:"2px solid #ddd"}}>
        <th style={{padding:".5rem .4rem"}}>원천</th><th>방식</th><th>귀속</th></tr></thead>
      <tbody>{수익원.map(r=>(
        <tr key={r.원천} style={{borderBottom:"1px solid #eee",verticalAlign:"top"}}>
          <td style={{padding:".5rem .4rem",fontWeight:700,whiteSpace:"nowrap"}}>{r.원천}</td>
          <td style={{padding:".5rem .4rem"}}>{r.방식}</td>
          <td style={{padding:".5rem .4rem",color:"#555"}}>{r.귀속}</td></tr>))}</tbody>
    </table>
    <p className={s.링크줄}>결제·수수료 면제를 직접 돌려 보려면 <Link href="/finance/">판정뱅크</Link> · 포인트는 <Link href="/play/">미니게임</Link>에서.</p>
  </div>);
}
