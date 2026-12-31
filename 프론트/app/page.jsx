// 메인 — 들어오자마자 파일을 올려 연산하고, 아래에서 컨텐츠를 고른다.
import Link from "next/link";
import 파일검증기 from "@/components/파일검증기";
import 빠른판정 from "@/components/빠른판정";
import 쓰임표 from "@/components/쓰임표";
import 윗글 from "@/components/윗글";
import { 묶음들 } from "@/lib/컨텐츠";

export default function 홈() {
  return (
    <>
      <section className="hero"><h1>파일을 올리면<br />숫자와 경향으로 판정합니다</h1>
        <p>참·거짓·미결을 가리고, 같은 자료를 수치해석 · 선형대수 · 산술 텐서 기하 · 대수기하의 네 관점에서 읽어 수치 경향성을 보여 줍니다.</p></section>
      <쓰임표 길="/" />
      <파일검증기 제목="파일 검증" 큰제목={false} />
      <윗글 />
      <section className="sec"><h2>값 하나만 바로 보기</h2><빠른판정 /></section>
      {묶음들.map((g) => (
        <section key={g.이름} className="sec"><h2>{g.이름}</h2><div className="feat">
          {g.것.map(([길, 아이콘, 이름, 말]) => <Link key={길} href={길} className="featcard" data-tone={g.결}><span className="featicon" aria-hidden="true"><i>{아이콘}</i></span><b>{이름}</b><p>{말}</p></Link>)}
        </div></section>
      ))}
    </>
  );
}
