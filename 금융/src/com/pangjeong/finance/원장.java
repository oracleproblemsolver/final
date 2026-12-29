package com.pangjeong.finance;
import java.util.*;
/** 원장 — 잔액 + 게임 포인트. 거래 적용 시 서명검증·잔액·수수료(게임 포인트 면제)를 처리. */
public class 원장 {
    public final Map<String,Long> 잔액=new HashMap<>(), 게임포인트=new HashMap<>();
    public final 수수료규칙 규칙=new 수수료규칙();
    public void 충전(String a, long v){ 잔액.merge(a,v,Long::sum); }
    public void 포인트지급(String a, long v){ 게임포인트.merge(a,v,Long::sum); }
    public long 잔(String a){ return 잔액.getOrDefault(a,0L); }
    public long 포(String a){ return 게임포인트.getOrDefault(a,0L); }
    /** 적용: 성공 시 true. 수수료는 채굴자에게. 게임 포인트 면제면 쿠폰값만큼 포인트 차감. */
    public boolean 적용(거래 t, String 채굴자) throws Exception {
        if (!지갑.검증(t)) return false;
        long 포인트 = 포(t.보낸이);
        long 수수료 = 규칙.적용(t.금액, 포인트, t.면제요청); t.수수료 = 수수료;
        boolean 면제 = (수수료==0 && t.면제요청 && 포인트 >= 규칙.쿠폰값);
        long 필요 = t.금액 + 수수료;
        if (잔(t.보낸이) < 필요) return false;
        if (면제) 게임포인트.merge(t.보낸이, -규칙.쿠폰값, Long::sum);
        잔액.merge(t.보낸이, -필요, Long::sum);
        잔액.merge(t.받는이, t.금액, Long::sum);
        if (수수료 > 0 && 채굴자 != null) 잔액.merge(채굴자, 수수료, Long::sum);
        return true;
    }
}
