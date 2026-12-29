package com.pangjeong.finance;
/** 거래 — 토큰 전송(또는 시세 기반 스왑). 서명 대상은 보낸이·받는이·금액·때(수수료는 규칙이 정함). */
public class 거래 {
    public final String 보낸이, 받는이; public final long 금액; public long 수수료; public final long 때;
    public byte[] 서명, 보낸이키; public boolean 면제요청;
    public 거래(String 보낸이, String 받는이, long 금액) { this.보낸이=보낸이; this.받는이=받는이; this.금액=금액; this.때=System.currentTimeMillis(); }
    public String 바탕() { return 보낸이 + "→" + 받는이 + ":" + 금액 + "@" + 때; }
    public String toString() { return 바탕() + " 수수료=" + 수수료 + (수수료==0 ? "(면제)" : "") + (서명!=null ? " ✔" : ""); }
}
