package com.pangjeong.finance;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.file.*;
import java.util.*;
/** 충전시험 — PG 충전: 주문 금액 대조, 한 번만 입금, PG 실패·응답 바꿔치기·끊김. 가짜 PG 로만 돈다. */
public class 충전시험 {
    static int ok=0, n=0;
    static void 검사(String t, boolean c){ n++; if(c) ok++; System.out.println((c?"[통과] ":"[실패] ")+t); }
    @SuppressWarnings("unchecked") static Map<String,Object> 값(은행.결과 r){ return (Map<String,Object>) r.값; }
    static String 답(String 상태, String 주문, long 금액){ return "{\"cashReceipts\":[{\"orderId\":\"가짜\",\"status\":\"X\"}],\"card\":{\"amount\":1,\"status\":\"X\"},\"status\":\""+상태+"\",\"orderId\":\""+주문+"\",\"totalAmount\":"+금액+",\"currency\":\"KRW\",\"orderName\":\"a\\\"b\"}"; }
    public static void main(String[] a) throws Exception {
        String 폴더 = Files.createTempDirectory("충전").toString();
        은행 은 = new 은행(new 저장소(폴더));
        은.승인기 = null;
        String 갑 = (String) 값(은.개설("시험용비번-1234")).get("토큰"), 을 = (String) 값(은.개설("시험용비번-5678")).get("토큰");
        검사("PG 열쇠가 없으면 주문 안 됨", !은.충전주문(갑, 1000).성공);
        int[] 부름 = {0}; String[] 말 = {null};
        은.승인기 = (키, 주문, 금액) -> { 부름[0]++; return 말[0]; };
        검사("로그인 없이 주문 안 됨", !은.충전주문(null, 1000).성공);
        검사("금액 한도 밖 거부", !은.충전주문(갑, -1).성공 && !은.충전주문(갑, 충전원장.최소-1).성공 && !은.충전주문(갑, 충전원장.최대+1).성공);
        String 주문 = (String) 값(은.충전주문(갑, 10000)).get("주문번호");
        검사("주문번호 꼴(6~64자)", 주문.matches("[A-Za-z0-9_-]{10,64}"));
        검사("금액이 다르면 PG 를 부르지도 않음", !은.충전승인(갑, "pk", 주문, 100).성공 && 부름[0]==0);
        검사("남의 주문 거부", !은.충전승인(을, "pk", 주문, 10000).성공 && 부름[0]==0);
        검사("없는 주문 거부", !은.충전승인(갑, "pk", "nope-nope-nope", 10000).성공 && 부름[0]==0);
        말[0] = "카드 거절";
        검사("PG 가 거절하면 잔액 그대로", !은.충전승인(갑, "pk", 주문, 10000).성공 && 은.보기(갑).잔("KRW")==0);
        말[0] = null;
        검사("거절 뒤 다시 하면 입금", 은.충전승인(갑, "pk", 주문, 10000).성공 && 은.보기(갑).잔("KRW")==10000);
        int 전 = 부름[0];
        검사("새로고침해도 한 번만 입금", 은.충전승인(갑, "pk", 주문, 10000).성공 && 은.보기(갑).잔("KRW")==10000 && 부름[0]==전);
        은행 은2 = new 은행(new 저장소(폴더)); 은2.승인기 = 은.승인기;
        검사("다시 띄워도 한 번만 입금", 은2.충전승인(갑, "pk", 주문, 10000).성공 && 은2.보기(갑).잔("KRW")==10000 && 부름[0]==전);
        for (int i=0;i<충전원장.열린한도;i++) 은.충전주문(을, 1000);
        검사("끝내지 않은 주문은 5개까지", !은.충전주문(을, 1000).성공 && 은.충전주문(갑, 1000).성공);

        // 토스승인 — 가짜 HTTP 서버로 요청 꼴과 응답 검사
        String[] 받음 = new String[4], 줄것 = {"", ""}; int[] 코드 = {200};
        HttpServer s = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        s.createContext("/", ex -> { boolean 승인 = ex.getRequestURI().getPath().equals("/v1/payments/confirm");
            if (승인) { 받음[0]=ex.getRequestHeaders().getFirst("Authorization"); 받음[1]=ex.getRequestHeaders().getFirst("Idempotency-Key"); 받음[2]=new String(ex.getRequestBody().readAllBytes(), "UTF-8"); }
            else 받음[3]=ex.getRequestURI().getRawPath();
            byte[] b = 줄것[승인?0:1].getBytes("UTF-8"); ex.sendResponseHeaders(승인?코드[0]:(b.length>0?200:404), b.length==0?-1:b.length); if(b.length>0) ex.getResponseBody().write(b); ex.close(); });
        s.start();
        토스승인 토 = new 토스승인("test_gsk_x", "http://127.0.0.1:"+s.getAddress().getPort());
        줄것[0] = 답("DONE", "ord-1", 5000);
        검사("승인됨", 토.승인("p/k\"1", "ord-1", 5000)==null);
        검사("Basic 인증(열쇠:)", ("Basic "+Base64.getEncoder().encodeToString("test_gsk_x:".getBytes())).equals(받음[0]));
        검사("멱등 열쇠 = 주문번호", "ord-1".equals(받음[1]));
        검사("보낸 몸", "{\"paymentKey\":\"p/k\\\"1\",\"orderId\":\"ord-1\",\"amount\":5000}".equals(받음[2]));
        줄것[0] = 답("DONE", "ord-1", 100); 검사("PG 금액이 다르면 거부", 토.승인("k", "ord-1", 5000)!=null);
        줄것[0] = 답("DONE", "ord-2", 5000); 검사("PG 주문이 다르면 거부", 토.승인("k", "ord-1", 5000)!=null);
        줄것[0] = 답("WAITING_FOR_DEPOSIT", "ord-1", 5000); 검사("가상계좌 입금 전이면 거부", 토.승인("k", "ord-1", 5000)!=null);
        코드[0] = 400; 줄것[0] = "{\"code\":\"REJECT_CARD_PAYMENT\",\"message\":\"한도 초과\"}";
        검사("거절 사유를 전함", String.valueOf(토.승인("k", "ord-1", 5000)).contains("한도 초과"));
        줄것[0] = "{\"code\":\"ALREADY_PROCESSED_PAYMENT\",\"message\":\"이미\"}"; 줄것[1] = 답("DONE", "ord-1", 5000);
        검사("이미 승인된 결제는 조회해서 인정", 토.승인("a/b", "ord-1", 5000)==null && "/v1/payments/a%2Fb".equals(받음[3]));
        코드[0] = 500; 줄것[1] = ""; 검사("PG 장애면 입금하지 않음", 토.승인("k", "ord-1", 5000)!=null);
        s.stop(0); 검사("연결이 안 되면 입금하지 않음", 토.승인("k", "ord-1", 5000)!=null);
        검사("열쇠 꼴이 아니면 꺼짐", 토스승인.환경(Map.of("판정틀_토스_시크릿키","엉뚱"))==null && 토스승인.환경(Map.of())==null);
        System.out.println("== "+ok+"/"+n+" 통과 =="); System.exit(ok==n?0:1);
    }
}
