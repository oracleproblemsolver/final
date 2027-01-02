package com.pangjeong.finance;
import java.nio.charset.StandardCharsets;
import java.util.*;
/** 크레딧사슬 — 크레딧이 움직인 기록을 앞 기록의 해시로 이어, 잔액이나 기록을 고치면 드러나게 한다. 실제 크레딧만 본다.
 *  마디 = 해시(앞 해시 | 번호 | 때 | 움직임들 | 그때의 잔액 루트). 잔액 루트는 계좌마다 '번호|크레딧|받은 몫' 을 잎으로 한 머클 루트라, 잔액 하나만 달라도 바뀐다.
 *  열쇠를 가진 사람이 사슬을 처음부터 다시 만들면 여기서는 모른다. 그것은 DB 바깥에 적어 둔 마지막 해시로 가린다 (index.mjs). */
class 크레딧사슬 {
    static final int 남길수 = 100;   // 이보다 오래된 마디는 마지막 해시만 바탕으로 남긴다
    static final List<String> 갈래들 = List.of("시작","충전","사용","환불","결제취소","판매수수료","매출전환","이동","맡김");
    record 마디(long 번호, long 때, String 글, String 루트, String 해시) {}
    private final List<마디> 마디들 = new ArrayList<>(); private final Map<String,Long> 합 = new LinkedHashMap<>(); private final List<String> 쌓음 = new ArrayList<>(); private final Map<String,Long> 움직임 = new HashMap<>();
    private Map<String,Long> 전잔 = new HashMap<>(); private long 바탕번호 = 0; private String 바탕해시 = 은행.sha256("크레딧 사슬의 시작".getBytes(StandardCharsets.UTF_8));
    long 옛충전 = 0;   // 지금 있는 주문의 합과 견줄 때 더할 값: 시작하기 전의 주문은 빼고, 오래돼 지운 주문은 더한다
     String 어긋남 = ""; boolean 켜짐 = false;

    // ── 비교 ──
    static String 루트(Map<String,long[]> 잔액) { List<String> l = new ArrayList<>(); 잔액.forEach((k,v) -> { if (v[0] != 0 || v[1] != 0) l.add(k+"|"+v[0]+"|"+v[1]); }); return 식별.루트(l); }
    private static String 해시(String 앞, long 번호, long 때, String 글, String 루트) { return 은행.sha256((앞+"|"+번호+"|"+때+"|"+글+"|"+루트).getBytes(StandardCharsets.UTF_8)); }
    private static Map<String,Long> 크레딧만(Map<String,long[]> 잔액) { Map<String,Long> m = new HashMap<>(); 잔액.forEach((k,v) -> m.put(k, v[0])); return m; }
    String 끝해시() { return 마디들.isEmpty() ? 바탕해시 : 마디들.get(마디들.size()-1).해시; }
    long 끝번호() { return 마디들.isEmpty() ? 바탕번호 : 마디들.get(마디들.size()-1).번호; }
    long 합(String 갈래) { return 합.getOrDefault(갈래, 0L); }
    long 모두() { return 합.values().stream().mapToLong(v -> v).sum(); }
    /** 이어짐과 잔액 루트를 다시 계산한다. 맞으면 null, 아니면 까닭. */
    String 살핌(Map<String,long[]> 잔액) {
        String 앞 = 바탕해시; long n = 바탕번호; for (마디 m : 마디들) { if (m.번호 != ++n || !해시(앞, m.번호, m.때, m.글, m.루트).equals(m.해시)) return m.번호+"번 기록이 앞 기록과 이어지지 않음"; 앞 = m.해시; }
        return 마디들.isEmpty() || 마디들.get(마디들.size()-1).루트.equals(루트(잔액)) ? null : "잔액이 마지막 기록과 다름";
    }

    // ── 종속변수 ──
    /** 사슬이 없던 장부에서 시작하거나, 소유자가 살펴본 뒤 지금 상태를 새 기준으로 삼는다. 번호와 해시는 이어진다. */
    void 시작(Map<String,long[]> 잔액, long 맡은, long 앞선충전, long 때, String 까닭) {
        long 온 = 잔액.values().stream().mapToLong(v -> v[0]).sum(); 합.clear(); 합.put("시작", 온+맡은); if (맡은 != 0) 합.put("맡김", -맡은); 쌓음.clear(); 움직임.clear(); 옛충전 = -앞선충전; 어긋남 = ""; 켜짐 = true; 붙임(까닭+",시작,"+온, 잔액, 때);
    }
    void 쌓기(String 계좌, String 갈래, long v) { if (!갈래들.contains(갈래)) throw new IllegalArgumentException(갈래); if (v == 0) return; 쌓음.add(계좌+","+갈래+","+v); 움직임.merge(계좌, v, Long::sum); 합.merge(갈래, v, Long::sum); }
    /** 장부를 저장할 때마다 — 기록 없이 바뀐 잔액이 있으면 알아챈다. */
    void 맺기(Map<String,long[]> 잔액, long 때) {
        Map<String,Long> 지금 = 크레딧만(잔액); Set<String> 모두 = new HashSet<>(지금.keySet()); 모두.addAll(전잔.keySet());
        for (String k : 모두) if (지금.getOrDefault(k,0L) != 전잔.getOrDefault(k,0L) + 움직임.getOrDefault(k,0L) && 어긋남.isEmpty()) 어긋남 = "기록 없이 바뀐 잔액이 있음";
        if (쌓음.isEmpty()) { 전잔 = 지금; return; } 붙임(String.join(";", 쌓음), 잔액, 때); 쌓음.clear(); 움직임.clear();
    }
    private void 붙임(String 글, Map<String,long[]> 잔액, long 때) {
        long n = 끝번호()+1; String r = 루트(잔액); 마디들.add(new 마디(n, 때, 글, r, 해시(끝해시(), n, 때, 글, r))); 전잔 = 크레딧만(잔액);
        while (마디들.size() > 남길수) { 마디 m = 마디들.remove(0); 바탕번호 = m.번호; 바탕해시 = m.해시; }
    }

    // ── 저장과 읽기 ──
    void 적음(StringBuilder b) {
        구독장부.적음(b,"사슬","바탕번호",바탕번호,"바탕해시",바탕해시,"옛충전",옛충전,"어긋남",어긋남); 합.forEach((k,v) -> 구독장부.적음(b,"사슬합","갈래",k,"값",v));
        for (마디 m : 마디들) 구독장부.적음(b,"사슬마디","번호",m.번호,"해시",m.해시,"때",m.때,"글",m.글,"루트",m.루트);
    }
    void 읽기(String x, Map<String,long[]> 잔액) {
        for (String s : 저장소.조각(x,"사슬")) { 켜짐 = true; 바탕번호=저장소.롱(s,"바탕번호"); 바탕해시=저장소.attr(s,"바탕해시"); 옛충전=저장소.롱(s,"옛충전"); 어긋남=저장소.attr(s,"어긋남"); } if (!켜짐) return;
        for (String s : 저장소.조각(x,"사슬합")) 합.put(저장소.attr(s,"갈래"), 저장소.롱(s,"값"));
        for (String s : 저장소.조각(x,"사슬마디")) 마디들.add(new 마디(저장소.롱(s,"번호"), 저장소.롱(s,"때"), 저장소.attr(s,"글"), 저장소.attr(s,"루트"), 저장소.attr(s,"해시")));
        전잔 = 크레딧만(잔액); String 말 = 살핌(잔액); if (말 != null && 어긋남.isEmpty()) 어긋남 = 말;
    }
}
