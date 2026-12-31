package com.pangjeong.finance;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.function.LongSupplier;
/** 게시판 — 서버가 다시 계산해 통과한 항목이 많은 글일수록 위에 뜬다. 점수는 크레딧으로 살 수 없다.
 *  점수 = 붙인 실험마다 min(통과한 항목, 실험당최대) 의 합. 계좌번호는 어디에도 내보내지 않고 별명만 보인다. */
public class 게시판 {
    static final int 실험당최대 = 100, 쪽크기 = 20, 제목최대 = 60, 본문최대 = 1000, 댓글최대 = 300, 글댓글수 = 50, 가림수 = 3, 시험최대 = 3000, 글자최대 = 120_000;
    static final Map<String,Integer> 글한도 = Map.of("무료", 2, "프로", 20, "팀", 100);
    record 시험(String 계좌, String 열쇠, int 통과, int 전체, long 때) {}
    record 댓글(String 번호, String 글, String 계좌, String 본문, long 때) {}
    static class 글 { String 번호, 계좌, 제목, 본문, 상태=""; long 때, 응원; List<시험> 실험 = new ArrayList<>(); Set<String> 신고 = new LinkedHashSet<>();
        int 점수(){ return 실험.stream().mapToInt(x -> Math.min(x.통과, 실험당최대)).sum(); } }
    private final Path 파일; private final Map<String,시험> 시험들 = new LinkedHashMap<>(); private final Map<String,String> 별명들 = new LinkedHashMap<>(); private final Map<String,글> 글들 = new LinkedHashMap<>(); private final Map<String,댓글> 댓글들 = new LinkedHashMap<>();
    LongSupplier 시계 = System::currentTimeMillis; String 운영계좌 = System.getenv("판정틀_운영계좌");

