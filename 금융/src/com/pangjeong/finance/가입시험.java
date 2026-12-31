package com.pangjeong.finance;
import java.nio.file.*;
import java.util.*;
/** 가입시험 — 아이디 · 비밀번호 · 이메일 가입, 아이디 로그인, 옛 번호 계좌, 재설정 코드. */
public class 가입시험 {
    static int ok=0, n=0; static void 검사(String t, boolean c){ n++; if(c) ok++; System.out.println((c?"[통과] ":"[실패] ")+t); }
    static String 값(은행.결과 r, String k){ return (String) ((Map<String,Object>) r.값).get(k); }
    public static void main(String[] a) throws Exception {
        String 폴더=Files.createTempDirectory("가입").toString(); 은행 은=new 은행(new 저장소(폴더));
        var r=은.가입(" Alice_01 ","password-11","a.b+c@example.co.kr",true,null); String 번=값(r,"계좌번호"); 검사("가입하면 계좌번호가 저절로 생기고 아이디는 소문자로", r.성공 && 번.startsWith("CH-판정-") && 값(r,"아이디").equals("alice_01"));
        for (String 친 : new String[]{"alice_01","ALICE_01"," alice_01 ",번,번.toLowerCase(),번.substring(6)}) 검사("이렇게 쳐도 로그인: "+친, 은.로그인(은.찾음(친),"password-11","9.9.9.9").성공); 검사("비밀번호가 다르면 거부", !은.로그인(은.찾음("alice_01"),"password-12",null).성공); 검사("없는 아이디 거부", !은.로그인(은.찾음("nobody"),"password-11",null).성공 && !은.로그인(은.찾음(null),"password-11",null).성공 && !은.로그인(은.찾음(""),"password-11",null).성공);
        for (String 틀 : new String[]{"","ab","1abc","한글아이디","a b c d","admin","abcdef1234","x".repeat(21),"a\"b<c>",null}) 검사("쓸 수 없는 아이디: "+틀, !은.가입(틀,"password-11","a@b.com",true,null).성공);
        for (String 틀 : new String[]{"","a","a@b","a b@c.com","\"x\"@c.com","a@c.com\n","<a@c.com>","a@"+"c".repeat(100)+".com",null}) 검사("틀린 이메일: "+(틀==null?null:틀.replace("\n","\\n")), 회원.이메일까닭(틀)!=null);
        검사("짧은 비번 · 아이디가 든 비번 · 동의 안 함 · 겹친 아이디", !은.가입("bobby","1234567","a@b.com",true,null).성공 && !은.가입("bobby","my-bobby-99","a@b.com",true,null).성공 && !은.가입("bobby","password-11","a@b.com",false,null).성공 && !은.가입("ALICE_01","password-11","a@b.com",true,null).성공);
        String 옛=값(은.개설("old-password"),"토큰"), 옛번=은.누구(옛); 검사("옛 번호 계좌는 비밀번호를 다시 넣어야 아이디를 붙임", !은.아이디설정(옛,"wrong-password","oldman","o@x.com",true,null).성공 && !은.아이디설정(옛,"old-password","alice_01","o@x.com",true,null).성공 && 은.아이디설정(옛,"old-password","oldman","o@x.com",true,null).성공 && 은.로그인(은.찾음("oldman"),"old-password",null).성공 && 은.찾음("oldman").equals(옛번));
        은.아이디설정(옛,"old-password","another","new@x.com",true,null); 검사("아이디는 못 바꾸고 이메일만 바뀜, 화면에는 가려서", 은.찾음("oldman").equals(옛번) && 은.내계정(옛).contains("\"아이디\":\"oldman\"") && 은.내계정(옛).contains("n***@x.com") && !은.내계정(옛).contains("new@") && 은.내계정(null)==null);
        String 글=은.재설정발급("oldman"), 코드=글.substring(글.lastIndexOf(' ')+1); 검사("재설정 코드의 원문은 장부에 없음", 코드.length()==20 && !Files.readString(Path.of(폴더,"장부.xml")).contains(코드) && 글.contains("new@x.com"));
        검사("틀린 코드 · 남의 코드 · 짧은 비번 거부", !은.비번재설정("oldman","x".repeat(20),"new-password",null).성공 && !은.비번재설정("alice_01",코드,"new-password",null).성공 && !은.비번재설정("oldman",코드,"short",null).성공 && !은.비번재설정("oldman",null,"new-password",null).성공 && !은.비번재설정("nobody",코드,"new-password",null).성공);
        r=은.비번재설정("oldman",코드,"new-password",null); 검사("맞으면 바뀌고, 전에 로그인한 곳은 모두 풀림", r.성공 && 은.누구(옛)==null && 은.누구(값(r,"토큰")).equals(옛번) && !은.로그인(옛번,"old-password",null).성공 && 은.로그인(옛번,"new-password",null).성공); 검사("코드는 한 번만", !은.비번재설정("oldman",코드,"third-password",null).성공);
        글=은.재설정발급("alice_01"); 은.회원들.get(번).재설정끝=1; 검사("기한이 지난 코드 거부", !은.비번재설정("alice_01",글.substring(글.lastIndexOf(' ')+1),"new-password",null).성공);
        for (int i=0;i<5;i++) 은.비번재설정("alice_01","bad","new-password","7.7.7.7"); 검사("코드를 여러 번 틀리면 막힘", 은.비번재설정("alice_01","bad","new-password","8.8.8.8").말.contains("15분"));
        int 막=0; for (int i=0;i<40;i++) if (은.가입("alice_01","password-11","a@b.com",true,"6.6.6.6").말.contains("한 시간")) 막++; 검사("아이디가 있는지 마구 물어보기 막힘", 막==10);
        은행 새=new 은행(new 저장소(폴더)); 검사("다시 켜도 그대로", 새.찾음("alice_01").equals(번) && 새.회원들.get(번).이메일.equals("a.b+c@example.co.kr") && 새.로그인(옛번,"new-password",null).성공);
        System.out.println("== "+ok+"/"+n+" 통과 =="); if(ok!=n) System.exit(1);
    }
}
