package com.pangjeong.finance;

import java.util.*;

/**
 * 무결성 — 두 가지를 나눠 둔다.
 *   ① 장부 확인 (구독장부.장부점검 · 크레딧사슬): 크레딧 기록이 이어지는지, 합계와 결제가 맞는지 본다. 어긋나면 거래와 환불을 멈춘다.
 *   ② 식별번호 확인 (아래 돌리기): 번호가 겹치지 않는지, 포함증명이 도는지 본다. 이름은 밀레니엄 난제의 질문에서 따온 비유이고,
 *      난제를 풀거나 난제가 안전을 보장한다는 뜻이 아니다. 위조가 어려운 까닭은 SHA-256 이다. 잔액이 고쳐졌는지는 ①만 안다.
 */
public class 무결성 {
    public static class 점검 { public String 질문, 해석; public boolean 참; public String 근거=""; public 점검(String q,String h){질문=q;해석=h;} }
    static 점검 점검(String 질문, String 해석, boolean 참, String 근거) { 점검 p = new 점검(질문, 해석); p.참 = 참; p.근거 = 근거; return p; }
    static String 글(List<점검> l) { StringJoiner j = new StringJoiner(",","[","]"); for (점검 p : l) j.add(제이슨.쓰기("질문",p.질문,"해석",p.해석,"참",p.참,"근거",p.근거)); return j.toString(); }
    public static class 보고 { public final List<점검> 항목=new ArrayList<>(); public boolean 전부참(){ for(점검 p:항목) if(!p.참) return false; return true; } }

    /** 식별번호 목록만 본다. 잔액은 보지 않는다. */
    public static 보고 돌리기(List<String> 식별번호들) {
        보고 b = new 보고();

        // ── P-NP : 확인은 싸고, 조작은 거짓 ─────────────────────────────
        점검 pnp = new 점검("P-NP", "포함증명 확인은 다항(O(log n)). 위조가 어려운 까닭은 SHA-256 충돌을 찾기 어려워서");
        if (식별번호들.isEmpty()) { pnp.참=true; pnp.근거="빈 장부"; }
        else {
            String 대상=식별번호들.get(식별번호들.size()/2), 루트=식별.루트(식별번호들);
            List<Object[]> 길=식별.경로(식별번호들, 대상);
            boolean 진짜=식별.확인(대상, 길, 루트);
            boolean 조작거짓 = !식별.확인(대상, 길, "00".repeat(32));   // 루트를 바꾸면 반드시 거짓
            pnp.참 = 진짜 && 조작거짓; pnp.근거 = "참 경로 확인="+진짜+", 조작 루트 거부="+조작거짓;
        }
        b.항목.add(pnp);

        // ── 호지 : 잎 하나만 바뀌어도 루트가 달라진다(민감성) ────────────
        점검 hodge = new 점검("호지", "루트 = 잎 다발의 유일 대표원소; 임의 잎 변경 → 루트 변경");
        if (식별번호들.size() < 1) { hodge.참=true; hodge.근거="자명"; }
        else {
            String 루트0=식별.루트(식별번호들);
            List<String> 변형=new ArrayList<>(식별번호들); 변형.set(0, 변형.get(0)+"X");
            String 루트1=식별.루트(변형);
            hodge.참 = !루트0.equals(루트1); hodge.근거 = "루트 민감성="+hodge.참;
        }
        b.항목.add(hodge);

        // ── BSD/곡선 : 식별번호마다 곡선 위 유일 점 ─────────────────────
        점검 bsd = new 점검("BSD", "식별번호 → y²=x³+7 (mod p) 위의 유리점, 유일");
        Set<String> 점집합=new HashSet<>(); boolean 곡선위=true, 유일=true;
        for (String id : 식별번호들) {
            long[] pt=식별.곡선점(id);
            if (pt[1] < 0) { 곡선위=false; continue; }
            long lhs=식별.mod(pt[1]*pt[1]); long rhs=식별.mod(식별.mod(pt[0]*pt[0]%식별.P*pt[0])+7);
            if (lhs != rhs) 곡선위=false;
            if (!점집합.add(pt[0]+","+pt[1])) 유일=false;
        }
        bsd.참 = 곡선위 && 유일; bsd.근거 = "모두 곡선 위="+곡선위+", 점 유일="+유일;
        b.항목.add(bsd);

        // ── 양밀스 간극 : 두 계좌가 같은 잎으로 충돌하지 않음(최소 간극>0) ─
        점검 ym = new 점검("양밀스 간극", "서로 다른 식별번호의 잎 해시는 충돌하지 않는다(간극>0)");
        Set<String> 잎집합=new HashSet<>(); boolean 충돌없음=true;
        for (String id : 식별번호들) if (!잎집합.add(식별.hex(식별.잎(id)))) 충돌없음=false;
        ym.참 = 충돌없음; ym.근거 = "잎 충돌 없음="+충돌없음;
        b.항목.add(ym);

        return b;
    }

    /** 방법 자체(merkle·curve)가 참인지 Rust 오라클 검증기로 인증(있으면). */
    public static String 방법인증() { return 식별.방법인증(); }

    /** CIA 한 줄 요약. */
    public static String cia(List<String> 식별번호들) {
        보고 b = 돌리기(식별번호들);
        return "기밀성(C): 이름 안 받음, 장부는 잠가서 저장, 비밀번호 scrypt · 세션 SHA-256 | "
             + "가용성(A): 정적 화면 + 필요할 때만 켜지는 서버 | "
             + "무결성(I): 식별번호 네 확인 = " + (b.전부참() ? "전부 참" : "위반 있음");
    }
}
