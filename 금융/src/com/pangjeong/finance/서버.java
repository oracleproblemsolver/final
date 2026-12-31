package com.pangjeong.finance;

import com.sun.net.httpserver.*;
import java.io.*;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.*;

/**
 * 서버 — JDK 내장 HttpServer 로 결제 REST. WAS(톰캣 등)를 쓰지 않는다. 리버스 프록시 + VPN 뒤에 둔다(배포/프록시, 배포/vpn).
 *   가용성(A): 경량 단일 프로세스, 외부 애플리케이션서버 장애점 없음.
 *   토큰은 Authorization: Bearer <토큰> 헤더로. 응답은 제이슨.쓰기.
 */
public class 서버 {
    static final 은행 은 = new 은행();

    public static void main(String[] a) throws Exception {
        int port = (a.length > 0) ? Integer.parseInt(a[0]) : 8099;
        // 기본은 루프백(프록시/VPN 뒤). 컨테이너/AWS 배포 때는 판정틀_바인드=0.0.0.0 으로 공개.
        String bind = System.getenv().getOrDefault("판정틀_바인드", "127.0.0.1");
        HttpServer s = HttpServer.create(new InetSocketAddress(bind, port), 0);
        s.createContext("/api/가입", ex -> { var m=제이슨.읽기(몸(ex)); 인증(ex, 은.가입(m.get("아이디"), m.get("비번"), m.get("이메일"), "true".equals(m.get("동의")), 주소(ex))); });
        s.createContext("/api/아이디설정", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.아이디설정(토큰(ex), m.get("비번"), m.get("아이디"), m.get("이메일"), "true".equals(m.get("동의")), 주소(ex)); }));
        s.createContext("/api/비번재설정", ex -> { var m=제이슨.읽기(몸(ex)); 인증(ex, 은.비번재설정(m.get("아이디"), m.get("코드"), m.get("비번"), 주소(ex))); });
        s.createContext("/api/관리", ex -> { if(옵션(ex)) return; 관리답(ex, 은.관리(토큰(ex))); });
        s.createContext("/api/관리회원", ex -> { if(옵션(ex)) return; 관리답(ex, 은.관리회원(토큰(ex), 제이슨.읽기(몸(ex)).get("찾기"))); });
        s.createContext("/api/관리재설정", ex -> { if(옵션(ex)) return; var m=제이슨.읽기(몸(ex)); var r=은.관리재설정(토큰(ex), m.get("비번"), m.get("아이디"), 주소(ex)); if(r==null) 관리답(ex,null); else 보냄(ex, r.성공?200:400, 제이슨.쓰기("성공",String.valueOf(r.성공),"말",r.말)); });
        s.createContext("/api/관리글", ex -> { if(옵션(ex)) return; var m=제이슨.읽기(몸(ex)); var r=은.관리글(토큰(ex), m.get("번호"), m.get("일")); if(r==null) 관리답(ex,null); else 보냄(ex, r.성공?200:400, 제이슨.쓰기("성공",String.valueOf(r.성공),"말",r.말)); });
        s.createContext("/api/내계정", ex -> { if(옵션(ex)) return; String r=은.내계정(토큰(ex)); 보냄(ex, r==null?401:200, r==null?제이슨.쓰기("성공","false","말","로그인 필요"):r); });
        s.createContext("/api/로그인", ex -> { var m=제이슨.읽기(몸(ex)); 인증(ex, 은.로그인(은.찾음(m.getOrDefault("아이디", m.get("계좌번호"))), m.get("비번"), ex.getRequestHeaders().getFirst("X-Real-IP"))); });
        s.createContext("/api/나", ex -> { if(옵션(ex)) return; 계좌 c=은.보기(토큰(ex)); if(c==null){ 보냄(ex,401,제이슨.쓰기("성공","false","말","로그인 필요")); return; }
            StringBuilder 잔=new StringBuilder("{"); boolean f=true; for(var e:c.잔액.entrySet()){ if(!f) 잔.append(","); 잔.append("\"").append(e.getKey()).append("\":").append(e.getValue()); f=false; } 잔.append("}");
            보냄(ex,200,"{\"성공\":true,\"잔액\":"+잔+",\"신용한도\":"+c.신용한도+",\"신용사용\":"+c.신용사용+",\"포인트\":"+c.게임포인트+",\"장부루트\":\""+은.장부루트()+"\"}"); });
        s.createContext("/api/예금", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.전표예금(토큰(ex), m.get("전표")); }));
        s.createContext("/api/판매자등록", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.판매자등록(토큰(ex), m.get("아이디"), m.get("연동키"), m.get("연동값")); }));
        s.createContext("/api/상품등록", ex -> { var m=제이슨.읽기(몸(ex)); 인증(ex, 은.상품등록(토큰(ex), m.get("이름"), 롱(m,"가격"))); });
        s.createContext("/api/상품내림", ex -> 처리(ex, b -> 은.상품내림(토큰(ex), 제이슨.읽기(몸(ex)).get("상품번호"))));
        s.createContext("/api/상품보기", ex -> 인증(ex, 은.상품보기(제이슨.읽기(몸(ex)).get("상품번호"))));
        s.createContext("/api/로그아웃", ex -> 처리(ex, b -> 은.로그아웃(토큰(ex))));
        s.createContext("/api/내구독", ex -> { if(옵션(ex)) return; String r=은.내구독(토큰(ex)); 보냄(ex, r==null?401:200, r==null?제이슨.쓰기("성공","false","말","로그인 필요"):r); });
        s.createContext("/api/실행", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.실행(토큰(ex), 롱(m,"줄수"), m.get("이름")); }));
        s.createContext("/api/구독주문", ex -> { var m=제이슨.읽기(몸(ex)); 인증(ex, !은.횟수.세기("주문",주소(ex),은행.주문한도,System.currentTimeMillis())? new 은행.결과(false,"주문이 너무 많음 — 한 시간 뒤 다시") : 은.구독주문(토큰(ex), m.get("종류"), m.get("대상"), m.get("휴대폰"), 뿌리(ex))); });
        s.createContext("/api/구독승인", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.구독승인(토큰(ex), m.get("주문번호"), 롱(m,"금액")); }));
        s.createContext("/api/환불신청", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.환불신청(토큰(ex), m.get("주문번호"), 롱(m,"환불액")); }));
        s.createContext("/api/환불취소", ex -> 처리(ex, b -> 은.환불취소(토큰(ex), 제이슨.읽기(몸(ex)).get("주문번호"))));
        s.createContext("/api/환불완료", ex -> 처리(ex, b -> 은.환불완료(토큰(ex), 제이슨.읽기(몸(ex)).get("주문번호"))));
        s.createContext("/api/구독해지", ex -> 처리(ex, b -> 은.구독해지(토큰(ex), "true".equals(제이슨.읽기(몸(ex)).get("취소")))));
        s.createContext("/api/경매장", ex -> { if(옵션(ex)) return; String r=은.경매보기(토큰(ex), 제이슨.읽기(몸(ex)).get("번호")); 보냄(ex, r==null?401:200, r==null?제이슨.쓰기("성공","false","말","로그인 필요"):r); });
        s.createContext("/api/경매올리기", ex -> { var m=제이슨.읽기(몸(ex)); 인증(ex, 많음(ex,"경매",은행.글쓰기한도)? 천천히 : 은.경매올리기(토큰(ex), 주소(ex), m.get("종류"), "줌".equals(m.get("방향")), 롱(m,"값"), 롱(m,"원"), m.get("대신"), 롱(m,"날"), 롱(m,"즉시"))); });
        s.createContext("/api/경매수락", ex -> 처리(ex, b -> 은.경매수락(토큰(ex), 주소(ex), 제이슨.읽기(몸(ex)).get("번호"), 점수(ex))));
        s.createContext("/api/경매입찰", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.경매입찰(토큰(ex), 주소(ex), m.get("번호"), 롱(m,"값"), 점수(ex)); }));
        s.createContext("/api/경매현금", ex -> { var m=제이슨.읽기(몸(ex)); 인증(ex, 많음(ex,"주문",은행.주문한도)? 천천히 : 은.경매현금(토큰(ex), 주소(ex), m.get("번호"), m.get("휴대폰"), 뿌리(ex), 점수(ex))); });
        s.createContext("/api/경매일", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.경매일(토큰(ex), m.get("번호"), m.get("일")); }));
        s.createContext("/api/경매말", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 많음(ex,"댓글",은행.댓글한도)? 천천히 : 은.경매말(토큰(ex), m.get("번호"), m.get("말")); }));
        s.createContext("/api/경매판단", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.경매판단(토큰(ex), m.get("번호"), m.get("결정")); }));
        s.createContext("/api/거래살핌", ex -> { var m=제이슨.읽기(몸(ex)); 보냄(ex,200,은.거래살핌(토큰(ex), 주소(ex), m.get("일"), m)); });   // 바깥에서는 못 부른다 (index.mjs 만)
        s.createContext("/api/수수료현금", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.수수료현금(토큰(ex), 롱(m,"값"), 롱(m,"원")); }));
        s.createContext("/api/크레딧돌려주기", ex -> 처리(ex, b -> 은.크레딧돌려주기(토큰(ex), 제이슨.읽기(몸(ex)).get("거래번호"))));
        s.createContext("/api/크레딧환불요청", ex -> 처리(ex, b -> 은.크레딧환불요청(토큰(ex), 제이슨.읽기(몸(ex)).get("거래번호"))));
        s.createContext("/api/크레딧보내기", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.크레딧보내기(토큰(ex), 은.찾음(m.get("받는")), 롱(m,"값"), 주소(ex), 점수(ex)); }));
        s.createContext("/api/크레딧출금", ex -> 처리(ex, b -> 은.크레딧출금(토큰(ex), 롱(제이슨.읽기(몸(ex)),"값"))));
        s.createContext("/api/크레딧상품올림", ex -> { var m=제이슨.읽기(몸(ex)); 인증(ex, 은.크레딧상품올림(토큰(ex), m.get("이름"), 롱(m,"값"))); });
        s.createContext("/api/크레딧상품보기", ex -> 인증(ex, 은.크레딧상품보기(제이슨.읽기(몸(ex)).get("상품번호"))));
        s.createContext("/api/크레딧상품내림", ex -> 처리(ex, b -> 은.크레딧상품내림(토큰(ex), 제이슨.읽기(몸(ex)).get("상품번호"))));
        s.createContext("/api/크레딧상품사기", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.크레딧상품사기(토큰(ex), m.get("상품번호"), 롱(m,"값"), 주소(ex), 점수(ex)); }));
        s.createContext("/api/확인서발급", ex -> { var m=제이슨.읽기(몸(ex)); 인증(ex, 은.확인서(토큰(ex), m.get("지문"), m.get("요약"), 롱(m,"줄수"), m.get("열쇠"), 롱(m,"통과"), 롱(m,"전체"))); });   // 바깥에서는 못 부른다 (index.mjs 가 서버 계산 뒤에만)
        s.createContext("/api/게시판", ex -> { if(옵션(ex)) return; var m=제이슨.읽기(몸(ex)); 보냄(ex,200,은.게시판목록(토큰(ex), m.get("정렬"), Math.max(1,롱(m,"쪽")))); });
        s.createContext("/api/글보기", ex -> { if(옵션(ex)) return; String r=은.글보기(토큰(ex), 제이슨.읽기(몸(ex)).get("번호")); 보냄(ex, r==null?404:200, r==null?제이슨.쓰기("성공","false","말","없는 글입니다."):r); });
        s.createContext("/api/내게시", ex -> { if(옵션(ex)) return; String r=은.내게시(토큰(ex)); 보냄(ex, r==null?401:200, r==null?제이슨.쓰기("성공","false","말","로그인 필요"):r); });
        s.createContext("/api/글쓰기", ex -> { var m=제이슨.읽기(몸(ex)); 인증(ex, 많음(ex,"글",은행.글쓰기한도)? 천천히 : 은.글쓰기(토큰(ex), m.get("번호"), m.get("제목"), m.get("본문"), m.get("실험"))); });
        s.createContext("/api/글지움", ex -> 처리(ex, b -> 은.글지움(토큰(ex), 제이슨.읽기(몸(ex)).get("번호"))));
        s.createContext("/api/글신고", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 많음(ex,"신고",은행.댓글한도)? 천천히 : 은.글신고(토큰(ex), m.get("번호")); }));
        s.createContext("/api/글응원", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.글응원(토큰(ex), m.get("번호"), 롱(m,"값"), 주소(ex), 점수(ex)); }));
        s.createContext("/api/댓글쓰기", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 많음(ex,"댓글",은행.댓글한도)? 천천히 : 은.댓글쓰기(토큰(ex), m.get("번호"), m.get("본문")); }));
        s.createContext("/api/댓글지움", ex -> 처리(ex, b -> 은.댓글지움(토큰(ex), 제이슨.읽기(몸(ex)).get("번호"))));
        s.createContext("/api/별명", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 많음(ex,"별명",은행.글쓰기한도)? 천천히 : 은.별명짓기(토큰(ex), m.get("이름")); }));
        s.createContext("/api/확인서확인", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); if(!은.횟수.세기("확인",주소(ex),은행.확인한도,System.currentTimeMillis())) return new 은행.결과(false,"확인이 너무 많음 — 한 시간 뒤 다시"); boolean ok=은.확인서맞나(m.get("지문"),m.get("요약"),m.get("때"),m.get("서명")); return new 은행.결과(ok, ok?"이 서버가 발급한 확인서가 맞습니다.":"맞지 않는 확인서입니다."); }));
        s.createContext("/api/주문", ex -> { var m=제이슨.읽기(몸(ex)); 인증(ex, !은.횟수.세기("주문",주소(ex),은행.주문한도,System.currentTimeMillis())? new 은행.결과(false,"주문이 너무 많음 — 한 시간 뒤 다시") : 은.주문(m.get("상품번호"), m.get("휴대폰"), 뿌리(ex))); });
        s.createContext("/api/주문상태", ex -> 처리(ex, b -> 은.주문상태(제이슨.읽기(몸(ex)).get("주문번호"))));
        s.createContext("/api/판매내역", ex -> { if(옵션(ex)) return; String r=은.판매내역(토큰(ex)); 보냄(ex, r==null?401:200, r==null?제이슨.쓰기("성공","false","말","로그인 필요"):r); });
        s.createContext("/api/페이앱통보", ex -> { boolean ok=은.페이앱통보(몸(ex)); 보냄(ex, ok?200:400, ok?"SUCCESS":"FAIL"); });
        s.createContext("/api/출금", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.출금(토큰(ex), m.get("통화"), 롱(m,"금액")); }));
        s.createContext("/api/현금결제", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.현금결제(토큰(ex), m.get("지불통화"), m.get("받는통화"), 롱(m,"받는금액"), "true".equals(m.get("면제"))); }));
        s.createContext("/api/크레딧결제", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.크레딧결제(토큰(ex), m.get("받는통화"), 롱(m,"받는금액")); }));
        s.createContext("/api/상환", ex -> 처리(ex, b -> { var m=제이슨.읽기(몸(ex)); return 은.상환(토큰(ex), 롱(m,"금액CHF")); }));
        s.createContext("/api/환율", ex -> { if(옵션(ex)) return; StringBuilder r=new StringBuilder("{\"성공\":true,\"대CHF\":{"); boolean f=true; for(var e:은.환율.대CHF.entrySet()){ if(!f) r.append(","); r.append("\"").append(e.getKey()).append("\":").append(e.getValue()); f=false; } 판정기.결과 v=은.환율.일관(50); r.append("},\"일관\":\"").append(v.있음?(v.증명?"증명":v.반례?"반례":"미결"):"검증기미빌드").append("\"}"); 보냄(ex,200,r.toString()); });
        s.createContext("/api/무결성", ex -> { if(옵션(ex)) return; 무결성.보고 b=무결성.돌리기(은.계좌목록()); StringBuilder r=new StringBuilder("{\"성공\":true,\"전부참\":"+b.전부참()+",\"항목\":["); for(int i=0;i<b.항목.size();i++){ var p=b.항목.get(i); if(i>0) r.append(","); r.append("{\"질문\":\"").append(p.질문).append("\",\"해석\":\"").append(제이슨.esc(p.해석)).append("\",\"참\":").append(p.참).append(",\"근거\":\"").append(제이슨.esc(p.근거)).append("\"}"); } r.append("],\"cia\":\"").append(제이슨.esc(무결성.cia(은.계좌목록()))).append("\"}"); 보냄(ex,200,r.toString()); });
        s.setExecutor(null);
        System.out.println("판정뱅크 서버 127.0.0.1:"+port+" (WAS 아님 · 프록시/VPN 뒤)");
        s.start();
    }

    /** 개설·로그인 응답 — 계좌번호·토큰·장부루트 포함(개인정보 없음). */
    @SuppressWarnings("unchecked")
    static void 인증(HttpExchange ex, 은행.결과 r) throws IOException {
        if (옵션(ex)) return;
        if (!r.성공) { 보냄(ex, 400, 제이슨.쓰기("성공","false","말",r.말)); return; }
        Map<String,Object> v = (Map<String,Object>) r.값;
        StringBuilder b = new StringBuilder("{\"성공\":true,\"말\":\"").append(제이슨.esc(r.말)).append("\"");
        for (var e : v.entrySet()) b.append(",\"").append(e.getKey()).append("\":\"").append(제이슨.esc(String.valueOf(e.getValue()))).append("\"");
        보냄(ex, 200, b.append("}").toString());
    }

    static final 은행.결과 천천히 = new 은행.결과(false,"너무 자주 했습니다. 한 시간 뒤 다시 해 주세요.");
    static boolean 많음(HttpExchange ex, String 일, int 한도){ return !은.횟수.세기(일, 주소(ex), 한도, System.currentTimeMillis()); }
    interface 핸들 { 은행.결과 하다(HttpExchange ex) throws IOException; }
    static void 처리(HttpExchange ex, 핸들 h) throws IOException {
        if (옵션(ex)) return;
        try { 은행.결과 r = h.하다(ex); 보냄(ex, r.성공?200:400, 제이슨.쓰기("성공", String.valueOf(r.성공), "말", r.말)); }
        catch (Exception e) { 보냄(ex, 500, 제이슨.쓰기("성공","false","말","처리하지 못함")); }
    }
    static boolean 옵션(HttpExchange ex) throws IOException { 머리(ex); if("OPTIONS".equals(ex.getRequestMethod())){ ex.sendResponseHeaders(204,-1); ex.close(); return true; } return false; }
    static void 머리(HttpExchange ex){ var h=ex.getResponseHeaders(); h.set("Access-Control-Allow-Origin","*"); h.set("Access-Control-Allow-Headers","Authorization,Content-Type"); h.set("Access-Control-Allow-Methods","GET,POST,OPTIONS"); h.set("Content-Type","application/json; charset=utf-8"); }
    static String 몸(HttpExchange ex) throws IOException { return new String(ex.getRequestBody().readAllBytes(), StandardCharsets.UTF_8); }
    static String 토큰(HttpExchange ex){ String h=ex.getRequestHeaders().getFirst("Authorization"); return (h!=null && h.startsWith("Bearer "))? h.substring(7) : null; }
    /** 운영자가 아니면 정말 없는 주소와 똑같이 답한다. */
    static void 관리답(HttpExchange ex, String r) throws IOException { 보냄(ex, r==null?404:200, r==null?제이슨.쓰기("성공","false","말","없는 주소"):r); }
    static int 점수(HttpExchange ex){ String h=ex.getRequestHeaders().getFirst("X-AI"); return h!=null && h.matches("\\d{1,3}")? Integer.parseInt(h) : 0; }
    static String 주소(HttpExchange ex){ return ex.getRequestHeaders().getFirst("X-Real-IP"); }
    static String 뿌리(HttpExchange ex){ String h=ex.getRequestHeaders().getFirst("X-Public-Host"); return h!=null && h.matches("[a-z0-9.-]{4,200}")? "https://"+h : null; }
    static long 롱(Map<String,String> m, String k){ try { return Long.parseLong(m.getOrDefault(k,"0")); } catch(Exception e){ return 0; } }
    static void 보냄(HttpExchange ex, int code, String body) throws IOException { 머리(ex); byte[] b=body.getBytes(StandardCharsets.UTF_8); ex.sendResponseHeaders(code, b.length); try(OutputStream os=ex.getResponseBody()){ os.write(b);} }
}
