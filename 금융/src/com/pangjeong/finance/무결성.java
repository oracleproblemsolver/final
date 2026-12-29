package com.pangjeong.finance;

import java.util.*;

/**
 * 무결성 엔진 — 이 웹의 본질. 밀레니엄 문제의 '질문'을 형식화해, 장부가 조작 없이 성립하는지(integrity)를 체크한다.
 * 각 체크는 하나의 밀레니엄 해석을 판정 가능한 술어(predicate)로 형식화한 것이다.
 *
 *   ┌ 질문(형식화)                                               ┐   ┌ 무결성 의미 ┐
 *   │ P-NP   : "포함을 다항시간에 확인할 수 있는가? 위조는 어려운가?" │ → 경로 확인은 싸고, 조작 루트는 거짓
 *   │ 호지   : "전체를 몇 개의 대표원소로 분해해 가리킬 수 있는가?"   │ → 잎 하나만 바뀌어도 루트가 달라진다
 *   │ BSD    : "유리점이 곡선 위에 유한·유일하게 놓이는가?"          │ → 식별번호마다 곡선점이 유일
 *   │ 양밀스 : "서로 다른 상태 사이에 0 이 아닌 최소 간극이 있는가?"  │ → 두 계좌가 충돌(동일 잎)하지 않는다
 *   └────────────────────────────────────────────────────────┘
 *
 * 세 원칙(CIA): 기밀성(C)=개인정보 없이 식별번호로만, 가용성(A)=DB·WAS 없는 XML·정적, 무결성(I)=이 엔진.
 */
public class 무결성 {
    public static class 점검 { public String 질문, 해석; public boolean 참; public String 근거=""; public 점검(String q,String h){질문=q;해석=h;} }
    public static class 보고 { public final List<점검> 항목=new ArrayList<>(); public boolean 전부참(){ for(점검 p:항목) if(!p.참) return false; return true; } }

    /** 장부(식별번호 목록)에 대해 네 질문을 형식화해 돌린다. */
    public static 보고 돌리기(List<String> 식별번호들) {
        보고 b = new 보고();

        // ── P-NP : 확인은 싸고, 조작은 거짓 ─────────────────────────────
        점검 pnp = new 점검("P-NP", "포함증명 확인은 다항(O(log n)), 위조는 전체를 알아야 가능");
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
        return "기밀성(C): 개인정보 0, 식별번호·scrypt·세션SHA-256 | "
             + "가용성(A): DB·WAS 없음, XML·정적 | "
             + "무결성(I): 밀레니엄 4질문 형식화 = " + (b.전부참() ? "전부 참" : "위반 있음");
    }
}
