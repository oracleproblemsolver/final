import s from "@/components/원리.module.css";
export const metadata = { title: "원리 — 판정틀" };
const 단계 = [
  { n: "1", 제목: "범위를 정한다", 본문: "지켜야 할 값의 아래·위 한계(하한·상한)를 정합니다. 예: 체온 36.1~37.2℃." },
  { n: "2", 제목: "값을 넣는다", 본문: "검사할 값을 파일(CSV)로 올리거나 메인의 정상 범위 칸에 직접 넣습니다." },
  { n: "3", 제목: "범위와 비교한다", 본문: "하한 ≤ 값 ≤ 상한 인지 봅니다. 정답을 몰라도, 범위만 있으면 판정이 섭니다." },
  { n: "4", 제목: "참·거짓·미결로 가린다", 본문: "범위 안이면 참, 벗어나면 거짓, 경계에 딱 걸치면 미결. 거짓엔 '왜 벗어났는지'가 남습니다." },
];
export default function How() {
  return (
    <div className={s.틀}>
      <header className={s.머리}>
        <h1>어떻게 판별하나</h1>
        <p>이 웹은 ‘정답’을 구하지 않습니다. 값이 정해 둔 <b>범위를 지키는지</b>만 봅니다. 그래서 정답을 몰라도 참·거짓을 가릴 수 있어요.</p>
      </header>

      <ol className={s.단계}>
        {단계.map((d) => (
          <li key={d.n}><span className={s.번호}>{d.n}</span><div><b>{d.제목}</b><p>{d.본문}</p></div></li>
        ))}
      </ol>

      <figure className={s.그림}>
        <img src="/전체알고리즘.svg" alt="판정 알고리즘 전체 그림" />
        <figcaption>전체 알고리즘 — 입력부터 참·거짓·미결 판정, 저장까지</figcaption>
      </figure>

      <div className={s.더}>
        <h2>더 자세히</h2>
        <p>네 갈래 해석, 세 값 불린(참·거짓·미결), 저장·보안 같은 자세한 구조와 코드는 GitHub README 에 정리돼 있습니다.</p>
        <a className={s.깃버튼} href="https://github.com/oracleproblemsolver/final" target="_blank" rel="noreferrer">GitHub 에서 보기 →</a>
      </div>
    </div>
  );
}
