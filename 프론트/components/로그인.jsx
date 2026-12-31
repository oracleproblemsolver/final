"use client";
// 로그인 — 모든 페이지 오른쪽 위 구석. 누르기 전에는 버튼 하나만 보이고, 어떤 페이지도 로그인을 요구하며 막지 않는다.
// 꼴: 로그인 · 가입 · 잊음 (로그인 전) / 계정 · 아이디 (로그인 뒤). 아이디 · 비밀번호의 규칙은 서버(회원.java)가 정한다.
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import * as 뱅 from "@/lib/은행";
import { 지켜봄, 들어감, 나감, 됨, 지난번호 } from "@/lib/세션";
import s from "./로그인.module.css";
const 풀림 = "로그인이 풀렸습니다. 다시 로그인하세요.", 비번칸 = (이름, 글, 새, 힌트) => <label>{글}<input name={이름} type="password" minLength={8} maxLength={200} required autoComplete={새 ? "new-password" : "current-password"} placeholder={힌트} /></label>;
const 아이디칸 = <label>아이디<input name="아이디" required minLength={4} maxLength={20} pattern="[A-Za-z][A-Za-z0-9_]{3,19}" title="영문으로 시작하고 영문 · 숫자 · 밑줄 4~20자" autoComplete="username" autoCapitalize="none" spellCheck={false} placeholder="영문 · 숫자 4~20자" /></label>;
const 이메일칸 = <label>이메일<input name="이메일" type="email" required maxLength={100} autoComplete="email" placeholder="비밀번호를 잊었을 때만 씁니다" /></label>;
const 동의칸 = <label className={s.동의}><input name="동의" type="checkbox" required /><span>만 14세 이상이고 <Link href="/terms/" target="_blank">이용약관</Link>과 <Link href="/privacy/" target="_blank">개인정보 처리방침</Link>에 동의합니다</span></label>;

