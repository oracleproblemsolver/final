package com.pangjeong.finance;
import java.nio.file.*;
/** 수익시험 — 수수료가 수익 원장에 쌓이고, 면제 거래는 안 쌓이는지 확인. */
public class 수익시험 {
    static int ok=0, n=0;
    static void 검사(String t, boolean c){ n++; if(c) ok++; System.out.println((c?"[통과] ":"[실패] ")+t); }
    public static void main(String[] a) throws Exception {
        Path 임시 = Files.createTempDirectory("수익");
        수익원장 원장 = new 수익원장(임시.toString());
        검사("처음엔 0건", 원장.건수()==0);
        원장.기록("USD", 5, "현금수수료"); 원장.기록("USD", 3, "현금수수료"); 원장.기록("EUR", 2, "현금수수료");
        검사("3건 적립", 원장.건수()==3);
        검사("USD 합계 8", 원장.합계().getOrDefault("USD",0L)==8);
        검사("EUR 합계 2", 원장.합계().getOrDefault("EUR",0L)==2);
        원장.기록("USD", 0, "면제");   // 면제(0)는 안 쌓임
        검사("0원(면제)은 적립 안 됨", 원장.건수()==3);
        수익원장 다시 = new 수익원장(임시.toString());   // 파일에서 다시 읽기(영속)
        검사("재적재 후에도 USD 8 유지", 다시.합계().getOrDefault("USD",0L)==8);
        System.out.println("== "+ok+"/"+n+" 통과 ==");
        System.exit(ok==n?0:1);
    }
}
