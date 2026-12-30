package com.pangjeong.finance;
import java.util.*;
/** 수상탐지 — 짜고 치는 거래의 흔적을 점수로 센다. 장부도 네트워크도 모르고, 받은 흐름만 본다.
 *  확인선 아래는 통과, 확인선부터는 AI 에게 한 번 더 묻고, 보류선부터는 사람이 볼 때까지 멈춘다. */
public class 수상탐지 {
    static final long 하루 = 86400000L, 돌아봄 = 14*하루, 한주 = 7*하루, 새계좌 = 3*하루;
    static final int 확인선 = 30, 보류선 = 60, AI선 = 70;
    static final int 같은망점 = 45, 되돌이점 = 35, 고리점 = 35, 모음점 = 25, 충전점 = 25, 반복점 = 20, 한쪽새점 = 15, 둘새점 = 25, 큼점 = 10, 아주큼점 = 20, 싼값점 = 10;
    static final int 반복수 = 3, 모음수 = 5, 작음 = 100, 큼 = 1000, 아주큼 = 5000, 싼값 = 6;

    public record 흐름(String 주는, String 받는, long 값, long 때) {}
    /** 첫때 0 은 오래된 계좌. 충전 = 주는 쪽이 하루 안에 산 크레딧. 원 = 현금 거래의 값(아니면 0). */
    public record 후보(String 주는, String 받는, long 값, long 원, long 때, long 주는첫때, long 받는첫때, long 충전, boolean 같은망) {}
    public record 판정(int 점수, List<String> 까닭, String 특징) {
        boolean 물어볼까() { return 점수 >= 확인선 && 점수 < 보류선; }
        boolean 위험(int AI) { return 점수 >= 보류선 || 점수 >= 확인선 && AI >= AI선; }
    }

    public static 판정 보기(List<흐름> 모두, 후보 h) {
        List<흐름> 요즘 = 모두.stream().filter(f -> h.때 - f.때 <= 돌아봄).toList(), 주 = 요즘.stream().filter(f -> h.때 - f.때 <= 한주).toList();
        long 거꾸로 = 요즘.stream().filter(f -> f.주는.equals(h.받는) && f.받는.equals(h.주는)).mapToLong(흐름::값).sum();
        long 반복 = 주.stream().filter(f -> f.주는.equals(h.주는) && f.받는.equals(h.받는)).count() + 1;
        Set<String> 다음 = new HashSet<>(), 낸 = new HashSet<>(Set.of(h.주는));
        for (흐름 f : 요즘) if (f.주는.equals(h.받는) && !f.받는.equals(h.주는)) 다음.add(f.받는);
        for (흐름 f : 주) if (f.받는.equals(h.받는)) 낸.add(f.주는);
        boolean 고리 = 요즘.stream().anyMatch(f -> f.받는.equals(h.주는) && 다음.contains(f.주는));
        int 새 = (새것(h.주는첫때, h.때) ? 1 : 0) + (새것(h.받는첫때, h.때) ? 1 : 0);
        int 점 = 0; List<String> 말 = new ArrayList<>();
        if (h.같은망) { 점 += 같은망점; 말.add("두 계좌가 같은 인터넷에서 접속"); }
        if (거꾸로*2 >= h.값) { 점 += 되돌이점; 말.add("반대 방향으로 오간 거래가 있음"); }
        if (고리) { 점 += 고리점; 말.add("다른 계좌를 거쳐 되돌아옴"); }
        if (낸.size() >= 모음수) { 점 += 모음점; 말.add("한 주 동안 "+낸.size()+"개 계좌에서 모음"); }
        if (h.충전 > 0 && h.값*10 >= h.충전*8) { 점 += 충전점; 말.add("충전하자마자 대부분을 보냄"); }
        if (반복 >= 반복수) { 점 += 반복점; 말.add("같은 상대와 한 주에 "+반복+"번"); }
        if (새 > 0) { 점 += 새 == 2 ? 둘새점 : 한쪽새점; 말.add(새 == 2 ? "두 계좌 모두 만든 지 3일 안" : "한쪽 계좌가 만든 지 3일 안"); }
        if (h.값 >= 큼) { 점 += h.값 >= 아주큼 ? 아주큼점 : 큼점; 말.add("큰 거래 ("+h.값+")"); }
        if (h.원 > 0 && h.원 <= h.값*싼값) { 점 += 싼값점; 말.add("정가보다 많이 쌈"); }
        long 둘합 = 주.stream().filter(f -> f.주는.equals(h.주는) && f.받는.equals(h.받는) || f.주는.equals(h.받는) && f.받는.equals(h.주는)).mapToLong(흐름::값).sum() + h.값;
        if (둘합 < 작음) 점 = Math.min(점, 확인선-1);   // 한 주에 둘 사이가 100크레딧(1,000원)도 안 되면 멈추지 않는다
        String 특징 = 제이슨.쓰기("credits", h.값, "krw", h.원, "same_network", h.같은망, "reverse_credits_14d", 거꾸로, "cycle_14d", 고리, "same_pair_7d", 반복, "senders_to_receiver_7d", 낸.size(), "sender_bought_24h", h.충전, "new_accounts", 새, "rule_score", Math.min(100, 점));
        return new 판정(Math.min(100, 점), 말, 특징);
    }
    private static boolean 새것(long 첫때, long 이제) { return 첫때 > 0 && 이제 - 첫때 < 새계좌; }
}
