package com.pangjeong.finance;
/** 전표발행 — 실제로 돈을 받은 뒤 소유자만 실행하는 입금 허가 도구. 웹에 열지 않는다.
 *  사용: java -cp out com.pangjeong.finance.전표발행 계좌번호 통화 금액 */
public class 전표발행 {
    public static void main(String[] a) {
        은행 은 = new 은행();
        String 전표 = a.length == 3 && 은.계(a[0]) != null && 은.환율.대CHF.containsKey(a[1]) && a[2].matches("\\d{1,13}")
            ? 은.전표.발행(a[0], a[1], Long.parseLong(a[2]), System.currentTimeMillis()) : null;
        System.out.println(전표 == null ? "발행 실패 — 계좌번호·통화·금액·금고를 확인" : 전표);
        System.exit(전표 == null ? 1 : 0);
    }
}
