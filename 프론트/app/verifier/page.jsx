// 판정기 결과 — 프론트가 아니라 백엔드(Rust 오라클 검증기)가 빌드 때 실제로 돌려 낸 판정을 보여준다.
import 결과 from "@/data/판정결과.json";
import 코드판정기 from "@/components/코드판정기";
import s from "@/components/판정기.module.css";

export const metadata = { title: "판정기 결과 — 판정틀" };
const 색 = { 증명: "#15803d", 반례: "#b91c1c", 미결: "#a16207" };

export default function Verifier() {
  const c = 결과.합계;
  return (
    <><코드판정기 />
    <div className={s.틀}>
      <header className={s.머리}>
        <p>이 숫자들은 화면이 지어낸 게 아니라, 백엔드의 <b>오라클 검증기</b>가 실제로 돌려 낸 판정입니다. 각 레이어마다 수천~수만 가지 경우를 만들어 ‘의도한 식을 범위 안에서 지키는가’를 검사합니다.</p>
        <span className={s.주입}>빌드할 때 검증기를 실행해 담은 값 · 환율 사이클 일관: {결과.환율일관}</span>
      </header>

      <div className={s.요약}>
        <div className={`${s.요약칸} ${결과.통과 ? s.게이트 : ""}`}><b>{결과.통과 ? "통과" : "실패"}</b><span>전체 게이트</span></div>
        <div className={s.요약칸}><b>{c.레이어수}</b><span>검사 레이어</span></div>
        <div className={s.요약칸}><b>{c.총사례.toLocaleString()}</b><span>검사한 경우</span></div>
        <div className={s.요약칸}><b>{c.검증기총검출}</b><span>잡아낸 버그</span></div>
      </div>

      <div className={s.목록}>
        {결과.레이어.map((m, i) => (
          <div key={i} className={s.칸}>
            <div className={s.칸머리}>
              <span className={s.이름}>{m.이름}</span>
              <span className={s.뱃지} style={{ background: (색[m.판정] || "#64748b") + "22", color: 색[m.판정] || "#64748b" }}>{m.판정}</span>
            </div>
            <p className={s.검사}>{m.검사}</p>
            <div className={s.지표}>
              <span>검사 {m.사례수.toLocaleString()}건</span>
              <span className={s.킬}>검증기 {m.검증기검출} / 기준선 {m.기준선검출} 검출</span>
              {m.검증기검출 > m.기준선검출 && <span>→ 기준선이 놓친 걸 {m.검증기검출 - m.기준선검출}개 더 잡음</span>}
            </div>
            {m.발견 && <p className={s.발견}>기준선이 놓친 것: {m.발견}</p>}
          </div>
        ))}
      </div>

      <p className={s.꼬리}>파일 검증이 ‘값 하나’를 보는 거라면, 판정기는 같은 원리로 ‘구현 전체’를 수천 번 두들겨 봅니다.</p>
    </div></>
  );
}
