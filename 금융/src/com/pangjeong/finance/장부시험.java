package com.pangjeong.finance;
import java.nio.file.*;
import java.util.*;
/** 장부시험 — 크레딧 사슬과 합계 맞추기. 마구 거래해도 맞고, 장부 파일을 고치면 드러나 거래가 멈추는가. DB 없이. */
public class 장부시험 {
    static int ok=0,n=0; static long 시=1_800_000_000_000L; static int 번=0; static final long 날=86400000L;
    static void 검사(String s, boolean b){ n++; if(b) ok++; System.out.println((b?"[통과] ":"[실패] ")+s); }
    static 은행 열기(String 폴더, String 운영){ 은행 은=new 은행(new 저장소(폴더)); 은.구독.시계=() -> 시; 은.구독.운영계좌=운영; 은.구독.거래허가=true; 은.직판.요청기=(아,이,가,전,주,뿌) -> new 직판.답("77"+(++번),"https://www.payapp.kr/L/x#"+주,null); return 은; }
    static boolean 맞나(은행 은){ return 은.구독.장부점검(은.경매.맡은진짜()).stream().allMatch(p->p.참) && !은.구독.장부멈춤(); }
    static String 어디(은행 은){ for(무결성.점검 p : 은.구독.장부점검(은.경매.맡은진짜())) if(!p.참) return p.질문+" / "+p.근거; return ""; }
    static void 충전(은행 은, String 계, String 팩, long 값){ String 번호="o-"+(++번); 은.구독.주문(번호,계,"크레딧",팩,값); 은.구독.반영(번호,"결제됨"); }
    static String 고침(String 폴더, String 파일, String 앞, String 뒤) throws Exception { Path 새=Files.createTempDirectory("고침"); try(var s=Files.list(Path.of(폴더))){ for(Path p : s.toList()) if(Files.isRegularFile(p)) Files.copy(p, 새.resolve(p.getFileName())); } Path f=새.resolve(파일); String x=Files.readString(f), y=x.replaceFirst(앞,뒤); if(x.equals(y)) throw new IllegalStateException("바뀐 것이 없음: "+앞); Files.writeString(f,y); return 새.toString(); }

