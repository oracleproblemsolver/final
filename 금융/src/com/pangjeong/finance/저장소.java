package com.pangjeong.finance;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;

/**
 * 저장소 — DB(SQL·NoSQL)도 WAS도 쓰지 않는다. 상태는 XML 파일에만 둔다.
 *   가용성(A): 파일 하나로 끝 — 외부 DB·서버 장애점이 없다. 오프라인 복원 가능.
 *   기밀성(C): 비밀번호와 토큰은 되돌릴 수 없는 값만 적는다. 이메일은 원문이라, 배포에서는 장부째 쪼갠 열쇠로 잠근다 (index.mjs).
 * XML 자체는 WASM 파서(프론트 lib/xml-wasm)로도 읽히도록 평평한 스키마를 쓴다.
 */
public class 저장소 {
    final Path 뿌리, 장부;
    public 저장소(String 폴더) { 뿌리 = Paths.get(폴더); 장부 = 뿌리.resolve("장부.xml"); try { Files.createDirectories(뿌리); } catch (IOException e) {} }
    public String 폴더() { return 뿌리.toString(); }

    static String esc(String s){ return s.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace("\"","&quot;"); }
    static String unesc(String s){ return s.replace("&quot;","\"").replace("&gt;",">").replace("&lt;","<").replace("&amp;","&"); }
    static String attr(String xml, String name){ Matcher m=Pattern.compile("(?<![^\\s<])"+Pattern.quote(name)+"=\"([^\"]*)\"").matcher(xml); return m.find()?unesc(m.group(1)):""; }

    public synchronized void 저장(Map<String,회원> 회원들, Map<String,계좌> 계좌들, Map<String,은행.세션> 세션들) {
        StringBuilder b = new StringBuilder();
        b.append("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<장부 루트=\"").append(식별.루트(new ArrayList<>(계좌들.keySet()))).append("\">\n");
        b.append("  <회원들>\n");
        for (회원 u : 회원들.values()) b.append("    <회원 번호=\"").append(esc(u.계좌번호)).append("\" 비번=\"").append(esc(u.비번해시)).append("\" 아이디=\"").append(esc(u.아이디)).append("\" 이메일=\"").append(esc(u.이메일)).append("\" 동의때=\"").append(u.동의때).append("\" 재설정=\"").append(esc(u.재설정)).append("\" 재설정끝=\"").append(u.재설정끝).append("\"/>\n");
        b.append("  </회원들>\n  <계좌들>\n");
        for (Map.Entry<String,계좌> e : 계좌들.entrySet()) {
            계좌 c = e.getValue();
            b.append("    <계좌 번호=\"").append(esc(e.getKey())).append("\" 신용한도=\"").append(c.신용한도).append("\" 신용사용=\"").append(c.신용사용).append("\" 포인트=\"").append(c.게임포인트).append("\">\n");
            for (Map.Entry<String,Long> j : c.잔액.entrySet()) b.append("      <잔 통화=\"").append(esc(j.getKey())).append("\" 값=\"").append(j.getValue()).append("\"/>\n");
            b.append("    </계좌>\n");
        }
        b.append("  </계좌들>\n  <세션들>\n");
        for (Map.Entry<String,은행.세션> e : 세션들.entrySet()) b.append("    <세션 토큰해시=\"").append(esc(e.getKey())).append("\" 계좌=\"").append(esc(e.getValue().계좌번호)).append("\" 발급=\"").append(e.getValue().발급).append("\" 마지막=\"").append(e.getValue().마지막).append("\"/>\n");
        b.append("  </세션들>\n</장부>\n");
        try { Files.writeString(장부, b.toString(), StandardCharsets.UTF_8); } catch (IOException ex) { throw new RuntimeException(ex); }
    }

    public synchronized void 불러오기(Map<String,회원> 회원들, Map<String,계좌> 계좌들, Map<String,은행.세션> 세션들) {
        if (!Files.isRegularFile(장부)) return;
        String xml; try { xml = Files.readString(장부, StandardCharsets.UTF_8); } catch (IOException e) { return; }
        for (String seg : 조각(xml, "회원")) { String n=attr(seg,"번호"); if(n.isEmpty()) continue; 회원 u=new 회원(n, attr(seg,"비번")); u.아이디=attr(seg,"아이디"); u.이메일=attr(seg,"이메일"); u.동의때=롱(seg,"동의때"); u.재설정=attr(seg,"재설정"); u.재설정끝=롱(seg,"재설정끝"); 회원들.put(n, u); }
        for (String blk : 블록(xml, "계좌")) {
            String n=attr(blk,"번호"); if(n.isEmpty()) continue;
            계좌 c=new 계좌(); c.신용한도=롱(blk,"신용한도"); c.신용사용=롱(blk,"신용사용"); c.게임포인트=롱(blk,"포인트");
            for (String j : 조각(blk, "잔")) { String t=attr(j,"통화"); if(!t.isEmpty()) c.잔액.put(t, Long.parseLong(attr(j,"값"))); }
            계좌들.put(n, c);
        }
        for (String seg : 조각(xml, "세션")) { String h=attr(seg,"토큰해시"); if(!h.isEmpty()) 세션들.put(h, new 은행.세션(attr(seg,"계좌"), 롱(seg,"발급"), 롱(seg,"마지막"))); }
    }

    static long 롱(String xml, String name){ String v=attr(xml,name); return v.isEmpty()?0:Long.parseLong(v); }
    /** 자기닫음 태그(<x .../>) 목록 */
    static List<String> 조각(String xml, String tag){ List<String> r=new ArrayList<>(); Matcher m=Pattern.compile("<"+tag+"\\s[^>]*/>").matcher(xml); while(m.find()) r.add(m.group()); return r; }
    /** 여는·닫는 태그 블록(<x ...>...</x>) 목록 */
    static List<String> 블록(String xml, String tag){ List<String> r=new ArrayList<>(); Matcher m=Pattern.compile("<"+tag+"\\s[^>]*?>.*?</"+tag+">", Pattern.DOTALL).matcher(xml); while(m.find()) r.add(m.group()); return r; }
}