    public 게시판(String 폴더) {
        파일 = Paths.get(폴더).resolve("게시판.xml"); if (!Files.isRegularFile(파일)) return;
        String x; try { x = Files.readString(파일); } catch (IOException e) { throw new UncheckedIOException(e); }
        for (String s : 저장소.조각(x,"시험")) { 시험 t = new 시험(a(s,"계좌"), a(s,"열쇠"), (int) l(s,"통과"), (int) l(s,"전체"), l(s,"때")); 시험들.put(t.계좌+"|"+t.열쇠, t); }
        for (String s : 저장소.조각(x,"별명")) 별명들.put(a(s,"계좌"), a(s,"이름"));
        for (String s : 저장소.조각(x,"글")) { 글 g = new 글(); g.번호=a(s,"번호"); g.계좌=a(s,"계좌"); g.제목=a(s,"제목"); g.본문=a(s,"본문"); g.상태=a(s,"상태"); g.때=l(s,"때"); g.응원=l(s,"응원"); for (String r : a(s,"신고").split(",")) if (!r.isEmpty()) g.신고.add(r);
            for (String r : a(s,"실험").split(",")) { String[] p = r.split(";"); if (p.length == 3) g.실험.add(new 시험(g.계좌, p[0], Integer.parseInt(p[1]), Integer.parseInt(p[2]), 0)); } 글들.put(g.번호, g); }
        for (String s : 저장소.조각(x,"댓글")) 댓글들.put(a(s,"번호"), new 댓글(a(s,"번호"), a(s,"글"), a(s,"계좌"), a(s,"본문"), l(s,"때")));
    }
    // ── 시험 기록: 서버검증이 끝난 뒤 index.mjs → 확인서 발급 길로만 들어온다. 같은 실험은 더 많이 통과한 것만 남는다 ──
    public synchronized void 시험기록(String 계좌, String 열쇠, long 통과, long 전체) {
        if (열쇠 == null || !열쇠.matches("[가-힣a-z:]{1,40}") || 통과 < 1 || 통과 > 전체 || 전체 > 10_000_000) return;
        String k = 계좌+"|"+열쇠; 시험 옛 = 시험들.get(k); if (옛 != null && 옛.통과 >= 통과) return;
        시험들.remove(k); 시험들.put(k, new 시험(계좌, 열쇠, (int) 통과, (int) 전체, 시계.getAsLong()));
        while (시험들.size() > 시험최대) 시험들.remove(시험들.keySet().iterator().next()); 저장();
    }
    // ── 별명 ──
    String 별명(String 계좌) { String s = 별명들.get(계좌); return s != null ? s : "회원-" + 은행.sha256(("별명|"+계좌).getBytes(StandardCharsets.UTF_8)).substring(0,4); }
    public synchronized String 별명짓기(String 계좌, String 이름) {
        String s = 이름 == null ? "" : 이름.trim(); if (!s.matches("[가-힣A-Za-z0-9_]{2,12}")) return "별명은 한글 · 영문 · 숫자 2~12자입니다."; if (s.matches("(?i).*(운영|관리자|판정틀|판정뱅크|admin).*")) return "쓸 수 없는 별명입니다.";
        if (별명들.entrySet().stream().anyMatch(e -> e.getValue().equalsIgnoreCase(s) && !e.getKey().equals(계좌))) return "이미 쓰는 별명입니다."; 별명들.put(계좌, s); 저장(); return null;
    }
    // ── 글 ──
    private boolean 운영자(String 계좌) { return 계좌 != null && 계좌.equals(운영계좌); }
    private static String 다듬(String s) { return s == null ? "" : s.replace("\r","").replaceAll("[\\p{Cntrl}&&[^\n]]", " ").replaceAll("[\u200B-\u200F\u202A-\u202E\u2060-\u2069\uFEFF]", "").strip(); }
    private long 글자() { return 글들.values().stream().mapToLong(g -> g.제목.length()+g.본문.length()).sum() + 댓글들.values().stream().mapToLong(d -> d.본문.length()).sum(); }
    /** 새 글이면 번호가 null. 되면 {번호}, 아니면 {null, 까닭} */
    public synchronized String[] 쓰기(String 계좌, String 번호, String 새번호, String 제목, String 본문, String 실험, int 한도) {
        글 옛 = 번호 == null || 번호.isBlank() ? null : 글들.get(번호); if (번호 != null && !번호.isBlank() && (옛 == null || !옛.계좌.equals(계좌))) return 안("고칠 수 없는 글입니다.");
        String t = 다듬(제목).replace('\n',' '), b = 다듬(본문); if (t.isEmpty() || t.length() > 제목최대) return 안("제목은 1~"+제목최대+"자입니다."); if (b.length() > 본문최대) return 안("본문은 "+본문최대+"자까지입니다.");
        if (옛 == null && 글들.values().stream().filter(g -> g.계좌.equals(계좌)).count() >= 한도) return 안("지금 요금제로는 글을 "+한도+"개까지 둘 수 있습니다.");
        if (글자() + t.length() + b.length() > 글자최대) return 안("게시판이 가득 찼습니다. 잠시 뒤 다시 해 주세요.");
        List<시험> 붙 = new ArrayList<>(); for (String k : new LinkedHashSet<>(Arrays.asList((실험 == null ? "" : 실험).split(",")))) { if (k.isBlank()) continue; 시험 r = 시험들.get(계좌+"|"+k); if (r == null && 옛 != null) r = 옛.실험.stream().filter(x -> x.열쇠.equals(k)).findFirst().orElse(null); if (r == null) return 안("서버 검증을 통과한 기록이 없는 실험입니다.");
            if (글들.values().stream().anyMatch(g -> g != 옛 && g.계좌.equals(계좌) && g.실험.stream().anyMatch(x -> x.열쇠.equals(k)))) return 안("같은 실험은 글 하나에만 붙일 수 있습니다."); 붙.add(r); }
        if (붙.isEmpty()) return 안("서버 검증을 통과한 실험을 하나 이상 붙여 주세요.");
        글 g = 옛 != null ? 옛 : new 글(); if (옛 == null) { g.번호 = 새번호; g.계좌 = 계좌; g.때 = 시계.getAsLong(); } else if (g.상태.equals("확인") && !(g.제목.equals(t) && g.본문.equals(b))) g.상태 = "";
        g.제목 = t; g.본문 = b; g.실험 = 붙; 글들.put(g.번호, g); 저장(); return new String[]{g.번호, null};
    }
    private static String[] 안(String 말) { return new String[]{null, 말}; }
    private static boolean 가려짐(글 g) { return g.상태.equals("가림"); }
    private 글 보이는(String 계좌, String 번호) { 글 g = 번호 == null ? null : 글들.get(번호); return g == null || 가려짐(g) && !g.계좌.equals(계좌) && !운영자(계좌) ? null : g; }
    public synchronized boolean 지움(String 계좌, String 번호) { 글 g = 번호 == null ? null : 글들.get(번호); if (g == null || !g.계좌.equals(계좌) && !운영자(계좌)) return false; 글들.remove(번호); 댓글들.values().removeIf(d -> d.글.equals(번호)); 저장(); return true; }
    public synchronized String 신고(String 계좌, String 번호) {
        글 g = 보이는(계좌, 번호); if (g == null) return "없는 글입니다."; if (g.계좌.equals(계좌)) return "내 글은 신고할 수 없습니다."; String 나 = 은행.sha256(("신고|"+번호+"|"+계좌).getBytes(StandardCharsets.UTF_8)).substring(0,16);
        if (!g.신고.contains(나) && g.신고.size() < 20) { g.신고.add(나); if (g.신고.size() >= 가림수 && g.상태.isEmpty()) g.상태 = "가림"; 저장(); } return null;
    }
    /** 운영자가 볼 글 — 신고가 있거나 가려진 것 */
    public synchronized String 볼글() { StringJoiner j = new StringJoiner(","); for (글 g : 글들.values()) if (!g.신고.isEmpty() || !g.상태.isEmpty() && !g.상태.equals("확인")) j.add(제이슨.쓰기("번호",g.번호,"제목",g.제목,"본문",g.본문,"상태",g.상태,"신고",g.신고.size(),"때",g.때)); return "["+j+"]"; }
    /** 운영자 도구: 가림 · 확인(다시 보이고, 고치기 전까지 신고로 안 가려짐) · 지움 */
    public synchronized boolean 관리(String 번호, String 일) { 글 g = 글들.get(번호); if (g == null) return false; switch (일) { case "가림" -> g.상태 = "가림"; case "확인" -> { g.상태 = "확인"; g.신고.clear(); } case "지움" -> { 글들.remove(번호); 댓글들.values().removeIf(d -> d.글.equals(번호)); } default -> { return false; } } 저장(); return true; }
    public synchronized String 글쓴이(String 계좌, String 번호) { 글 g = 보이는(계좌, 번호); return g == null || 가려짐(g) ? null : g.계좌; }
    public synchronized void 응원됨(String 번호, long 값) { 글 g = 글들.get(번호); if (g != null) { g.응원 += 값; 저장(); } }
    // ── 댓글 ──
    public synchronized String 댓글쓰기(String 계좌, String 글번호, String 새번호, String 본문) {
        if (보이는(계좌, 글번호) == null) return "없는 글입니다."; String b = 다듬(본문); if (b.isEmpty() || b.length() > 댓글최대) return "댓글은 1~"+댓글최대+"자입니다."; if (댓글들.values().stream().filter(d -> d.글.equals(글번호)).count() >= 글댓글수) return "이 글에는 댓글을 더 달 수 없습니다."; if (글자() + b.length() > 글자최대) return "게시판이 가득 찼습니다. 잠시 뒤 다시 해 주세요.";
        댓글들.put(새번호, new 댓글(새번호, 글번호, 계좌, b, 시계.getAsLong())); 저장(); return null;
    }
    public synchronized boolean 댓글지움(String 계좌, String 번호) { 댓글 d = 번호 == null ? null : 댓글들.get(번호); if (d == null) return false; 글 g = 글들.get(d.글); if (!d.계좌.equals(계좌) && !(g != null && g.계좌.equals(계좌)) && !운영자(계좌)) return false; 댓글들.remove(번호); 저장(); return true; }
    // ── 보기 ──
    private List<글> 순위() { return 글들.values().stream().filter(g -> !가려짐(g)).sorted(Comparator.<글>comparingInt(g -> -g.점수()).thenComparingInt(g -> -g.실험.size()).thenComparingLong(g -> g.때)).toList(); }
    private String 줄(글 g, int 순, String 계좌) { return 제이슨.쓰기("번호",g.번호,"순위",순,"제목",g.제목,"별명",별명(g.계좌),"점수",g.점수(),"실험수",g.실험.size(),"댓글",댓글들.values().stream().filter(d -> d.글.equals(g.번호)).count(),"응원",g.응원,"때",g.때,"내글",g.계좌.equals(계좌),"가림",가려짐(g)); }
    public synchronized String 목록(String 계좌, String 정렬, long 쪽) {
        List<글> 순 = 순위(), 볼 = new ArrayList<>(순); Map<String,Integer> 등 = new HashMap<>(); for (int i = 0; i < 순.size(); i++) 등.put(순.get(i).번호, i+1); if ("최신".equals(정렬)) 볼.sort(Comparator.comparingLong(g -> -g.때));
        StringJoiner j = new StringJoiner(","); long p = Math.max(1, Math.min(쪽, 1000)); 볼.stream().skip((p-1)*쪽크기).limit(쪽크기).forEach(g -> j.add(줄(g, 등.get(g.번호), 계좌))); return "{\"성공\":true,\"전체\":"+볼.size()+",\"쪽크기\":"+쪽크기+",\"글\":["+j+"]}";
    }
    private static String 실험글(Collection<시험> v) { StringJoiner j = new StringJoiner(","); for (시험 r : v) j.add(제이슨.쓰기("열쇠",r.열쇠,"통과",r.통과,"전체",r.전체)); return "["+j+"]"; }
    public synchronized String 보기(String 계좌, String 번호) {
        글 g = 보이는(계좌, 번호); if (g == null) return null; StringJoiner j = new StringJoiner(","); for (댓글 d : 댓글들.values()) if (d.글.equals(번호)) j.add(제이슨.쓰기("번호",d.번호,"별명",별명(d.계좌),"본문",d.본문,"때",d.때,"글쓴이",d.계좌.equals(g.계좌),"지울수",계좌 != null && (d.계좌.equals(계좌) || g.계좌.equals(계좌) || 운영자(계좌))));
        String 머 = 줄(g, 순위().indexOf(g)+1, 계좌); return "{\"성공\":true,\"본문\":\""+제이슨.esc(g.본문)+"\",\"운영자\":"+운영자(계좌)+",\"실험\":"+실험글(g.실험)+",\"댓글들\":["+j+"],"+머.substring(1);
    }
    public synchronized String 내것(String 계좌, int 한도) {
        StringJoiner t = new StringJoiner(","), w = new StringJoiner(","); for (시험 r : 시험들.values()) if (r.계좌.equals(계좌)) { String 쓴 = ""; for (글 g : 글들.values()) if (g.계좌.equals(계좌) && g.실험.stream().anyMatch(x -> x.열쇠.equals(r.열쇠))) 쓴 = g.번호; t.add(제이슨.쓰기("열쇠",r.열쇠,"통과",r.통과,"전체",r.전체,"때",r.때,"글",쓴)); }
        for (글 g : 글들.values()) if (g.계좌.equals(계좌)) w.add(줄(g, 순위().indexOf(g)+1, 계좌)); return "{\"성공\":true,\"별명\":\""+제이슨.esc(별명(계좌))+"\",\"글한도\":"+한도+",\"시험\":["+t+"],\"글\":["+w+"]}";
    }
    private static String a(String s, String k) { return 저장소.attr(s, k); } private static long l(String s, String k) { return 저장소.롱(s, k); }
    private void 저장() {
        StringBuilder b = new StringBuilder("<게시판>\n");
        for (시험 t : 시험들.values()) 적음(b,"시험","계좌",t.계좌,"열쇠",t.열쇠,"통과",t.통과,"전체",t.전체,"때",t.때);
        별명들.forEach((k,v) -> 적음(b,"별명","계좌",k,"이름",v));
        for (글 g : 글들.values()) 적음(b,"글","번호",g.번호,"계좌",g.계좌,"제목",g.제목,"상태",g.상태,"때",g.때,"응원",g.응원,"신고",String.join(",",g.신고),"실험",String.join(",", g.실험.stream().map(x -> x.열쇠+";"+x.통과+";"+x.전체).toList()),"본문",g.본문);
        for (댓글 d : 댓글들.values()) 적음(b,"댓글","번호",d.번호,"글",d.글,"계좌",d.계좌,"때",d.때,"본문",d.본문);
        try { Files.writeString(파일, b.append("</게시판>\n")); } catch (IOException e) { throw new UncheckedIOException(e); }
    }
    private static void 적음(StringBuilder b, String 태그, Object... kv) { b.append("  <").append(태그); for (int i=0;i<kv.length;i+=2) b.append(' ').append(kv[i]).append("=\"").append(저장소.esc(String.valueOf(kv[i+1]))).append('"'); b.append("/>\n"); }
}
