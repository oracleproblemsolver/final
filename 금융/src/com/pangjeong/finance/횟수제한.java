package com.pangjeong.finance;
import java.io.*;
import java.nio.file.*;
import java.util.*;
/** 횟수제한 — 한 주소가 한 시간에 할 수 있는 일의 수. 주소는 SHA-256 으로만 남기고 시간이 지나면 지운다. */
public class 횟수제한 {
    static final long 창 = 3600_000L; static final int 최대칸 = 5000;
    private final Path 파일; private final Map<String,long[]> 칸들 = new LinkedHashMap<>();   // 열쇠 → {횟수, 처음}
    public 횟수제한(String 폴더) { 파일 = Paths.get(폴더).resolve("횟수제한.xml");
        try { if (Files.isRegularFile(파일)) for (String s : 저장소.조각(Files.readString(파일), "칸")) 칸들.put(저장소.attr(s,"열쇠"), new long[]{저장소.롱(s,"횟수"), 저장소.롱(s,"처음")}); } catch (IOException e) { throw new UncheckedIOException(e); } }
    /** 한도 안이면 한 번 세고 참. 주소를 모르면(직접 부름) 세지 않는다. */
    public synchronized boolean 세기(String 일, String 주소, int 한도, long 이제) {
        if (주소 == null || 주소.isBlank()) return true;
        칸들.values().removeIf(v -> 이제 - v[1] >= 창); String k = 로그인제한.주소열쇠(일 + "|", 주소); long[] v = 칸들.get(k);
        if (v != null ? v[0] >= 한도 : 칸들.size() >= 최대칸) return false;
        칸들.computeIfAbsent(k, x -> new long[]{0, 이제})[0]++; 저장(); return true;
    }
    private void 저장() { StringBuilder b = new StringBuilder("<횟수제한>\n"); 칸들.forEach((k, v) -> b.append("  <칸 열쇠=\"").append(k).append("\" 횟수=\"").append(v[0]).append("\" 처음=\"").append(v[1]).append("\"/>\n"));
        try { Files.writeString(파일, b.append("</횟수제한>\n")); } catch (IOException e) { throw new UncheckedIOException(e); } }
}
