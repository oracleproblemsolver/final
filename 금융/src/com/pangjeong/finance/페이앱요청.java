package com.pangjeong.finance;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
/** 페이앱요청 — 페이앱 결제요청 API(payrequest). 판매자 아이디만 보내면 되고 비밀 키는 쓰지 않는다. 결과는 /hook/payapp 통보로 온다. */
public class 페이앱요청 implements 직판.요청기 {
    static final String 주소 = "https://api.payapp.kr/oapi/v2";
    static final int 연결제한 = 3000, 읽기제한 = 9000;
    private final String 곳;
    public 페이앱요청(String 곳) { this.곳 = 곳; }

    @Override public 직판.답 요청(String 아이디, String 이름, long 가격, String 전화, String 주문번호, String 뿌리) {
        String[] kv = {"cmd","payrequest", "userid",아이디, "goodname",이름, "price",String.valueOf(가격), "recvphone",전화, "smsuse","n", "checkretry","y",
            "var1",주문번호, "feedbackurl",뿌리 + "/hook/payapp", "returnurl",뿌리 + "/buy/done?o=" + 주문번호};
        StringJoiner 몸 = new StringJoiner("&"); for (int i = 0; i < kv.length; i += 2) 몸.add(kv[i] + "=" + URLEncoder.encode(kv[i + 1], StandardCharsets.UTF_8));
        Map<String,String> m; try { m = 직판.풀기(보냄(몸.toString())); } catch (IOException e) { return new 직판.답(null, null, "페이앱에 연결할 수 없음 — 잠시 뒤 다시"); }
        if (!"1".equals(m.get("state"))) return new 직판.답(null, null, m.getOrDefault("errorMessage", "페이앱이 결제요청을 받지 않음"));
        String u = m.getOrDefault("payurl", "").replaceFirst("^http://", "https://");
        return u.matches("https://([a-z0-9-]+\\.)*payapp\\.kr/\\S*") && !m.getOrDefault("mul_no", "").isEmpty() ? new 직판.답(m.get("mul_no"), u, null) : new 직판.답(null, null, "페이앱 답을 믿을 수 없음");
    }
    private String 보냄(String 몸) throws IOException {
        HttpURLConnection c = (HttpURLConnection) URI.create(곳).toURL().openConnection();
        c.setConnectTimeout(연결제한); c.setReadTimeout(읽기제한); c.setInstanceFollowRedirects(false); c.setRequestMethod("POST"); c.setDoOutput(true);
        c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
        try (OutputStream o = c.getOutputStream()) { o.write(몸.getBytes(StandardCharsets.UTF_8)); }
        try (InputStream i = c.getInputStream()) { return new String(i.readAllBytes(), StandardCharsets.UTF_8).trim(); }
    }
}
