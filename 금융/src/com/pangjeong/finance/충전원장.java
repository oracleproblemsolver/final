package com.pangjeong.finance;
import java.io.*;
import java.nio.file.*;
import java.security.SecureRandom;
import java.util.*;
/** 충전원장 — PG 충전 주문. 금액을 결제창보다 먼저 서버에 적어 두고, 승인 때 이 금액과 맞춰 본다. 끝난 주문은 환불·대조용으로 남긴다. */
public class 충전원장 {
    static final long 최소 = 100, 최대 = 1_000_000, 수명 = 24L*3600*1000;
    static final int 열린한도 = 5;
    public static final class 주문 { public final String 번호, 계좌; public final long 금액, 때; String 결제키;
        주문(String n, String a, long v, long t, String k){ 번호=n; 계좌=a; 금액=v; 때=t; 결제키=k; }
        public boolean 끝남(){ return !결제키.isEmpty(); } }
    private final Path 파일;
    private final Map<String,주문> 주문들 = new LinkedHashMap<>();

    public 충전원장(String 폴더) {
        파일 = Paths.get(폴더).resolve("충전주문.xml");
        try { if (Files.isRegularFile(파일)) for (String s : 저장소.조각(Files.readString(파일), "주문")) { String n = 저장소.attr(s,"번호");
            주문들.put(n, new 주문(n, 저장소.attr(s,"계좌"), 저장소.롱(s,"금액"), 저장소.롱(s,"때"), 저장소.attr(s,"결제키"))); } }
        catch (IOException e) { throw new UncheckedIOException(e); }
    }
    /** 새 주문 — 금액이 한도 밖이거나 안 끝낸 주문이 많으면 null. */
    public synchronized 주문 새로(String 계좌, long 금액, long 이제) {
        주문들.values().removeIf(o -> !o.끝남() && 이제 - o.때 >= 수명);
        if (금액 < 최소 || 금액 > 최대 || 주문들.values().stream().filter(o -> !o.끝남() && o.계좌.equals(계좌)).count() >= 열린한도) return null;
        byte[] r = new byte[16]; new SecureRandom().nextBytes(r);
        주문 o = new 주문("pj-" + HexFormat.of().formatHex(r), 계좌, 금액, 이제, "");
        주문들.put(o.번호, o); 저장(); return o;
    }
    public synchronized 주문 찾기(String 번호, String 계좌) { 주문 o = 주문들.get(번호); return o != null && o.계좌.equals(계좌) ? o : null; }
    public synchronized void 끝(주문 o, String 결제키) { o.결제키 = 결제키; 저장(); }

    private void 저장() {
        StringBuilder b = new StringBuilder("<충전주문>\n");
        for (주문 o : 주문들.values()) b.append("  <주문 번호=\"").append(o.번호).append("\" 계좌=\"").append(저장소.esc(o.계좌)).append("\" 금액=\"").append(o.금액)
            .append("\" 때=\"").append(o.때).append("\" 결제키=\"").append(저장소.esc(o.결제키)).append("\"/>\n");
        try { Files.writeString(파일, b.append("</충전주문>\n")); } catch (IOException e) { throw new UncheckedIOException(e); }
    }
}
