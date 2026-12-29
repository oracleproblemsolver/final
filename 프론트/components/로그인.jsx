"use client";
// 로그인 — 모든 페이지 오른쪽 위 구석. 누르기 전에는 버튼 하나만 보이고, 어떤 페이지도 로그인을 요구하며 막지 않는다.
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import * as 뱅 from "@/lib/은행";
import { 지켜봄, 들어감, 나감, 됨 } from "@/lib/세션";
import s from "./로그인.module.css";

export default function 로그인() {
  const [번호, 번호놓기] = useState(null), [열림, 열림놓기] = useState(false), [말, 말놓기] = useState(""), [바쁨, 바쁨놓기] = useState(false);
  const 칸 = useRef(null);
  useEffect(() => 지켜봄(번호놓기), []);
  useEffect(() => {
    if (!열림) return;
    const 밖 = (e) => { if (!칸.current?.contains(e.target)) 열림놓기(false); }, 키 = (e) => { if (e.key === "Escape") 열림놓기(false); };
    document.addEventListener("pointerdown", 밖); document.addEventListener("keydown", 키);
    return () => { document.removeEventListener("pointerdown", 밖); document.removeEventListener("keydown", 키); };
  }, [열림]);
  async function 보냄(e) {
    e.preventDefault(); const f = new FormData(e.currentTarget), 새로 = e.nativeEvent.submitter?.value === "개설", 비번 = f.get("비번"), 폼 = e.currentTarget;
    바쁨놓기(true); 말놓기("확인 중… 처음에는 몇 초 걸립니다.");
    const r = await 들어감(() => (새로 ? 뱅.개설(비번) : 뱅.로그인(f.get("번호").trim(), 비번)));
    바쁨놓기(false); 폼.reset(); 말놓기(됨(r) ? (새로 ? "계좌를 만들었습니다. 번호를 꼭 적어 두세요. 다시 알려 드릴 수 없습니다." : "") : r.말);
    if (됨(r) && !새로) 열림놓기(false);
  }
  return (
    <div className={s.칸} ref={칸}>
      <button type="button" className={s.버튼} aria-expanded={열림} onClick={() => { 열림놓기(!열림); 말놓기(""); }}>{번호 === null ? "로그인" : "내 계좌"}</button>
      {열림 && (
        <div className={s.창}>
          {번호 === null ? (
            <form onSubmit={보냄}>
              <label>계좌번호<input name="번호" autoComplete="username" placeholder="새로 만들 때는 비워 두세요" /></label>
              <label>비밀번호<input name="비번" type="password" minLength={8} required autoComplete="current-password" placeholder="8자 이상" /></label>
              <button className={s.주} value="로그인" disabled={바쁨}>로그인</button>
              <button className={s.부} value="개설" disabled={바쁨}>새 계좌 만들기</button>
            </form>
          ) : (
            <>
              <p className={s.번호}>{번호}</p>
              <Link className={s.주} href="/sell/" onClick={() => 열림놓기(false)}>내 판매</Link>
              <button type="button" className={s.부} onClick={() => { 나감(); 열림놓기(false); }}>로그아웃</button>
            </>
          )}
          {말 && <p className={s.말} role="status">{말}</p>}
        </div>
      )}
    </div>
  );
}
