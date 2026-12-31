package com.pangjeong.finance;
import java.util.regex.Pattern;
/** 회원 — 아이디로 들어오고, 안에서는 계좌번호로만 구별한다. 비번은 scrypt 해시만. 이메일은 비밀번호를 되찾을 때만 쓴다. */
public class 회원 {
    static final Pattern 아이디꼴 = Pattern.compile("[a-z][a-z0-9_]{3,19}"), 이메일꼴 = Pattern.compile("[^\\s@\"<>(),;:\\\\\\[\\]]{1,64}@[A-Za-z0-9-]+(\\.[A-Za-z0-9-]+)*\\.[A-Za-z]{2,}");
    static final java.util.Set<String> 못쓸것 = java.util.Set.of("admin","administrator","root","operator","owner","system","support","manager","master","pangjeong","null","undefined");
    static final long 재설정때 = 24L*3600*1000;
    public final String 계좌번호; public String 비번해시; public final long 가입때;
    public String 아이디 = "", 이메일 = "", 재설정 = ""; public long 동의때, 재설정끝;
    public 회원(String 계좌번호, String 비번해시) { this.계좌번호=계좌번호; this.비번해시=비번해시; this.가입때=System.currentTimeMillis(); }

    static String 다듬(String s) { return s == null ? "" : java.text.Normalizer.normalize(s, java.text.Normalizer.Form.NFKC).trim().toLowerCase(java.util.Locale.ROOT); }
    /** 쓸 수 없는 까닭, 없으면 null. 계좌번호처럼 생긴 아이디는 남의 계좌로 오해되므로 막는다. */
    static String 아이디까닭(String 아이디) {
        if (!아이디꼴.matcher(아이디).matches()) return "아이디는 영문 소문자로 시작하고, 소문자 · 숫자 · 밑줄 4~20자입니다."; return 못쓸것.contains(아이디) || 식별.다듬기(아이디).startsWith("CH-") ? "쓸 수 없는 아이디입니다." : null;
    }
    static String 이메일까닭(String 이메일) { return 이메일 != null && 이메일.length() <= 100 && 이메일꼴.matcher(이메일).matches() ? null : "이메일 주소를 확인하세요."; }
    static String 비번까닭(String 비번, String 아이디) { return 비번 == null || 비번.length() < 8 || 비번.length() > 200 ? "비밀번호는 8자 이상 200자 이하입니다." : !아이디.isEmpty() && 비번.toLowerCase(java.util.Locale.ROOT).contains(아이디) ? "비밀번호에 아이디를 넣지 마세요." : null; }
    /** a***@example.com */
    String 가린이메일() { int i = 이메일.indexOf('@'); return i < 1 ? "" : 이메일.charAt(0)+"***"+이메일.substring(i); }
}
