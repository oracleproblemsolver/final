package com.pangjeong.finance;
import java.io.*;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.util.*;
/** 직판 — 판매자가 자기 페이앱 계정으로 직접 받는 판매. 대금은 구매자 → 페이앱 → 판매자로 가고 이 서버는 맡지 않는다.
 *  판매자의 연동 KEY·VALUE 는 원문 대신 SHA-256 지문만 둔다: 통보가 진짜인지 가리는 데만 쓰고, 털려도 쓸 수 없다. 구매자 전화번호도 남기지 않는다. */
public class 직판 {
    static final long 최소 = 1_000, 최대 = 1_000_000, 대기수명 = 24L*3600*1000;
    static final int 상품한도 = 50, 대기한도 = 100, 이름길이 = 60;
    static final Set<String> 취소 = Set.of("8","16","31","32","9","64"), 일부 = Set.of("70","71");

    public record 답(String 번호, String 주소, String 까닭) {}
    public interface 요청기 { 답 요청(String 아이디, String 이름, long 가격, String 전화, String 주문번호, String 뿌리); }
    record 판매자(String 계좌, String 아이디, String 키지문, String 값지문) {}
    record 상품(String 번호, String 계좌, String 이름, long 가격) {}
    record 주문(String 번호, String 상품, String 계좌, String 이름, long 가격, String 결제번호, String 상태, long 때) {
        주문 바꿈(String 새상태) { return new 주문(번호, 상품, 계좌, 이름, 가격, 결제번호, 새상태, 때); } }

    private final Path 파일;
    요청기 요청기 = new 페이앱요청(페이앱요청.주소);
    private final Map<String,판매자> 판매자들 = new LinkedHashMap<>();
    private final Map<String,상품> 상품들 = new LinkedHashMap<>();
    private final Map<String,주문> 주문들 = new LinkedHashMap<>();

    public 직판(String 폴더) {
        파일 = Paths.get(폴더).resolve("직판.xml");
        if (!Files.isRegularFile(파일)) return;
        String x; try { x = Files.readString(파일); } catch (IOException e) { throw new UncheckedIOException(e); }
        for (String s : 저장소.조각(x, "판매자")) 판매자들.put(a(s,"계좌"), new 판매자(a(s,"계좌"), a(s,"아이디"), a(s,"키지문"), a(s,"값지문")));
        for (String s : 저장소.조각(x, "상품")) 상품들.put(a(s,"번호"), new 상품(a(s,"번호"), a(s,"계좌"), a(s,"이름"), 저장소.롱(s,"가격")));
        for (String s : 저장소.조각(x, "주문")) 주문들.put(a(s,"번호"), new 주문(a(s,"번호"), a(s,"상품"), a(s,"계좌"), a(s,"이름"), 저장소.롱(s,"가격"), a(s,"결제번호"), a(s,"상태"), 저장소.롱(s,"때")));
    }
    /** 등록 — 되면 null, 아니면 까닭. */
    public synchronized String 등록(String 계좌, String 아이디, String 키, String 값) {
        if (아이디 == null || !아이디.matches("[A-Za-z0-9_.@-]{2,40}") || 빔(키) || 빔(값)) return "페이앱 아이디와 연동 KEY · VALUE 를 확인";
        if (판매자들.values().stream().anyMatch(p -> p.아이디.equals(아이디) && !p.계좌.equals(계좌))) return "이미 다른 회원에게 등록된 페이앱 아이디";
        판매자들.put(계좌, new 판매자(계좌, 아이디, 지문(아이디, 키), 지문(아이디, 값))); 저장(); return null;
    }
    public synchronized boolean 연결됨(String 계좌) { return 판매자들.containsKey(계좌); }
    public synchronized 상품 올림(String 계좌, String 이름, long 가격) {
        if (!판매자들.containsKey(계좌) || 빔(이름) || 이름.length() > 이름길이 || 가격 < 최소 || 가격 > 최대 || 상품들.values().stream().filter(p -> p.계좌.equals(계좌)).count() >= 상품한도) return null;
        상품 p = new 상품("p-" + 난수(8), 계좌, 이름.trim(), 가격); 상품들.put(p.번호, p); 저장(); return p;
    }
    public synchronized boolean 내림(String 계좌, String 번호) { 상품 p = 보기(번호); if (p == null || !p.계좌.equals(계좌)) return false; 상품들.remove(번호); 저장(); return true; }
    public synchronized 상품 보기(String 번호) { return 번호 == null ? null : 상품들.get(번호); }
    public synchronized 주문 주문보기(String 번호) { return 번호 == null ? null : 주문들.get(번호); }

