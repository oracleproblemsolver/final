// 게임 판정 — 게임 코드가 '주장한 식·계약'을 지키는지 백엔드가 판정한 결과(빌드 주입).
import 목록 from "@/data/게임판정.json";
import 성장계산기 from "@/components/성장계산기";
import s from "@/components/판정기.module.css";

export const metadata = { title: "게임 판정 — 판정틀" };
const 색 = { "증명": "#15803d", "통과": "#15803d", "경향 일치": "#4338ca", "반례": "#b91c1c", "거짓": "#b91c1c", "미결": "#a16207" };

export default function GameCheck() {
  const 참 = 목록.filter((x) => x.판정 === "증명" || x.판정 === "통과").length;
  const 반례 = 목록.filter((x) => x.판정 === "반례" || x.판정 === "거짓").length;
  return (
    <div className={s.틀}>
      <header className={s.머리}>
        <h1>게임 판정</h1>
        <p>게임을 하는 화면이 아니라, <b>게임 코드를 판정 대상</b>으로 세운 결과입니다. 성장 곡선·합산·자료형 한계 같은 게 ‘주장한 식’을 지키는지 백엔드가 가립니다.</p>
        <span className={s.주입}>빌드할 때 게임/판정.py 를 실행해 담은 값 · 증명 {참} · 반례 {반례}</span>
      </header>
      <성장계산기 />
      <div className={s.목록}>
        {목록.map((m, i) => (
          <div key={i} className={s.칸}>
            <div className={s.칸머리}>
              <span className={s.이름}>{m.항목}</span>
              <span className={s.뱃지} style={{ background: (색[m.판정] || "#64748b") + "22", color: 색[m.판정] || "#64748b" }}>{m.판정}</span>
            </div>
            <p className={s.검사}>{m.대상}</p>
            {m.설명 && <p className={s.발견} style={{ background: "#f8fafc", border: "1px solid #e2e8f0", color: "#475569" }}>{m.설명}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}
