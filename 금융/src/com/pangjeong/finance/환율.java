package com.pangjeong.finance;
import java.util.*;
/** 환율 — CHF 기준. 은행이 고시하는 환율은 삼각 사이클이 일관(차익 없음)하도록 구성하고,
 *   결제 전에 블록체인 판정기(오라클 검증기)로 '증명'을 받아야 FX 체결이 성립한다. */
public class 환율 {
    // 1 단위 통화 → CHF
    public final Map<String,Double> 대CHF = new LinkedHashMap<>();
    public 환율() { 대CHF.put("CHF",1.0); 대CHF.put("USD",0.88); 대CHF.put("EUR",0.95); 대CHF.put("GBP",1.12); 대CHF.put("JPY",0.0058); 대CHF.put("KRW",0.00066); }
    public double 환율값(String from, String to) { return 대CHF.get(from) / 대CHF.get(to); }
    public long 변환(String from, String to, long 금액) { return Math.round(금액 * 환율값(from, to)); }
    /** 판정기에 넣을 피드 글: 삼각 사이클 USD/CHF · EUR/CHF · USD/EUR (구성상 일관). */
    public String 피드글() {
        double uc=환율값("USD","CHF"), ec=환율값("EUR","CHF"), ue=환율값("USD","EUR");
        return String.format("USD/CHF %.4f%nEUR/CHF %.4f%nUSD/EUR %.4f", uc, ec, ue);
    }
    public 판정기.결과 일관(int tolBp) { return 판정기.시세판정(피드글(), tolBp); }
}
