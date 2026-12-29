package com.pangjeong.finance;
import java.util.*;
/** 데모 — 블록체인 판정기(오라클 검증기)를 settlement 권위로 쓰는 토큰 거래. 게임 포인트로 수수료 면제. */
public class 데모 {
    public static void main(String[] a) throws Exception {
        체인 c = new 체인(3);
        지갑 앨리스=new 지갑(), 밥=new 지갑(), 채굴=new 지갑();
        c.원장.충전(앨리스.주소, 1000);
        c.원장.포인트지급(앨리스.주소, 120);     // 게임(AR 레이더 포획)에서 번 판정 포인트
        System.out.println("== 판정코인 — 블록체인 판정기로 체결, 게임 포인트로 수수료 면제 ==");
        System.out.println("앨리스 잔액 " + c.원장.잔(앨리스.주소) + " · 게임포인트 " + c.원장.포(앨리스.주소) + "\n");

        // 블록 1: 일관된 시세(증명) → 체결. t1 일반 수수료, t2 게임 포인트 면제.
        거래 t1=new 거래(앨리스.주소, 밥.주소, 200); 앨리스.서명(t1);
        거래 t2=new 거래(앨리스.주소, 밥.주소, 300); t2.면제요청=true; 앨리스.서명(t2);
        블록 b1=c.채굴("ETH/USD 3000\nBTC/USD 60000\nBTC/ETH 20", 10, Arrays.asList(t1,t2), 채굴.주소);
        System.out.println("[블록1] 시세판정: " + b1.시세판정);
        for (거래 t:b1.거래들) System.out.println("   체결 " + t.금액 + " 수수료 " + t.수수료 + (t.수수료==0?" (게임 포인트 면제)":""));
        System.out.println("   해시 " + b1.해시.substring(0,16) + "… 논스 " + b1.논스);

        // 블록 2: 조작된 시세(반례, 사이클 곱≠1) → 체결 거부.
        거래 t3=new 거래(앨리스.주소, 밥.주소, 100); 앨리스.서명(t3);
        블록 b2=c.채굴("ETH/USD 3000\nBTC/USD 60000\nBTC/ETH 25", 10, Arrays.asList(t3), 채굴.주소);
        System.out.println("\n[블록2] 시세판정: " + b2.시세판정);
        System.out.println("   체결된 거래 수: " + b2.거래들.size() + " (반례면 시세 기반 거래 거부)");

        System.out.println("\n앨리스 잔액 " + c.원장.잔(앨리스.주소) + " · 게임포인트 " + c.원장.포(앨리스.주소));
        System.out.println("밥 잔액 " + c.원장.잔(밥.주소) + " · 채굴자 수수료수입 " + c.원장.잔(채굴.주소));
        System.out.println("체인 유효? " + c.유효());
    }
}
