// 쓰임표 — 이 기능이 무엇을 받아 무엇을 하고 무엇을 내는지. 화면 머리 바로 아래에 둔다.
import { 쓰임 } from "@/lib/쓰임";
export default function 쓰임표({ 길 }) {
  const w = 쓰임[길]; if (!w) return null; const [넣, 하, 나, 아님] = w;
  return <section className="use" aria-label="이 기능이 하는 일"><dl><div><dt>넣는 것</dt><dd>{넣}</dd></div><div><dt>하는 일</dt><dd>{하}</dd></div><div><dt>나오는 것</dt><dd>{나}</dd></div></dl>{아님 && <p>{아님}</p>}</section>;
}
