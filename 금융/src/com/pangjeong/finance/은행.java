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
    final 로그인제한 제한; final 예금전표 전표; final 충전원장 충전; 승인기 승인기 = 토스승인.환경(System.getenv());
    boolean 실거래 = "1".equals(System.getenv("판정틀_실거래"));   // 진짜 돈 장부: 외상·외화·숫자뿐인 출금을 닫는다
    static final long 수명 = 7L*24*3600*1000, 유휴 = 24L*3600*1000;

    public 은행() { this(new 저장소("금융/data")); }
    public 은행(저장소 s) { 저장소 = s; 수익 = new 수익원장(s.폴더()); 제한 = new 로그인제한(s.폴더()); 전표 = new 예금전표(s.폴더(), this::서명); 충전 = new 충전원장(s.폴더()); 저장소.불러오기(회원들, 계좌들, 세션들); }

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

    public 결과 로그인(String 계좌번호, String 비밀번호) {
        회원 u=회원들.get(계좌번호);
        boolean ok = (u!=null) && 비번.맞음(비밀번호, u.비번해시);
        if (!ok) { if(u==null) 비번.맞음(비밀번호, "scrypt$32768$8$3$AAAAAAAAAAAAAAAAAAAAAA==$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="); return new 결과(false,"계좌번호 또는 비밀번호가 틀림"); }
        String t=발급(계좌번호); 저장소.저장(회원들, 계좌들, 세션들);
        return new 결과(true,"로그인", Map.of("계좌번호",계좌번호,"토큰",t));
    }
    /** 웹 로그인 — 시도 제한을 거친다. */
    public 결과 로그인(String 계좌번호, String 비밀번호, String 주소) {
        long 이제=System.currentTimeMillis();
        if(!제한.허용(계좌번호,주소,이제)) return new 결과(false,"로그인 시도가 너무 많음 — 15분 뒤 다시");
        결과 r=로그인(계좌번호,비밀번호);
        if(r.성공) 제한.성공(계좌번호); else 제한.실패(계좌번호,주소,이제);
        return r;
    }
    /** 웹 예금 — 소유자가 발행한 전표가 있어야만 들어간다. */
    public 결과 전표예금(String 토큰, String 표){ String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); 예금전표.내용 v=전표.사용(a,표,System.currentTimeMillis()); return v==null? new 결과(false,"예금은 소유자가 발행한 전표가 필요함(틀림·만료·이미 씀)") : 전표넣기(토큰,a,v); }
    private 결과 전표넣기(String 토큰, String a, 예금전표.내용 v) {
        if(!"KRW".equals(v.통화)) return 실거래? new 결과(false,"실거래 장부는 원화만") : 예금(토큰,v.통화,v.금액);
        String 까닭=한도(a,v.금액); if(까닭!=null) return new 결과(false,까닭);
        충전.전표적기(a,v.금액,System.currentTimeMillis()); return 예금(토큰,"KRW",v.금액);
    }
    long 원화잔액(){ return 계좌들.values().stream().mapToLong(c->Math.max(0,c.잔("KRW"))).sum(); }
    private String 한도(String a, long 금액){ return 발행한도.까닭(계(a).잔("KRW"),금액,원화잔액(),충전.발행(System.currentTimeMillis()-발행한도.해)); }
    /** PG 충전 1 — 결제창을 열기 전에 금액을 서버에 적는다. 클라이언트키는 공개용이라 내보내도 된다. */
    public 결과 충전주문(String 토큰, long 금액) {
        String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요");
        if(승인기==null) return new 결과(false,"카드 충전은 아직 열리지 않음(PG 열쇠 없음)");
        String 까닭=금액검사.참(금액)? 한도(a,금액) : null; if(까닭!=null) return new 결과(false,까닭);
        충전원장.주문 o=충전.새로(a,금액,System.currentTimeMillis());
        if(o==null) return new 결과(false,"충전은 "+충전원장.최소+"~"+충전원장.최대+"원, 끝내지 않은 주문은 "+충전원장.열린한도+"개까지");
        return new 결과(true,"주문됨",Map.of("주문번호",o.번호,"금액",o.금액,"클라이언트키",System.getenv().getOrDefault("판정틀_토스_클라이언트키","")));
    }
    /** PG 충전 2 — 적어 둔 금액과 맞고 PG 가 승인해야만 원화 잔액에 넣는다. 끝난 주문은 다시 불러도 더 넣지 않는다. */
    public 결과 충전승인(String 토큰, String 결제키, String 주문번호, long 금액) {
        String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요");
        if(승인기==null) return new 결과(false,"카드 충전은 아직 열리지 않음(PG 열쇠 없음)");
        충전원장.주문 o=충전.찾기(주문번호,a);
        if(o==null || o.금액!=금액 || 결제키==null || 결제키.isBlank() || 결제키.length()>200) return new 결과(false,"주문과 맞지 않는 결제");
        if(o.끝남()) return new 결과(true,"이미 충전된 주문");
        String 까닭=한도(a,금액); if(까닭!=null) return new 결과(false,까닭);   // 승인 전이라 돈은 빠지지 않는다
        까닭=승인기.승인(결제키,주문번호,금액); if(까닭!=null) return new 결과(false,까닭);
        충전.끝(o,결제키); 결과 r=예금(토큰,"KRW",금액);
        return r.성공? new 결과(true,"충전 "+금액+" KRW") : r;
    }
    /** 환불 — 충전한 카드로 돌려준다. 먼저 토스의 취소 누계와 맞추므로, 응답이 끊긴 환불을 다시 눌러도 두 번 나가지 않는다. */
    public 결과 환불(String 토큰, String 주문번호, long 금액, String 요청) {
        String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요");
        충전원장.주문 o=충전.찾기(주문번호,a);
        if(o==null || !o.카드() || !(승인기 instanceof 결제대행 pg)) return new 결과(false,"환불할 수 없는 주문");
        long 앞=o.취소액, 지금=pg.취소액(o.결제키,o.번호,o.금액);
        if(지금<0) return new 결과(false,"토스에 확인할 수 없음 — 잠시 뒤 다시");
        if(맞춤(o,지금)) return new 결과(true,"환불 "+(지금-앞)+" KRW");
        if(금액<1 || 금액>o.금액-o.취소액 || 금액>계(a).잔("KRW")) return new 결과(false,"환불할 수 있는 금액을 넘음");
        결제대행.취소답 답=pg.취소(o.결제키,o.번호,o.금액,금액,o.번호+"-"+요청);
        맞춤(o,답.취소액());
        return 답.까닭()==null || o.취소액>=앞+금액 ? new 결과(true,"환불 "+금액+" KRW — 카드사에 따라 며칠 걸림") : new 결과(false,답.까닭());
    }
    /** 토스의 취소 누계가 장부보다 크면 그만큼 잔액을 줄인다. 이미 쓴 돈이면 음수(빚)로 남는다. */
    private boolean 맞춤(충전원장.주문 o, long 누계) {
        if(누계<=o.취소액) return false;
        계(o.계좌).더("KRW",-(누계-o.취소액)); 충전.취소됨(o,누계); 저장소.저장(회원들,계좌들,세션들); return true;
    }
    /** 웹훅 — 알림 내용은 믿지 않고 주문번호만 꺼내 토스에 다시 묻는다. false 면 나중에 다시 보내라는 뜻. */
    public boolean 웹훅(String 글) {
        java.util.regex.Matcher m=java.util.regex.Pattern.compile("\"orderId\"\\s*:\\s*\"(pj-[0-9a-f]{32})\"").matcher(글==null?"":글);
        충전원장.주문 o=m.find()? 충전.번호로(m.group(1)) : null;
        if(o==null || !o.카드() || !(승인기 instanceof 결제대행 pg)) return true;
        long v=pg.취소액(o.결제키,o.번호,o.금액); if(v<0) return false;
        맞춤(o,v); return true;
    }
    public String 충전내역(String 토큰) {
        String a=누구(토큰); if(a==null) return null; long 잔=Math.max(0,계(a).잔("KRW")); StringBuilder b=new StringBuilder();
        for(충전원장.주문 o:충전.목록(a)) b.insert(0,(b.length()>0?"{X},":"{X}").replace("X","\"주문번호\":\""+o.번호+"\",\"금액\":"+o.금액+",\"환불됨\":"+o.취소액+",\"환불가능\":"+Math.min(o.금액-o.취소액,잔)+",\"때\":"+o.때));
        return "{\"성공\":true,\"실거래\":"+실거래+",\"내역\":["+b+"]}";
    }
    /** 웹 출금 — 원화는 숫자만 줄이지 않고 카드 환불로만 나간다. */
    public 결과 웹출금(String 토큰, String 통화, long 금액) {
        return 실거래 || "KRW".equals(통화) ? new 결과(false,"원화는 충전 내역에서 충전한 카드로 환불받을 수 있음") : 출금(토큰,통화,금액);
    }
    String 발급(String 번호){ String t=새토큰(); 세션들.put(sha256(t.getBytes()), new 세션(번호)); return t; }

    public String 누구(String 토큰){ if(토큰==null) return null; 세션 s=세션들.get(sha256(토큰.getBytes())); if(s==null) return null;
        long 이제=System.currentTimeMillis(); if(이제-s.발급>수명 || 이제-s.마지막>유휴){ 세션들.remove(sha256(토큰.getBytes())); return null; } s.마지막=이제; return s.계좌번호; }

    계좌 계(String 번호){ return 계좌들.get(번호); }
    public 계좌 보기(String 토큰){ String a=누구(토큰); return a==null?null:계(a); }

    public 결과 예금(String 토큰, String 통화, long 금액){ String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); if(!환율.대CHF.containsKey(통화)) return new 결과(false,"모르는 통화"); if(금액<=0) return new 결과(false,"금액 오류"); 계(a).더(통화,금액); 저장소.저장(회원들,계좌들,세션들); return new 결과(true,"예금 "+금액+" "+통화); }
    public 결과 출금(String 토큰, String 통화, long 금액){ String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); 계좌 c=계(a); if(금액<=0) return new 결과(false,"금액 오류"); if(c.잔(통화)<금액) return new 결과(false,"잔액 부족"); c.더(통화,-금액); 저장소.저장(회원들,계좌들,세션들); return new 결과(true,"출금 "+금액+" "+통화); }

    /** 현금 결제 — 받는통화 금액을 지불통화 잔액에서 환율로 환산해 지불. 환율은 판정기 '증명'이어야 체결. 게임 포인트로 수수료 면제. */
    public 결과 현금결제(String 토큰, String 지불통화, String 받는통화, long 받는금액, boolean 면제){
        String a=누구(토큰); if(a==null) return new 결과(false,"로그인 필요"); if(실거래 && !("KRW".equals(지불통화) && "KRW".equals(받는통화))) return new 결과(false,"실거래 장부는 원화만"); 계좌 c=계(a);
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
        if(실거래) return new 결과(false,"외상 결제는 열지 않음");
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
