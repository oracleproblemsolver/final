package com.pangjeong.finance;

import java.io.*;
import java.nio.charset.StandardCharsets;

/**
 * 블록체인 판정기 다리 — 저장소의 Rust 오라클 검증기(오라클검증기/oracle-verifier)를 불러
 * 시세(피드) 묶음이 사이클 일관(차익 없음)인지 판정한다. 증명=체결 가능, 반례=조작/불일치, 미결=경계.
 * 금융층은 이 판정을 settlement 권위로 쓴다. (웹/오라클.py 와 같은 검증기를 Java 에서 부른다.)
 */
public class 판정기 {
    public static class 결과 { public boolean 증명, 반례, 있음=true; public String 설명=""; }

    static String 경로() {
        String env = System.getenv("판정틀_오라클");
        if (env != null) return env;
        return "오라클검증기/oracle-verifier/target/release/oracle-verifier";
    }

    static String esc(String s) { return s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n"); }

    /** feeds 층으로 시세 글을 판정. 검증기가 없으면 있음=false. */
    public static 결과 시세판정(String 시세글, int tolBp) {
        결과 r = new 결과();
        File bin = new File(경로());
        if (!bin.isFile()) { r.있음 = false; r.설명 = "검증기 미빌드 (cargo build --release in 오라클검증기/oracle-verifier)"; return r; }
        String req = "{\"layer\":\"feeds\",\"tol\":" + tolBp + ",\"text\":\"" + esc(시세글) + "\"}";
        try {
            ProcessBuilder pb = new ProcessBuilder(bin.getPath(), "json"); pb.redirectErrorStream(false);
            Process p = pb.start();
            try (OutputStream os = p.getOutputStream()) { os.write(req.getBytes(StandardCharsets.UTF_8)); }
            String out = new String(p.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
            p.waitFor();
            r.증명 = out.contains("\"proved\":true");
            r.반례 = out.contains("\"refuted\":true");
            r.설명 = r.증명 ? "모든 사이클의 환율 곱이 허용 오차 안 (증명)"
                   : r.반례 ? "불일치 사이클 — 조작·차익 신호 (반례)"
                   : "경계 (미결)";
        } catch (Exception e) { r.있음 = false; r.설명 = "검증기 호출 실패: " + e.getMessage(); }
        return r;
    }

    /** 범용 레이어 판정 — merkle(포함증명)·curve(타원곡선)·sort·median 등 '방법 자체'가 참인지.
     *  식별·구별 방법(식별.java)이 밀레니엄 해석 위에 서 있음을 settlement 전에 인증하는 데 쓴다. */
    public static 결과 레이어판정(String 층) {
        결과 r = new 결과();
        File bin = new File(경로());
        if (!bin.isFile()) { r.있음 = false; r.설명 = "검증기 미빌드"; return r; }
        String req = "{\"layer\":\"" + esc(층) + "\"}";
        try {
            ProcessBuilder pb = new ProcessBuilder(bin.getPath(), "json"); pb.redirectErrorStream(false);
            Process p = pb.start();
            try (OutputStream os = p.getOutputStream()) { os.write(req.getBytes(StandardCharsets.UTF_8)); }
            String out = new String(p.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
            p.waitFor();
            r.증명 = out.contains("\"proved\":true");
            r.반례 = out.contains("\"refuted\":true");
            r.설명 = 층 + " 레이어: " + (r.증명 ? "방법 증명" : r.반례 ? "반례" : "미결");
        } catch (Exception e) { r.있음 = false; r.설명 = "검증기 호출 실패: " + e.getMessage(); }
        return r;
    }
}
