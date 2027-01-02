package com.pangjeong.finance;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
/** 경매장 — "크레딧 몇 개 ↔ 무엇". 둘 다 수락하면 크레딧을 맡아 두고, 받았다고 해야 넘긴다.
 *  경매: 값을 가장 높게 부른 사람의 크레딧만 맡고, 밀린 사람에게는 바로 돌려준다.
 *  물건: 크레딧 ↔ 물건이나 도움.  현금: 크레딧 ↔ 원. 원은 산 사람이 판 사람의 페이앱으로 바로 내고 이 서버는 만지지 않는다.
 *  맡은 크레딧은 여기 '값' 에 있고, 옮기는 일은 모두 구독장부가 한다. */
public class 경매장 {
    static final long 하루 = 86400000L, 자동 = 14*하루, 예약 = 30*60000L, 막판 = 5*60000L, 보관 = 365*하루;
    static final int 열린한도 = 10, 최대날 = 7, 올림율 = 5, 모두한도 = 2000, 목록수 = 50, 글길이 = 100, 말길이 = 500;
    static final long 묵힘날 = 7, 하루한도 = 3000, 싼값 = 5, 비싼값 = 10;   // 현금: 들어온 지 7일 지난 크레딧만, 하루 3,000개, 1크레딧에 5~10원
    static final Set<String> 맡음 = Set.of("열림","맡김","보류","분쟁","결제중"), 끝남 = Set.of("완료","되돌림","내림");
    static class 건 { String 번호, 종류, 올린, 주는="", 받는="", 대신, 상태="열림", 까닭="", 통과="", 주문="", 주는말="", 받는말=""; long 값, 원, 산몫, 때, 맡긴때, 보낸때, 끝때, 점수, AI, 마감, 즉시, 입찰; boolean 모의, 맡았나; }
    static class 표 { String 주문, 건, 사는, 상태="대기"; long 때; }

    private final Path 파일; private final 구독장부 장부; private final 직판 직판;
    private final Map<String,건> 건들 = new LinkedHashMap<>(); private final Map<String,표> 표들 = new LinkedHashMap<>(); private final Map<String,String[]> 망들 = new HashMap<>();
    boolean 현금허가 = "1".equals(System.getenv("판정틀_현금거래"));

    public 경매장(String 폴더, 구독장부 장부, 직판 직판) {
        파일 = Paths.get(폴더).resolve("경매장.xml"); this.장부 = 장부; this.직판 = 직판; if (!Files.isRegularFile(파일)) return;
        String x; try { x = Files.readString(파일); } catch (IOException e) { throw new UncheckedIOException(e); }
        for (String s : 저장소.조각(x,"건")) { 건 k = new 건(); k.번호=a(s,"번호"); k.종류=a(s,"종류"); k.올린=a(s,"올린"); k.주는=a(s,"주는"); k.받는=a(s,"받는"); k.대신=a(s,"대신"); k.상태=a(s,"상태"); k.까닭=a(s,"까닭"); k.통과=a(s,"통과"); k.주문=a(s,"주문"); k.주는말=a(s,"주는말"); k.받는말=a(s,"받는말"); k.값=l(s,"값"); k.원=l(s,"원"); k.산몫=l(s,"산몫"); k.때=l(s,"때"); k.맡긴때=l(s,"맡긴때"); k.보낸때=l(s,"보낸때"); k.끝때=l(s,"끝때"); k.점수=l(s,"점수"); k.AI=l(s,"AI"); k.마감=l(s,"마감"); k.즉시=l(s,"즉시"); k.입찰=l(s,"입찰"); k.모의=a(s,"모의").equals("true"); k.맡았나=a(s,"맡았나").equals("true"); 건들.put(k.번호, k); }
        for (String s : 저장소.조각(x,"표")) { 표 t = new 표(); t.주문=a(s,"주문"); t.건=a(s,"건"); t.사는=a(s,"사는"); t.상태=a(s,"상태"); t.때=l(s,"때"); 표들.put(t.주문, t); }
        for (String s : 저장소.조각(x,"망")) 망들.put(a(s,"계좌"), new String[]{a(s,"지문"), a(s,"때")});
    }
    private long 이제() { return 장부.시계.getAsLong(); }
    boolean 현금됨() { return 장부.실제() && 장부.거래됨() && 현금허가; }