export default function 로그인() {
  const [번호, 번호놓기] = useState(null), [열림, 열림놓기] = useState(false), [말, 말놓기] = useState(""), [좋음, 좋음놓기] = useState(false), [바쁨, 바쁨놓기] = useState(false), [꼴, 꼴놓기] = useState("로그인"), [나, 나놓기] = useState(null);
  const 칸 = useRef(null), 알림 = (글, 좋 = false) => { 말놓기(글); 좋음놓기(좋); };
  useEffect(() => { window.__켜짐 = true; }, []);   // 화면이 살아났다는 표시 (layout.jsx 의 다시받기)
  useEffect(() => 지켜봄((n) => { 번호놓기(n); 나놓기(null); if (n === null) { 꼴놓기("로그인"); if (뱅.만료됐나()) 알림(풀림); } else 꼴놓기("계정"); }), []);
  useEffect(() => {
    if (!열림) return;
    const 밖 = (e) => { if (!칸.current?.contains(e.target)) 열림놓기(false); }, 키 = (e) => { if (e.key === "Escape") 열림놓기(false); };
    document.addEventListener("pointerdown", 밖); document.addEventListener("keydown", 키);
    return () => { document.removeEventListener("pointerdown", 밖); document.removeEventListener("keydown", 키); };
  }, [열림]);
  const 내것 = () => 뱅.내계정().then((r) => 됨(r) && 나놓기(r)).catch(() => {});   // 풀린 로그인이면 여기서 알아차려 로그인 칸으로 바뀐다
  const 열기 = () => { 열림놓기(!열림); 꼴놓기(번호 === null ? "로그인" : "계정"); 알림(번호 === null && 뱅.만료됐나() ? 풀림 : ""); if (번호 !== null) 내것(); };
  const 바꿈 = (x) => { 꼴놓기(x); 알림(""); };
  async function 보냄(e) {
    e.preventDefault(); const 폼 = e.currentTarget, f = new FormData(폼), g = (k) => String(f.get(k) ?? ""), 지움 = () => { for (const x of 폼.querySelectorAll("input[type=password]")) x.value = ""; };
    if (f.has("비번확인") && g("비번") !== g("비번확인")) return 알림("두 비밀번호가 다릅니다. 다시 넣으세요.");
    바쁨놓기(true); 알림("확인 중… 처음에는 몇 초 걸립니다.", true);
    if (꼴 === "아이디") { let r; try { r = await 뱅.아이디설정(g("비번"), g("아이디"), g("이메일"), f.get("동의")); } catch { r = { 말: "서버에 연결할 수 없습니다. 잠시 뒤 다시 해 주세요." }; } 바쁨놓기(false); if (!됨(r)) { 지움(); return 알림(r.말); } 꼴놓기("계정"); 내것(); return 알림(r.말, true); }
    const r = await 들어감(() => (꼴 === "가입" ? 뱅.가입(g("아이디"), g("비번"), g("이메일"), f.get("동의")) : 꼴 === "잊음" ? 뱅.비번재설정(g("아이디").trim(), g("코드"), g("비번")) : 뱅.로그인(g("아이디").trim(), g("비번")))); 바쁨놓기(false);
    if (!됨(r)) { 지움(); return 알림(꼴 === "로그인" && /틀림/.test(r.말) ? "아이디나 비밀번호가 맞지 않습니다. 5번 틀리면 15분 동안 막힙니다." : r.말); }
    if (꼴 === "로그인") { 알림(""); 열림놓기(false); if (r.운영자 === "true") location.href = "/admin/"; } else { 내것(); 알림(꼴 === "가입" ? "가입했고, 이미 로그인됐습니다." : "비밀번호를 바꿨고, 로그인됐습니다.", true); }
  }
  const 복사 = async () => { try { await navigator.clipboard.writeText(나?.아이디 || 번호); 알림("아이디를 복사했습니다.", true); } catch { 알림("복사하지 못했습니다. 번호를 직접 적어 두세요."); } };
  const 넘김 = (x, 글) => <button type="button" className={s.글} disabled={바쁨} onClick={() => 바꿈(x)}>{글}</button>;
  return (
    <div className={s.칸} ref={칸}>
      <button type="button" className={s.버튼} aria-expanded={열림} onClick={열기}>{번호 === null ? "로그인" : "내 계정"}</button>
      {열림 && (
        <div className={s.창}>
          {꼴 === "로그인" && <form key="로그인" onSubmit={보냄}><label>아이디<input name="아이디" required autoComplete="username" autoCapitalize="none" spellCheck={false} defaultValue={지난번호()} placeholder="아이디" /></label>{비번칸("비번", "비밀번호")}<button className={s.주} disabled={바쁨}>로그인</button><button type="button" className={s.부} disabled={바쁨} onClick={() => 바꿈("가입")}>회원가입</button>{넘김("잊음", "비밀번호를 잊었어요")}</form>}
          {꼴 === "가입" && <form key="가입" onSubmit={보냄}><h2 className={s.제목}>회원가입</h2>{아이디칸}{비번칸("비번", "비밀번호", true, "8자 이상")}{비번칸("비번확인", "비밀번호 한 번 더", true)}{이메일칸}{동의칸}<button className={s.주} disabled={바쁨}>가입하기</button>{넘김("로그인", "이미 계정이 있어요")}</form>}
          {꼴 === "잊음" && <form key="잊음" onSubmit={보냄}><h2 className={s.제목}>비밀번호 다시 정하기</h2><p className={s.설명}><Link href="/terms/" onClick={() => 열림놓기(false)}>운영자 연락처</Link>로 아이디를 알려 주세요. 가입한 이메일로 재설정 코드를 보내 드립니다.</p><label>아이디<input name="아이디" required autoCapitalize="none" spellCheck={false} defaultValue={지난번호()} /></label><label>재설정 코드<input name="코드" required maxLength={40} autoComplete="one-time-code" spellCheck={false} /></label>{비번칸("비번", "새 비밀번호", true, "8자 이상")}{비번칸("비번확인", "새 비밀번호 한 번 더", true)}<button className={s.주} disabled={바쁨}>바꾸기</button>{넘김("로그인", "로그인으로 돌아가기")}</form>}
          {꼴 === "아이디" && <form key="아이디" onSubmit={보냄}><h2 className={s.제목}>{나?.아이디 ? "이메일 바꾸기" : "아이디 만들기"}</h2>{!나?.아이디 && 아이디칸}{이메일칸}{비번칸("비번", "지금 비밀번호")}{동의칸}<button className={s.주} disabled={바쁨}>저장</button>{넘김("계정", "그만두기")}</form>}
          {꼴 === "계정" && <>
            <p className={s.번호}>{나 ? 나.아이디 || "아이디가 아직 없습니다" : "불러오는 중…"}</p>{나?.이메일 && <p className={s.설명}>{나.이메일}</p>}<p className={s.설명}>회원식별번호 {번호}</p>
            {나 && !나.아이디 && <button type="button" className={s.주} onClick={() => 바꿈("아이디")}>아이디 만들기</button>}
            <button type="button" className={s.부} onClick={복사}>아이디 복사</button>
            {나?.운영자 && <Link className={s.주} href="/admin/" onClick={() => 열림놓기(false)}>관리자 페이지</Link>}
            <Link className={s.부} href="/sell/" onClick={() => 열림놓기(false)}>내 판매</Link>
            <button type="button" className={s.부} onClick={() => { 나감(); 열림놓기(false); }}>로그아웃</button>
            {나?.아이디 && 넘김("아이디", "이메일 바꾸기")}
          </>}
          {말 && <p className={`${s.말} ${좋음 ? s.좋은말 : ""}`} role="status">{말}</p>}
        </div>
      )}
    </div>
  );
}
