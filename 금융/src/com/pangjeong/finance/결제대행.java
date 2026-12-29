package com.pangjeong.finance;
/** 결제대행 — 승인에 취소·조회를 더한 PG. 취소액은 언제나 PG 가 말하는 누계(원)이고, 모르면 -1 이다. */
public interface 결제대행 extends 승인기 {
    record 취소답(long 취소액, String 까닭) {}
    취소답 취소(String 결제키, String 주문번호, long 총액, long 금액, String 멱등);
    long 취소액(String 결제키, String 주문번호, long 총액);
}
