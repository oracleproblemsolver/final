package com.pangjeong.finance;
import java.util.*;
/** 계좌 — 다통화 잔액 + 크레딧(한도·사용) + 게임 포인트. 기준 통화 CHF. */
public class 계좌 {
    public final Map<String,Long> 잔액 = new HashMap<>();   // 통화 → 단위
    public long 신용한도 = 0, 신용사용 = 0, 게임포인트 = 0;
    public long 잔(String 통화) { return 잔액.getOrDefault(통화, 0L); }
    public void 더(String 통화, long v) { 잔액.merge(통화, v, Long::sum); }
}
