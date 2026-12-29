// 게임 판정기 (서버 컴포넌트가 데이터 조립 → 클라이언트 목록이 필터·렌더)
//   데이터는 퍼사드(lib/데이터)로 빌드 타임 주입, 상호작용(필터)만 클라이언트 컴포넌트.
import { 판정행들, 요약 } from "@/lib/데이터";
import 판정목록 from "@/components/판정목록";

export const metadata = { title: "게임 판정기 — 판정틀" };

export default function 게임() {
  const 행들 = 판정행들();
  const q = 요약();
  return (
    <>
      <section className="hero" style={{ paddingBottom: 12 }}>
        <h1 style={{ fontSize: 34 }}>게임 판정기</h1>
        <p>게임을 하는 화면이 아니라, <b>게임 코드를 판정 대상으로</b> 세운 결과입니다. 주장한 식·계약을 지키는지 가립니다.</p>
        <p className="sub">대상 {q.전체}개 · 참 {q.참} · 거짓 {q.거짓}(오버플로·발산) · 경향 {q.경향} — 반례는 두 자리 분해로 고쳐 증명.</p>
      </section>
      <section className="sec" style={{ marginTop: 24 }}>
        <판정목록 행들={행들} />
      </section>
    </>
  );
}
