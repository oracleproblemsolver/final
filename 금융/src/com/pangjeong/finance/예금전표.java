package com.pangjeong.finance;
import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.function.UnaryOperator;
/** 예금전표 — 소유자가 금고 열쇠로 서명한 1회용 입금 허가. 계좌·통화·금액·기한이 서명에 묶여 고치거나 다시 쓸 수 없다.
 *  꼴: 통화.금액.만료.난수.서명 */
public class 예금전표 {
    static final long 수명 = 7L*24*3600*1000;
    public static final class 내용 { public final String 통화; public final long 금액; 내용(String t, long v){ 통화=t; 금액=v; } }
    private final Path 파일;
    private final UnaryOperator<String> 서명기;
    private final Map<String,Long> 쓴것 = new LinkedHashMap<>();   // 난수 → 만료

    public 예금전표(String 폴더, UnaryOperator<String> 서명기) {
        this.서명기 = 서명기; 파일 = Paths.get(폴더).resolve("예금전표.xml");
        try { if (Files.isRegularFile(파일)) for (String s : 저장소.조각(Files.readString(파일), "쓴것")) 쓴것.put(저장소.attr(s,"난수"), 저장소.롱(s,"만료")); }
        catch (IOException e) { throw new UncheckedIOException(e); }
    }
    /** 발행 — 금고가 멈췄거나 금액이 틀리면 null. */
    public String 발행(String 번호, String 통화, long 금액, long 이제) {
        if (!금액검사.참(금액)) return null;
        byte[] r = new byte[16]; new SecureRandom().nextBytes(r);
        String 몸 = 통화 + "." + 금액 + "." + (이제 + 수명) + "." + HexFormat.of().formatHex(r), 서명 = 서명(번호, 몸);
        return 서명 == null ? null : 몸 + "." + 서명;
    }
    /** 사용 — 맞으면 쓴 것으로 적고 내용을, 아니면 null 을 준다. */
    public synchronized 내용 사용(String 번호, String 전표, long 이제) {
        if (전표 == null || !전표.matches("[A-Z]{3}\\.\\d{1,13}\\.\\d{1,15}\\.[0-9a-f]{32}\\.[0-9a-f]{64}")) return null;
        String[] t = 전표.split("\\."); long 금액 = Long.parseLong(t[1]), 만료 = Long.parseLong(t[2]);
        if (!금액검사.참(금액) || 만료 <= 이제 || 쓴것.containsKey(t[3])) return null;
        String 바른 = 서명(번호, 전표.substring(0, 전표.lastIndexOf('.')));
        if (바른 == null || !MessageDigest.isEqual(바른.getBytes(), t[4].getBytes())) return null;
        쓴것.values().removeIf(m -> m <= 이제); 쓴것.put(t[3], 만료); 저장();
        return new 내용(t[0], 금액);
    }
    private String 서명(String 번호, String 몸) { String s = 서명기.apply("예금전표|" + 번호 + "|" + 몸); return s != null && s.matches("[0-9a-f]{64}") ? s : null; }
    private void 저장() {
        StringBuilder b = new StringBuilder("<예금전표>\n");
        쓴것.forEach((k, v) -> b.append("  <쓴것 난수=\"").append(k).append("\" 만료=\"").append(v).append("\"/>\n"));
        try { Files.writeString(파일, b.append("</예금전표>\n")); } catch (IOException e) { throw new UncheckedIOException(e); }
    }
}
