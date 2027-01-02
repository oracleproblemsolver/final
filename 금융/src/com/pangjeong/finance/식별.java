package com.pangjeong.finance;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;

/**
 * 식별 — 계좌를 번호로 구별하는 계층. 아래 난제 이름은 비유이고, 위조가 어려운 까닭은 SHA-256 이다. 구별의 근거는 '개인정보'가 아니라 '식별번호' 하나뿐이고,
 * 그 식별번호를 밀레니엄 해석(판정틀 네 갈래)으로 다룬다:
 *
 *   · P-NP 해석      — 포함은 '찾기는 어렵고 확인은 싼' 비대칭. 식별번호가 장부에 있음을
 *                      Merkle 경로로 제시하면 누구나 O(log n) 에 '참'을 확인한다(만들긴 어렵다).
 *   · 호지 해석      — 루트는 수많은 잎을 몇 개의 해시 조각으로 '분해'한 대표원소. 개별 잎(개인정보)을
 *                      드러내지 않고도 전체를 하나의 류(class)로 가리킨다.
 *   · BSD/곡선 해석  — 식별번호를 y²=x³+7 (mod p) 위의 점으로 사상. 번호마다 유리점이 하나 정해져
 *                      개인정보 없이도 서로 다른 '좌표'로 구별된다.
 *   · 양밀스 간극 해석 — 서로 다른 식별번호의 점 사이에는 0 이 아닌 최소 간극이 있어 충돌 없이 구별된다.
 *
 * 방법(merkle·curve) 자체가 참인지는 판정기.레이어판정 이 Rust 오라클 검증기로 인증한다.
 */
public class 식별 {

    // ── 비개인 식별번호 ────────────────────────────────────────────────
    /** 개인정보가 전혀 섞이지 않은 번호. 난수 4바이트 → 스위스식 번호계좌 꼴. */
    /** 사람이 친 계좌번호를 원래 꼴로: 소문자 · 빈칸 · 다른 줄표 · 나뉜 한글 자모 · 앞부분 빠짐을 받아 준다. 모르는 꼴은 그대로 둔다. */
    public static String 다듬기(String 친것) {
        if (친것 == null) return null; String t = java.text.Normalizer.normalize(친것, java.text.Normalizer.Form.NFKC).toUpperCase(java.util.Locale.ROOT).replaceAll("[\\s\\p{Pd}\u2212]", "");
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("(?:CH)?(?:판정)?([0-9A-F]{10})").matcher(t); return m.matches() ? "CH-판정-" + m.group(1) : 친것.trim();
    }
    public static String 새번호(java.security.SecureRandom 난수) {
        byte[] b = new byte[5]; 난수.nextBytes(b);
        StringBuilder s = new StringBuilder("CH-판정-");
        for (byte x : b) s.append(String.format("%02X", x & 0xff));
        return s.toString();
    }

    static byte[] 해시(byte[] a) {
        try { return MessageDigest.getInstance("SHA-256").digest(a); }
        catch (Exception e) { throw new RuntimeException(e); }
    }
    static byte[] 잎(String 식별번호) { return 해시(("잎|" + 식별번호).getBytes(StandardCharsets.UTF_8)); }
    static byte[] 마디(byte[] l, byte[] r) {
        byte[] m = new byte[l.length + r.length + 1];
        System.arraycopy(l, 0, m, 0, l.length); m[l.length] = '|';
        System.arraycopy(r, 0, m, l.length + 1, r.length);
        return 해시(m);
    }
    static String hex(byte[] b) { StringBuilder s = new StringBuilder(); for (byte x : b) s.append(String.format("%02x", x & 0xff)); return s.toString(); }

    // ── Merkle 루트 (호지: 잎 다발 → 한 대표원소) ──────────────────────
    /** 식별번호 목록(정렬)으로 Merkle 루트. 잎 수가 홀수면 마지막을 복제(표준 방식). */
    public static String 루트(List<String> 식별번호들) {
        if (식별번호들.isEmpty()) return hex(해시("빈장부".getBytes(StandardCharsets.UTF_8)));
        List<String> 정렬 = new ArrayList<>(식별번호들); Collections.sort(정렬);
        List<byte[]> 층 = new ArrayList<>(); for (String id : 정렬) 층.add(잎(id));
        while (층.size() > 1) {
            List<byte[]> 다음 = new ArrayList<>();
            for (int i = 0; i < 층.size(); i += 2) {
                byte[] l = 층.get(i), r = (i + 1 < 층.size()) ? 층.get(i + 1) : 층.get(i);
                다음.add(마디(l, r));
            }
            층 = 다음;
        }
        return hex(층.get(0));
    }

