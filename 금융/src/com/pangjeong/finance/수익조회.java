package com.pangjeong.finance;
import java.util.Map;
/** 수익조회 — 은행 수익(수수료) 정산 도구. 웹에 열지 않는다. 서버 인스턴스에서 AWS 소유자만 직접 실행한다.
 *  사용: java -cp out com.pangjeong.finance.수익조회 [데이터폴더]   (기본 금융/data) */
public class 수익조회 {
    public static void main(String[] a) {
        String 폴더 = a.length > 0 ? a[0] : "금융/data";
        수익원장 원장 = new 수익원장(폴더);
        Map<String,Long> 합 = 원장.합계();
        System.out.println("== 수익 정산 (" + 폴더 + ") ==");
        System.out.println("거래 건수: " + 원장.건수());
        if (합.isEmpty()) System.out.println("(아직 적립된 수수료 없음)");
        else 합.forEach((통화, 금액) -> System.out.println("  " + 통화 + " : " + 금액));
    }
}
