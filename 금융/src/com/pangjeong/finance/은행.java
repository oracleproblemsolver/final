package com.pangjeong.finance;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.*;

/**
 * 판정뱅크 — 스위스식 번호 계좌 결제 은행. 코인 거래가 아니라 결제·예금·출금.
 *   · 보안은 저장소에서 끌어옴: scrypt 비번 해시(비번.java), 세션 토큰은 SHA-256 만 보관,
 *     주열쇠 서명은 Node 금고(금융/금고/금고.js, 샤미르 키 공유)로 위임 — 서버를 가져가도 조각 없이 못 연다.
 *   · DB 없음. 계좌·세션은 XML 파일에만 저장(저장소.java). 개인정보는 저장하지 않는다.
 *   · 계좌 구별은 개인정보가 아니라 식별번호 하나로만 — 식별.java 가 Merkle 포함증명(P-NP 해석)과
 *     곡선점(BSD 해석)으로 구별. 밀레니엄 해석을 식별에 응용.
 *   · 다통화 결제는 환율을 블록체인 판정기(오라클 검증기)로 '증명' 받아야 체결. 게임 포인트로 수수료 면제.
 *   · 대출·적금 같은 금융상품은 없다 — 예금·출금·현금결제·크레딧결제·상환만.
 */
public class 은행 {
    public static class 결과 { public boolean 성공; public String 말=""; public Object 값; public 결과(boolean s,String m){성공=s;말=m;} public 결과(boolean s,String m,Object v){성공=s;말=m;값=v;} }
    static class 세션 { String 계좌번호; long 발급, 마지막; 세션(String a){계좌번호=a; 발급=마지막=System.currentTimeMillis();} 세션(String a,long b,long c){계좌번호=a;발급=b;마지막=c;} }

    final Map<String,회원> 회원들 = new LinkedHashMap<>();
    final Map<String,계좌> 계좌들 = new LinkedHashMap<>();
    final Map<String,세션> 세션들 = new HashMap<>();     // 토큰SHA256 → 세션
    public final 환율 환율 = new 환율();
    public final 수수료규칙 규칙 = new 수수료규칙();
    final SecureRandom 난수 = new SecureRandom();
    final 저장소 저장소;
    public final 수익원장 수익;   // 은행이 버는 돈(수수료)이 쌓이는 장부 — 웹에 안 열고 소유자(AWS)만 읽는다
    final 로그인제한 제한; final 예금전표 전표; public final 직판 직판; public final 구독장부 구독; public final 게시판 게시; public final 경매장 경매; final 횟수제한 횟수;
    static final int 세션한도 = 5, 개설한도 = 5, 주문한도 = 20, 확인한도 = 60, 가입확인한도 = 30, 글쓰기한도 = 20, 댓글한도 = 30, 계좌한도 = 1200;
    static final long 수명 = 7L*24*3600*1000, 유휴 = 24L*3600*1000;

    public 은행() { this(new 저장소("금융/data")); }
    public 은행(저장소 s) { 저장소 = s; 수익 = new 수익원장(s.폴더()); 제한 = new 로그인제한(s.폴더()); 전표 = new 예금전표(s.폴더(), this::서명); 직판 = new 직판(s.폴더()); 구독 = new 구독장부(s.폴더()); 경매 = new 경매장(s.폴더(), 구독, 직판); 구독.사슬잇기(경매.맡은진짜()); 게시 = new 게시판(s.폴더()); 횟수 = new 횟수제한(s.폴더()); 저장소.불러오기(회원들, 계좌들, 세션들); }

    static String sha256(byte[] b){ try{ byte[] h=MessageDigest.getInstance("SHA-256").digest(b); StringBuilder s=new StringBuilder(); for(byte x:h) s.append(String.format("%02x",x&0xff)); return s.toString(); }catch(Exception e){ throw new RuntimeException(e);} }
    String 새토큰(){ byte[] b=new byte[32]; 난수.nextBytes(b); return java.util.Base64.getUrlEncoder().withoutPadding().encodeToString(b); }

    // ── Node 금고 다리 : 서명은 Node 가 조각 k개를 모아 주열쇠를 되살려 HMAC ──
    static String 금고경로(){ String e=System.getenv("판정틀_금고"); return e!=null?e:"금융/금고/금고.js"; }
    String 서명(String data){
        try {
            ProcessBuilder pb=new ProcessBuilder("node", 금고경로(), "서명", data);
            Process p=pb.start();
            String out=new String(p.getInputStream().readAllBytes(), StandardCharsets.UTF_8).trim();
            p.waitFor();
            return out.isEmpty()? "금고-미동작" : out;
        } catch(Exception e){ return "금고-미동작"; }
    }

    // ── 식별 : 전 계좌의 Merkle 커밋 (호지: 잎 다발 → 한 루트) ──
    public String 장부루트(){ return 식별.루트(new ArrayList<>(계좌들.keySet())); }
    public List<String> 계좌목록(){ return new ArrayList<>(계좌들.keySet()); }
    /** 개인정보 없이 계좌 존재를 구별·증명: 식별번호 + Merkle 경로 → 루트 재구성 확인. */
    public 결과 포함증명(String 계좌번호){
        if(!계좌들.containsKey(계좌번호)) return new 결과(false,"장부에 없음");
        List<String> ids=new ArrayList<>(계좌들.keySet());
        List<Object[]> 길=식별.경로(ids, 계좌번호); String 루트=식별.루트(ids);
        boolean ok=식별.확인(계좌번호, 길, 루트);
        long[] 점=식별.곡선점(계좌번호);
        return new 결과(ok,"포함증명 "+(ok?"참":"거짓"), Map.of("루트",루트,"경로길이",길.size(),"곡선점",점[0]+","+점[1]));
    }

