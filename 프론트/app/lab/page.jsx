import Link from "next/link";
import { 묶음들 } from "@/lib/컨텐츠";
export const metadata = { title: "계산 실험 — 판정틀" };
export default function Lab() {
  const g = 묶음들.find((x) => x.이름 === "계산 실험");
  return <><header className="chead" data-tone={g.결}><span className="cicon" aria-hidden="true">🧫</span><div><h1>계산 실험</h1><p>하나를 골라 들어가 파일을 올리고 연산을 누르면, 그 계산의 수치와 네 관점의 경향성이 나옵니다.</p></div></header>
    <div className="feat">{g.것.map(([길, 아이콘, 이름, 말]) => <Link key={길} href={길} className="featcard" data-tone={g.결}><span className="featicon" aria-hidden="true"><i>{아이콘}</i></span><b>{이름}</b><p>{말}</p></Link>)}</div></>;
}
