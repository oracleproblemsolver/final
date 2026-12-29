package com.pangjeong.finance;
import java.io.*;
import java.net.InetAddress;
import java.nio.file.*;
import java.util.*;
/** 로그인제한 — 15분 창 안에서 계좌 5회·주소 20회 실패하면 막는다. 계좌·주소는 SHA-256 으로만 남기고 창이 지나면 지운다. */
public class 로그인제한 {
    static final int 계좌한도 = 5, 주소한도 = 20;
    static final long 창 = 15L*60*1000;
    private final Path 파일;
    private final Map<String,long[]> 실패들 = new LinkedHashMap<>();   // 열쇠 → {횟수, 처음}

    public 로그인제한(String 폴더) {
        파일 = Paths.get(폴더).resolve("로그인제한.xml");
        try { if (Files.isRegularFile(파일)) for (String s : 저장소.조각(Files.readString(파일), "실패"))
            실패들.put(저장소.attr(s,"열쇠"), new long[]{저장소.롱(s,"횟수"), 저장소.롱(s,"처음")}); }
        catch (IOException e) { throw new UncheckedIOException(e); }
    }
    public synchronized boolean 허용(String 번호, String 주소, long 이제) {
        return 횟수(계좌열쇠(번호), 이제) < 계좌한도 && (빔(주소) || 횟수(주소열쇠(주소), 이제) < 주소한도);
    }
    public synchronized void 실패(String 번호, String 주소, long 이제) {
        실패들.values().removeIf(v -> 이제 - v[1] >= 창);
        더(계좌열쇠(번호), 이제); if (!빔(주소)) 더(주소열쇠(주소), 이제);
        저장();
    }
    /** 성공하면 계좌 쪽만 지운다 — 주소 쪽까지 지우면 자기 계좌 로그인으로 한도를 되돌릴 수 있다. */
    public synchronized void 성공(String 번호) { if (실패들.remove(계좌열쇠(번호)) != null) 저장(); }

    private long 횟수(String k, long 이제) { long[] v = 실패들.get(k); return v == null || 이제 - v[1] >= 창 ? 0 : v[0]; }
    private void 더(String k, long 이제) { 실패들.computeIfAbsent(k, x -> new long[]{0, 이제})[0]++; }
    private static boolean 빔(String s) { return s == null || s.isBlank(); }
    private static String 계좌열쇠(String 번호) { return 은행.sha256(("계좌:" + 번호).getBytes()); }
    /** IPv6 는 한 집이 /64 를 통째로 쓰므로 앞 8바이트만 본다. */
    private static String 주소열쇠(String 주소) { return 주소열쇠("주소:", 주소); }
    static String 주소열쇠(String 앞, String 주소) {
        String 묶음 = 주소;
        if (주소.matches("[0-9a-fA-F:.]*:[0-9a-fA-F:.]*"))
            try { byte[] b = InetAddress.getByName(주소).getAddress(); if (b.length == 16) 묶음 = Arrays.toString(Arrays.copyOf(b, 8)); } catch (IOException e) { /* 원문 그대로 */ }
        return 은행.sha256((앞 + 묶음).getBytes());
    }
    private void 저장() {
        StringBuilder b = new StringBuilder("<로그인제한>\n");
        실패들.forEach((k, v) -> b.append("  <실패 열쇠=\"").append(k).append("\" 횟수=\"").append(v[0]).append("\" 처음=\"").append(v[1]).append("\"/>\n"));
        try { Files.writeString(파일, b.append("</로그인제한>\n")); } catch (IOException e) { throw new UncheckedIOException(e); }
    }
}
