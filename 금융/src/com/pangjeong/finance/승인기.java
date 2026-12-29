package com.pangjeong.finance;
/** 승인기 — 결제대행사(PG)에 최종 승인을 묻는 자리. 승인되면 null, 아니면 까닭을 준다. */
public interface 승인기 { String 승인(String 결제키, String 주문번호, long 금액); }
