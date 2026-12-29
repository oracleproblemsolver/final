package com.pangjeong.finance;
import java.util.*;
/** 체인 — 블록 사슬. 채굴 전에 블록의 시세를 블록체인 판정기로 판정: 증명이어야 시세 기반 거래가 체결된다. */
public class 체인 {
    public final List<블록> 블록들=new ArrayList<>(); public final int 난이도; public final 원장 원장=new 원장();
    public 체인(int 난이도){ this.난이도=난이도; 블록들.add(new 블록("0","제네시스", new ArrayList<>())); }
    public 블록 마지막(){ return 블록들.get(블록들.size()-1); }
    /** 시세 글을 판정기로 통과시키고(증명이어야 함), 통과하면 거래들을 적용해 블록을 채굴. 반례면 시세 기반 거래는 거부. */
    public 블록 채굴(String 시세글, int tolBp, List<거래> 거래들, String 채굴자) throws Exception {
        판정기.결과 v = 판정기.시세판정(시세글, tolBp);
        String 판정 = !v.있음 ? "미빌드" : v.증명 ? "증명" : v.반례 ? "반례" : "미결";
        List<거래> 확정=new ArrayList<>();
        if (v.증명 || !v.있음) {                 // 증명이면 체결 (검증기 없으면 데모로 통과)
            for (거래 t:거래들) if (원장.적용(t, 채굴자)) 확정.add(t);
        }                                        // 반례·미결이면 시세 기반 거래는 체결 안 함
        블록 b=new 블록(마지막().해시, 판정 + " · " + v.설명, 확정); b.채굴(난이도); 블록들.add(b);
        return b;
    }
    public boolean 유효(){
        for (int i=1;i<블록들.size();i++){ 블록 c=블록들.get(i),p=블록들.get(i-1);
            if (!c.해시.equals(c.계산())) return false;
            if (!c.이전.equals(p.해시)) return false;
            if (!c.해시.substring(0,난이도).equals("0".repeat(난이도))) return false; }
        return true;
    }
}