    /** 주문 — 페이앱에 결제요청을 만들고 결제 주소를 돌려준다. 전화번호는 페이앱에만 건넨다. */
    public synchronized 답 주문하기(String 상품번호, String 전화, String 뿌리, long 이제) {
        주문들.values().removeIf(o -> o.상태.equals("대기") && 이제 - o.때 >= 대기수명);
        상품 p = 보기(상품번호); 판매자 s = p == null ? null : 판매자들.get(p.계좌); String 폰 = 전화 == null ? "" : 전화.replace("-", "").trim();
        if (s == null) return new 답(null, null, "없는 상품");
        if (!폰.matches("01\\d{8,9}")) return new 답(null, null, "휴대폰 번호를 확인");
        if (뿌리 == null || 주문들.values().stream().filter(o -> o.상태.equals("대기") && o.상품.equals(p.번호)).count() >= 대기한도) return new 답(null, null, "지금은 주문을 받을 수 없음");
        return 만들기(s, p.번호, p.이름, p.가격, 폰, 뿌리, 이제);
    }
    /** 크레딧 · 요금제 주문 — 운영자의 판매자 계정으로 받는다. */
    public synchronized 답 운영주문(String 운영계좌, String 이름, long 가격, String 전화, String 뿌리, long 이제) {
        주문들.values().removeIf(o -> o.상태.equals("대기") && 이제 - o.때 >= 대기수명);
        판매자 s = 판매자들.get(운영계좌); String 폰 = 전화 == null ? "" : 전화.replace("-", "").trim();
        if (s == null || 뿌리 == null) return new 답(null, null, "아직 결제를 받을 수 없음"); if (!폰.matches("01\\d{8,9}")) return new 답(null, null, "휴대폰 번호를 확인");
        return 만들기(s, "구독", 이름, 가격, 폰, 뿌리, 이제);
    }
    /** 경매장의 현금 거래 — 크레딧을 판 회원의 페이앱으로 바로 받는다. */
    public synchronized 답 경매주문(String 파는, String 번호, String 이름, long 가격, String 전화, String 뿌리, long 이제) {
        판매자 s = 판매자들.get(파는); String 폰 = 전화 == null ? "" : 전화.replace("-", "").trim(); if (s == null || 뿌리 == null) return new 답(null, null, "판 사람이 지금 결제를 받을 수 없음"); if (!폰.matches("01\\d{8,9}")) return new 답(null, null, "휴대폰 번호를 확인");
        return 만들기(s, 번호, 이름, 가격, 폰, 뿌리, 이제);
    }
    private 답 만들기(판매자 s, String 상품번호, String 이름, long 가격, String 폰, String 뿌리, long 이제) {
        String 번호 = "o-" + 난수(16); 답 r = 요청기.요청(s.아이디, 이름, 가격, 폰, 번호, 뿌리);
        if (r.까닭 != null) return r;
        주문들.put(번호, new 주문(번호, 상품번호, s.계좌, 이름, 가격, r.번호, "대기", 이제)); 저장();
        return new 답(번호, r.주소, null);
    }
    /** 통보 — 페이앱이 서버로 보낸 결과. 판매자의 키·값 지문, 결제번호, 금액이 모두 맞아야 받아들인다. */
    public synchronized boolean 통보(String 글) {
        Map<String,String> m = 풀기(글); 주문 o = 주문보기(m.get("var1")); 판매자 s = o == null ? null : 판매자들.get(o.계좌);
        if (s == null || !s.아이디.equals(m.get("userid")) || !같음(s.키지문, 지문(s.아이디, m.get("linkkey"))) || !같음(s.값지문, 지문(s.아이디, m.get("linkval")))) return false;
        if (!o.결제번호.equals(m.get("mul_no")) && !o.결제번호.equals(m.get("orig_mul_no"))) return false;
        String 상태 = m.getOrDefault("pay_state", ""), 새것 = null;
        if (상태.equals("4")) { if (!String.valueOf(o.가격).equals(m.get("price"))) return false; if (o.상태.equals("대기")) 새것 = "결제됨"; }
        else if (취소.contains(상태)) 새것 = "취소됨";
        else if (일부.contains(상태) && !o.상태.equals("취소됨")) 새것 = "일부취소";
        if (새것 != null && !새것.equals(o.상태)) { 주문들.put(o.번호, o.바꿈(새것)); 저장(); }
        return true;
    }
    /** {결제된 금액 합, 건수} — 취소된 것은 빼고, 일부취소는 금액을 알 수 없어 뺀다. */
    public synchronized long[] 매출(long 부터) { long[] r = {0, 0}; for (주문 o : 주문들.values()) if (o.상태.equals("결제됨") && o.때 >= 부터) { r[0] += o.가격; r[1]++; } return r; }
    public synchronized String 내역(String 계좌) {
        판매자 s = 판매자들.get(계좌); StringJoiner p = new StringJoiner(","), q = new StringJoiner(",");
        for (상품 x : 상품들.values()) if (x.계좌.equals(계좌)) p.add(제이슨.쓰기("상품번호", x.번호, "이름", x.이름, "가격", x.가격));
        List<주문> l = new ArrayList<>(주문들.values()); Collections.reverse(l);
        for (주문 x : l) if (x.계좌.equals(계좌)) q.add(제이슨.쓰기("이름", x.이름, "가격", x.가격, "상태", x.상태, "때", x.때));
        return "{\"성공\":true,\"아이디\":\"" + (s == null ? "" : s.아이디) + "\",\"상품\":[" + p + "],\"주문\":[" + q + "]}";
    }

