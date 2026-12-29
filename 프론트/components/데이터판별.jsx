"use client";
// 데이터 참·거짓 판별 — CSV 파일을 올리면 각 줄을 '값이 범위 안인가'로 검사한다. 브라우저에서 바로.
import { useEffect, useState } from "react";
import { 판별하기, 예시CSV } from "@/lib/판별";
import { 기록추가 } from "@/lib/기록";
import { 불러, 저장 } from "@/lib/브릿지";
import s from "./데이터판별.module.css";

const 색 = { 참: "#15803d", 거짓: "#b91c1c", 미결: "#a16207", 기각: "#64748b" };

export default function 데이터판별() {
  const [결과, 결과놓기] = useState(null);
  const [파일명, 파일명놓기] = useState("");

  // 예제 페이지에서 넘어온 데이터가 있으면 바로 판별
  useEffect(() => {
    const 미리 = 불러("데이터_미리", null);
    if (미리 && 미리.글) { 저장("데이터_미리", null); 처리(미리.글, 미리.이름 || "예제.csv"); }
  }, []);

  function 처리(글, 이름) {
    파일명놓기(이름); const r = 판별하기(글); 결과놓기(r);
    if (!r.오류) 기록추가({ 종류: "데이터", 제목: 이름, 참: r.참, 거짓: r.거짓, 미결: r.미결, 전체: r.전체, 판정: r.요약판정 });
  }
  function 파일선택(e) { const f = e.target.files?.[0]; if (!f) return; const r = new FileReader(); r.onload = () => 처리(String(r.result), f.name); r.readAsText(f); }
  function 예시() { 처리(예시CSV, "예시.csv"); }

  return (
    <div className={s.틀}>
      <header className={s.머리}>
        <h1>데이터 참·거짓 판별</h1>
        <p>CSV 파일을 올리면 각 줄의 <b>값</b>이 정해 둔 <b>범위(하한~상한)</b> 안에 있는지 검사합니다.</p>
        <p className={s.규칙}>범위 안이면 <span style={{ color: 색.참 }}>참</span>, 벗어나면 <span style={{ color: 색.거짓 }}>거짓</span>, 경계에 딱 걸치면 <span style={{ color: 색.미결 }}>미결</span>.</p>
      </header>

      <div className={s.업로드}>
        <label className={s.드롭}>
          <input type="file" accept=".csv,.tsv,.txt" onChange={파일선택} hidden />
          <span className={s.드롭아이콘}>⬆</span>
          <b>CSV 파일 올리기</b>
          <small>머리글에 <code>값, 하한, 상한</code> (또는 value, low, high) 열이 필요합니다</small>
        </label>
        <button className={s.예시버튼} onClick={예시}>예시 데이터로 해보기</button>
      </div>

      {결과 && 결과.오류 && <div className={s.오류}>{결과.오류}</div>}

      {결과 && !결과.오류 && (
        <div className={s.결과}>
          <div className={s.요약}>
            <span className={s.파일}>{파일명}</span>
            <div className={s.칸들}>
              <div className={s.칸} style={{ borderColor: 색.참 }}><b style={{ color: 색.참 }}>{결과.참}</b><span>참</span></div>
              <div className={s.칸} style={{ borderColor: 색.거짓 }}><b style={{ color: 색.거짓 }}>{결과.거짓}</b><span>거짓</span></div>
              <div className={s.칸} style={{ borderColor: 색.미결 }}><b style={{ color: 색.미결 }}>{결과.미결}</b><span>미결</span></div>
              <div className={s.칸}><b>{결과.전체}</b><span>전체 줄</span></div>
            </div>
            <p className={s.총평}>전체 판정: <b style={{ color: 색[결과.요약판정] }}>{결과.요약판정}</b>
              {결과.요약판정 === "거짓" && " — 범위를 벗어난 줄이 있습니다"}
              {결과.요약판정 === "참" && " — 모든 줄이 범위 안입니다"}
              {결과.요약판정 === "미결" && " — 경계에 걸친 줄이 있습니다"}
            </p>
          </div>

          <div className={s.표틀}>
            <table className={s.표}>
              <thead><tr><th>줄</th><th>값</th><th>하한</th><th>상한</th><th>판정</th></tr></thead>
              <tbody>
                {결과.결과.slice(0, 100).map((r) => (
                  <tr key={r.줄}>
                    <td>{r.줄}</td><td>{r.값}</td><td>{r.하한}</td><td>{r.상한}</td>
                    <td><span className={s.뱃지} style={{ background: 색[r.판정] + "22", color: 색[r.판정] }}>{r.판정}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {결과.결과.length > 100 && <p className={s.더보기}>…외 {결과.결과.length - 100}줄</p>}
          </div>
        </div>
      )}
    </div>
  );
}
