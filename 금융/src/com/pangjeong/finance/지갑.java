package com.pangjeong.finance;
import java.security.*;
import java.security.spec.X509EncodedKeySpec;
import java.nio.charset.StandardCharsets;
/** 지갑 — EC 키쌍으로 서명·검증. 주소는 공개키 SHA-256 앞 8바이트(16자). (Base64 앞부분은 키마다 같은 헤더라 못 씀) */
public class 지갑 {
    public final KeyPair 키; public final String 주소;
    public 지갑() throws Exception { KeyPairGenerator g=KeyPairGenerator.getInstance("EC"); g.initialize(256); 키=g.generateKeyPair(); 주소=주소화(키.getPublic()); }
    static String 주소화(PublicKey pk) {
        try { byte[] h=MessageDigest.getInstance("SHA-256").digest(pk.getEncoded());
            StringBuilder sb=new StringBuilder(); for (int i=0;i<8;i++) sb.append(String.format("%02x", h[i])); return sb.toString(); }
        catch (Exception e) { throw new RuntimeException(e); }
    }
    public void 서명(거래 t) throws Exception {
        Signature s=Signature.getInstance("SHA256withECDSA"); s.initSign(키.getPrivate()); s.update(t.바탕().getBytes(StandardCharsets.UTF_8));
        t.서명=s.sign(); t.보낸이키=키.getPublic().getEncoded();
    }
    public static boolean 검증(거래 t) throws Exception {
        if (t.서명==null || t.보낸이키==null) return false;
        PublicKey pk=KeyFactory.getInstance("EC").generatePublic(new X509EncodedKeySpec(t.보낸이키));
        if (!주소화(pk).equals(t.보낸이)) return false;           // 주소가 공개키와 맞는가
        Signature s=Signature.getInstance("SHA256withECDSA"); s.initVerify(pk); s.update(t.바탕().getBytes(StandardCharsets.UTF_8));
        return s.verify(t.서명);
    }
}