    // ── 살핌: 거래 기록과 지금 맡아 둔 것을 모아 수상탐지에 넘긴다 ──
    /** 거래할 때의 접속 주소를 바꾼 값으로 남긴다. 두 계좌를 한 사람이 쓰는지 가리는 데만. */
    public synchronized void 망적기(String 계좌, String 주소) { if (계좌 == null || 주소 == null || 주소.isBlank()) return; long 이제 = 이제(); 망들.values().removeIf(v -> 이제 - Long.parseLong(v[1]) > 30*하루); 망들.put(계좌, new String[]{은행.sha256(("거래망|"+주소).getBytes(StandardCharsets.UTF_8)).substring(0,24), ""+이제}); 저장(); }
    public synchronized 수상탐지.판정 살핌(String 주는, String 받는, long 값, long 원) { return 살핌(주는, 받는, 값, 원, null); }
    /** 뺄것 = 지금 살피는 건 — 자기 입찰을 다시 부를 때 앞 입찰을 다른 거래로 세지 않는다. */
    private 수상탐지.판정 살핌(String 주는, String 받는, long 값, long 원, 건 뺄것) {
        List<수상탐지.흐름> l = new ArrayList<>(장부.흐름들()); for (건 k : 건들.values()) if (k != 뺄것 && k.모의 != 장부.실제() && k.맡았나 && !k.주는.isEmpty() && !k.받는.isEmpty()) l.add(new 수상탐지.흐름(k.주는, k.받는, k.값, k.맡긴때));
        String[] x = 망들.get(주는), y = 망들.get(받는);
        return 수상탐지.보기(l, new 수상탐지.후보(주는, 받는, 값, 원, 이제(), 장부.첫때(주는), 장부.첫때(받는), 장부.최근충전(주는), x != null && y != null && x[0].equals(y[0])));
    }
    /** 건 번호와 상대로 살핀다. 볼 수 없으면 null. */
    public synchronized 수상탐지.판정 살핌(String 나, String 번호) { 건 k = 찾기(번호); if (k == null || k.올린.equals(나) || !k.상태.equals("열림")) return null; boolean 내가줌 = k.주는.isEmpty() || k.마감 > 0; return 살핌(내가줌 ? 나 : k.주는, 내가줌 ? k.받는 : 나, k.값, k.원, k); }

