package com.pangjeong.finance;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.util.*;
/** 블록 — 이전 해시 + 시세 판정 + 거래들. SHA-256 작업증명. */
public class 블록 {
    public final String 이전, 시세판정; public final List<거래> 거래들; public final long 때; public long 논스; public String 해시;
    public 블록(String 이전, String 시세판정, List<거래> 거래들) { this.이전=이전; this.시세판정=시세판정; this.거래들=거래들; this.때=System.currentTimeMillis(); this.해시=계산(); }
    public String 계산() {
        StringBuilder b=new StringBuilder(이전).append('|').append(시세판정).append('|').append(때).append('|').append(논스);
        for (거래 t:거래들) b.append('|').append(t.toString());
        return sha256(b.toString());
    }
    public void 채굴(int 난이도) { String target="0".repeat(난이도); while(!해시.substring(0,난이도).equals(target)){ 논스++; 해시=계산(); } }
    public static String sha256(String s) {
        try { byte[] h=MessageDigest.getInstance("SHA-256").digest(s.getBytes(StandardCharsets.UTF_8));
            StringBuilder sb=new StringBuilder(); for(byte x:h) sb.append(String.format("%02x",x)); return sb.toString(); }
        catch (Exception e) { throw new RuntimeException(e); }
    }
}