    /** 개설 — 번호 계좌 생성(이름 없음). 반환 값에 계좌번호·토큰. */
    public 결과 개설(String 비밀번호) {
        if (비밀번호==null || 비밀번호.length()<8) return new 결과(false,"비밀번호는 8자 이상");
        String 번호=식별.새번호(난수);
        회원들.put(번호, new 회원(번호, 비번.해시(비밀번호)));
        계좌 c=new 계좌(); c.신용한도=5000; 계좌들.put(번호, c);      // 기본 크레딧 한도(상품 아님, 결제 편의)
        String 토큰=발급(번호);
        저장소.저장(회원들, 계좌들, 세션들);
        return new 결과(true,"개설됨", Map.of("계좌번호",번호,"토큰",토큰,"장부루트",장부루트()));
    }

    // ── 가입 · 아이디 : 웹에서는 아이디 · 비밀번호 · 이메일로 만든다. 계좌번호는 저절로 생기고, 옛 번호 계좌도 그대로 들어온다 ──
    private 회원 아이디로(String 아이디){ if(아이디.isEmpty()) return null; for(회원 u : 회원들.values()) if(u.아이디.equals(아이디)) return u; return null; }
    /** 아이디나 계좌번호로 친 것을 계좌번호로. 모르면 친 것 그대로. */
    public String 찾음(String 친것){ if(친것==null) return null; 회원 u=아이디로(회원.다듬(친것)); return u!=null? u.계좌번호 : 식별.다듬기(친것); }
    public synchronized 결과 가입(String 아이디, String 비밀번호, String 이메일, boolean 동의, String 주소){
        String id=회원.다듬(아이디), 메일=이메일==null?"":이메일.trim(), 말=회원.아이디까닭(id); if(말==null) 말=회원.비번까닭(비밀번호,id); if(말==null) 말=회원.이메일까닭(메일); if(말==null && !동의) 말="이용약관과 개인정보 처리방침에 동의해야 가입할 수 있습니다."; if(말!=null) return new 결과(false,말);
        if(!횟수.세기("가입확인",주소,가입확인한도,System.currentTimeMillis())) return new 결과(false,"한 시간 뒤에 다시 하세요."); if(아이디로(id)!=null) return new 결과(false,"이미 쓰는 아이디입니다.");
        결과 r=개설(비밀번호,주소); if(!r.성공) return r; Map<String,Object> v=(Map<String,Object>) r.값; 회원 u=회원들.get(v.get("계좌번호")); u.아이디=id; u.이메일=메일; u.동의때=System.currentTimeMillis(); 저장소.저장(회원들,계좌들,세션들);
        return new 결과(true,"가입했습니다.",Map.of("계좌번호",u.계좌번호,"토큰",v.get("토큰"),"아이디",id));
    }
    /** 번호로만 쓰던 계좌에 아이디와 이메일을 붙이거나, 이메일을 바꾼다. 비밀번호를 다시 묻는다. 아이디는 한 번 정하면 못 바꾼다. */
    public synchronized 결과 아이디설정(String 토큰, String 비밀번호, String 아이디, String 이메일, boolean 동의, String 주소){
        String a=누구(토큰); if(a==null) return 손님; 회원 u=회원들.get(a); String id=u.아이디.isEmpty()? 회원.다듬(아이디) : u.아이디, 메일=이메일==null?"":이메일.trim(), 말=회원.아이디까닭(id); if(말==null) 말=회원.이메일까닭(메일); if(말==null && !동의) 말="이용약관과 개인정보 처리방침에 동의해야 합니다."; if(말!=null) return new 결과(false,말);
        long 이제=System.currentTimeMillis(); if(!제한.허용(a,주소,이제)) return new 결과(false,"비밀번호를 너무 많이 틀렸습니다. 15분 뒤에 다시 하세요."); if(비밀번호==null || !비번.맞음(비밀번호,u.비번해시)){ 제한.실패(a,주소,이제); return new 결과(false,"비밀번호가 맞지 않습니다."); }
        회원 o=아이디로(id); if(o!=null && o!=u) return 횟수.세기("가입확인",주소,가입확인한도,이제)? new 결과(false,"이미 쓰는 아이디입니다.") : new 결과(false,"한 시간 뒤에 다시 하세요."); u.아이디=id; u.이메일=메일; u.동의때=이제; 저장소.저장(회원들,계좌들,세션들); return new 결과(true,"저장했습니다. 이제 아이디로 로그인할 수 있습니다.");
    }
    /** 누구나 보는 장부 확인 — 참 · 거짓만, 금액 없이. */
    public String 무결성글(){ List<무결성.점검> l=구독.장부점검(경매.맡은진짜()); return "{\"성공\":true,\"전부참\":"+l.stream().allMatch(p->p.참)+",\"항목\":"+무결성.글(l)+",\"비유\":"+무결성.글(무결성.돌리기(계좌목록()).항목)+"}"; }
    synchronized String 장부확인(boolean 새기준){ long 맡은=경매.맡은진짜(); if(새기준) 구독.사슬새기준(맡은); StringBuilder b=new StringBuilder(); for(무결성.점검 p : 구독.장부점검(맡은)) b.append(p.참?"맞음  ":"어긋남 ").append(p.질문).append(" — ").append(p.근거).append("\n"); return b.toString().trim(); }
    /** 소유자만 (AWS 에서 직접). 운영 계좌의 아이디와 비밀번호를 난수로 새로 정한다. 원문은 여기 한 번만 나오고, 전에 로그인한 곳은 모두 풀린다. */
    synchronized String 관리자열쇠(){ 회원 u=구독.실제()? 회원들.get(구독.운영계좌) : null; if(u==null) return "운영 계좌가 없습니다."; String 비=난수(32,"ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"), id; do id=난수(1,"ghjkmnpqrstuvwxyz")+난수(19,"abcdefghijkmnpqrstuvwxyz23456789"); while(회원.아이디까닭(id)!=null || 아이디로(id)!=null);
        u.아이디=id; u.비번해시=비번.해시(비); u.재설정=""; u.재설정끝=0; 세션들.values().removeIf(s->s.계좌번호.equals(u.계좌번호)); 저장소.저장(회원들,계좌들,세션들); return "관리자 아이디: "+id+"\n관리자 비밀번호: "+비; }
    private static String 난수(int n, String 글자){ var r=new java.security.SecureRandom(); StringBuilder b=new StringBuilder(); while(n-->0) b.append(글자.charAt(r.nextInt(글자.length()))); return b.toString(); }
    /** 소유자만 (AWS 에서 직접). 코드의 원문은 여기 한 번만 나오고 장부에는 해시만 남는다. */
    synchronized String 재설정발급(String 친것){ 회원 u=회원들.get(찾음(친것)); if(u==null) return "없는 회원입니다."; String 코드=새토큰().replaceAll("[-_]","x").substring(0,20); u.재설정=sha256(("재설정|"+u.계좌번호+"|"+코드).getBytes(java.nio.charset.StandardCharsets.UTF_8)); u.재설정끝=System.currentTimeMillis()+회원.재설정때; 저장소.저장(회원들,계좌들,세션들);
        return "아이디: "+(u.아이디.isEmpty()? "(없음) "+u.계좌번호 : u.아이디)+"\n가입한 이메일: "+(u.이메일.isEmpty()?"(없음)":u.이메일)+"\n재설정 코드 (24시간, 한 번): "+코드; }
    public synchronized 결과 비번재설정(String 친것, String 코드, String 새비번, String 주소){
        String a=찾음(친것); long 이제=System.currentTimeMillis(); if(!제한.허용(a,주소,이제)) return new 결과(false,"너무 많이 틀렸습니다. 15분 뒤에 다시 하세요."); 회원 u=회원들.get(a); String 말=회원.비번까닭(새비번,u==null?"":u.아이디); if(말!=null) return new 결과(false,말);
        boolean ok=u!=null && !u.재설정.isEmpty() && 이제<u.재설정끝 && 코드!=null && java.security.MessageDigest.isEqual(u.재설정.getBytes(), sha256(("재설정|"+a+"|"+코드.trim()).getBytes(java.nio.charset.StandardCharsets.UTF_8)).getBytes()); if(!ok){ 제한.실패(a,주소,이제); return new 결과(false,"아이디나 재설정 코드가 맞지 않습니다."); }
        u.비번해시=비번.해시(새비번); u.재설정=""; u.재설정끝=0; 세션들.values().removeIf(s->s.계좌번호.equals(a)); 제한.성공(a); String t=발급(a); 저장소.저장(회원들,계좌들,세션들); return new 결과(true,"비밀번호를 바꿨습니다.",Map.of("계좌번호",a,"토큰",t,"아이디",u.아이디));
    }
    /** 내 계정 — 아이디 · 가린 이메일 */
    public String 내계정(String 토큰){ String a=누구(토큰); if(a==null) return null; 회원 u=회원들.get(a); return 제이슨.쓰기("성공",true,"계좌번호",a,"아이디",u.아이디,"이메일",u.가린이메일(),"운영자",운영자(a)); }

