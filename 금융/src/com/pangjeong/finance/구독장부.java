package com.pangjeong.finance;
import java.io.*;
import java.nio.file.*;
import java.time.*;
import java.util.*;
import java.util.function.LongSupplier;
/** 구독장부 — 웹/구독.py 의 요금제 · 월 한도 · 사용량 크레딧. 한도를 넘은 실행만 크레딧을 쓰고, 음수가 되는 소비는 막는다.
 *  운영계좌가 정해지기 전에는 모의(돈이 오가지 않음). 정해지면 페이앱 통보가 확인된 뒤에만 지급하고, 모의로 받은 것은 쓰이지 않는다. */
public class 구독장부 {
    record 요금(long 가격, int 월실행) {}
    record 상품(String 번호, String 계좌, String 이름, long 값) {}
    record 팩(int 크레딧, long 가격) {}
    static final Map<String,요금> 요금제들 = Map.of("무료", new 요금(0,30), "프로", new 요금(9900,1000), "팀", new 요금(49000,10000));
    static final Map<String,팩> 팩들 = Map.of("소형", new 팩(100,1000), "중형", new 팩(600,5000), "대형", new 팩(1500,10000));
    static final long 기간 = 30L*86400000, 최대줄수 = 1_000_000; static final int 원당크레딧 = 10, 기록수 = 20, 대기수 = 5, 상품수 = 20; static final long 거래최소 = 2, 거래최대 = 100_000; static final String 운영 = "운영";
    static final int 전액일 = 7, 공제율 = 10; static final long 하루 = 86400000L, 보관 = 5L*365*하루;   // 환불 규정 (프론트 /refund/ 와 같은 값) · 결제 기록은 5년
    static final ZoneId 서울 = ZoneId.of("Asia/Seoul");
    static class 칸 { String 요금제="무료", 상태="", 달=""; long 끝=0, 수=0, 크레딧=0, 모의=0, 받음=0, 첫때=0; final TreeMap<Long,Long> 들어옴 = new TreeMap<>(); }   // 받음: 크레딧 가운데 다른 회원에게 받은 몫. 먼저 쓰고, 돈으로 환불되지 않는다
    static class 주문 { String 번호, 계좌, 종류, 대상, 상태; long 금액, 때, 승인때, 시작, 환불액, 환불몫, 신청때; boolean 모의; }
    private long 바꾼수, 바꾼원;   // 운영자가 매출로 바꾼 수수료 크레딧과 그 값. 크레딧은 없어지고, 돈은 손님이 살 때 이미 페이앱으로 들어와 있다
    static class 거래 { String 번호, 주는, 받는, 이름, 상태="끝"; long 값, 떼, 산몫, 때; boolean 모의, 요청; }
    static final int 거래기록 = 3000; static final long 되돌림 = 90L*하루;
    static class 줄 { String 계좌, 사유; long 변화, 잔액, 때; }
    private final Path 파일; final 크레딧사슬 사슬 = new 크레딧사슬(); private final Map<String,칸> 칸들 = new LinkedHashMap<>(); private final Map<String,주문> 주문들 = new LinkedHashMap<>(); private final List<줄> 줄들 = new ArrayList<>(); private final Map<String,상품> 상품들 = new LinkedHashMap<>(); private final Map<String,거래> 거래들 = new LinkedHashMap<>();
    LongSupplier 시계 = System::currentTimeMillis; String 운영계좌 = System.getenv("판정틀_운영계좌"); boolean 거래허가 = "1".equals(System.getenv("판정틀_거래허가"));