    // ── 올리기 · 수락 ──
    /** {번호, 까닭} */
    public synchronized String[] 올리기(String 나, String 번호, String 종류, boolean 내가줌, long 값, long 원, String 대신, long 날, long 즉시) {
        if (!장부.거래됨()) return 안됨(장부.닫힌까닭()); if (값 < 구독장부.거래최소 || 값 > 구독장부.거래최대) return 안됨("크레딧은 "+구독장부.거래최소+"개에서 "+구독장부.거래최대+"개까지입니다.");
        치움(); if (건들.values().stream().filter(k -> k.올린.equals(나) && k.상태.equals("열림")).count() >= 열린한도 || 건들.size() >= 모두한도) return 안됨("올려 둔 물건이 너무 많습니다."); 건 k = new 건(); k.종류 = 종류;
        if ("현금".equals(종류)) {
            if (!현금됨()) return 안됨("현금 거래은 아직 열리지 않았습니다."); if (!직판.연결됨(나)) return 안됨("현금을 받으려면 직접 판매 화면에서 내 페이앱을 먼저 연결하세요.");
            if (원 < 값*싼값 || 원 > 값*비싼값 || 원 < 직판.최소 || 원 > 직판.최대) return 안됨("값은 1크레딧에 "+싼값+"~"+비싼값+"원, 모두 "+직판.최소+"원부터입니다.");
            if (장부.묵은(나, 묵힘날) < 값) return 안됨("들어온 지 "+묵힘날+"일이 지난 크레딧만 현금으로 팔 수 있습니다 (지금 "+장부.묵은(나, 묵힘날)+"개)."); if (오늘(나, true) + 값 > 하루한도) return 안됨("현금 거래은 하루 "+하루한도+"개까지입니다.");
            k.주는 = 나; k.원 = 원; k.대신 = 원+"원"; k.산몫 = 장부.맡기기(나, 값, "경매장에 맡김"); if (k.산몫 < 0) return 안됨("크레딧이 모자랍니다."); k.맡았나 = true;
        } else if ("물건".equals(종류)) {
            if (대신 == null || 대신.isBlank() || 대신.length() > 글길이 || 대신.chars().anyMatch(c -> c < 32)) return 안됨("무엇과 바꿀지 "+글길이+"자 안으로 적으세요."); k.대신 = 대신.trim(); if (내가줌) k.주는 = 나; else k.받는 = 나;
            if (날 != 0) { if (내가줌 || 날 < 0 || 날 > 최대날) return 안됨("경매는 1일에서 "+최대날+"일까지입니다."); if (즉시 != 0 && (즉시 <= 값 || 즉시 > 구독장부.거래최대)) return 안됨("바로 사는 값은 시작 값보다 높아야 합니다."); k.마감 = 이제() + 날*하루; k.즉시 = 즉시; }
            if (내가줌 && 장부.잔액(나) < 값) return 안됨("크레딧이 모자랍니다 (잔액 "+장부.잔액(나)+").");
        } else return 안됨("물건이나 현금 가운데 고르세요.");
        k.번호 = 번호; k.올린 = 나; k.값 = 값; k.때 = 이제(); k.모의 = !장부.실제(); 건들.put(번호, k); 저장(); return new String[]{번호, null};
    }
    /** 물건 경매장 수락 — 이때 크레딧을 맡는다. 위험하면 맡은 채 멈춘다. */
    public synchronized String 수락(String 나, String 번호, int AI) {
        if (장부.장부멈춤()) return 구독장부.멈춘말; 건 k = 찾기(번호); if (k == null || !k.상태.equals("열림") || !k.종류.equals("물건") || k.마감 > 0) return "거래할 수 없는 물건입니다."; if (k.올린.equals(나)) return "내가 올린 것은 수락할 수 없습니다."; if (!장부.거래됨()) return 장부.닫힌까닭();
        String 주 = k.주는.isEmpty() ? 나 : k.주는, 받 = k.받는.isEmpty() ? 나 : k.받는; return 맡기(k, 주, 받, AI, true);
    }
    static long 다음값(건 k) { return k.입찰 == 0 ? k.값 : k.값 + Math.max(1, (k.값*올림율 + 99)/100); }
    /** 입찰 — 부른 값을 맡고, 앞사람 것은 돌려준다. 바로 사는 값에 닿으면 그 자리에서 끝난다. 끝나기 5분 안의 입찰은 5분을 늘린다. */
    public synchronized String 입찰(String 나, String 번호, long 값, int AI) {
        if (장부.장부멈춤()) return 구독장부.멈춘말; 건 k = 찾기(번호); if (k == null || !k.상태.equals("열림") || k.마감 == 0) return "입찰할 수 없는 물건입니다."; if (k.올린.equals(나)) return "내가 올린 것에는 입찰할 수 없습니다."; if (!장부.거래됨()) return 장부.닫힌까닭();
        if (k.즉시 > 0 && 값 >= k.즉시) 값 = k.즉시; long 적어도 = 다음값(k); if (값 != k.즉시 && 값 < 적어도 || 값 > 구독장부.거래최대) return "지금은 "+적어도+" 크레딧부터 부를 수 있습니다.";
        String[] x = 망들.get(나), y = 망들.get(k.올린); if (장부.실제() && x != null && y != null && x[0].equals(y[0])) return "판 사람과 같은 인터넷에서는 입찰할 수 없습니다.";
        수상탐지.판정 p = 살핌(나, k.받는, 값, 0, k); if (장부.실제() && p.위험(AI)) return "평소와 다른 움직임이라 입찰을 막았습니다. 문의해 주세요.";
        boolean 나였나 = k.맡았나 && k.주는.equals(나); if (장부.잔액(나) + (나였나 ? k.값 : 0) < 값) return "크레딧이 모자랍니다 (잔액 "+장부.잔액(나)+").";
        if (k.맡았나) 장부.풀기(k.주는, k.값, k.산몫, 나였나 ? "입찰 다시 부름" : "다른 사람이 더 높게 부름"); k.산몫 = 장부.맡기기(나, 값, "입찰: "+k.대신); k.맡았나 = true; k.주는 = 나; k.값 = 값; k.입찰++; k.맡긴때 = 이제(); 적기(k, p, AI);
        if (값 == k.즉시) k.상태 = "맡김"; else k.마감 = Math.max(k.마감, 이제() + 막판); 저장(); return null;
    }
    private void 마감처리(건 k) { if (!k.상태.equals("열림") || k.마감 == 0 || 이제() < k.마감) return; if (k.맡았나) { k.상태 = "맡김"; k.맡긴때 = 이제(); 저장(); } else 물림(k, "내림"); }
    /** 올려 둔 상품을 살 때 — 판 사람은 올리면서 이미 수락한 것이다. */
    public synchronized String 바로(String 사는, String 파는, String 이름, long 값, String 번호, int AI) {
        if (!장부.거래됨()) return 장부.닫힌까닭(); if (사는.equals(파는)) return "내 상품은 살 수 없습니다."; 치움(); if (건들.size() >= 모두한도) return "지금은 거래를 받을 수 없습니다.";
        건 k = new 건(); k.번호 = 번호; k.종류 = "물건"; k.올린 = 파는; k.받는 = 파는; k.대신 = 이름; k.값 = 값; k.때 = 이제(); k.모의 = !장부.실제(); String 말 = 맡기(k, 사는, 파는, AI, false); if (말 == null) { 건들.put(번호, k); 저장(); } return 말;
    }
    private String 맡기(건 k, String 주, String 받, int AI, boolean 적나) {
        수상탐지.판정 p = 살핌(주, 받, k.값, 0); long 산몫 = 장부.맡기기(주, k.값, "경매장에 맡김: "+k.대신); if (산몫 < 0) return "크레딧을 낼 쪽의 잔액이 모자랍니다.";
        k.주는 = 주; k.받는 = 받; k.산몫 = 산몫; k.맡았나 = true; k.맡긴때 = 이제(); 적기(k, p, AI); k.상태 = 장부.실제() && p.위험(AI) ? "보류" : "맡김"; if (적나) 저장(); return null;
    }
    public synchronized boolean 멈췄나(String 번호) { 건 k = 건들.get(번호); return k != null && k.상태.equals("보류"); }
    private static void 적기(건 k, 수상탐지.판정 p, int AI) { k.점수 = p.점수(); k.AI = p.물어볼까() ? AI : 0; k.까닭 = String.join(", ", p.까닭()); }

