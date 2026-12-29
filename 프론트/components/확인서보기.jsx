"use client";
// 확인서보기 — 받은 확인서가 이 서버가 서명한 것인지, 가지고 있는 파일이 그 파일인지 확인한다.
import { useState } from "react";
import * as 뱅 from "@/lib/은행";
import { 됨 } from "@/lib/세션";
import s from "./도구.module.css";
export default function 확인서보기() {
  const [c, 놓기] = useState(null), [답, 답놓기] = useState(null), [같, 같놓기] = useState(null);
  async function 확인서(f) { if (!f) return; 같놓기(null); 답놓기(null); try { const x = JSON.parse(await f.text()); 놓기(x); 답놓기(await 뱅.확인서확인(String(x.지문), String(x.요약), String(x.때), String(x.서명))); } catch { 놓기(null); 답놓기({ 말: "확인서 파일을 읽을 수 없거나 서버에 연결할 수 없습니다." }); } }
  async function 원본(f) { if (!f) return; const h = [...new Uint8Array(await crypto.subtle.digest("SHA-256", await f.arrayBuffer()))].map((x) => x.toString(16).padStart(2, "0")).join(""); 같놓기(h === c.지문); }
  const 칸 = (글, 작, f, 형) => <label className={s.드롭} style={{ marginTop: 12 }}><input className={s.숨김} type="file" accept={형} onChange={(e) => { f(e.target.files?.[0]); e.target.value = ""; }} /><b>{글}</b><small>{작}</small></label>;
  return (
    <div className={s.틀}><section className={s.판}><h1 style={{ margin: 0, fontSize: 26 }}>확인서 진위 확인</h1><p className={s.작게}>확인서의 숫자가 한 글자라도 바뀌면 서명이 맞지 않습니다.</p>
      {칸("확인서 올리기", "서버 검증에서 받은 확인서.json", 확인서, ".json")}
      {답 && <p className={s.답}><b className={됨(답) ? s.참 : s.거짓}>{됨(답) ? "참" : "거짓"}</b> {답.말}</p>}
      {c && 됨(답) && <><p>{c.요약} · {new Date(Number(c.때)).toLocaleString("ko-KR")}</p>{칸("원본 파일 올리기", "이 확인서가 말하는 바로 그 파일인지 지문으로 비교합니다. 서버로 보내지 않습니다.", 원본)}{같 !== null && <p className={s.답}><b className={같 ? s.참 : s.거짓}>{같 ? "같은 파일" : "다른 파일"}</b> {같 ? "지문이 확인서와 일치합니다." : "지문이 확인서와 다릅니다."}</p>}</>}
    </section></div>
  );
}