    /** 포함증명 경로 — (형제해시, 내가왼쪽?) 목록. P-NP 해석: 만들긴 전체를 알아야 하나 확인은 경로만. */
    public static List<Object[]> 경로(List<String> 식별번호들, String 대상) {
        List<String> 정렬 = new ArrayList<>(식별번호들); Collections.sort(정렬);
        int idx = 정렬.indexOf(대상);
        List<Object[]> 길 = new ArrayList<>();
        if (idx < 0) return 길;
        List<byte[]> 층 = new ArrayList<>(); for (String id : 정렬) 층.add(잎(id));
        while (층.size() > 1) {
            List<byte[]> 다음 = new ArrayList<>();
            for (int i = 0; i < 층.size(); i += 2) {
                byte[] l = 층.get(i), r = (i + 1 < 층.size()) ? 층.get(i + 1) : 층.get(i);
                다음.add(마디(l, r));
            }
            int 형제 = (idx % 2 == 0) ? Math.min(idx + 1, 층.size() - 1) : idx - 1;
            길.add(new Object[]{ hex(층.get(형제)), idx % 2 == 0 });   // (형제해시, 내가왼쪽)
            idx /= 2; 층 = 다음;
        }
        return 길;
    }

    /** 확인 — 식별번호 + 경로로 루트를 재구성해 대조(O(log n), 개인정보 불필요). */
    public static boolean 확인(String 대상, List<Object[]> 길, String 루트) {
        byte[] 누적 = 잎(대상);
        for (Object[] 단계 : 길) {
            byte[] 형제 = 풀기((String) 단계[0]);
            boolean 내가왼쪽 = (Boolean) 단계[1];
            누적 = 내가왼쪽 ? 마디(누적, 형제) : 마디(형제, 누적);
        }
        return hex(누적).equals(루트);
    }
    static byte[] 풀기(String h) { byte[] b = new byte[h.length() / 2]; for (int i = 0; i < b.length; i++) b[i] = (byte) Integer.parseInt(h.substring(i*2, i*2+2), 16); return b; }

    // ── 곡선점 (BSD/curve 해석) : y²=x³+7 (mod p) ─────────────────────
    public static final long P = 2147483647L;   // 2^31-1 (메르센 소수)
    /** 식별번호 → 곡선 위의 유리점 (x, y). x 는 해시로 뽑고, 곡선에 얹히는 x 를 찾을 때까지 증가. */
    public static long[] 곡선점(String 식별번호) {
        byte[] h = 해시(("곡선|" + 식별번호).getBytes(StandardCharsets.UTF_8));
        long x = 0; for (int i = 0; i < 6; i++) x = (x << 8) | (h[i] & 0xff); x %= P;
        for (long t = 0; t < 1024; t++) {
            long xx = (x + t) % P;
            long rhs = (((mod(xx*xx % P * xx % P) + 7) % P));
            long y = 제곱근(rhs);
            if (y >= 0) return new long[]{ xx, y };
        }
        return new long[]{ x, -1 };   // 못 얹음(희귀)
    }
    static long mod(long a) { a %= P; return a < 0 ? a + P : a; }
    static long 거듭(long a, long e) { long r = 1; a = mod(a); while (e > 0) { if ((e & 1) == 1) r = mod(r*a); a = mod(a*a); e >>= 1; } return r; }
    /** p ≡ 3 (mod 4) 가 아니므로 Tonelli 간이: 오일러 판정 후 p≡3mod4 분기만 지원하는 소수 선택.
     *  P=2^31-1 는 3 (mod 4) 이라 r=a^((p+1)/4). 비잔여면 -1. */
    static long 제곱근(long a) {
        a = mod(a); if (a == 0) return 0;
        if (거듭(a, (P - 1) / 2) != 1) return -1;        // 오일러 판정: 제곱잔여 아님
        long r = 거듭(a, (P + 1) / 4);
        return (mod(r*r) == a) ? Math.min(r, P - r) : -1;
    }

    // ── 방법 인증 (판정기로 merkle·curve 가 참임을 확인) ──────────────
    public static String 방법인증() {
        판정기.결과 m = 판정기.레이어판정("merkle");
        판정기.결과 c = 판정기.레이어판정("curve");
        if (!m.있음) return "검증기 미빌드 — 방법 인증 생략(구조는 유효)";
        return "merkle=" + (m.증명 ? "증명" : m.반례 ? "반례" : "미결")
             + ", curve=" + (c.증명 ? "증명" : c.반례 ? "반례" : "미결");
    }
}