    // ── 두 사람이 하는 일 ──
    public synchronized String 하기(String 나, String 번호, String 일) {
        건 k = 찾기(번호); if (k == null || 일 == null) return "없는 물건입니다."; boolean 줌 = 나.equals(k.주는), 받 = 나.equals(k.받는), 물건 = k.종류.equals("물건");
        switch (일) {
            case "내리기": 예약풀기(k); if (k.마감 > 0 && k.맡았나) return "입찰이 있어 내릴 수 없습니다."; if (!나.equals(k.올린) || !k.상태.equals("열림")) return k.상태.equals("결제중") ? "지금 결제하는 사람이 있습니다. 30분 뒤에 다시 하세요." : "내릴 수 없습니다."; 물림(k, "내림"); return null;
            case "보냈음": if (!물건 || !받 || !k.상태.equals("맡김") || k.보낸때 > 0) return "할 수 없습니다."; k.보낸때 = 이제(); 저장(); return null;
            case "받음": if (!물건 || !줌 || !Set.of("맡김","분쟁").contains(k.상태)) return "할 수 없습니다."; return 넘김(k);
            case "문제": if (!물건 || !줌 || !k.상태.equals("맡김")) return "할 수 없습니다."; k.상태 = "분쟁"; 저장(); return null;
            case "취소": if (!물건 || !줌 || !k.상태.equals("맡김") || k.보낸때 > 0 || 이제() - k.맡긴때 < 자동) return "상대가 14일 동안 보내지 않았을 때 취소할 수 있습니다."; 물림(k, "되돌림"); return null;
            case "돌려주기": if (!물건 || !받 || !Set.of("맡김","분쟁","보류").contains(k.상태)) return "할 수 없습니다."; 물림(k, "되돌림"); return null;
            case "환불받음": if (물건 || !받 || !k.상태.equals("취소확인")) return "할 수 없습니다."; return 거둠(k);
            default: return "모르는 일입니다.";
        }
    }
    /** 두 사람만 보는 말 — 링크나 받을 방법. 다툼이 나면 운영자도 본다. 다시 쓰면 바뀐다. */
    public synchronized String 말하기(String 나, String 번호, String 말) {
        건 k = 찾기(번호); if (k == null || !k.종류.equals("물건") || !Set.of("맡김","보류","분쟁").contains(k.상태) || !나.equals(k.주는) && !나.equals(k.받는)) return "말을 남길 수 없는 거래입니다."; if (말 == null || 말.isBlank() || 말.length() > 말길이 || 말.chars().anyMatch(c -> c < 32 && c != 10)) return 말길이+"자 안으로 적으세요.";
        if (나.equals(k.주는)) k.주는말 = 말.trim(); else k.받는말 = 말.trim(); 저장(); return null;
    }
    /** 운영자 — 멈춘 것과 다툼을 가린다. 통과 · 넘김 · 되돌림 */
    public synchronized String 판단(String 나, String 번호, String 결정) {
        if (!나.equals(장부.운영계좌)) return "운영자만 할 수 있습니다."; 건 k = 찾기(번호); if (k == null || 결정 == null) return "없는 물건입니다."; boolean 물건 = k.종류.equals("물건");
        if (결정.equals("통과") && k.상태.equals("보류")) { if (물건) k.상태 = "맡김"; else { k.상태 = "열림"; k.통과 = k.받는; k.받는 = ""; } 저장(); return null; }
        if (결정.equals("넘김") && k.상태.equals("분쟁")) return 넘김(k);
        if (결정.equals("넘김") && k.상태.equals("취소확인")) { k.상태 = "완료"; 저장(); return null; }   // 취소 통보가 거짓이었다: 산 사람이 그대로 갖는다
        if (결정.equals("되돌림") && k.상태.equals("취소확인")) return 거둠(k);
        if (결정.equals("되돌림") && Set.of("열림","보류","분쟁","맡김").contains(k.상태)) { 물림(k, "되돌림"); return null; }
        return "지금은 할 수 없습니다.";
    }
    private String 넘김(건 k) { 장부.넘기기(k.주는, k.받는, k.값, k.산몫, "경매장: "+k.대신, "t-"+k.번호, k.종류.equals("물건")); k.맡았나 = false; k.상태 = "완료"; k.끝때 = 이제(); 저장(); return null; }
    private void 물림(건 k, String 상태) { if (k.맡았나) 장부.풀기(k.주는, k.값, k.산몫, "경매장에서 돌아옴"); k.맡았나 = false; k.상태 = 상태; k.끝때 = 이제(); 저장(); }