    public static void main(String[] a) throws Exception {
        String 폴더=Files.createTempDirectory("장부").toString(); 은행 은=열기(폴더,null); List<String> 표=new ArrayList<>(), 계=new ArrayList<>(); for(int i=0;i<6;i++){ String t=(String)((Map<?,?>)은.개설("시험용비번-1234").값).get("토큰"); 표.add(t); 계.add(은.누구(t)); }
        은.구독.운영계좌=계.get(0); 검사("빈 장부는 맞음", 맞나(은)); for(int i=1;i<6;i++) 충전(은,계.get(i),"대형",10000); for(int i=1;i<6;i++) for(int k=0;k<32;k++) 은.구독.실행(계.get(i),1,"a"); 시+=10*날;
        // 마구 거래: 보내기 · 환불 · 실행 · 경매 · 수수료 전환 · 결제 환불
        Random r=new Random(7); int 된=0, 어긋=0; for(int k=0;k<1500;k++){ int i=1+r.nextInt(5), j=1+r.nextInt(5); String t=표.get(i), u=표.get(j), x=계.get(i); long 값=2+r.nextInt(90); 시+=r.nextInt(3600000);
            switch(r.nextInt(12)){
                case 0 -> { if(은.구독.보내기(x,계.get(j),값,"t-"+k)==null) 된++; }
                case 1 -> { if(은.구독.돌려주기(x,"t-"+r.nextInt(k+1))==null) 된++; }
                case 2 -> { if(은.구독.실행(x,10,"실행")==null) 된++; }
                case 3 -> 은.경매올리기(t,null,"물건",r.nextBoolean(),값,0,"일"+k,0,0);
                case 4 -> 은.경매올리기(t,null,"물건",false,값,0,"경매"+k,1+r.nextInt(3),r.nextBoolean()?값*3:0);
                case 5,6,7 -> { var m=java.util.regex.Pattern.compile("\"번호\":\"([^\"]+)\"").matcher(은.경매보기(t,null)); List<String> l=new ArrayList<>(); while(m.find()) l.add(m.group(1)); if(l.isEmpty()) break; String b=l.get(r.nextInt(l.size()));
                    if(은.경매수락(t,null,b,0).성공 || 은.경매입찰(t,null,b,값*2,0).성공 || 은.경매일(t,b,List.of("받음","돌려주기","보냈음","취소","문제").get(r.nextInt(5))).성공 || 은.경매판단(표.get(0),b,r.nextBoolean()?"넘김":"되돌림").성공) 된++; }
                case 8 -> { if(r.nextInt(4)==0) 충전(은,x,"소형",1000); }
                case 9 -> { var m=java.util.regex.Pattern.compile("\"쌓인\":(\\d+),\"원\":(\\d+)").matcher(은.구독.보기(계.get(0))); if(m.find() && 은.구독.수수료현금(계.get(0),Long.parseLong(m.group(1)),Long.parseLong(m.group(2)))==null) 된++; }
                case 10 -> { var m=java.util.regex.Pattern.compile("\"주문번호\":\"([^\"]+)\"[^}]*?\"상태\":\"완료\"[^}]*?\"환불액\":(\\d+)").matcher(은.구독.보기(x)); if(r.nextInt(5)==0 && m.find() && 은.구독.환불신청(x,m.group(1),Long.parseLong(m.group(2)))==null){ 된++; if(r.nextBoolean()) 은.구독.환불취소(x,m.group(1)); else 은.구독.반영(m.group(1),"취소됨"); } }
                default -> { if(r.nextInt(6)==0) 은.구독.반영("o-"+(1+r.nextInt(번)),"취소됨"); }
            }
            if(!맞나(은)){ if(어긋++==0) System.out.println("  "+k+" "+어디(은)); } }
        검사("마구 거래 1500번 뒤에도 늘 맞음 (된 거래 "+된+")", 어긋==0 && 된>300 && 은.경매.맡은진짜()>0); 검사("오래된 기록을 덜어도 이어짐", 은.구독.사슬.끝번호()>크레딧사슬.남길수);
        String 장=Files.readString(Path.of(폴더,"구독.xml")); 검사("마디는 정해진 수까지만 남김", 저장소.조각(장,"사슬마디").size()==크레딧사슬.남길수); 검사("다시 켜도 맞음", 맞나(열기(폴더,계.get(0)))); String 운=계.get(0), 갑=계.get(1), 칸="(<구독칸 계좌=\""+갑+"\"[^>]*? 크레딧=\")(\\d+)";

        // 장부 파일을 고치기
        은행 x=열기(고침(폴더,"구독.xml",칸,"$199999"),운); 검사("잔액을 99999 로 고치면 드러남: "+어디(x), !맞나(x) && x.무결성글().contains("\"전부참\":false"));
        long 전=x.구독.잔액(갑); 검사("그러면 보내기 · 환불 · 경매 · 수수료 전환이 멈춤", 크레딧막힘(x.구독.보내기(갑,계.get(2),10,"n-1")) && 크레딧막힘(x.구독.환불신청(갑,"o-1",1)) && 크레딧막힘(x.구독.수수료현금(운,1,1)) && !x.경매올리기(x.발급(갑),null,"물건",false,10,0,"a",0,0).성공 && x.구독.잔액(갑)==전);
        검사("실행과 충전은 계속되고, 그 뒤에도 어긋남이 지워지지 않음", x.구독.실행(갑,1,"a")==null && 충전됨(x,갑) && x.구독.장부멈춤());
        검사("소유자가 확인하면 지금을 기준으로 다시 열림", x.장부확인(true).lines().allMatch(l->l.startsWith("맞음")) && 맞나(x) && x.구독.보내기(갑,계.get(2),10,"n-2")==null && 맞나(x));
        x=열기(고침(폴더,"구독.xml","(<사슬마디 번호=\"\\d+\" 해시=\"[0-9a-f]+\" 때=\"\\d+\" 글=\")","$1x"),운); 검사("옛 기록을 고치면 드러남: "+어디(x), !맞나(x));
        x=열기(고침(폴더,"구독.xml","  <사슬마디[^>]*/>\n(  <사슬마디)","$1"),운); 검사("기록 하나를 지우면 드러남", !맞나(x));
        x=열기(고침(폴더,"구독.xml","(<사슬합 갈래=\"사용\" 값=\")(-?\\d+)","$1-1"),운); 검사("합계를 고치면 드러남: "+어디(x), !맞나(x));
        x=열기(고침(폴더,"경매장.xml","맡았나=\"true\"","맡았나=\"false\""),운); 검사("맡은 크레딧을 없애면 드러남: "+어디(x), !맞나(x));
        x=열기(고침(폴더,"구독.xml","(<구독주문 [^>]*종류=\"크레딧\" 대상=\")대형","$1소형"),운); 검사("결제된 주문을 바꾸면 드러남: "+어디(x), !맞나(x));

        시+=6*365*날; 충전(은,갑,"소형",1000); 검사("5년 지난 주문을 지워도 충전 합이 맞음", 맞나(은) && 맞나(열기(폴더,운)));

        // 사슬이 없던 장부 (지금 라이브에 있는 것)
        Path 옛=Path.of(고침(폴더,"구독.xml","<사슬 ","<없앰 ")); Files.writeString(옛.resolve("구독.xml"), Files.readString(옛.resolve("구독.xml")).replaceAll("  <(없앰|사슬마디|사슬합) [^>]*/>\n","")); x=열기(옛.toString(),운); 검사("사슬이 없던 장부는 맡은 것까지 세어 지금부터 잇고, 멈추지 않음", 맞나(x) && x.경매.맡은진짜()>0 && x.구독.보내기(갑,계.get(2),10,"n-3")==null && 맞나(x) && 맞나(열기(옛.toString(),운)));
        검사("누구나 보는 확인에는 금액도 계좌도 없음", !은.무결성글().contains("CH-") && !은.무결성글().contains("크레딧\":") && 은.관리(표.get(0)).contains("\"장부\":{\"멈춤\":false"));
        System.out.println("== "+ok+"/"+n+" 통과 =="); if(ok!=n) System.exit(1);
    }
    static boolean 크레딧막힘(String 말){ return 구독장부.멈춘말.equals(말); }
    static boolean 충전됨(은행 x, String 계){ long 전=x.구독.잔액(계); 충전(x,계,"소형",1000); return x.구독.잔액(계)==전+100; }
}
