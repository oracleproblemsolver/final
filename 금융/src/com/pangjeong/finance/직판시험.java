package com.pangjeong.finance;
import com.sun.net.httpserver.HttpServer;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
/** 직판시험 — 판매자 등록, 상품, 주문, 페이앱 통보 검증. 가짜 페이앱으로만 돈다. */
public class 직판시험 {
    static int ok=0, n=0;
    static void 검사(String t, boolean c){ n++; if(c) ok++; System.out.println((c?"[통과] ":"[실패] ")+t); }
    @SuppressWarnings("unchecked") static Map<String,Object> 값(은행.결과 r){ return (Map<String,Object>) r.값; }
    static String 통보(String... kv){ StringBuilder b=new StringBuilder(); for(int i=0;i<kv.length;i+=2) b.append(i>0?"&":"").append(kv[i]).append('=').append(URLEncoder.encode(kv[i+1], StandardCharsets.UTF_8)); return b.toString(); }
    static String 답(String 주문, String 상태, String 번호, String 가격, String 값){ return 통보("userid","seller1","linkkey","K+/=1","linkval",값,"var1",주문,"mul_no",번호,"price",가격,"pay_state",상태); }
    public static void main(String[] a) throws Exception {
        String 폴더 = Files.createTempDirectory("직판").toString();
        은행 은 = new 은행(new 저장소(폴더)); int[] 부름 = {0}; String[] 막힘 = {null};
        은.직판.요청기 = (아이디, 이름, 가격, 전화, 주문, 뿌리) -> { 부름[0]++; return 막힘[0]!=null ? new 직판.답(null,null,막힘[0]) : new 직판.답("77"+부름[0], "https://www.payapp.kr/L/x"+부름[0], null); };
        String 갑 = (String) 값(은.개설("시험용비번-1234")).get("토큰"), 을 = (String) 값(은.개설("시험용비번-5678")).get("토큰");
        검사("로그인 없이 등록 안 됨", !은.판매자등록(null, "seller1", "K+/=1", "V+/=1").성공);
        검사("등록 전에는 상품을 못 올림", !은.상품등록(갑, "책", 5000).성공);
        검사("빈 키·이상한 아이디 거부", !은.판매자등록(갑, "seller1", "", "V").성공 && !은.판매자등록(갑, "a b&c", "K", "V").성공);
        검사("판매자 등록", 은.판매자등록(갑, "seller1", "K+/=1", "V+/=1").성공);
        String 파일 = Files.readString(Paths.get(폴더, "직판.xml"));
        검사("연동 키·값 원문은 저장하지 않음", !파일.contains("K+/=1") && !파일.contains("V+/=1"));
        검사("같은 페이앱 아이디를 남이 못 씀", !은.판매자등록(을, "seller1", "K2", "V2").성공);
        검사("가격 한도", !은.상품등록(갑, "책", 999).성공 && !은.상품등록(갑, "책", -1).성공 && !은.상품등록(갑, "책", 직판.최대+1).성공 && !은.상품등록(갑, " ", 5000).성공);
        String 상품 = (String) 값(은.상품등록(갑, "책 <1>&\"권\"", 5000)).get("상품번호");
        검사("상품 보기는 누구나", "책 <1>&\"권\"".equals(값(은.상품보기(상품)).get("이름")) && !은.상품보기("없음").성공 && !은.상품보기(null).성공);
        검사("전화번호 꼴 검사", !은.주문(상품, "abc", "https://x.example").성공 && !은.주문(상품, null, "https://x.example").성공 && 부름[0]==0);
        검사("공개 주소가 이상하면 주문 안 됨", !은.주문(상품, "01012345678", null).성공 && 부름[0]==0);
        막힘[0] = "가입되지 않은 아이디"; 검사("페이앱이 거절하면 까닭을 전함", 은.주문(상품, "01012345678", "https://x.example").말.contains("가입되지 않은")); 막힘[0] = null;
        Map<String,Object> o = 값(은.주문(상품, "010-1234-5678", "https://x.example")); String 주문 = (String) o.get("주문번호"), 번호 = "772";
        검사("주문하면 결제 주소", String.valueOf(o.get("결제주소")).startsWith("https://www.payapp.kr/") && "대기".equals(은.주문상태(주문).말));
        검사("전화번호는 저장하지 않음", !Files.readString(Paths.get(폴더, "직판.xml")).contains("5678"));
        검사("연동값이 틀린 통보 거부", !은.직판.통보(답(주문,"4",번호,"5000","가짜")) && "대기".equals(은.주문상태(주문).말));
        검사("금액이 다른 통보 거부", !은.직판.통보(답(주문,"4",번호,"1000","V+/=1")) && "대기".equals(은.주문상태(주문).말));
        검사("결제번호가 다른 통보 거부", !은.직판.통보(답(주문,"4","999","5000","V+/=1")));
        검사("없는 주문·깨진 통보 거부", !은.직판.통보(답("o-x","4",번호,"5000","V+/=1")) && !은.직판.통보("%zz=%") && !은.직판.통보(null));
        검사("입금 대기(10)는 결제로 안 봄", 은.직판.통보(답(주문,"10",번호,"5000","V+/=1")) && "대기".equals(은.주문상태(주문).말));
        검사("맞는 통보면 결제됨", 은.직판.통보(답(주문,"4",번호,"5000","V+/=1")) && "결제됨".equals(은.주문상태(주문).말));
        검사("같은 통보가 또 와도 한 번", 은.직판.통보(답(주문,"4",번호,"5000","V+/=1")) && 은.직판.매출(0)[0]==5000 && 은.직판.매출(0)[1]==1);
        검사("서버는 잔액을 맡지 않음", 은.보기(갑).잔액.isEmpty());
        검사("취소 통보", 은.직판.통보(답(주문,"9",번호,"5000","V+/=1")) && "취소됨".equals(은.주문상태(주문).말) && 은.직판.매출(0)[0]==0);
        검사("취소 뒤 늦게 온 결제 통보는 무시", 은.직판.통보(답(주문,"4",번호,"5000","V+/=1")) && "취소됨".equals(은.주문상태(주문).말));
        String 주문2 = (String) 값(은.주문(상품, "01012345678", "https://x.example")).get("주문번호"); 은.직판.통보(답(주문2,"4","773","5000","V+/=1"));
        검사("부분 취소는 원래 결제번호로 찾음", 은.직판.통보(답(주문2,"70","900","2000","V+/=1")+"&orig_mul_no=773") && "일부취소".equals(은.주문상태(주문2).말));
        은행 은2 = new 은행(new 저장소(폴더));
        검사("다시 띄워도 그대로", "취소됨".equals(은2.주문상태(주문).말) && "책 <1>&\"권\"".equals(값(은2.상품보기(상품)).get("이름")) && 은2.직판.통보(답(주문,"9",번호,"5000","V+/=1")));
        검사("판매내역은 자기 것만", 은.판매내역(갑).contains(상품) && !은.판매내역(을).contains(상품) && 은.판매내역(null)==null);
        검사("남의 상품은 못 내림", !은.상품내림(을, 상품).성공 && 은.상품내림(갑, 상품).성공 && !은.상품보기(상품).성공 && !은.주문(상품, "01012345678", "https://x.example").성공);

        String[] 받음 = new String[2], 줄것 = {"state=1&mul_no=123&payurl=" + URLEncoder.encode("http://www.payapp.kr/L/ab", StandardCharsets.UTF_8)};
        HttpServer s = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        s.createContext("/", ex -> { 받음[0]=ex.getRequestURI().getPath(); 받음[1]=new String(ex.getRequestBody().readAllBytes(), "UTF-8"); byte[] b=줄것[0].getBytes("UTF-8"); ex.sendResponseHeaders(200,b.length); ex.getResponseBody().write(b); ex.close(); });
        s.start(); 직판.요청기 페 = new 페이앱요청("http://127.0.0.1:"+s.getAddress().getPort()+"/oapi/v2");
        직판.답 r = 페.요청("seller1", "책&", 5000, "01012345678", "o-1", "https://x.example");
        검사("페이앱 요청 꼴", "/oapi/v2".equals(받음[0]) && 받음[1].contains("cmd=payrequest") && 받음[1].contains("goodname=%EC%B1%85%26&") && 받음[1].contains("price=5000") && 받음[1].contains("smsuse=n") && 받음[1].contains("feedbackurl=https%3A%2F%2Fx.example%2Fhook%2Fpayapp"));
        검사("결제 주소는 https 로", "https://www.payapp.kr/L/ab".equals(r.주소()) && "123".equals(r.번호()));
        줄것[0] = "state=1&mul_no=1&payurl=https%3A%2F%2Fevil.example%2F"; 검사("페이앱이 아닌 주소는 버림", 페.요청("s","g",1000,"010","o","https://x").주소()==null);
        줄것[0] = "state=0&errorMessage=" + URLEncoder.encode("아이디 오류", StandardCharsets.UTF_8); 검사("실패 까닭", "아이디 오류".equals(페.요청("s","g",1000,"010","o","https://x").까닭()));
        s.stop(0); 검사("연결 실패", 페.요청("s","g",1000,"010","o","https://x").까닭()!=null);
        System.out.println("== "+ok+"/"+n+" 통과 =="); System.exit(ok==n?0:1);
    }
}
