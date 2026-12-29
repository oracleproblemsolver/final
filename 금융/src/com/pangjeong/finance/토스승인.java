package com.pangjeong.finance;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
/** 토스승인 — 토스페이먼츠 결제 승인 API. 시크릿 키는 환경변수(판정틀_토스_시크릿키)로만 받는다(웹/구독.py 와 같은 이름).
 *  멱등 열쇠로 주문번호를 보내므로 같은 승인을 다시 불러도 돈은 한 번만 빠진다. */
public class 토스승인 implements 결제대행 {
    static final String 주소 = "https://api.tosspayments.com";
    static final int 연결제한 = 2000, 승인제한 = 9000, 조회제한 = 4000;
    private final String 인증, 뿌리;

    public 토스승인(String 시크릿키, String 뿌리) {
        인증 = "Basic " + Base64.getEncoder().encodeToString((시크릿키 + ":").getBytes(StandardCharsets.UTF_8)); this.뿌리 = 뿌리;
    }
    /** 열쇠가 없거나 꼴이 틀리면 null — 충전이 닫힌다. */
    public static 승인기 환경(Map<String,String> env) {
        String k = env.getOrDefault("판정틀_토스_시크릿키", "");
        return k.matches("(test|live)_g?sk_\\w+") ? new 토스승인(k, env.getOrDefault("판정틀_토스_주소", 주소)) : null;
    }
    @Override public String 승인(String 결제키, String 주문번호, long 금액) {
        String 몸 = "{\"paymentKey\":\"" + 제이슨.esc(결제키) + "\",\"orderId\":\"" + 제이슨.esc(주문번호) + "\",\"amount\":" + 금액 + "}";
        Map<String,String> m = 보냄("/v1/payments/confirm", 몸, 주문번호, 승인제한);
        if ("200".equals(m.get("")) ) return 확인(m, 주문번호, 금액);
        if (m.get("").startsWith("4") && !"ALREADY_PROCESSED_PAYMENT".equals(m.get("code"))) return "결제 거절: " + m.getOrDefault("message", "까닭 모름");
        // 끊김·장애·이미 처리됨: 실제로는 승인됐을 수 있으니 조회로 가린다
        m = 조회(결제키);
        return "200".equals(m.get("")) ? 확인(m, 주문번호, 금액) : "결제 확인이 늦어지고 있음 — 잠시 뒤 다시 확인";
    }
    /** 취소(환불) — 성공이든 실패든 토스가 말하는 취소 누계를 돌려준다. */
    @Override public 취소답 취소(String 결제키, String 주문번호, long 총액, long 금액, String 멱등) {
        Map<String,String> m = 보냄(길(결제키) + "/cancel", "{\"cancelReason\":\"고객 요청 환불\",\"cancelAmount\":" + 금액 + "}", 멱등, 승인제한);
        if ("200".equals(m.get(""))) return new 취소답(누계(m, 주문번호, 총액), null);
        return new 취소답(취소액(결제키, 주문번호, 총액), m.get("").startsWith("4") ? "환불 거절: " + m.getOrDefault("message", "까닭 모름") : "환불 확인이 늦어지고 있음 — 잠시 뒤 다시 확인");
    }
    @Override public long 취소액(String 결제키, String 주문번호, long 총액) { return 누계(조회(결제키), 주문번호, 총액); }
    private static long 누계(Map<String,String> m, String 주문번호, long 총액) {
        if (!"200".equals(m.get("")) || !주문번호.equals(m.get("orderId")) || !String.valueOf(총액).equals(m.get("totalAmount")) || !m.getOrDefault("balanceAmount", "").matches("\\d{1,13}")) return -1;
        return 총액 - Long.parseLong(m.get("balanceAmount"));
    }
    private static String 길(String 결제키) { return "/v1/payments/" + URLEncoder.encode(결제키, StandardCharsets.UTF_8); }
    private Map<String,String> 조회(String 결제키) { return 보냄(길(결제키), null, null, 조회제한); }
    private static String 확인(Map<String,String> m, String 주문번호, long 금액) {
        if (!주문번호.equals(m.get("orderId")) || !String.valueOf(금액).equals(m.get("totalAmount")) || !"KRW".equals(m.get("currency"))) return "결제 내용이 주문과 다름";
        return "DONE".equals(m.get("status")) ? null : "아직 끝나지 않은 결제: " + m.get("status");
    }
    /** 응답의 맨 윗칸만 읽어 준다. "" 칸은 HTTP 코드(연결 실패는 0). */
    private Map<String,String> 보냄(String 길, String 몸, String 멱등, int 제한) {
        try {
            HttpURLConnection c = (HttpURLConnection) URI.create(뿌리 + 길).toURL().openConnection();
            c.setConnectTimeout(연결제한); c.setReadTimeout(제한); c.setInstanceFollowRedirects(false);
            c.setRequestProperty("Authorization", 인증);
            if (몸 != null) {
                c.setRequestMethod("POST"); c.setDoOutput(true);
                c.setRequestProperty("Content-Type", "application/json"); c.setRequestProperty("Idempotency-Key", 멱등);
                try (OutputStream o = c.getOutputStream()) { o.write(몸.getBytes(StandardCharsets.UTF_8)); }
            }
            int 코드 = c.getResponseCode();
            try (InputStream i = 코드 < 400 ? c.getInputStream() : c.getErrorStream()) {
                Map<String,String> m = 윗칸(i == null ? "" : new String(i.readAllBytes(), StandardCharsets.UTF_8));
                m.put("", String.valueOf(코드)); return m;
            }
        } catch (IOException e) { return new HashMap<>(Map.of("", "0")); }
    }
    /** 제이슨.읽기 는 평평한 글만 읽으므로, 안쪽 칸(card·cashReceipts …)의 같은 이름에 속지 않게 깊이 1 의 글·수만 모은다. */
    static Map<String,String> 윗칸(String s) {
        Map<String,String> m = new HashMap<>(); int 깊이 = 0, n = s.length(); String 열쇠 = null; boolean 값차례 = false;
        for (int i = 0; i < n; i++) {
            char c = s.charAt(i);
            if (c == '{' || c == '[') { 깊이++; 값차례 = false; }
            else if (c == '}' || c == ']') 깊이--;
            else if (c == ':' && 깊이 == 1) 값차례 = true;
            else if (c == ',' && 깊이 == 1) 값차례 = false;
            else if (c == '"') {
                int j = i + 1; while (j < n && s.charAt(j) != '"') j += s.charAt(j) == '\\' ? 2 : 1;
                String t = s.substring(i + 1, Math.min(j, n)); i = j;
                if (깊이 == 1) { if (값차례) m.put(열쇠, t); else 열쇠 = t; }
            } else if (값차례 && 깊이 == 1 && !Character.isWhitespace(c)) {
                int j = i; while (j < n && ",}".indexOf(s.charAt(j)) < 0) j++;
                m.put(열쇠, s.substring(i, j).trim()); i = j - 1;
            }
        }
        return m;
    }
}
