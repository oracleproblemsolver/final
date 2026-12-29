package com.pangjeong.finance;
/** 매출조회 — 판매자들이 페이앱으로 직접 받은 금액의 합(최근 30일·전체). 웹에 열지 않는다. 리셀러 마진의 정산 기준은 페이앱 관리자 화면이다. */
public class 매출조회 {
    static final long 달 = 30L*24*3600*1000;
    public static void main(String[] a) {
        직판 판 = new 직판("금융/data"); long[] m = 판.매출(System.currentTimeMillis() - 달), t = 판.매출(0);
        System.out.println("최근 30일 " + m[0] + " KRW (" + m[1] + "건)\n전체 " + t[0] + " KRW (" + t[1] + "건)\n쌓인 크레딧 수수료 " + new 구독장부("금융/data").쌓인수수료() + " 크레딧 (1크레딧 = 10원)");
    }
}
