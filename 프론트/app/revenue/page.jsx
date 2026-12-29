import Link from "next/link";
import s from "@/components/참조.module.css";
export const metadata = { title: "수익 구조 — 판정뱅크 비즈니스 모델" };
const 수익원 = [
  { 원천: "거래 수수료", 방식: "현금 결제액의 1% (최소 1). 게임 포인트 50 이상이면 면제(0)", 귀속: "수익 원장(수익.xml)에 통화별 적립" },
  { 원천: "게임포인트 면제 루프", 방식: "미니게임 판정 통과로 포인트 적립 → 수수료 면제에 사용(소진)", 귀속: "사용 유지·재방문 유도(수수료 할인 비용은 포인트로 상쇄)" },
  { 원천: "크레딧 결제", 방식: "한도 안에서 선사용 → CHF 상환. 결제 편의(대출 상품 아님)", 귀속: "회전 편의 제공, 현재 이자 0" },
  { 원천: "직접 판매 마진", 방식: "판매자가 자기 페이앱 계정으로 직접 받음", 귀속: "운영자는 페이앱 리셀러 마진만 페이앱에서 정산" },
  { 원천: "환전", 방식: "CHF 기준 삼각 사이클 일관(차익 0) — 오라클 검증기가 '증명'해야 체결", 귀속: "현재 무스프레드(마진 0). 투명성 우선" },
];
export default function Revenue(){
  return (<div className={s.상세}>
    <h1>수익 구조 — 판정뱅크가 버는 방법</h1>
    <p className={s.설명}>이 서비스가 돈을 버는 핵심은 <b>거래 수수료</b>입니다. 수수료는 저장소(XML)와 분리된 <b>수익 원장</b>에
      통화별로 쌓이고, 면제 거래는 쌓이지 않습니다. 환전은 일부러 차익 0(무스프레드)로 두어 신뢰를 택했습니다.</p>
    <table style={{width:"100%",borderCollapse:"collapse",fontSize:".92rem",margin:"1rem 0"}}>
      <thead><tr style={{textAlign:"left",borderBottom:"2px solid #ddd"}}>
        <th style={{padding:".5rem .4rem"}}>원천</th><th>방식</th><th>귀속</th></tr></thead>
      <tbody>{수익원.map(r=>(
        <tr key={r.원천} style={{borderBottom:"1px solid #eee",verticalAlign:"top"}}>
          <td style={{padding:".5rem .4rem",fontWeight:700,whiteSpace:"nowrap"}}>{r.원천}</td>
          <td style={{padding:".5rem .4rem"}}>{r.방식}</td>
          <td style={{padding:".5rem .4rem",color:"#555"}}>{r.귀속}</td></tr>))}</tbody>
    </table>
    <section className={s.틀} style={{padding:"1rem 1.1rem",margin:"1rem 0"}}>
      <h2 style={{fontSize:"1.05rem",marginTop:0}}>정산은 소유자만 — 웹 관리자 없음</h2>
      <p className={s.설명} style={{margin:0}}>수익 원장은 <b>웹에 열지 않습니다</b>(수익 조회 API·관리자 페이지 없음 — 서비스의 '루트·관리자 없음' 원칙 유지).
        운영자는 서버 인스턴스에 <b>AWS 소유자 권한(SSH/콘솔)</b>으로 접근해 정산 도구(<code>수익조회</code>)로만 합계를 읽습니다.
        회원·금액은 남기지 않고 <b>통화별 집계</b>만 남겨 기밀성도 지킵니다.</p>
    </section>
    <p className={s.링크줄}>결제·수수료 면제를 직접 돌려 보려면 <Link href="/finance/">판정뱅크</Link> · 포인트는 <Link href="/play/">미니게임</Link>에서.</p>
  </div>);
}
