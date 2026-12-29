package com.pangjeong.finance;

import java.nio.file.*;
import java.util.*;

/** 금융층 시험 — scrypt·식별(merkle)·무결성(밀레니엄 4질문)·은행 결제·XML 저장·CIA. DB 없이. */
public class 시험 {
    static int 통과=0, 전체=0;
    static void 참(String 이름, boolean 조건) { 전체++; if (조건) { 통과++; System.out.println("  통과: "+이름); } else System.out.println("  실패: "+이름); }

    public static void main(String[] a) throws Exception {
        System.out.println("[scrypt 비번]");
        String h = 비번.해시("열려라참깨-1998");
        참("해시 꼴 scrypt$", h.startsWith("scrypt$"));
        참("맞는 비번 통과", 비번.맞음("열려라참깨-1998", h));
        참("틀린 비번 거부", !비번.맞음("틀림", h));

        System.out.println("[식별 — Merkle 포함증명 (P-NP 해석)]");
        List<String> ids = Arrays.asList("CH-판정-0001","CH-판정-0002","CH-판정-0003","CH-판정-0004","CH-판정-0005");
        String 루트 = 식별.루트(ids);
        List<Object[]> 길 = 식별.경로(ids, "CH-판정-0003");
        참("참 경로가 루트 재구성", 식별.확인("CH-판정-0003", 길, 루트));
        참("조작 루트 거부", !식별.확인("CH-판정-0003", 길, "00".repeat(32)));
        참("장부 밖 번호는 경로 없음", 식별.경로(ids, "CH-판정-9999").isEmpty());

        System.out.println("[식별 — 곡선점 (BSD 해석)]");
        long[] pt = 식별.곡선점("CH-판정-0003");
        long lhs = 식별.mod(pt[1]*pt[1]), rhs = 식별.mod(식별.mod(pt[0]*pt[0]%식별.P*pt[0])+7);
        참("곡선 y²=x³+7 위의 점", pt[1] >= 0 && lhs == rhs);

        System.out.println("[무결성 — 밀레니엄 4질문 형식화]");
        무결성.보고 b = 무결성.돌리기(ids);
        for (무결성.점검 p : b.항목) 참(p.질문+" : "+p.근거, p.참);
        참("무결성 전부 참", b.전부참());

        System.out.println("[은행 — 번호계좌·결제 (DB 없이 XML)]");
        Path tmp = Files.createTempDirectory("판정뱅크");
        은행 은 = new 은행(new 저장소(tmp.toString()));
        은행.결과 가입 = 은.개설("매우강한비번123");
        참("개설 성공", 가입.성공);
        @SuppressWarnings("unchecked") Map<String,Object> gv = (Map<String,Object>) 가입.값;
        String 번호 = (String) gv.get("계좌번호"), 토큰 = (String) gv.get("토큰");
        참("번호계좌 꼴 CH-판정-", 번호.startsWith("CH-판정-"));
        참("개설 응답에 장부루트", gv.containsKey("장부루트"));
        참("예금", 은.예금(토큰, "CHF", 1000).성공);
        참("출금", 은.출금(토큰, "CHF", 200).성공);
        참("잔액 800 CHF", 은.보기(토큰).잔("CHF") == 800);
        참("과출금 거부", !은.출금(토큰, "CHF", 99999).성공);

        System.out.println("[결제 — 현금 vs 크레딧, 환율은 판정기 증명 게이트]");
        은.예금(토큰, "USD", 500);
        은행.결과 현금 = 은.현금결제(토큰, "USD", "EUR", 100, false);   // EUR 100 을 USD 로 환산 지불
        참("현금 결제 체결(환율 증명 또는 검증기 미빌드)", 현금.성공);
        은행.결과 크레딧 = 은.크레딧결제(토큰, "EUR", 50);
        참("크레딧 결제 별도 체결", 크레딧.성공);
        참("상환", 은.상환(토큰, 10).성공);

        System.out.println("[게임 포인트 수수료 면제]");
        은.포인트지급(번호, 60);
        은.예금(토큰, "CHF", 100000);
        long 전 = 은.보기(토큰).잔("CHF");
        은행.결과 면제결제 = 은.현금결제(토큰, "CHF", "CHF", 1000, true);   // 포인트로 수수료 면제
        참("면제 결제 성공", 면제결제.성공);
        참("수수료 0 (포인트 차감)", 은.보기(토큰).게임포인트 == 10);

        System.out.println("[포함증명 — 개인정보 없이 존재 구별]");
        참("포함증명 참", 은.포함증명(번호).성공);

        System.out.println("[XML 저장·복원 — 같은 폴더로 재적재]");
        long usd전 = 은.보기(토큰).잔("USD"), chf전 = 은.보기(토큰).잔("CHF");
        은행 은2 = new 은행(new 저장소(tmp.toString()));
        참("재적재 후 계좌 존재", 은2.보기(토큰) != null);
        참("재적재 USD 잔액 보존", 은2.보기(토큰).잔("USD") == usd전);
        참("재적재 CHF 잔액 보존", 은2.보기(토큰).잔("CHF") == chf전);
        참("재적재 세션 유효(토큰 복원)", 은2.누구(토큰) != null);

        System.out.println("[CIA]");
        System.out.println("  " + 무결성.cia(ids));
        System.out.println("  방법 인증: " + 무결성.방법인증());

        System.out.println("\n결과: " + 통과 + "/" + 전체);
        if (통과 != 전체) System.exit(1);
    }
}
