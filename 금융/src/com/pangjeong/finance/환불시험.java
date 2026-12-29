package com.pangjeong.finance;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.file.*;
import java.util.*;
/** 환불시험 — 카드 환불, 토스 쪽 취소 맞추기, 발행 한도, 실거래 때 닫히는 것. 가짜 PG 로만 돈다. */
public class 환불시험 {
    static int ok=0, n=0;
    static void 검사(String t, boolean c){ n++; if(c) ok++; System.out.println((c?"[통과] ":"[실패] ")+t); }
    @SuppressWarnings("unchecked") static Map<String,Object> 값(은행.결과 r){ return (Map<String,Object>) r.값; }
    /** 멱등 열쇠를 지키는 가짜 PG */
    static class 가짜 implements 결제대행 {
        final Map<String,Long> 취소됨 = new HashMap<>(), 답 = new HashMap<>(); int 취소부름 = 0; boolean 조회고장, 응답끊김; String 거절;
        public String 승인(String k, String o, long v){ return null; }
        public long 취소액(String k, String o, long v){ return 조회고장 ? -1 : 취소됨.getOrDefault(k, 0L); }
        public 취소답 취소(String k, String o, long 총, long v, String 멱등){ 취소부름++;
            if (거절 != null) return new 취소답(취소됨.getOrDefault(k, 0L), 거절);
            if (!답.containsKey(멱등)) { 취소됨.merge(k, v, Long::sum); 답.put(멱등, 취소됨.get(k)); }
            return 응답끊김 ? new 취소답(-1, "끊김") : new 취소답(답.get(멱등), null); }
    }
    static String 충전(은행 은, String 토큰, String 키, long v){ String o=(String) 값(은.충전주문(토큰, v)).get("주문번호"); 은.충전승인(토큰, 키, o, v); return o; }
    public static void main(String[] a) throws Exception {
        String 폴더 = Files.createTempDirectory("환불").toString();
        은행 은 = new 은행(new 저장소(폴더)); 가짜 pg = new 가짜(); 은.승인기 = pg;
        String 갑 = (String) 값(은.개설("시험용비번-1234")).get("토큰"), 을 = (String) 값(은.개설("시험용비번-5678")).get("토큰");
        String 주문 = 충전(은, 갑, "k1", 10000);
        검사("부분 환불 → 잔액 줄고 카드 취소", 은.환불(갑, 주문, 3000, "r1").성공 && 은.보기(갑).잔("KRW")==7000 && pg.취소됨.get("k1")==3000);
        검사("남은 금액 넘는 환불 거부", !은.환불(갑, 주문, 7001, "r2").성공 && !은.환불(갑, 주문, 0, "r2").성공 && !은.환불(갑, 주문, -5, "r2").성공 && pg.취소부름==1);
        검사("남의 주문 환불 거부", !은.환불(을, 주문, 100, "r2").성공 && pg.취소부름==1);
        은.현금결제(갑, "KRW", "KRW", 6000, false);
        검사("이미 쓴 돈은 환불 안 됨", !은.환불(갑, 주문, 7000, "r3").성공 && pg.취소부름==1);
        pg.거절 = "취소 기간 지남"; long 전 = 은.보기(갑).잔("KRW");
        검사("PG 가 거절하면 잔액 그대로", !은.환불(갑, 주문, 100, "r4").성공 && 은.보기(갑).잔("KRW")==전); pg.거절 = null;
        pg.조회고장 = true; int 부 = pg.취소부름;
        검사("조회가 안 되면 취소를 부르지 않음", !은.환불(갑, 주문, 100, "r5").성공 && pg.취소부름==부); pg.조회고장 = false;
        // 취소는 됐는데 응답이 끊긴 경우: 다시 눌러도 두 번 나가지 않는다
        pg.응답끊김 = true; 은.환불(갑, 주문, 200, "r6"); pg.응답끊김 = false; 부 = pg.취소부름;
        검사("끊긴 환불을 다시 누르면 맞추기만", 은.환불(갑, 주문, 200, "r7").성공 && pg.취소부름==부 && pg.취소됨.get("k1")==3200 && 은.보기(갑).잔("KRW")==전-200);
        // 웹훅이 먼저 저장해 요청을 다시 처리하는 경우: 같은 요청이면 한 번만
        충전원장.주문 o = 은.충전.찾기(주문, 은.누구(갑)); long 잔 = 은.보기(갑).잔("KRW");
        은.환불(갑, 주문, 50, "r8"); 은.환불(갑, 주문, 50, "r8");
        검사("같은 요청을 다시 처리해도 한 번만 환불", pg.취소됨.get("k1")==3250 && 은.보기(갑).잔("KRW")==잔-50 && o.취소액==3250);

        String 주문2 = 충전(은, 을, "k2", 5000); pg.취소됨.put("k2", 5000L);
        String 훅 = "{\"eventType\":\"PAYMENT_STATUS_CHANGED\",\"data\":{\"orderId\":\""+주문2+"\",\"status\":\"CANCELED\"}}";
        pg.조회고장 = true; 검사("웹훅: 조회 실패면 다시 보내라고 함", !은.웹훅(훅) && 은.보기(을).잔("KRW")==5000); pg.조회고장 = false;
        검사("웹훅: 토스에서 취소하면 잔액도 줄어듦", 은.웹훅(훅) && 은.보기(을).잔("KRW")==0);
        검사("웹훅: 두 번 와도 한 번만", 은.웹훅(훅) && 은.보기(을).잔("KRW")==0);
        String 주문3 = 충전(은, 을, "k3", 5000);
        검사("웹훅: 가짜 취소 알림은 조회로 걸러짐", 은.웹훅(훅.replace(주문2, 주문3)) && 은.보기(을).잔("KRW")==5000 && 은.웹훅("엉뚱") && 은.웹훅(null));
        은.현금결제(을, "KRW", "KRW", 4000, false); pg.취소됨.put("k3", 5000L); 은.웹훅(훅.replace(주문2, 주문3));
        검사("쓴 뒤 취소되면 빚(음수)으로 남고 결제가 막힘", 은.보기(을).잔("KRW")==-4040 && !은.현금결제(을, "KRW", "KRW", 100, false).성공);
        은행 은2 = new 은행(new 저장소(폴더));
        검사("다시 띄워도 취소액 유지", 은2.충전.찾기(주문, 은2.누구(갑)).취소액==3250 && 은2.보기(을).잔("KRW")==-4040);
        검사("내역에 남은 환불액", 은.충전내역(갑).contains("\"환불가능\":" + Math.min(10000-3250, 은.보기(갑).잔("KRW"))));

        String 병 = (String) 값(은.개설("시험용비번-9999")).get("토큰"); 충전(은, 병, "k4", 발행한도.계좌);
        검사("1인 50만 원 넘는 충전 거부", 은.보기(병).잔("KRW")==500_000 && !은.충전주문(병, 100).성공);
        String 정 = (String) 값(은.개설("시험용비번-0000")).get("토큰");
        String 열1 = (String) 값(은.충전주문(정, 300_000)).get("주문번호"), 열2 = (String) 값(은.충전주문(정, 300_000)).get("주문번호");
        은.충전승인(정, "k5", 열1, 300_000);
        검사("주문을 여러 개 열어도 승인 때 다시 막음", !은.충전승인(정, "k6", 열2, 300_000).성공 && 은.보기(정).잔("KRW")==300_000);
        검사("전체 잔액·연간 한도", 발행한도.까닭(0, 100, 발행한도.전체, 0)!=null && 발행한도.까닭(0, 100, 0, 발행한도.연간)!=null && 발행한도.까닭(0, 100, 0, 0)==null);
        검사("한도가 등록 면제 기준(30억 · 500억)보다 작음", 발행한도.전체 < 3_000_000_000L && 발행한도.연간 < 50_000_000_000L);

        검사("원화 출금은 환불로 안내", !은.웹출금(정, "KRW", 100).성공 && 은.보기(정).잔("KRW")==300_000);
        은.실거래 = true;
        검사("실거래: 외상·외화 결제·출금 닫힘", !은.크레딧결제(정, "KRW", 5000).성공 && !은.현금결제(정, "KRW", "USD", 10, false).성공 && !은.웹출금(정, "CHF", 1).성공);
        검사("실거래: 원화 결제는 됨", 은.현금결제(정, "KRW", "KRW", 1000, false).성공);

        // 토스승인 취소 — 가짜 HTTP
        String[] 받음 = new String[3], 줄것 = {"", ""}; int[] 코드 = {200};
        HttpServer s = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        s.createContext("/", ex -> { boolean 취 = ex.getRequestMethod().equals("POST"); if (취) { 받음[0]=ex.getRequestURI().getRawPath(); 받음[1]=ex.getRequestHeaders().getFirst("Idempotency-Key"); 받음[2]=new String(ex.getRequestBody().readAllBytes(), "UTF-8"); }
            byte[] b = 줄것[취?0:1].getBytes("UTF-8"); ex.sendResponseHeaders(취?코드[0]:200, b.length); ex.getResponseBody().write(b); ex.close(); });
        s.start(); 토스승인 토 = new 토스승인("test_sk_x", "http://127.0.0.1:"+s.getAddress().getPort());
        줄것[0] = "{\"orderId\":\"o\",\"totalAmount\":5000,\"balanceAmount\":4000,\"cancels\":[{\"cancelAmount\":1000}]}";
        결제대행.취소답 r = 토.취소("a/b", "o", 5000, 1000, "멱1".hashCode()+"");
        검사("토스 취소 요청 꼴", r.취소액()==1000 && r.까닭()==null && "/v1/payments/a%2Fb/cancel".equals(받음[0]) && 받음[1]!=null && 받음[2].contains("\"cancelAmount\":1000"));
        코드[0] = 403; 줄것[0] = "{\"code\":\"NOT_CANCELABLE_PAYMENT\",\"message\":\"취소 불가\"}"; 줄것[1] = "{\"orderId\":\"o\",\"totalAmount\":5000,\"balanceAmount\":5000}";
        r = 토.취소("k", "o", 5000, 1000, "m"); 검사("취소 거절이면 까닭과 실제 취소액 0", r.취소액()==0 && r.까닭().contains("취소 불가"));
        줄것[1] = "{\"orderId\":\"다름\",\"totalAmount\":5000,\"balanceAmount\":0}"; 검사("다른 주문의 답은 안 믿음", 토.취소액("k", "o", 5000)==-1);
        s.stop(0);
        System.out.println("== "+ok+"/"+n+" 통과 =="); System.exit(ok==n?0:1);
    }
}
