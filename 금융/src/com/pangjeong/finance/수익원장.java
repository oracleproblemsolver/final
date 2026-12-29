package com.pangjeong.finance;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/** 수익원장 — 은행이 버는 돈(수수료 등)을 통화별로 쌓는 append-only 장부. DB·WAS 없이 XML 파일(수익.xml)에만 둔다.
 *  개인정보·계좌 잔액과 분리된 '집계'만 남긴다(누가 냈는지는 안 남김 → 기밀성). 운영자는 이 합계로 정산한다(관리자 페이지 없음). */
public class 수익원장 {
    public static final class 항목 { public final String 통화, 종류; public final long 금액, 시각;
        항목(String t, long a, String k, long when){ 통화=t; 금액=a; 종류=k; 시각=when; } }

    private final Path 파일;
    private final List<항목> 기록들 = new ArrayList<>();

    public 수익원장(String 폴더) {
        파일 = Paths.get(폴더).resolve("수익.xml");
        불러오기();
    }

    /** 수익 한 건 적립(수수료·환전마진 등). 금액 0 이하는 무시(면제 거래는 쌓이지 않음). */
    public synchronized void 기록(String 통화, long 금액, String 종류) {
        if (금액 <= 0) return;
        기록들.add(new 항목(통화, 금액, 종류, System.currentTimeMillis()));
        저장();
    }

    /** 통화별 누적 수익 합계. */
    public synchronized Map<String,Long> 합계() {
        Map<String,Long> m = new LinkedHashMap<>();
        for (항목 r : 기록들) m.merge(r.통화, r.금액, Long::sum);
        return m;
    }

    public synchronized int 건수() { return 기록들.size(); }

    private void 불러오기() {
        try {
            if (!Files.exists(파일)) return;
            for (String line : Files.readAllLines(파일, StandardCharsets.UTF_8)) {
                String t = 속성(line, "통화"); if (t == null) continue;
                기록들.add(new 항목(t, Long.parseLong(속성(line, "금액")), 속성(line, "종류"), Long.parseLong(속성(line, "시각"))));
            }
        } catch (Exception e) { /* 손상 시 빈 장부로 시작 */ }
    }

    private void 저장() {
        StringBuilder b = new StringBuilder("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<수익원장>\n");
        for (항목 r : 기록들)
            b.append("  <수익 통화=\"").append(esc(r.통화)).append("\" 금액=\"").append(r.금액)
             .append("\" 종류=\"").append(esc(r.종류)).append("\" 시각=\"").append(r.시각).append("\"/>\n");
        b.append("</수익원장>\n");
        try { Files.createDirectories(파일.getParent()); Files.writeString(파일, b.toString(), StandardCharsets.UTF_8); }
        catch (IOException e) { /* 쓰기 실패는 치명 아님 */ }
    }

    private static String esc(String s) { return s==null?"":s.replace("&","&amp;").replace("\"","&quot;").replace("<","&lt;"); }
    private static String 속성(String line, String 이름) {
        int i = line.indexOf(이름 + "=\""); if (i < 0) return null;
        int j = line.indexOf('"', i + 이름.length() + 2);
        return j < 0 ? null : line.substring(i + 이름.length() + 2, j).replace("&quot;","\"").replace("&lt;","<").replace("&amp;","&");
    }
}