    public 구독장부(String 폴더) {
        파일 = Paths.get(폴더).resolve("구독.xml"); if (!Files.isRegularFile(파일)) { 사슬.켜짐 = true; return; }
        String x; try { x = Files.readString(파일); } catch (IOException e) { throw new UncheckedIOException(e); }
        for (String s : 저장소.조각(x,"구독칸")) { 칸 c = new 칸(); c.요금제=a(s,"요금제"); c.상태=a(s,"상태"); c.달=a(s,"달"); c.끝=l(s,"끝"); c.수=l(s,"수"); c.크레딧=l(s,"크레딧"); c.모의=l(s,"모의"); c.받음=l(s,"받음"); c.첫때=l(s,"첫때"); for (String d : a(s,"들어옴").split(",")) if (d.contains(":")) c.들어옴.put(Long.parseLong(d.split(":")[0]), Long.parseLong(d.split(":")[1])); 칸들.put(a(s,"계좌"), c); }
        for (String s : 저장소.조각(x,"구독주문")) { 주문 o = new 주문(); o.번호=a(s,"번호"); o.계좌=a(s,"계좌"); o.종류=a(s,"종류"); o.대상=a(s,"대상"); o.상태=a(s,"상태"); o.금액=l(s,"금액"); o.때=l(s,"때"); o.승인때=l(s,"승인때"); o.시작=l(s,"시작"); o.환불액=l(s,"환불액"); o.환불몫=l(s,"환불몫"); o.신청때=l(s,"신청때"); o.모의=a(s,"모의").equals("true"); 주문들.put(o.번호, o); }
        for (String s : 저장소.조각(x,"크레딧상품")) 상품들.put(a(s,"번호"), new 상품(a(s,"번호"), a(s,"계좌"), a(s,"이름"), l(s,"값")));
        for (String s : 저장소.조각(x,"수수료현금")) { 바꾼수=l(s,"수"); 바꾼원=l(s,"원"); }
        for (String s : 저장소.조각(x,"크레딧거래")) { 거래 t = new 거래(); t.번호=a(s,"번호"); t.주는=a(s,"주는"); t.받는=a(s,"받는"); t.이름=a(s,"이름"); t.상태=a(s,"상태"); t.값=l(s,"값"); t.떼=l(s,"떼"); t.산몫=l(s,"산몫"); t.때=l(s,"때"); t.모의=a(s,"모의").equals("true"); t.요청=a(s,"요청").equals("true"); 거래들.put(t.번호, t); }
        for (String s : 저장소.조각(x,"구독줄")) { 줄 z = new 줄(); z.계좌=a(s,"계좌"); z.사유=a(s,"사유"); z.변화=l(s,"변화"); z.잔액=l(s,"잔액"); z.때=l(s,"때"); 줄들.add(z); }
        사슬.읽기(x, 잔액들());
    }
    boolean 실제() { return 운영계좌 != null && !운영계좌.isBlank(); }
    private 칸 칸(String 계좌) {
        long 이제 = 시계.getAsLong(); 칸 c = 칸들.computeIfAbsent(계좌, k -> { 칸 z = new 칸(); z.첫때 = 이제; return z; }); String 달 = YearMonth.from(Instant.ofEpochMilli(이제).atZone(서울)).toString();
        if (!달.equals(c.달)) { c.달 = 달; c.수 = 0; } if (!c.요금제.equals("무료") && c.끝 <= 이제) { c.요금제 = "무료"; c.상태 = ""; c.끝 = 0; } return c;
    }
    private long 잔(칸 c) { return 실제() ? c.크레딧 : c.모의; }
    private void 더(String 계좌, 칸 c, long v, String 갈래, String 사유) {
        if (실제()) { 사슬.쌓기(계좌, 갈래, v); c.크레딧 += v; if (v > 0) c.들어옴.merge(시계.getAsLong()/하루, v, Long::sum); c.들어옴.headMap(시계.getAsLong()/하루 - 7).clear(); if (v < 0) c.받음 = Math.max(0, c.받음 + v); } else c.모의 += v; 줄 z = new 줄(); z.계좌=계좌; z.사유=사유+(실제()?"":" (모의)"); z.변화=v; z.잔액=잔(c); z.때=시계.getAsLong(); 줄들.add(z);
        int 셈 = 0; for (int i = 줄들.size()-1; i >= 0; i--) if (줄들.get(i).계좌.equals(계좌) && ++셈 > 기록수) 줄들.remove(i);
    }
    /** 산 크레딧에서만 빼거나 더한다 (환불 · 결제 취소). 받은 몫은 그대로 둔다. */
    private void 더산(String 계좌, 칸 c, long v, String 갈래, String 사유) { long 전 = c.받음; 더(계좌, c, v, 갈래, 사유); c.받음 = Math.min(전, c.크레딧); }
    /** 실행 한 번 — 되면 null, 아니면 까닭. */
    public synchronized String 실행(String 계좌, long 줄수, String 이름) {
        if (줄수 < 0 || 줄수 > 최대줄수) return "줄 수 오류"; 칸 c = 칸(계좌); int 한도 = 요금제들.get(c.요금제).월실행;
        if (c.수 >= 한도) { if (잔(c) < 1) return "이번 달 실행 "+한도+"회를 다 썼습니다. 크레딧이 1개 필요한데 잔액이 없습니다."; 더(계좌, c, -1, "사용", "실행: "+짧게(이름)); }
        c.수++; 저장(); return null;
    }
    /** {금액, 이름} 또는 null — 모르는 상품 */
    static Object[] 값매김(String 종류, String 대상) {
        if (대상 == null) return null;
        if ("크레딧".equals(종류) && 팩들.containsKey(대상)) return new Object[]{팩들.get(대상).가격, "판정틀 크레딧 "+팩들.get(대상).크레딧+"개"};
        if ("요금제".equals(종류) && 요금제들.containsKey(대상) && !대상.equals("무료")) return new Object[]{요금제들.get(대상).가격, "판정틀 "+대상+" 요금제 30일"};
        return null;
    }
    public synchronized void 주문(String 번호, String 계좌, String 종류, String 대상, long 금액) {
        long 이제 = 시계.getAsLong(); 주문들.values().removeIf(o -> { boolean 낡음 = o.상태.equals("대기") && 이제-o.때 > 86400000L || !o.상태.equals("대기") && 이제-o.때 > (o.모의 ? 180L*하루 : 보관); if (낡음 && 산크레딧(o)) 사슬.옛충전 += 팩들.get(o.대상).크레딧; return 낡음; });
        List<주문> 대기 = 주문들.values().stream().filter(o -> o.계좌.equals(계좌) && o.상태.equals("대기")).toList(); if (대기.size() >= 대기수) 주문들.remove(대기.get(0).번호);
        주문 o = new 주문(); o.번호=번호; o.계좌=계좌; o.종류=종류; o.대상=대상; o.금액=금액; o.상태="대기"; o.때=이제; o.모의=!실제(); 주문들.put(번호, o); 저장();
    }
    public synchronized String 모의승인(String 계좌, String 번호, long 금액) {
        if (실제()) return "결제는 페이앱에서 확인된 뒤 지급됩니다."; 주문 o = 번호==null? null : 주문들.get(번호);
        if (o == null || !o.계좌.equals(계좌) || !o.모의) return "주문을 찾을 수 없습니다."; if (!o.상태.equals("대기")) return "이미 처리된 주문입니다 ("+o.상태+").";
        if (금액 != o.금액) { o.상태 = "실패"; 저장(); return "결제 금액이 주문 금액과 다릅니다. 주문을 취소했습니다."; } 지급(o); return null;
    }
    /** 페이앱 통보가 확인된 주문의 새 상태를 반영한다. 같은 통보가 또 와도 한 번만. */
    public synchronized void 반영(String 번호, String 상태) {
        주문 o = 주문들.get(번호); if (o == null || o.모의 || o.종류.equals("수수료")) return;
        if (상태.equals("결제됨") && o.상태.equals("대기")) 지급(o);
        else if ((상태.equals("취소됨") || 상태.equals("일부취소")) && o.상태.equals("완료")) { 칸 c = 칸(o.계좌);
            if (o.종류.equals("크레딧")) { long 뺌 = Math.min(c.크레딧, 팩들.get(o.대상).크레딧); if (뺌 > 0) 더산(o.계좌, c, -뺌, "결제취소", "결제 취소: "+o.대상+" 팩"); } else if (c.요금제.equals(o.대상)) { c.끝 -= 기간; }
            o.상태 = "취소"; 저장(); }
        else if ((상태.equals("취소됨") || 상태.equals("일부취소")) && o.상태.equals("환불요청")) { o.상태 = "환불됨"; 저장(); }   // 몫은 신청할 때 이미 거뒀다
        else if (상태.equals("취소됨") && o.상태.equals("대기")) { o.상태 = "취소"; 저장(); }
    }
    // ── 환불: 신청하면 남은 몫을 먼저 거두고, 운영자가 페이앱에서 취소하면 통보로 끝난다. 현금 출금이 아니라 낸 사람에게 낸 돈을 돌려주는 것 ──
    record 환불셈(long 액, long 몫) {}
    private static LocalDate 날(long 때) { return Instant.ofEpochMilli(때).atZone(서울).toLocalDate(); }
    private static long 산때(주문 o) { return o.승인때 > 0 ? o.승인때 : o.때; }
    /** 돌려줄 돈과 거둘 몫. 크레딧은 남은 개수, 요금제는 남은 날. 7일이 지나면 10% 를 뺀다. 없으면 0. */
    private 환불셈 환불셈(주문 o) {
        if (o.모의 || !o.상태.equals("완료") || o.종류.equals("수수료")) return new 환불셈(0,0);
        long 이제 = 시계.getAsLong(), 몫, 온; boolean 전 = !날(이제).isAfter(날(산때(o)).plusDays(전액일)); 칸 c = 칸(o.계좌);
        if (o.종류.equals("크레딧")) { 온 = 팩들.get(o.대상).크레딧; long 뒤 = 0; boolean 지남 = false; for (주문 p : 주문들.values()) { if (p == o) { 지남 = true; continue; } if (!p.모의 && p.계좌.equals(o.계좌) && p.종류.equals("크레딧") && p.상태.equals("완료") && (산때(p) > 산때(o) || 산때(p) == 산때(o) && 지남)) 뒤 += 팩들.get(p.대상).크레딧; } 몫 = Math.min(온, Math.max(0, c.크레딧 - c.받음 - 뒤)); }   // 먼저 산 것부터 쓴 것으로 본다
        else { 온 = 30; long 시작 = o.시작 > 0 ? o.시작 : 산때(o), 지난 = 이제 < 시작 ? 0 : (이제-시작)/하루+1; boolean 안씀 = 전 && c.수 <= 요금제들.get("무료").월실행; 몫 = 안씀 ? 온 : Math.max(0, 온-지난); }
        long 액 = o.금액*몫/온; return new 환불셈(전 ? 액 : 액*(100-공제율)/100, 몫);
    }
    private boolean 나중것있음(주문 o) { return o.종류.equals("요금제") && 주문들.values().stream().anyMatch(p -> p != o && !p.모의 && p.계좌.equals(o.계좌) && p.종류.equals("요금제") && p.상태.equals("완료") && p.시작 > o.시작); }
    private long 되돌릴기간(주문 o) { long 끝 = (o.시작 > 0 ? o.시작 : 산때(o)) + 기간; return Math.max(0, 끝 - Math.max(시계.getAsLong(), o.시작)); }
    public synchronized String 환불신청(String 계좌, String 번호, long 본액) {
        if (장부멈춤()) return 멈춘말; 주문 o = 번호 == null ? null : 주문들.get(번호); if (o == null || !o.계좌.equals(계좌) || o.모의 || o.종류.equals("수수료") || !o.상태.equals("완료")) return "환불을 신청할 수 없는 결제입니다."; if (나중것있음(o)) return "나중에 산 요금제부터 신청해 주세요.";
        환불셈 v = 환불셈(o); if (v.액 < 1) return "남은 것이 없어 환불할 금액이 없습니다."; if (v.액 != 본액) return "환불 금액이 바뀌었습니다. 새로 확인해 주세요."; 칸 c = 칸(계좌);
        if (o.종류.equals("크레딧")) { o.환불몫 = v.몫; 더산(계좌, c, -v.몫, "환불", "환불 신청: "+o.대상+" 팩"); } else { o.환불몫 = c.요금제.equals(o.대상) ? 되돌릴기간(o) : 0; c.끝 -= o.환불몫; }
        o.환불액 = v.액; o.신청때 = 시계.getAsLong(); o.상태 = "환불요청"; 저장(); return null;
    }
    public synchronized String 환불취소(String 계좌, String 번호) {
        주문 o = 번호 == null ? null : 주문들.get(번호); if (o == null || !o.계좌.equals(계좌) || !o.상태.equals("환불요청")) return "취소할 환불 신청이 없습니다."; 칸 c = 칸(계좌);
        if (o.종류.equals("크레딧")) 더(계좌, c, o.환불몫, "환불", "환불 신청 취소: "+o.대상+" 팩"); else if (o.환불몫 > 0) { if (c.요금제.equals("무료")) { c.요금제 = o.대상; c.상태 = "활성"; c.끝 = 시계.getAsLong(); } if (c.요금제.equals(o.대상)) c.끝 += o.환불몫; }
        o.상태 = "완료"; o.환불액 = 0; o.환불몫 = 0; o.신청때 = 0; 저장(); return null;
    }
    /** 페이앱에서 취소할 수 없어 운영자가 따로 송금했을 때만 쓴다. 페이앱 취소는 통보가 알아서 끝낸다. */
    public synchronized String 환불완료(String 계좌, String 번호) { 주문 o = 번호 == null ? null : 주문들.get(번호); if (!실제() || !계좌.equals(운영계좌) || o == null || !o.상태.equals("환불요청")) return "처리할 수 없는 환불입니다."; o.상태 = "환불됨"; 저장(); return null; }
    private static String 이름(주문 o) { return o.종류.equals("크레딧") ? "크레딧 "+팩들.get(o.대상).크레딧+"개" : o.대상+" 요금제 30일"; }
    private String 결제글(String 계좌) {
        List<주문> l = new ArrayList<>(주문들.values()); Collections.reverse(l); StringJoiner j = new StringJoiner(","), k = new StringJoiner(",");
        l.stream().filter(o -> !o.모의 && o.계좌.equals(계좌) && !o.종류.equals("수수료") && !o.상태.equals("대기")).limit(30).forEach(o -> j.add(제이슨.쓰기("주문번호",o.번호,"이름",이름(o),"금액",o.금액,"상태",o.상태,"때",산때(o),"환불액",o.상태.equals("완료")? (나중것있음(o)?0:환불셈(o).액) : o.환불액)));
        if (실제() && 계좌.equals(운영계좌)) l.stream().filter(o -> o.상태.equals("환불요청")).forEach(o -> k.add(제이슨.쓰기("주문번호",o.번호,"이름",이름(o),"금액",o.금액,"환불액",o.환불액,"결제때",산때(o),"신청때",o.신청때)));
        return (실제() && 계좌.equals(운영계좌) ? 수수료글() : "")+"\"결제들\":["+j+"],\"운영자\":"+(실제() && 계좌.equals(운영계좌))+",\"환불요청들\":["+k+"]";
    }
    // ── 판매 수수료: 판매액의 1% 를 판매자의 크레딧에서. 대금은 만지지 않는다. 운영자 자신과 모의일 때는 없다 ──
    static long 수수료(long 가격) { return Math.max(1, (가격 + 100*원당크레딧 - 1) / (100*원당크레딧)); }
    public synchronized boolean 팔수있나(String 판매자, long 가격) { return !실제() || 판매자.equals(운영계좌) || 칸(판매자).크레딧 >= 수수료(가격); }
    public synchronized void 판매반영(String 번호, String 판매자, long 가격, String 상태) {
        if (!실제() || 판매자.equals(운영계좌)) return; 주문 o = 주문들.get(번호);
        if (상태.equals("결제됨") && o == null) { 칸 c = 칸(판매자); long 뺌 = Math.min(c.크레딧, 수수료(가격)); if (뺌 > 0) 더(판매자, c, -뺌, "판매수수료", "판매 수수료 1%"); o = new 주문(); o.번호=번호; o.계좌=판매자; o.종류="수수료"; o.대상=""; o.금액=뺌; o.상태="완료"; o.때=시계.getAsLong(); 주문들.put(번호, o); 저장(); }
        else if (상태.equals("취소됨") && o != null && o.종류.equals("수수료") && o.상태.equals("완료")) { if (o.금액 > 0) 더(판매자, 칸(판매자), o.금액, "판매수수료", "판매 취소: 수수료 돌려줌"); o.상태 = "취소"; 저장(); }
    }
    private void 지급(주문 o) {
        칸 c = 칸(o.계좌); o.상태 = "완료"; o.승인때 = 시계.getAsLong();
        if (o.종류.equals("크레딧")) 더(o.계좌, c, 팩들.get(o.대상).크레딧, "충전", "충전: "+o.대상+" 팩"); else { boolean 이음 = c.요금제.equals(o.대상); o.시작 = 이음 ? c.끝 : o.승인때; c.끝 = (이음 ? c.끝 : 시계.getAsLong()) + 기간; c.요금제 = o.대상; c.상태 = "활성"; }
        저장();
    }
    public synchronized String 해지(String 계좌, boolean 취소) { 칸 c = 칸(계좌); if (!c.상태.equals(취소?"해지예정":"활성")) return 취소?"해지 예정인 구독이 없습니다.":"구독 중이 아닙니다."; c.상태 = 취소?"활성":"해지예정"; 저장(); return null; }
    // ── 크레딧 거래: 낸 만큼 나가고, 1%(최소 1)는 운영자, 나머지는 받는 사람. 새로 생기거나 사라지는 크레딧은 없다 ──
    boolean 거래됨() { return (!실제() || 거래허가) && !장부멈춤(); }
    // ── 장부 확인: 사슬과 합계가 어긋나면 크레딧이 사람 사이로 옮겨 가거나 돈으로 나가는 일을 멈춘다. 충전과 실행은 그대로 ──
    synchronized boolean 장부멈춤() { return 실제() && !사슬.어긋남.isEmpty(); }
    String 닫힌까닭() { return 장부멈춤() ? 멈춘말 : "크레딧 거래는 아직 열리지 않았습니다."; } static final String 멈춘말 = "장부를 확인하는 중이라 크레딧 거래와 환불을 잠시 멈췄습니다.";
    private Map<String,long[]> 잔액들() { Map<String,long[]> m = new HashMap<>(); 칸들.forEach((k,c) -> m.put(k, new long[]{c.크레딧, c.받음})); return m; }
    private void 떼넣기(long 떼, String 갈래) { 칸 우 = 칸(운영); if (실제()) { 사슬.쌓기(운영, 갈래, 떼); 우.크레딧 += 떼; } else 우.모의 += 떼; }
    private static boolean 산크레딧(주문 o) { return !o.모의 && o.종류.equals("크레딧") && o.승인때 > 0; }
    private long 산합() { return 주문들.values().stream().filter(구독장부::산크레딧).mapToLong(o -> 팩들.get(o.대상).크레딧).sum(); }
    /** 사슬이 없던 장부면 지금부터 잇는다. 맡은: 경매장이 맡고 있는 실제 크레딧. */
    synchronized void 사슬잇기(long 맡은) { if (!사슬.켜짐) { 사슬.시작(잔액들(), 맡은, 산합(), 시계.getAsLong(), "처음"); 저장(); } for (무결성.점검 p : 장부점검(맡은)) if (!p.참 && 사슬.어긋남.isEmpty()) 사슬.어긋남 = p.질문; }
    synchronized void 사슬새기준(long 맡은) { 사슬.시작(잔액들(), 맡은, 산합(), 시계.getAsLong(), "소유자 확인"); 저장(); }
    /** 네 가지를 처음부터 다시 계산한다. 근거에는 금액을 쓰지 않는다 (누구나 본다). */
    synchronized List<무결성.점검> 장부점검(long 맡은) {
        String 말 = 사슬.살핌(잔액들()); long 온 = 칸들.values().stream().mapToLong(c -> c.크레딧).sum(), 판 = 산합() + 사슬.옛충전; boolean 음수 = 칸들.values().stream().anyMatch(c -> c.크레딧 < 0 || c.받음 < 0 || c.받음 > c.크레딧);
        return List.of(무결성.점검("기록이 이어짐", "크레딧이 움직일 때마다 앞 기록의 해시를 다음 기록에 넣는다", 말 == null && 사슬.어긋남.isEmpty(), 말 != null ? 말 : !사슬.어긋남.isEmpty() ? 사슬.어긋남 : 사슬.끝번호()+"번까지 이어짐, 잔액이 마지막 기록과 같음"),
            무결성.점검("크레딧이 저절로 생기거나 없어지지 않음", "판 것 − 쓴 것 − 환불한 것 = 회원들이 가진 것 + 맡아 둔 것", 온 == 사슬.모두() && 사슬.합("이동") == 0 && 맡은 == -사슬.합("맡김"), 온 != 사슬.모두() ? "가진 크레딧의 합이 기록과 다름" : 맡은 != -사슬.합("맡김") ? "맡아 둔 크레딧이 기록과 다름" : 사슬.합("이동") != 0 ? "주고받은 합이 0 이 아님" : "합계가 맞음"),
            무결성.점검("충전이 결제와 맞음", "지급한 크레딧 = 결제가 확인된 주문의 크레딧", 판 == 사슬.합("충전"), 판 == 사슬.합("충전") ? "결제된 주문과 같음" : "결제된 주문과 다름"),
            무결성.점검("마이너스 잔액이 없음", "모든 회원의 크레딧 ≥ 0", !음수, 음수 ? "0 보다 작은 잔액이 있음" : "없음"));
    }
    /** 관리 화면에만 — 금액까지. */
    synchronized String 장부셈(long 맡은) { StringJoiner j = new StringJoiner(",","{","}"); for (String k : 크레딧사슬.갈래들) j.add("\""+k+"\":"+사슬.합(k)); return "{\"멈춤\":"+장부멈춤()+",\"번호\":"+사슬.끝번호()+",\"해시\":\""+사슬.끝해시()+"\",\"가진\":"+칸들.values().stream().mapToLong(c -> c.크레딧).sum()+",\"맡은\":"+맡은+",\"합\":"+j+",\"항목\":"+무결성.글(장부점검(맡은))+"}"; }
    static long 거래수수료(long 값) { return Math.max(1, (값 + 99) / 100); }
    // ── 수수료를 현금 매출로: 크레딧을 없애면 그만큼은 더 해 줄 일이 없는 돈이 된다. 새로 송금되는 돈은 없다 ──
    /** 크레딧 값을 원으로 — 지금까지 실제로 판 크레딧의 평균 값. 판 적이 없으면 0. */
    private long 원으로(long 값) { long 원 = 0, 수 = 0; for (주문 o : 주문들.values()) if (!o.모의 && o.종류.equals("크레딧") && o.상태.equals("완료")) { 원 += o.금액; 수 += 팩들.get(o.대상).크레딧; } return 수 == 0 ? 0 : 값*원/수; }
    public synchronized String 수수료현금(String 계좌, long 값, long 본원) {
        if (!실제() || !계좌.equals(운영계좌)) return "운영자만 할 수 있습니다."; if (장부멈춤()) return 멈춘말; 칸 c = 칸(운영); if (값 < 1 || 값 > c.크레딧) return "바꿀 수 있는 것은 "+c.크레딧+" 크레딧까지입니다."; long 원 = 원으로(값); if (원 < 1) return "아직 판 크레딧이 없어 값을 정할 수 없습니다."; if (원 != 본원) return "값이 바뀌었습니다. 다시 확인하세요.";
        더(운영, c, -값, "매출전환", "수수료를 매출로 바꿈: "+원+"원"); 바꾼수 += 값; 바꾼원 += 원; 저장(); return null;
    }
    /** 거래가 환불돼 수수료를 돌려줄 때 — 이미 매출로 바꿔 모자라면 바꾼 것을 그만큼 되돌린다. 회원의 환불이 막히지 않게. */
    private boolean 떼있나(long 떼) { 칸 우 = 칸(운영); long 모자람 = 떼 - 잔(우); if (모자람 <= 0) return true; if (!실제() || 모자람 > 바꾼수) return false; 바꾼원 -= 바꾼원*모자람/바꾼수; 바꾼수 -= 모자람; 더(운영, 우, 모자람, "매출전환", "거래 환불: 바꾼 수수료 되돌림"); return true; }
    private String 수수료글() { 칸 c = 칸(운영); return "\"수수료\":"+제이슨.쓰기("쌓인",c.크레딧,"원",원으로(c.크레딧),"바꾼",바꾼수,"바꾼원",바꾼원)+","; }
    /** 관리 화면의 셈 — 실제 돈만. 판돈은 환불한 것을 뺀 값, 도는크레딧은 회원들이 가진 것. */
    synchronized String 운영셈() {
        long 판 = 0, 돌려 = 0, 건 = 0, 기다림 = 0, 돎 = 0; StringJoiner j = new StringJoiner(","); List<주문> l = new ArrayList<>(주문들.values()); Collections.reverse(l); int n = 0;
        for (주문 o : l) { if (o.모의 || o.종류.equals("수수료")) continue; if (o.상태.equals("대기")) { 기다림++; } else { 판 += o.금액; 건++; if (o.상태.equals("환불됨") || o.상태.equals("취소")) 돌려 += o.환불액 > 0 ? o.환불액 : o.금액; } if (n++ < 20) j.add(제이슨.쓰기("이름",이름(o),"금액",o.금액,"상태",o.상태,"때",o.때)); }
        for (var e : 칸들.entrySet()) if (!e.getKey().equals(운영)) 돎 += e.getValue().크레딧;
        return "\"판돈\":"+(판-돌려)+",\"결제수\":"+건+",\"대기수\":"+기다림+",\"도는크레딧\":"+돎+",\"주문들\":["+j+"]";
    }
    synchronized long 가진크레딧(String 계좌) { 칸 c = 칸들.get(계좌); return c == null ? 0 : 잔(c); }
    synchronized long 바꾼수수료() { return 바꾼수; }
    synchronized long 쌓인수수료() { 칸 c = 칸들.get(운영); return c == null ? 0 : 잔(c); }
    private String 이체(String 주는, String 받는, long 값, String 뜻, String 번호) {
        if (!거래됨()) return 닫힌까닭(); if (값 < 거래최소 || 값 > 거래최대) return "크레딧은 "+거래최소+"개에서 "+거래최대+"개까지 보낼 수 있습니다."; if (주는.equals(받는) || 받는.equals(운영)) return "자기 자신에게는 보낼 수 없습니다.";
        칸 c = 칸(주는); if (잔(c) < 값) return "크레딧이 모자랍니다 (잔액 "+잔(c)+")."; long 떼 = 거래수수료(값);
        long 산몫 = 실제() ? Math.max(0, 값 - c.받음) : 값; 칸 r = 칸(받는);
        더(주는, c, -값, "이동", 뜻+" 보냄"); 더(받는, r, 값-떼, "이동", 뜻+" 받음 (수수료 "+떼+" 뺌)"); if (실제()) r.받음 += 값-떼;
        거래적기(번호, 주는, 받는, 뜻, 값, 떼, 산몫);
        떼넣기(떼, "이동"); 저장(); return null;
    }
    /** 번호가 없으면 응원 — 환불은 안 되지만 수상한 흐름을 볼 때는 센다. */
    private void 거래적기(String 번호, String 주는, String 받는, String 뜻, long 값, long 떼, long 산몫) {
        거래 t = new 거래(); t.번호 = 번호 != null ? 번호 : "e-"+Long.toHexString(System.nanoTime())+거래들.size(); if (번호 == null) t.상태 = "응원"; t.주는=주는; t.받는=받는; t.이름=짧게(뜻); t.값=값; t.떼=떼; t.산몫=산몫; t.때=시계.getAsLong(); t.모의=!실제();
        거래들.put(t.번호, t); 거래들.values().removeIf(o -> t.때-o.때 > 365L*하루); while (거래들.size() > 거래기록) 거래들.remove(거래들.keySet().iterator().next());
    }
    // ── 경매장이 쓰는 일: 맡기고, 돌려주고, 넘긴다. 맡은 크레딧은 경매장이 세고 여기서는 빠져 있다 ──
    synchronized long 잔액(String 계좌) { return 잔(칸(계좌)); }
    synchronized long 첫때(String 계좌) { 칸 c = 칸들.get(계좌); return c == null ? 시계.getAsLong() : c.첫때; }
    synchronized long 최근충전(String 계좌) { long 부터 = 시계.getAsLong()-하루; return 주문들.values().stream().filter(o -> !o.모의 && o.계좌.equals(계좌) && o.종류.equals("크레딧") && o.상태.equals("완료") && 산때(o) > 부터).mapToLong(o -> 팩들.get(o.대상).크레딧).sum(); }
    /** 들어온 지 그만큼 지난 크레딧. 요즘 들어온 것은 쓰지 않은 것으로 보고 뺀다. */
    synchronized long 묵은(String 계좌, long 날) { 칸 c = 칸(계좌); long 새 = c.들어옴.tailMap(시계.getAsLong()/하루 - 날, true).values().stream().mapToLong(v -> v).sum(); return Math.max(0, c.크레딧 - 새); }
    synchronized List<수상탐지.흐름> 흐름들() { return 거래들.values().stream().filter(t -> t.모의 != 실제() && !t.상태.equals("환불됨")).map(t -> new 수상탐지.흐름(t.주는, t.받는, t.값, t.때)).toList(); }
    /** 맡긴 것 가운데 돈 주고 산 몫. 모자라면 -1. */
    synchronized long 맡기기(String 계좌, long 값, String 뜻) { 칸 c = 칸(계좌); if (값 < 1 || 잔(c) < 값) return -1; long 산몫 = 실제() ? Math.max(0, 값 - c.받음) : 값; 더(계좌, c, -값, "맡김", 뜻); 저장(); return 산몫; }
    synchronized void 풀기(String 계좌, long 값, long 산몫, String 뜻) { 칸 c = 칸(계좌); long 날 = 시계.getAsLong()/하루; 더(계좌, c, 값, "맡김", 뜻); if (실제()) { c.받음 += 값-산몫; c.들어옴.merge(날, -값, Long::sum); if (c.들어옴.get(날) <= 0) c.들어옴.remove(날); } 저장(); }
    synchronized void 넘기기(String 주는, String 받는, long 값, long 산몫, String 뜻, String 번호, boolean 환불되나) {
        long 떼 = 거래수수료(값); 칸 r = 칸(받는); 더(받는, r, 값-떼, "맡김", 뜻+" 받음 (수수료 "+떼+" 뺌)"); if (실제()) r.받음 += 값-떼; 떼넣기(떼, "맡김");
        거래적기(번호, 주는, 받는, 뜻, 값, 떼, 산몫); if (!환불되나) 거래들.get(번호).상태 = "현금"; 저장();
    }
    /** 현금 거래의 결제가 취소됐을 때 — 받은 쪽이 확인한 뒤에만 부른다. */
    synchronized String 거두기(String 받은, String 준, long 값, long 산몫, String 뜻, String 번호) {
        long 떼 = 거래수수료(값), 순 = 값-떼; 칸 r = 칸(받은), c = 칸(준); if (잔(r) < 순) return "돌려줄 크레딧이 모자랍니다 (필요 "+순+", 잔액 "+잔(r)+")."; if (!떼있나(떼)) return "지금은 돌려줄 수 없습니다.";
        더(받은, r, -순, "이동", 뜻); 떼넣기(-떼, "이동"); 더(준, c, 값, "이동", 뜻); if (실제()) c.받음 += 값-산몫; 거래 t = 거래들.get(번호); if (t != null) t.상태 = "환불됨"; 저장(); return null;
    }
    private static String 들어옴글(칸 c) { StringJoiner j = new StringJoiner(","); c.들어옴.forEach((d,v) -> j.add(d+":"+v)); return j.toString(); }
    public synchronized String 보내기(String 주는, String 받는, long 값, String 번호) { return 이체(주는, 받는, 값, "크레딧", 번호); }
    // ── 회원끼리의 환불: 판 사람이 돌려주면 산 사람은 낸 만큼 그대로 받고, 운영자도 수수료를 돌려준다 ──
    private 거래 되돌릴(String 번호) { 거래 t = 번호 == null ? null : 거래들.get(번호); return t == null || !t.상태.equals("끝") || t.모의 == 실제() || 시계.getAsLong()-t.때 > 되돌림 ? null : t; }
    public synchronized String 돌려달라(String 계좌, String 번호) { 거래 t = 되돌릴(번호); if (t == null || !t.주는.equals(계좌)) return "환불을 요청할 수 없는 거래입니다."; if (t.요청) return "이미 요청했습니다."; t.요청 = true; 저장(); return null; }
    public synchronized String 돌려주기(String 계좌, String 번호) {
        if (장부멈춤()) return 멈춘말; 거래 t = 되돌릴(번호); if (t == null || !t.받는.equals(계좌)) return "돌려줄 수 없는 거래입니다."; 칸 r = 칸(계좌), c = 칸(t.주는); long 순 = t.값-t.떼;
        if (잔(r) < 순) return "돌려줄 크레딧이 모자랍니다 (필요 "+순+", 잔액 "+잔(r)+")."; if (!떼있나(t.떼)) return "지금은 돌려줄 수 없습니다.";
        더(계좌, r, -순, "이동", "환불해 줌: "+t.이름); 떼넣기(-t.떼, "이동"); 더(t.주는, c, t.값, "이동", "환불받음: "+t.이름); if (실제()) c.받음 += t.값-t.산몫; t.상태 = "환불됨"; 저장(); return null;
    }
    private String 거래글(String 계좌) {
        List<거래> l = new ArrayList<>(거래들.values()); Collections.reverse(l); StringJoiner j = new StringJoiner(",");
        l.stream().filter(t -> t.모의 != 실제() && !t.상태.equals("응원") && (t.주는.equals(계좌) || t.받는.equals(계좌))).limit(30).forEach(t -> { boolean 냄 = t.주는.equals(계좌); j.add(제이슨.쓰기("거래번호",t.번호,"이름",t.이름,"방향",냄?"보냄":"받음","값",냄?t.값:t.값-t.떼,"때",t.때,"상태",t.상태,"요청",t.요청,"되나",되돌릴(t.번호)!=null)); }); return "\"거래들\":["+j+"]";
    }
    public synchronized String 응원(String 주는, String 받는, long 값) { return 이체(주는, 받는, 값, "게시판 응원", null); }
    public synchronized String 요금제(String 계좌) { return 칸(계좌).요금제; }
    public synchronized String 출금(String 계좌, long 값) {
        if (실제()) return "현금 출금은 등록이 필요한 업무라 열지 않았습니다."; 칸 c = 칸(계좌); if (값 < 1 || 값 > 거래최대) return "출금할 크레딧을 확인하세요."; if (잔(c) < 값) return "크레딧이 모자랍니다 (잔액 "+잔(c)+").";
        더(계좌, c, -값, "사용", "출금 "+(값*원당크레딧)+"원"); 저장(); return null;
    }
    public synchronized 상품 올림(String 계좌, String 번호, String 이름, long 값) {
        if (!거래됨() || 이름 == null || 이름.isBlank() || 이름.length() > 60 || 이름.chars().anyMatch(ch -> ch < 32) || 값 < 거래최소 || 값 > 거래최대 || 상품들.values().stream().filter(p -> p.계좌.equals(계좌)).count() >= 상품수) return null;
        상품 p = new 상품(번호, 계좌, 이름.trim(), 값); 상품들.put(번호, p); 저장(); return p;
    }
    public synchronized 상품 상품보기(String 번호) { return 번호 == null ? null : 상품들.get(번호); }
    public synchronized boolean 내림(String 계좌, String 번호) { 상품 p = 상품보기(번호); if (p == null || !p.계좌.equals(계좌)) return false; 상품들.remove(번호); 저장(); return true; }
    public synchronized String 보기(String 계좌) {
        칸 c = 칸(계좌); 요금 h = 요금제들.get(c.요금제); StringJoiner g = new StringJoiner(","), 품 = new StringJoiner(","); for (상품 p : 상품들.values()) if (p.계좌.equals(계좌)) 품.add(제이슨.쓰기("상품번호",p.번호,"이름",p.이름,"값",p.값)); for (int i = 줄들.size()-1; i >= 0; i--) { 줄 z = 줄들.get(i); if (z.계좌.equals(계좌)) g.add(제이슨.쓰기("변화",z.변화,"잔액",z.잔액,"사유",z.사유,"때",z.때)); }
        return "{\"성공\":true,\"결제\":\""+(실제()?"페이앱":"모의")+"\",\"요금제\":\""+c.요금제+"\",\"한도\":{\"월실행\":"+h.월실행+"},\"거래\":"+거래됨()+",\"상품\":["+품+"],\"사용\":{\"실행\":"+c.수+"},\"크레딧\":"+잔(c)+",\"받은크레딧\":"+(실제()? c.받음 : 0)+","+거래글(계좌)+",\"구독\":"+(c.끝>0? 제이슨.쓰기("요금제",c.요금제,"상태",c.상태,"끝",c.끝) : "null")+","+결제글(계좌)+",\"기록\":["+g+"]}";
    }
    private static String 짧게(String s) { String t = s == null ? "" : s.replaceAll("[\\p{Cntrl}]", " "); return t.length() > 40 ? t.substring(0,40) : t; }
    private static String a(String s, String k) { return 저장소.attr(s, k); } private static long l(String s, String k) { return 저장소.롱(s, k); }
    private void 저장() {
        if (!사슬.켜짐) 사슬.시작(잔액들(), 0, 산합(), 시계.getAsLong(), "처음"); 사슬.맺기(잔액들(), 시계.getAsLong());
        StringBuilder b = new StringBuilder("<구독들>\n");
        칸들.forEach((k,c) -> 적음(b,"구독칸","계좌",k,"요금제",c.요금제,"상태",c.상태,"달",c.달,"끝",c.끝,"수",c.수,"크레딧",c.크레딧,"모의",c.모의,"받음",c.받음,"첫때",c.첫때,"들어옴",들어옴글(c)));
        적음(b,"수수료현금","수",바꾼수,"원",바꾼원); 사슬.적음(b);
        for (거래 t : 거래들.values()) 적음(b,"크레딧거래","번호",t.번호,"주는",t.주는,"받는",t.받는,"이름",t.이름,"상태",t.상태,"값",t.값,"떼",t.떼,"산몫",t.산몫,"때",t.때,"모의",t.모의,"요청",t.요청);
        for (주문 o : 주문들.values()) 적음(b,"구독주문","번호",o.번호,"계좌",o.계좌,"종류",o.종류,"대상",o.대상,"상태",o.상태,"금액",o.금액,"때",o.때,"승인때",o.승인때,"시작",o.시작,"환불액",o.환불액,"환불몫",o.환불몫,"신청때",o.신청때,"모의",o.모의);
        for (상품 p : 상품들.values()) 적음(b,"크레딧상품","번호",p.번호,"계좌",p.계좌,"이름",p.이름,"값",p.값);
        for (줄 z : 줄들) 적음(b,"구독줄","계좌",z.계좌,"사유",z.사유,"변화",z.변화,"잔액",z.잔액,"때",z.때);
        try { Files.writeString(파일, b.append("</구독들>\n")); } catch (IOException e) { throw new UncheckedIOException(e); }
    }
    static void 적음(StringBuilder b, String 태그, Object... kv) { b.append("  <").append(태그); for (int i=0;i<kv.length;i+=2) b.append(' ').append(kv[i]).append("=\"").append(저장소.esc(String.valueOf(kv[i+1]))).append('"'); b.append("/>\n"); }
}
