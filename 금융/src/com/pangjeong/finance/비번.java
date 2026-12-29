package com.pangjeong.finance;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

/**
 * 비밀번호 해시 — 저장소 웹/계정.py 와 같은 scrypt 스킴(N=2^15, r=8, p=3)으로 저장한다.
 *   저장 글: scrypt$N$r$p$소금$해시 — 원문은 어디에도 남지 않는다. 검증은 상수시간 비교.
 *   (JDK 에 scrypt 가 없어 순수 자바로 구현; 파이썬 hashlib.scrypt 와 바이트가 일치한다.)
 */
public class 비번 {
    static final int N = 1 << 15, R = 8, P = 3, DK = 32;
    static final SecureRandom 난수 = new SecureRandom();

    public static String 해시(String 비밀번호) {
        byte[] 소금 = new byte[16]; 난수.nextBytes(소금);
        byte[] h = scrypt(비밀번호.getBytes(StandardCharsets.UTF_8), 소금, N, R, P, DK);
        Base64.Encoder e = Base64.getEncoder();
        return "scrypt$" + N + "$" + R + "$" + P + "$" + e.encodeToString(소금) + "$" + e.encodeToString(h);
    }

    public static boolean 맞음(String 비밀번호, String 저장) {
        try {
            String[] t = 저장.split("\\$");
            if (!t[0].equals("scrypt")) return false;
            int n = Integer.parseInt(t[1]), r = Integer.parseInt(t[2]), p = Integer.parseInt(t[3]);
            byte[] 소금 = Base64.getDecoder().decode(t[4]), h = Base64.getDecoder().decode(t[5]);
            byte[] 다시 = scrypt(비밀번호.getBytes(StandardCharsets.UTF_8), 소금, n, r, p, h.length);
            return MessageDigest.isEqual(다시, h);
        } catch (Exception e) { return false; }
    }

    // ── scrypt (RFC 7914) ──
    public static byte[] scrypt(byte[] P_, byte[] S, int N, int r, int p, int dkLen) {
        byte[] B = pbkdf2(P_, S, 1, p * 128 * r);
        for (int i = 0; i < p; i++) {
            byte[] bi = new byte[128 * r]; System.arraycopy(B, i * 128 * r, bi, 0, 128 * r);
            roMix(bi, N, r);
            System.arraycopy(bi, 0, B, i * 128 * r, 128 * r);
        }
        return pbkdf2(P_, B, 1, dkLen);
    }

    static byte[] pbkdf2(byte[] pw, byte[] salt, int iter, int len) {
        try {
            // PBEKeySpec 는 char[] 라, 바이트열 비밀번호를 ISO-8859-1 로 1:1 매핑 (scrypt 바깥 PBKDF2 는 바이트 기준)
            char[] c = new char[pw.length]; for (int i = 0; i < pw.length; i++) c[i] = (char) (pw[i] & 0xff);
            SecretKeyFactory f = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
            return f.generateSecret(new PBEKeySpec(c, salt, iter, len * 8)).getEncoded();
        } catch (Exception e) { throw new RuntimeException(e); }
    }

    static void roMix(byte[] B, int N, int r) {
        int blk = 128 * r; byte[] X = B.clone(), T = new byte[blk]; byte[][] V = new byte[N][];
        for (int i = 0; i < N; i++) { V[i] = X.clone(); blockMix(X, T, r); }
        for (int i = 0; i < N; i++) {
            int j = integerify(X, r) & (N - 1);
            for (int k = 0; k < blk; k++) X[k] ^= V[j][k];
            blockMix(X, T, r);
        }
        System.arraycopy(X, 0, B, 0, blk);
    }

    static void blockMix(byte[] B, byte[] out, int r) {
        byte[] X = new byte[64]; System.arraycopy(B, (2 * r - 1) * 64, X, 0, 64);
        for (int i = 0; i < 2 * r; i++) {
            for (int k = 0; k < 64; k++) X[k] ^= B[i * 64 + k];
            salsa20_8(X);
            int d = (i / 2) + ((i & 1) * r);           // 짝수→앞 절반, 홀수→뒷 절반
            System.arraycopy(X, 0, out, d * 64, 64);
        }
        System.arraycopy(out, 0, B, 0, 128 * r);
    }

    static int integerify(byte[] B, int r) {
        int o = (2 * r - 1) * 64;
        return (B[o] & 0xff) | ((B[o + 1] & 0xff) << 8) | ((B[o + 2] & 0xff) << 16) | ((B[o + 3] & 0xff) << 24);
    }

    static void salsa20_8(byte[] b) {
        int[] x = new int[16], in = new int[16];
        for (int i = 0; i < 16; i++) in[i] = le(b, i * 4);
        System.arraycopy(in, 0, x, 0, 16);
        for (int round = 0; round < 8; round += 2) {
            x[4]^=rot(x[0]+x[12],7); x[8]^=rot(x[4]+x[0],9); x[12]^=rot(x[8]+x[4],13); x[0]^=rot(x[12]+x[8],18);
            x[9]^=rot(x[5]+x[1],7); x[13]^=rot(x[9]+x[5],9); x[1]^=rot(x[13]+x[9],13); x[5]^=rot(x[1]+x[13],18);
            x[14]^=rot(x[10]+x[6],7); x[2]^=rot(x[14]+x[10],9); x[6]^=rot(x[2]+x[14],13); x[10]^=rot(x[6]+x[2],18);
            x[3]^=rot(x[15]+x[11],7); x[7]^=rot(x[3]+x[15],9); x[11]^=rot(x[7]+x[3],13); x[15]^=rot(x[11]+x[7],18);
            x[1]^=rot(x[0]+x[3],7); x[2]^=rot(x[1]+x[0],9); x[3]^=rot(x[2]+x[1],13); x[0]^=rot(x[3]+x[2],18);
            x[6]^=rot(x[5]+x[4],7); x[7]^=rot(x[6]+x[5],9); x[4]^=rot(x[7]+x[6],13); x[5]^=rot(x[4]+x[7],18);
            x[11]^=rot(x[10]+x[9],7); x[8]^=rot(x[11]+x[10],9); x[9]^=rot(x[8]+x[11],13); x[10]^=rot(x[9]+x[8],18);
            x[12]^=rot(x[15]+x[14],7); x[13]^=rot(x[12]+x[15],9); x[14]^=rot(x[13]+x[12],13); x[15]^=rot(x[14]+x[13],18);
        }
        for (int i = 0; i < 16; i++) { int v = x[i] + in[i]; b[i*4]=(byte)v; b[i*4+1]=(byte)(v>>>8); b[i*4+2]=(byte)(v>>>16); b[i*4+3]=(byte)(v>>>24); }
    }
    static int le(byte[] b, int o) { return (b[o]&0xff)|((b[o+1]&0xff)<<8)|((b[o+2]&0xff)<<16)|((b[o+3]&0xff)<<24); }
    static int rot(int a, int n) { return (a << n) | (a >>> (32 - n)); }
}
