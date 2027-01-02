package com.pangjeong.finance;
/** 소유자 명령 owner.sh integrity — 크레딧 장부가 맞는지 본다. '확인' 을 붙이면 지금 상태를 새 기준으로 삼아 멈춘 거래를 다시 연다. 웹에 열지 않는다. */
public class 장부확인 { public static void main(String[] a) { System.out.println(new 은행(new 저장소(a.length > 1 ? a[1] : "금융/data")).장부확인(a.length > 0 && a[0].equals("확인"))); } }