    static Map<String,String> 풀기(String 글) {
        Map<String,String> m = new HashMap<>(); if (글 == null) return m;
        for (String s : 글.split("&")) { int i = s.indexOf('='); if (i > 0) try { m.put(풀(s.substring(0, i)), 풀(s.substring(i + 1))); } catch (IllegalArgumentException e) { /* 깨진 칸은 버림 */ } }
        return m;
    }
    private static String 풀(String s) { return URLDecoder.decode(s, StandardCharsets.UTF_8); }
    private static String a(String s, String 이름) { return 저장소.attr(s, 이름); }
    private static boolean 빔(String s) { return s == null || s.isBlank() || s.chars().anyMatch(c -> c < 32); }
    private static boolean 같음(String x, String y) { return MessageDigest.isEqual(x.getBytes(), y.getBytes()); }
    private static String 지문(String 아이디, String 값) { return 은행.sha256(("페이앱|" + 아이디 + "|" + 값).getBytes(StandardCharsets.UTF_8)); }
    private static String 난수(int n) { byte[] b = new byte[n]; new SecureRandom().nextBytes(b); return HexFormat.of().formatHex(b); }
    private static void 적음(StringBuilder b, String 태그, Object... kv) { b.append("  <").append(태그); for (int i = 0; i < kv.length; i += 2) b.append(' ').append(kv[i]).append("=\"").append(저장소.esc(String.valueOf(kv[i + 1]))).append('"'); b.append("/>\n"); }
    private void 저장() {
        StringBuilder b = new StringBuilder("<직판>\n");
        for (판매자 s : 판매자들.values()) 적음(b, "판매자", "계좌", s.계좌, "아이디", s.아이디, "키지문", s.키지문, "값지문", s.값지문);
        for (상품 p : 상품들.values()) 적음(b, "상품", "번호", p.번호, "계좌", p.계좌, "이름", p.이름, "가격", p.가격);
        for (주문 o : 주문들.values()) 적음(b, "주문", "번호", o.번호, "상품", o.상품, "계좌", o.계좌, "이름", o.이름, "가격", o.가격, "결제번호", o.결제번호, "상태", o.상태, "때", o.때);
        try { Files.writeString(파일, b.append("</직판>\n")); } catch (IOException e) { throw new UncheckedIOException(e); }
    }
}
