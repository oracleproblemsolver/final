package com.pangjeong.finance;
/** 금액검사 — 결제 금액은 1 이상 1조 이하. 음수(잔액이 늘어남)와 long 넘침을 막는다. */
public class 금액검사 {
    static final long 최소 = 1, 최대 = 1_000_000_000_000L;
    public static boolean 참(long 금액) { return 금액 >= 최소 && 금액 <= 최대; }
}
