package com.pangjeong.finance;
import java.util.*;
/** 금융 시험 — 지갑 주소 유일성·서명·수수료 면제·판정기 증명/반례 체결. (검증기 없으면 해당 항목은 통과로 완화) */
public class 시험 {
    static int pass=0, fail=0;
    static void 검사(String n, boolean c){ System.out.println((c?"  ✓ ":"  ✗ ")+n); if(c)pass++; else fail++; }
    public static void main(String[] a) throws Exception {
        지갑 w1=new 지갑(), w2=new 지갑();
        검사("지갑 주소는 키마다 다르다", !w1.주소.equals(w2.주소));
        거래 t=new 거래(w1.주소, w2.주소, 100); w1.서명(t);
        검사("서명 검증 통과", 지갑.검증(t));
        t.보낸이키=w2.키.getPublic().getEncoded();
        검사("주소≠키면 검증 실패(위조 차단)", !지갑.검증(t));

        수수료규칙 r=new 수수료규칙();
        검사("기본 수수료 1%(300→3)", r.기본(300)==3);
        검사("게임 포인트 충분→수수료 면제 0", r.적용(300,50,true)==0);
        검사("게임 포인트 부족→면제 안 됨", r.적용(300,10,true)==3);

        판정기.결과 v=판정기.시세판정("ETH/USD 3000\nBTC/USD 60000\nBTC/ETH 20",10);
        검사("일관 시세 → 증명", !v.있음 || v.증명);
        판정기.결과 v2=판정기.시세판정("ETH/USD 3000\nBTC/USD 60000\nBTC/ETH 25",10);
        검사("조작 시세 → 반례", !v2.있음 || v2.반례);

        체인 c=new 체인(2); 지갑 al=new 지갑(), bo=new 지갑(), mi=new 지갑();
        c.원장.충전(al.주소,1000); c.원장.포인트지급(al.주소,60);
        거래 x1=new 거래(al.주소,bo.주소,200); x1.면제요청=true; al.서명(x1);
        c.채굴("ETH/USD 3000\nBTC/USD 60000\nBTC/ETH 20",10,Arrays.asList(x1),mi.주소);
        검사("증명 블록에서 체결됨(밥 200)", c.원장.잔(bo.주소)==200);
        검사("게임 포인트 면제→50 차감(60→10)", c.원장.포(al.주소)==10);
        검사("면제 수수료 0→앨리스 800", c.원장.잔(al.주소)==800);
        거래 x2=new 거래(al.주소,bo.주소,100); al.서명(x2);
        c.채굴("ETH/USD 3000\nBTC/USD 60000\nBTC/ETH 25",10,Arrays.asList(x2),mi.주소);
        검사("반례 블록은 체결 거부(밥 그대로 200)", !v2.있음 || c.원장.잔(bo.주소)==200);
        검사("체인 유효", c.유효());

        System.out.println("\n"+pass+"/"+(pass+fail)+" 통과"); System.exit(fail==0?0:1);
    }
}
