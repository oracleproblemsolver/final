"use client";
// 로그인 — 모든 페이지 오른쪽 위 구석. 누르기 전에는 버튼 하나만 보이고, 어떤 페이지도 로그인을 요구하며 막지 않는다.
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import * as 뱅 from "@/lib/은행";
import { 지켜봄, 들어감, 나감, 됨, 지난번호 } from "@/lib/세션";
import s from "./로그인.module.css";

export default function 로그인() {
  const [번호, 번호놓기] = useState(null), [열림, 열림놓기] = useState(false), [말, 말놓기] = useState(""), [바쁨, 바쁨놓기] = useState(false), [새로, 새로놓기] = useState(false), [방금, 방금놓기] = useState(""), [복사됨, 복사됨놓기] = useState(false);
  const 칸 = useRef(null);
  useEffect(() => 지켜봄((n) => { 번호놓기(n); if (n === null) { 방금놓기(""); if (뱅.만료됐나()) 말놓기("로그인이 풀렸습니다. 다시 로그인하세요."); } }), []);
  useEffect(() => {
    if (!열림) return;
    const 밖 = (e) => { if (!칸.current?.contains(e.target)) 열림놓기(false); }, 키 = (e) => { if (e.key === "Escape") 열림놓기(false); };
    document.addEventListener("pointerdown", 밖); document.addEventListener("keydown", 키);
    return () => { document.removeEventListener("pointerdown", 밖); document.removeEventListener("keydown", 키); };
  }, [열림]);
  const 열기 = () => { if (번호 !== null) 뱅.나().catch(() => {});   // 풀린 로그인이면 여기서 알아차려 로그인 칸으로 바뀐다
    열림놓기(!열림); 새로놓기(false); 말놓기(번호 === null && 뱅.만료됐나() ? "로그인이 풀렸습니다. 다시 로그인하세요." : ""); };
  async function 보냄(e) {
    e.preventDefault(); const 폼 = e.currentTarget, f = new FormData(폼), 비번 = f.get("비번"), 친번호 = (f.get("번호") || "").trim();
    if (!새로 && !친번호) return 말놓기("계좌번호를 넣으세요. 처음이면 아래의 새 계좌 만들기를 누르세요.");
    if (새로 && 비번 !== f.get("비번확인")) return 말놓기("두 비밀번호가 다릅니다. 다시 넣으세요.");
    바쁨놓기(true); 말놓기("확인 중… 처음에는 몇 초 걸립니다.");
    const r = await 들어감(() => (새로 ? 뱅.개설(비번) : 뱅.로그인(친번호, 비번))); 바쁨놓기(false);
    if (!됨(r)) { for (const x of 폼.querySelectorAll("input[type=password]")) x.value = ""; return 말놓기(새로 ? r.말 : /틀림/.test(r.말) ? "계좌번호나 비밀번호가 맞지 않습니다. 계좌번호는 가입할 때 나온 CH-판정-으로 시작하는 번호입니다. 5번 틀리면 15분 동안 막힙니다." : r.말); }
    if (새로) { 방금놓기(r.계좌번호); 복사됨놓기(false); 말놓기(""); 새로놓기(false); } else { 말놓기(""); 열림놓기(false); }
  }
  const 복사 = async () => { try { await navigator.clipboard.writeText(번호); 복사됨놓기(true); } catch { 말놓기("복사하지 못했습니다. 번호를 직접 적어 두세요."); } };
  return (
    <div className={s.칸} ref={칸}>
      <button type="button" className={s.버튼} aria-expanded={열림} onClick={열기}>{번호 === null ? "로그인" : "내 계좌"}</button>
      {열림 && (
        <div className={s.창}>
          {번호 === null ? (
            <form key={새로 ? "새로" : "로그인"} onSubmit={보냄}>
              {새로 ? <p className={s.말} style={{ margin: 0 }}>계좌번호는 만들면 바로 나옵니다. 비밀번호만 정하세요.</p>
                : <label>계좌번호<input name="번호" autoComplete="username" autoCapitalize="characters" spellCheck={false} defaultValue={지난번호()} placeholder="CH-판정-…" /></label>}
              <label>비밀번호<input name="비번" type="password" minLength={8} maxLength={200} required autoComplete={새로 ? "new-password" : "current-password"} placeholder="8자 이상" /></label>
              {새로 && <label>비밀번호 한 번 더<input name="비번확인" type="password" minLength={8} maxLength={200} required autoComplete="new-password" /></label>}
              <button className={s.주} value={새로 ? "개설" : "로그인"} disabled={바쁨}>{새로 ? "만들기" : "로그인"}</button>
              <button type="button" className={s.부} disabled={바쁨} onClick={() => { 새로놓기(!새로); 말놓기(""); }}>{새로 ? "이미 계좌가 있음" : "새 계좌 만들기"}</button>
            </form>
          ) : (
            <>
              {방금 && <p className={s.말} role="status" style={{ margin: 0 }}><b>계좌를 만들었고, 이미 로그인됐습니다.</b> 다음에 로그인할 때 아래 번호와 비밀번호가 필요합니다. 잃어버리면 찾아 드릴 수 없으니 꼭 적어 두세요.</p>}
              <p className={s.번호}>{번호}</p>
              <button type="button" className={방금 ? s.주 : s.부} onClick={복사}>{복사됨 ? "복사했습니다" : "번호 복사"}</button>
              <Link className={방금 ? s.부 : s.주} href="/sell/" onClick={() => 열림놓기(false)}>내 판매</Link>
              <button type="button" className={s.부} onClick={() => { 나감(); 열림놓기(false); }}>로그아웃</button>
            </>
          )}
          {말 && <p className={s.말} role="status">{말}</p>}
        </div>
      )}
    </div>
  );
}
