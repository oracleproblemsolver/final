import 난제계산기 from "@/components/난제계산기";
import 경향들 from "@/data/연구경향.json";
export const metadata = { title: "밀레니엄 난제 계산 — 판정틀" };
export default function Problems() {
  const 줄 = Object.values(경향들).flat(), 셈 = (k) => 줄.filter((x) => x.판정 === k).length;
  return (
    <>
      <h1 style={{ margin: "0 0 4px" }}>밀레니엄 난제 계산</h1>
      <p style={{ color: "#475569", marginTop: 0 }}>난제를 증명하지 않습니다. 각 난제와 맞닿은 값을 직접 계산해 구간으로 판정합니다. 연구 코드(연구/경향.py)로 잰 경향은 {줄.length}건이고, 그중 경향 일치 {셈("경향 일치")} · 어긋남 {셈("어긋남")} · 아직 모름 {셈("아직 모름")} · 기술 통계 {셈("기술 통계")} 입니다.</p>
      <난제계산기 경향들={경향들} />
    </>
  );
}
