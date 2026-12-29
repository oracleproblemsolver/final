"use client";
// 예제 데이터 — 버튼 한 번으로 판별 페이지에 데이터를 실어 보낸다.
import { useRouter } from "next/navigation";
import { 예제들 } from "@/lib/예제들";
import { 저장 } from "@/lib/브릿지";
import s from "./예제.module.css";

export default function 예제() {
  const router = useRouter();
  function 해보기(e) { 저장("데이터_미리", { 글: e.csv, 이름: e.제목 + ".csv" }); router.push("/data/"); }
  return (
    <div className={s.틀}>
      <header className={s.머리}>
        <h1>예제 데이터</h1>
        <p>버튼을 누르면 그 데이터로 바로 참·거짓 판별을 해봅니다. 직접 만든 CSV는 <b>데이터 판별</b>에서 올리면 됩니다.</p>
      </header>
      <div className={s.목록}>
        {예제들.map((e) => (
          <div key={e.id} className={s.칸}>
            <b className={s.제목}>{e.제목}</b>
            <p className={s.설명}>{e.설명}</p>
            <pre className={s.미리}>{e.csv.split("\n").slice(0, 4).join("\n")}{e.csv.split("\n").length > 4 ? "\n…" : ""}</pre>
            <button className={s.버튼} onClick={() => 해보기(e)}>이 데이터로 판별 →</button>
          </div>
        ))}
      </div>
    </div>
  );
}