    // ── 관리 : 운영 계좌로 로그인했을 때만. 아니면 null 을 주고, 서버는 '없는 주소' 라고만 답한다 ──
    private boolean 운영자(String a){ return a!=null && 구독.실제() && a.equals(구독.운영계좌); }
    private boolean 관리됨(String 토큰){ return 운영자(누구(토큰)); }
    public String 관리(String 토큰){ if(!관리됨(토큰)) return null; long 하루전=System.currentTimeMillis()-24L*3600*1000; return "{\"성공\":true,\"회원수\":"+회원들.size()+",\"새회원\":"+회원들.values().stream().filter(u->u.동의때>하루전).count()+",\"살필수\":"+경매.살필수()+",\"장부\":"+구독.장부셈(경매.맡은진짜())+",\"글들\":"+게시.볼글()+","+구독.운영셈()+"}"; }
    public String 관리회원(String 토큰, String 찾을것){ if(!관리됨(토큰)) return null; String q=회원.다듬(찾을것); StringJoiner j=new StringJoiner(","); int n=0; List<회원> l=new ArrayList<>(회원들.values()); Collections.reverse(l);
        for(회원 u : l) if(q.isEmpty() || u.아이디.contains(q) || u.계좌번호.toLowerCase(Locale.ROOT).contains(q) || u.이메일.equalsIgnoreCase(q)) { if(n++>=20) break; j.add(제이슨.쓰기("아이디",u.아이디,"이메일",u.가린이메일(),"계좌번호",u.계좌번호,"크레딧",구독.가진크레딧(u.계좌번호),"가입",u.동의때)); } return "{\"성공\":true,\"회원들\":["+j+"]}"; }
    /** 남의 비밀번호를 바꿀 수 있는 코드라, 로그인돼 있어도 운영자의 비밀번호를 다시 묻는다. */
    public synchronized 결과 관리재설정(String 토큰, String 비밀번호, String 친것, String 주소){ if(!관리됨(토큰)) return null; String a=누구(토큰); long 이제=System.currentTimeMillis(); if(!제한.허용(a,주소,이제)) return new 결과(false,"비밀번호를 너무 많이 틀렸습니다. 15분 뒤에 다시 하세요."); if(비밀번호==null || !비번.맞음(비밀번호,회원들.get(a).비번해시)){ 제한.실패(a,주소,이제); return new 결과(false,"운영자 비밀번호가 맞지 않습니다."); }
        String 글=재설정발급(친것); return 글.startsWith("없는")? new 결과(false,글) : new 결과(true,글); }
    public 결과 관리글(String 토큰, String 번호, String 일){ return !관리됨(토큰)? null : 번호!=null && 일!=null && 게시.관리(번호,일)? new 결과(true,"처리했습니다.") : new 결과(false,"처리하지 못했습니다."); }