    // ── 현금: 판 사람의 페이앱으로 결제를 만들고, 진짜 통보가 와야 크레딧이 넘어간다 ──
    /** {결제주소, 까닭} */
    public synchronized String[] 현금주문(String 나, String 번호, String 전화, String 뿌리, int AI) {
        건 k = 찾기(번호); if (k == null || !k.종류.equals("현금")) return 안됨("없는 물건입니다."); if (!현금됨()) return 안됨("현금 거래은 아직 열리지 않았습니다."); 예약풀기(k);
        if (!k.상태.equals("열림")) return 안됨(k.상태.equals("결제중") ? "다른 사람이 결제하고 있습니다. 30분 뒤에 다시 보세요." : "살 수 없는 물건입니다."); if (k.주는.equals(나)) return 안됨("내가 올린 것은 살 수 없습니다."); if (오늘(나, false) + k.값 > 하루한도) return 안됨("현금 거래은 하루 "+하루한도+"개까지입니다.");
        if (!나.equals(k.통과)) { 수상탐지.판정 p = 살핌(k.주는, 나, k.값, k.원, k); 적기(k, p, AI); if (p.위험(AI)) { k.상태 = "보류"; k.받는 = 나; k.맡긴때 = 이제(); 저장(); return 안됨("확인이 필요한 거래라 결제를 멈췄습니다. 운영자가 확인한 뒤 다시 결제할 수 있습니다. 돈은 나가지 않았습니다."); } }
        직판.답 r = 직판.경매주문(k.주는, k.번호, "크레딧 "+k.값+"개", k.원, 전화, 뿌리, System.currentTimeMillis()); if (r.까닭() != null) return 안됨(r.까닭());
        표 t = new 표(); t.주문 = r.번호(); t.건 = k.번호; t.사는 = 나; t.때 = 이제(); 표들.put(t.주문, t); k.상태 = "결제중"; k.받는 = 나; k.주문 = t.주문; k.맡긴때 = t.때; 저장(); return new String[]{r.주소(), null};
    }
    /** 페이앱 통보. 판 사람은 자기 열쇠를 알아 취소 통보를 꾸밀 수 있으므로, 취소만으로는 산 사람의 크레딧을 거두지 않는다. */
    public synchronized void 반영(String 주문, String 상태) {
        표 t = 표들.get(주문); 건 k = t == null ? null : 건들.get(t.건); if (k == null) return;
        if (상태.equals("결제됨") && t.상태.equals("대기")) { boolean 줄수있나 = k.맡았나 && (k.상태.equals("열림") || k.상태.equals("결제중") && k.주문.equals(주문)); t.상태 = 줄수있나 ? "결제됨" : "환불필요"; if (줄수있나) { k.받는 = t.사는; k.주문 = 주문; k.맡긴때 = 이제(); 넘김(k); } else 저장(); }
        else if (상태.equals("취소됨") || 상태.equals("일부취소")) { if (t.상태.equals("환불필요") || t.상태.equals("대기")) { t.상태 = "취소"; if (k.상태.equals("결제중") && k.주문.equals(주문)) 열기(k); 저장(); } else if (t.상태.equals("결제됨") && k.상태.equals("완료") && k.주문.equals(주문)) { t.상태 = "취소"; k.상태 = "취소확인"; 저장(); } }
    }
    private String 거둠(건 k) { String 말 = 장부.거두기(k.받는, k.주는, k.값, k.산몫, "결제 취소: 크레딧 "+k.값+"개", "t-"+k.번호); if (말 != null) return 말; k.상태 = "되돌림"; k.끝때 = 이제(); 저장(); return null; }
    private void 열기(건 k) { k.상태 = "열림"; k.받는 = ""; k.주문 = ""; }
    private void 예약풀기(건 k) { if (k.상태.equals("결제중") && 이제() - k.맡긴때 > 예약) { 열기(k); 저장(); } }
    private long 오늘(String 나, boolean 팜) { long 부터 = 이제() - 하루; return 건들.values().stream().filter(k -> k.종류.equals("현금") && !Set.of("내림","되돌림","보류").contains(k.상태) && (팜 ? 나.equals(k.주는) && k.때 > 부터 : 나.equals(k.받는) && k.맡긴때 > 부터)).mapToLong(k -> k.값).sum(); }

