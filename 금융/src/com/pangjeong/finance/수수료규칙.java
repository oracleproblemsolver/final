package com.pangjeong.finance;
/** 수수료규칙 — 기본 1%(최소 1). 게임 포인트가 쿠폰값 이상이면 면제(0), 원장이 포인트를 차감한다. */
public class 수수료규칙 {
    public final double 비율 = 0.01; public final long 최소 = 1, 쿠폰값 = 50;
    public long 기본(long 금액) { return Math.max(최소, (long) Math.ceil(금액 * 비율)); }
    public long 적용(long 금액, long 게임포인트, boolean 면제요청) { return (면제요청 && 게임포인트 >= 쿠폰값) ? 0 : 기본(금액); }
}