    /** 웹 개설 — 한 주소에서 한 시간에 몇 개, 전체 몇 개까지만. 장부가 넘쳐 서비스가 멈추는 것을 막는다. */
    public 결과 개설(String 비밀번호, String 주소) {
        if (비밀번호==null || 비밀번호.length()<8 || 비밀번호.length()>200) return new 결과(false,"비밀번호는 8자 이상 200자 이하");
        if (계좌들.size()>=계좌한도) return new 결과(false,"지금은 새로 가입할 수 없음");
        if (!횟수.세기("개설",주소,개설한도,System.currentTimeMillis())) return new 결과(false,"한 시간 뒤 다시 — 가입을 너무 많이 함");
        return 개설(비밀번호);
    }
    public 결과 로그아웃(String 토큰){ boolean ok = 토큰!=null && 세션들.remove(sha256(토큰.getBytes()))!=null; if(ok) 저장소.저장(회원들,계좌들,세션들); return new 결과(ok, ok?"로그아웃":"이미 로그아웃됨"); }

    // ── 구독 : 월 한도 · 크레딧 (웹/구독.py). 돈은 운영자의 페이앱 판매자 계정으로만 받는다 ──
    public String 내구독(String 토큰){ String a=누구(토큰); return a==null? null : 구독.보기(a); }
    public 결과 실행(String 토큰, long 줄수, String 이름){ String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); String 말=구독.실행(a,줄수,이름); return new 결과(말==null, 말==null?"실행":말); }
    public 결과 구독주문(String 토큰, String 종류, String 대상, String 전화, String 뿌리){ String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요");
        Object[] v=구독장부.값매김(종류,대상); if(v==null) return new 결과(false,"모르는 상품"); long 금액=(Long)v[0];
        if(!구독.실제()){ String 번호="PJ-"+새토큰().substring(0,22); 구독.주문(번호,a,종류,대상,금액); return new 결과(true,"주문됨",Map.of("주문번호",번호,"금액",금액)); }
        직판.답 r=직판.운영주문(구독.운영계좌,(String)v[1],금액,전화,뿌리,System.currentTimeMillis()); if(r.까닭()!=null) return new 결과(false,r.까닭());
        구독.주문(r.번호(),a,종류,대상,금액); return new 결과(true,"주문됨",Map.of("주문번호",r.번호(),"금액",금액,"결제주소",r.주소())); }
    public 결과 구독승인(String 토큰, String 번호, long 금액){ String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); String 말=구독.모의승인(a,번호,금액); return new 결과(말==null, 말==null?"지급됨":말); }
    public 결과 구독해지(String 토큰, boolean 취소){ String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); String 말=구독.해지(a,취소); return new 결과(말==null, 말==null?(취소?"해지를 취소했습니다.":"해지했습니다. 남은 기간은 그대로 씁니다."):말); }
    public 결과 환불신청(String 토큰, String 번호, long 본액){ String a=누구(토큰); return a==null? new 결과(false,"로그인 필요") : 맺(구독.환불신청(a,번호,본액),"환불을 신청했습니다. 영업일 3일 안에 결제한 수단으로 돌려드립니다."); }
    public 결과 환불취소(String 토큰, String 번호){ String a=누구(토큰); return a==null? new 결과(false,"로그인 필요") : 맺(구독.환불취소(a,번호),"환불 신청을 거뒀습니다."); }
    public 결과 환불완료(String 토큰, String 번호){ String a=누구(토큰); return a==null? new 결과(false,"로그인 필요") : 맺(구독.환불완료(a,번호),"환불을 끝낸 것으로 표시했습니다."); }
    private 결과 맺(String 말, String 됨){ return new 결과(말==null, 말==null?됨:말); }
    // ── 경매장 : 올리기 · 입찰 · 수락 · 현금. 주소는 바꾼 값으로만 남기고, AI 는 바깥(index.mjs)에서 준 점수 ──
    public String 경매보기(String 토큰, String 번호){ String a=누구(토큰); return a==null? null : 경매.보기(a,번호); }
    public 결과 경매올리기(String 토큰, String 주소, String 종류, boolean 내가줌, long 값, long 원, String 대신, long 날, long 즉시){ String a=누구(토큰); if(a==null) return 손님; 경매.망적기(a,주소); String[] r=경매.올리기(a,"x-"+새토큰().substring(0,16),종류,내가줌,값,원,대신,날,즉시); return r[0]==null? new 결과(false,r[1]) : new 결과(true,"경매장에 올렸습니다.",Map.of("번호",r[0])); }
    private static final String 멈춤말="평소와 다른 움직임이라 운영자가 확인할 때까지 거래를 멈췄습니다. 크레딧은 맡아 두고, 되돌리면 그대로 돌아갑니다.";
    private String 시작말(String 번호){ return 경매.멈췄나(번호)? 멈춤말 : "거래를 시작했습니다. 받았다고 할 때까지 크레딧을 맡아 둡니다."; }
    public 결과 경매수락(String 토큰, String 주소, String 번호, int AI){ String a=누구(토큰); if(a==null) return 손님; 경매.망적기(a,주소); return 맺(경매.수락(a,번호,AI),시작말(번호)); }
    public 결과 경매입찰(String 토큰, String 주소, String 번호, long 값, int AI){ String a=누구(토큰); if(a==null) return 손님; 경매.망적기(a,주소); return 맺(경매.입찰(a,번호,값,AI),"입찰했습니다. 다른 사람이 더 높게 부르면 바로 돌려드립니다."); }
    public 결과 경매현금(String 토큰, String 주소, String 번호, String 전화, String 뿌리, int AI){ String a=누구(토큰); if(a==null) return 손님; 경매.망적기(a,주소); String[] r=경매.현금주문(a,번호,전화,뿌리,AI); return r[0]==null? new 결과(false,r[1]) : new 결과(true,"주문됨",Map.of("결제주소",r[0])); }
    public 결과 경매일(String 토큰, String 번호, String 일){ String a=누구(토큰); return a==null? 손님 : 맺(경매.하기(a,번호,일),"처리했습니다."); }
    public 결과 경매말(String 토큰, String 번호, String 말){ String a=누구(토큰); return a==null? 손님 : 맺(경매.말하기(a,번호,말),"상대에게 전했습니다."); }
    public 결과 경매판단(String 토큰, String 번호, String 결정){ String a=누구(토큰); return a==null? 손님 : 맺(경매.판단(a,번호,결정),"처리했습니다."); }
    /** 거래 앞에 index.mjs 만 부른다: 규칙 점수가 애매할 때 AI 에게 물을 숫자. 계좌번호는 넣지 않는다. */
    public String 거래살핌(String 토큰, String 주소, String 일, Map<String,String> m){ String a=누구(토큰); if(a==null || !구독.실제() || !구독.거래됨()) return "{}"; 경매.망적기(a,주소); long 값=서버.롱(m,"값"); 수상탐지.판정 p=null;
        if("크레딧보내기".equals(일)){ String b=m.get("받는"); if(b!=null && 계좌들.containsKey(b.trim())) p=경매.살핌(a,b.trim(),값,0); }
        else if("글응원".equals(일)){ String b=게시.글쓴이(a,m.get("번호")); if(b!=null) p=경매.살핌(a,b,값,0); }
        else if("크레딧상품사기".equals(일)){ 구독장부.상품 s=구독.상품보기(m.get("상품번호")); if(s!=null) p=경매.살핌(a,s.계좌(),s.값(),0); }
        else p=경매.살핌(a,m.get("번호"));
        return p==null || !p.물어볼까()? "{}" : p.특징(); }
    private String 막나(String a, String b, long 값, int AI){ return 구독.실제() && 구독.거래됨() && 경매.살핌(a,b,값,0).위험(AI)? "평소와 다른 움직임이라 막았습니다. 경매장에서 거래하면 운영자가 확인한 뒤 이어 갈 수 있습니다." : null; }
    public 결과 크레딧보내기(String 토큰, String 받는, long 값){ return 크레딧보내기(토큰,받는,값,null,0); }
    public 결과 크레딧보내기(String 토큰, String 받는, long 값, String 주소, int AI){ String a=누구(토큰); if(a!=null) 경매.망적기(a,주소); if(a==null) return new 결과(false,"로그인 필요"); if(받는==null || !계좌들.containsKey(받는.trim())) return new 결과(false,"받는 계좌번호를 확인하세요."); String 막=막나(a,받는.trim(),값,AI); if(막!=null) return new 결과(false,막); return 맺(구독.보내기(a,받는.trim(),값,"t-"+새토큰().substring(0,16)),"보냈습니다."); }
    public 결과 수수료현금(String 토큰, long 값, long 원){ String a=누구(토큰); return a==null? new 결과(false,"로그인 필요") : 맺(구독.수수료현금(a,값,원),"수수료 "+값+" 크레딧을 매출 "+원+"원으로 바꿨습니다."); }
    public 결과 크레딧돌려주기(String 토큰, String 번호){ String a=누구(토큰); return a==null? new 결과(false,"로그인 필요") : 맺(구독.돌려주기(a,번호),"환불해 줬습니다."); }
    public 결과 크레딧환불요청(String 토큰, String 번호){ String a=누구(토큰); return a==null? new 결과(false,"로그인 필요") : 맺(구독.돌려달라(a,번호),"판매자에게 환불을 요청했습니다."); }
    public 결과 크레딧출금(String 토큰, long 값){ String a=누구(토큰); return a==null? new 결과(false,"로그인 필요") : 맺(구독.출금(a,값),"출금 처리했습니다 (모의)."); }
    public 결과 크레딧상품올림(String 토큰, String 이름, long 값){ String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); 구독장부.상품 p=구독.올림(a,"c-"+새토큰().substring(0,16),이름,값); return p==null? new 결과(false,"상품 이름(60자까지)과 값("+구독장부.거래최소+"~"+구독장부.거래최대+" 크레딧)을 확인하세요.") : new 결과(true,"상품을 올렸습니다.",Map.of("상품번호",p.번호())); }
    public 결과 크레딧상품보기(String 번호){ 구독장부.상품 p=구독.상품보기(번호); return p==null? new 결과(false,"없는 상품입니다.") : new 결과(true,"상품",Map.of("이름",p.이름(),"값",p.값())); }
    public 결과 크레딧상품내림(String 토큰, String 번호){ String a=누구(토큰); boolean ok=a!=null && 구독.내림(a,번호); return new 결과(ok, ok?"상품을 내렸습니다.":"내릴 수 없는 상품입니다."); }
    public 결과 크레딧상품사기(String 토큰, String 번호, long 본값){ return 크레딧상품사기(토큰,번호,본값,null,0); }
    public 결과 크레딧상품사기(String 토큰, String 번호, long 본값, String 주소, int AI){ String a=누구(토큰); if(a==null) return 손님; 구독장부.상품 p=구독.상품보기(번호); if(p==null) return new 결과(false,"없는 상품입니다."); if(p.값()!=본값) return new 결과(false,"값이 바뀌었습니다. 다시 확인하세요."); 경매.망적기(a,주소); String x="x-"+새토큰().substring(0,16), 말=경매.바로(a,p.계좌(),p.이름(),p.값(),x,AI); return new 결과(말==null, 말==null?시작말(x):말, x); }
    public boolean 페이앱통보(String 글){ boolean ok=직판.통보(글); if(ok){ 직판.주문 o=직판.주문보기(직판.풀기(글).get("var1")); if(o!=null) { 구독.반영(o.번호(),o.상태()); 경매.반영(o.번호(),o.상태()); if(!o.상품().equals("구독") && !o.상품().startsWith("x-")) 구독.판매반영(o.번호(),o.계좌(),o.가격(),o.상태()); } } return ok; }

    // ── 게시판 : 서버 검증을 통과한 항목이 많은 글일수록 위에 ──
    private static final 결과 손님 = new 결과(false,"로그인 필요");
    private int 글한도(String a){ return 게시판.글한도.get(구독.요금제(a)); }
    public String 게시판목록(String 토큰, String 정렬, long 쪽){ return 게시.목록(누구(토큰),정렬,쪽); }
    public String 글보기(String 토큰, String 번호){ return 게시.보기(누구(토큰),번호); }
    public String 내게시(String 토큰){ String a=누구(토큰); return a==null? null : 게시.내것(a,글한도(a)); }
    public 결과 글쓰기(String 토큰, String 번호, String 제목, String 본문, String 실험){ String a=누구(토큰); if(a==null) return 손님; String[] r=게시.쓰기(a,번호,"g-"+새토큰().substring(0,12),제목,본문,실험,글한도(a)); return r[0]==null? new 결과(false,r[1]) : new 결과(true,"올렸습니다.",Map.of("번호",r[0])); }
    public 결과 글지움(String 토큰, String 번호){ String a=누구(토큰); boolean ok=a!=null && 게시.지움(a,번호); return new 결과(ok, ok?"글을 지웠습니다.":"지울 수 없는 글입니다."); }
    public 결과 글신고(String 토큰, String 번호){ String a=누구(토큰); return a==null? 손님 : 맺(게시.신고(a,번호),"신고했습니다."); }
    public 결과 글응원(String 토큰, String 번호, long 값){ return 글응원(토큰,번호,값,null,0); }
    public 결과 글응원(String 토큰, String 번호, long 값, String 주소, int AI){ String a=누구(토큰); if(a==null) return 손님; 경매.망적기(a,주소); String 쓴=게시.글쓴이(a,번호); if(쓴==null) return new 결과(false,"없는 글입니다."); String 막=막나(a,쓴,값,AI); if(막!=null) return new 결과(false,막); String 말=구독.응원(a,쓴,값); if(말==null) 게시.응원됨(번호,값); return 맺(말,"응원을 보냈습니다."); }
    public 결과 댓글쓰기(String 토큰, String 글, String 본문){ String a=누구(토큰); return a==null? 손님 : 맺(게시.댓글쓰기(a,글,"d-"+새토큰().substring(0,12),본문),"댓글을 달았습니다."); }
    public 결과 댓글지움(String 토큰, String 번호){ String a=누구(토큰); boolean ok=a!=null && 게시.댓글지움(a,번호); return new 결과(ok, ok?"댓글을 지웠습니다.":"지울 수 없는 댓글입니다."); }
    public 결과 별명짓기(String 토큰, String 이름){ String a=누구(토큰); return a==null? 손님 : 맺(게시.별명짓기(a,이름),"별명을 바꿨습니다."); }

    // ── 확인서 : 서버가 직접 계산한 결과에 금고 주열쇠로 서명한다. 파일은 남기지 않고 지문과 셈만 ──
    private static String 확인글(String 지문, String 요약, String 때){ return "확인서|"+지문+"|"+요약+"|"+때; }
    /** 서명까지 끝난 뒤에만 게시판에 붙일 시험 기록을 남긴다. */
    public 결과 확인서(String 토큰, String 지문, String 요약, long 줄수, String 열쇠, long 통과, long 전체){ 결과 r=확인서(토큰,지문,요약,줄수); if(r.성공) 게시.시험기록(누구(토큰),열쇠,통과,전체); return r; }
    public 결과 확인서(String 토큰, String 지문, String 요약, long 줄수){ if(지문==null || !지문.matches("[0-9a-f]{64}") || 요약==null || 요약.length()>300) return new 결과(false,"확인서 오류");
        결과 r=실행(토큰,줄수,"서버 검증"); if(!r.성공) return r; String 때=String.valueOf(System.currentTimeMillis()), 서=서명(확인글(지문,요약,때)); return 서.matches("[0-9a-f]{64}")? new 결과(true,"확인서",Map.of("때",때,"서명",서)) : new 결과(false,"지금은 서명할 수 없음"); }
    public boolean 확인서맞나(String 지문, String 요약, String 때, String 서명){ if(지문==null||요약==null||때==null||서명==null || 요약.length()>300 || !지문.matches("[0-9a-f]{64}") || !때.matches("\\d{1,15}") || !서명.matches("[0-9a-f]{64}")) return false; return MessageDigest.isEqual(서명.getBytes(), 서명(확인글(지문,요약,때)).getBytes()); }

    public 결과 로그인(String 계좌번호, String 비밀번호) {
        회원 u=회원들.get(계좌번호);
        boolean ok = (u!=null) && 비번.맞음(비밀번호, u.비번해시);
        if (!ok) { if(u==null) 비번.맞음(비밀번호, "scrypt$32768$8$3$AAAAAAAAAAAAAAAAAAAAAA==$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="); return new 결과(false,"아이디 또는 비밀번호가 틀림"); }
        String t=발급(계좌번호); 저장소.저장(회원들, 계좌들, 세션들);
        return new 결과(true,"로그인", Map.of("계좌번호",계좌번호,"토큰",t));
    }
    /** 웹 로그인 — 시도 제한을 거친다. */
    public 결과 로그인(String 계좌번호, String 비밀번호, String 주소) {
        long 이제=System.currentTimeMillis();
        if(!제한.허용(계좌번호,주소,이제)) return new 결과(false,"로그인 시도가 너무 많음 — 15분 뒤 다시");
        결과 r=로그인(계좌번호,비밀번호);
        if(r.성공) { 제한.성공(계좌번호); return new 결과(true,"로그인",Map.of("계좌번호",계좌번호,"토큰",((Map<String,Object>) r.값).get("토큰"),"아이디",회원들.get(계좌번호).아이디,"운영자",운영자(계좌번호))); } else 제한.실패(계좌번호,주소,이제);
        return r;
    }
    /** 웹 예금 — 소유자가 발행한 전표가 있어야만 들어간다. */
    public 결과 전표예금(String 토큰, String 표){ String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); 예금전표.내용 v=전표.사용(a,표,System.currentTimeMillis()); return v==null? new 결과(false,"예금은 소유자가 발행한 전표가 필요함(틀림·만료·이미 씀)") : 예금(토큰,v.통화,v.금액); }
    // ── 직판 : 판매자가 자기 페이앱 키로 직접 받는다. 잔액·장부와 섞이지 않는다 ──
    public 결과 판매자등록(String 토큰, String 아이디, String 키, String 값) { String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); String 까닭=직판.등록(a,아이디,키,값); return new 결과(까닭==null, 까닭==null?"판매자로 등록됨":까닭); }
    public 결과 상품등록(String 토큰, String 이름, long 가격) { String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); 직판.상품 p=직판.올림(a,이름,가격); return p==null? new 결과(false,"판매자 등록 · 상품 이름 · 가격("+직판.최소+"~"+직판.최대+"원)을 확인") : new 결과(true,"상품을 올림",Map.of("상품번호",p.번호())); }
    public 결과 상품내림(String 토큰, String 번호) { String a=누구(토큰); boolean ok=a!=null && 직판.내림(a,번호); return new 결과(ok, ok?"상품을 내림":"내릴 수 없는 상품"); }
    public 결과 상품보기(String 번호) { 직판.상품 p=직판.보기(번호); return p==null? new 결과(false,"없는 상품") : new 결과(true,"상품",Map.of("이름",p.이름(),"가격",p.가격())); }
    public 결과 주문(String 상품번호, String 전화, String 뿌리) { 직판.상품 p=직판.보기(상품번호); if(p!=null && !구독.팔수있나(p.계좌(),p.가격())) return new 결과(false,"판매자가 지금 주문을 받을 수 없음"); 직판.답 r=직판.주문하기(상품번호,전화,뿌리,System.currentTimeMillis()); return r.까닭()!=null? new 결과(false,r.까닭()) : new 결과(true,"주문됨",Map.of("주문번호",r.번호(),"결제주소",r.주소())); }
    public 결과 주문상태(String 번호) { 직판.주문 o=직판.주문보기(번호); return o==null? new 결과(false,"없는 주문") : new 결과(true,o.상태()); }
    public String 판매내역(String 토큰) { String a=누구(토큰); return a==null? null : 직판.내역(a); }
    String 발급(String 번호){ long 이제=System.currentTimeMillis(); 세션들.values().removeIf(s->이제-s.발급>수명 || 이제-s.마지막>유휴);
        var 내=세션들.entrySet().stream().filter(e->e.getValue().계좌번호.equals(번호)).sorted(Comparator.comparingLong(e->e.getValue().마지막)).map(Map.Entry::getKey).toList(); for(int i=0;i<=내.size()-세션한도;i++) 세션들.remove(내.get(i));
        String t=새토큰(); 세션들.put(sha256(t.getBytes()), new 세션(번호)); return t; }

    public String 누구(String 토큰){ if(토큰==null) return null; 세션 s=세션들.get(sha256(토큰.getBytes())); if(s==null) return null;
        long 이제=System.currentTimeMillis(); if(이제-s.발급>수명 || 이제-s.마지막>유휴){ 세션들.remove(sha256(토큰.getBytes())); return null; } s.마지막=이제; return s.계좌번호; }

    계좌 계(String 번호){ return 계좌들.get(번호); }
    public 계좌 보기(String 토큰){ String a=누구(토큰); return a==null?null:계(a); }

    public 결과 예금(String 토큰, String 통화, long 금액){ String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); if(!환율.대CHF.containsKey(통화)) return new 결과(false,"모르는 통화"); if(금액<=0) return new 결과(false,"금액 오류"); 계(a).더(통화,금액); 저장소.저장(회원들,계좌들,세션들); return new 결과(true,"예금 "+금액+" "+통화); }
    public 결과 출금(String 토큰, String 통화, long 금액){ String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); 계좌 c=계(a); if(금액<=0) return new 결과(false,"금액 오류"); if(c.잔(통화)<금액) return new 결과(false,"잔액 부족"); c.더(통화,-금액); 저장소.저장(회원들,계좌들,세션들); return new 결과(true,"출금 "+금액+" "+통화); }

    /** 현금 결제 — 받는통화 금액을 지불통화 잔액에서 환율로 환산해 지불. 환율은 판정기 '증명'이어야 체결. 게임 포인트로 수수료 면제. */
    public 결과 현금결제(String 토큰, String 지불통화, String 받는통화, long 받는금액, boolean 면제){
        String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); 계좌 c=계(a);
        if(!환율.대CHF.containsKey(지불통화)||!환율.대CHF.containsKey(받는통화)) return new 결과(false,"모르는 통화"); if(!금액검사.참(받는금액)) return new 결과(false,"금액 오류");
        판정기.결과 v=환율.일관(50); if(v.있음 && !v.증명) return new 결과(false,"환율이 증명이 아님(반례/미결) — 결제 거부");
        long 지불액=환율.변환(받는통화, 지불통화, 받는금액); if(!금액검사.참(지불액)) return new 결과(false,"금액 오류");
        long 수수료=규칙.적용(지불액, c.게임포인트, 면제); boolean 면제됨=(수수료==0 && 면제 && c.게임포인트>=규칙.쿠폰값);
        if(c.잔(지불통화) < 지불액+수수료) return new 결과(false,"잔액 부족");
        if(면제됨) c.게임포인트-=규칙.쿠폰값;
        c.더(지불통화, -(지불액+수수료));
        수익.기록(지불통화, 수수료, "현금수수료");   // 수수료는 은행 수익으로 적립(면제 거래는 0이라 안 쌓임)
        String 영수증=서명(a+"|현금|"+지불통화+"-"+지불액+"|수수료"+수수료+"|"+System.currentTimeMillis());
        저장소.저장(회원들,계좌들,세션들);
        return new 결과(true,"현금 결제 "+받는금액+" "+받는통화+" = "+지불액+" "+지불통화+" (수수료 "+수수료+(면제됨?", 포인트 면제":"")+")", Map.of("영수증",영수증,"지불액",지불액,"수수료",수수료));
    }

    /** 크레딧 결제 — 크레딧 한도 안에서 CHF 환산액을 사용액에 올린다(현금 결제와 별도). 상환으로 내린다. */
    public 결과 크레딧결제(String 토큰, String 받는통화, long 받는금액){
        String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); 계좌 c=계(a);
        if(!환율.대CHF.containsKey(받는통화)) return new 결과(false,"모르는 통화"); if(!금액검사.참(받는금액)) return new 결과(false,"금액 오류");
        판정기.결과 v=환율.일관(50); if(v.있음 && !v.증명) return new 결과(false,"환율이 증명이 아님 — 결제 거부");
        long 사용CHF=환율.변환(받는통화,"CHF",받는금액); if(!금액검사.참(사용CHF)) return new 결과(false,"금액 오류");
        if(c.신용사용+사용CHF > c.신용한도) return new 결과(false,"크레딧 한도 초과");
        c.신용사용+=사용CHF;
        String 영수증=서명(a+"|크레딧|CHF-"+사용CHF+"|"+System.currentTimeMillis());
        저장소.저장(회원들,계좌들,세션들);
        return new 결과(true,"크레딧 결제 "+받는금액+" "+받는통화+" = "+사용CHF+" CHF 사용 (잔여 한도 "+(c.신용한도-c.신용사용)+")", Map.of("영수증",영수증,"사용CHF",사용CHF));
    }
    public 결과 상환(String 토큰, long 금액CHF){ String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); 계좌 c=계(a);
        if(금액CHF<=0) return new 결과(false,"금액 오류"); if(c.잔("CHF")<금액CHF) return new 결과(false,"CHF 잔액 부족"); long 갚음=Math.min(금액CHF,c.신용사용); c.더("CHF",-갚음); c.신용사용-=갚음; 저장소.저장(회원들,계좌들,세션들); return new 결과(true,"상환 "+갚음+" CHF (잔여 사용 "+c.신용사용+")"); }

    public void 포인트지급(String 계좌번호, long v){ 계좌 c=계(계좌번호); if(c!=null){ c.게임포인트+=v; 저장소.저장(회원들,계좌들,세션들);} }
}