    // ── 보기 ──
    private 건 찾기(String 번호) { 건 k = 번호 == null ? null : 건들.get(번호); if (k == null || k.모의 == 장부.실제()) return null; 마감처리(k); 자동완료(k); return k; }
    /** 보냈다고 한 뒤 14일 동안 말이 없으면 받은 것으로 본다. */
    private void 자동완료(건 k) { if (k.상태.equals("맡김") && k.보낸때 > 0 && 이제() - k.보낸때 >= 자동) 넘김(k); }
    private void 치움() { long 이제 = 이제(); 건들.values().removeIf(k -> 끝남.contains(k.상태) && !k.맡았나 && 이제 - Math.max(k.끝때, k.때) > 보관); if (건들.size() >= 모두한도) 건들.values().removeIf(k -> 끝남.contains(k.상태) && !k.맡았나 && 이제 - Math.max(k.끝때, k.때) > 90*하루); 표들.values().removeIf(t -> !건들.containsKey(t.건) || t.상태.equals("대기") && 이제 - t.때 > 2*하루); }
    public synchronized String 보기(String 나, String 번호) {
        for (건 k : new ArrayList<>(건들.values())) if (k.모의 != 장부.실제()) { 마감처리(k); 자동완료(k); 예약풀기(k); }
        boolean 운영 = 장부.실제() && 나.equals(장부.운영계좌); List<건> l = new ArrayList<>(건들.values()); Collections.reverse(l); l.removeIf(k -> k.모의 == 장부.실제()); StringJoiner 열 = new StringJoiner(","), 내 = new StringJoiner(","), 살 = new StringJoiner(","), 물 = new StringJoiner(","); int n = 0, m = 0;
        for (건 k : l) { boolean 끼임 = 나.equals(k.주는) || 나.equals(k.받는) || 나.equals(k.올린); if (k.상태.equals("열림") && !끼임 && (n++ < 목록수 || k.번호.equals(번호))) 열.add(글(k, 나, 운영)); if (끼임 && (m++ < 목록수 || 맡음.contains(k.상태))) 내.add(글(k, 나, 운영)); if (운영 && Set.of("보류","분쟁","취소확인").contains(k.상태)) 살.add(글(k, 나, true)); }
        for (표 t : 표들.values()) if (t.상태.equals("환불필요")) { 건 k = 건들.get(t.건); if (k != null && (나.equals(t.사는) || 나.equals(k.주는))) 물.add(제이슨.쓰기("크레딧",k.값,"원",k.원,"때",t.때,"내가낸돈",나.equals(t.사는))); }
        return "{\"성공\":true,\"거래\":"+장부.거래됨()+",\"현금\":"+현금됨()+",\"페이앱\":"+직판.연결됨(나)+",\"묵은\":"+장부.묵은(나, 묵힘날)+",\"운영자\":"+운영+",\"열린\":["+열+"],\"내것\":["+내+"],\"살필\":["+살+"],\"물릴\":["+물+"]}";
    }
    /** 상대의 계좌번호는 넣지 않는다. 점수와 까닭은 운영자에게만. */
    private String 글(건 k, String 나, boolean 운영) {
        String g = 제이슨.쓰기("번호",k.번호,"종류",k.종류,"값",k.값,"원",k.원,"떼",구독장부.거래수수료(k.값),"마감",k.마감,"즉시",k.즉시,"입찰",k.입찰,"다음값",다음값(k),"대신",k.대신,"상태",k.상태,"때",k.때,"보낸때",k.보낸때,"맡긴때",k.맡긴때,"내가올림",나.equals(k.올린),"나",나.equals(k.주는)?"줌":나.equals(k.받는)?"받음":"","올린쪽",k.마감==0 && k.올린.equals(k.주는)?"줌":"받음","취소됨",k.보낸때==0 && k.맡긴때>0 && 이제()-k.맡긴때>=자동);
        if (운영 || 나.equals(k.주는) || 나.equals(k.받는)) g = g.substring(0, g.length()-1)+","+제이슨.쓰기("주는말",k.주는말,"받는말",k.받는말).substring(1);
        return !운영 ? g : g.substring(0, g.length()-1)+","+제이슨.쓰기("점수",k.점수,"AI",k.AI,"까닭",k.까닭).substring(1);
    }
    synchronized long 살필수() { return 건들.values().stream().filter(k -> k.모의 != 장부.실제() && Set.of("보류","분쟁","취소확인").contains(k.상태)).count(); }
    /** 결제 방식과 상관없이, 맡고 있는 실제 크레딧 — 장부 확인이 쓴다. */
    synchronized long 맡은진짜() { return 건들.values().stream().filter(k -> k.맡았나 && !k.모의).mapToLong(k -> k.값).sum(); }
    /** 맡아 둔 크레딧의 합 — 시험이 새거나 불어난 것이 없는지 볼 때 쓴다. */
    synchronized long 맡은합() { return 건들.values().stream().filter(k -> k.맡았나 && k.모의 != 장부.실제()).mapToLong(k -> k.값).sum(); }
    private static String[] 안됨(String 말) { return new String[]{null, 말}; }
    private static String a(String s, String k) { return 저장소.attr(s, k); } private static long l(String s, String k) { return 저장소.롱(s, k); }
    private void 저장() {
        StringBuilder b = new StringBuilder("<경매장>\n");
        for (건 k : 건들.values()) 적음(b,"건","번호",k.번호,"종류",k.종류,"올린",k.올린,"주는",k.주는,"받는",k.받는,"대신",k.대신,"상태",k.상태,"까닭",k.까닭,"통과",k.통과,"주문",k.주문,"주는말",k.주는말,"받는말",k.받는말,"값",k.값,"원",k.원,"산몫",k.산몫,"때",k.때,"맡긴때",k.맡긴때,"보낸때",k.보낸때,"끝때",k.끝때,"점수",k.점수,"AI",k.AI,"마감",k.마감,"즉시",k.즉시,"입찰",k.입찰,"모의",k.모의,"맡았나",k.맡았나);
        for (표 t : 표들.values()) 적음(b,"표","주문",t.주문,"건",t.건,"사는",t.사는,"상태",t.상태,"때",t.때);
        망들.forEach((k,v) -> 적음(b,"망","계좌",k,"지문",v[0],"때",v[1]));
        try { Files.writeString(파일, b.append("</경매장>\n")); } catch (IOException e) { throw new UncheckedIOException(e); }
    }
    private static void 적음(StringBuilder b, String 태그, Object... kv) { b.append("  <").append(태그); for (int i=0;i<kv.length;i+=2) b.append(' ').append(kv[i]).append("=\"").append(저장소.esc(String.valueOf(kv[i+1]))).append('"'); b.append("/>\n"); }
}
