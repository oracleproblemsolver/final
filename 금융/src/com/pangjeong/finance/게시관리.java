package com.pangjeong.finance;
/** 게시관리 — 신고된 글을 AWS 소유자가 처리한다. 웹에 열지 않는다. 사용: 게시관리 <글번호> 가림|확인|지움 [데이터폴더] */
public class 게시관리 {
    public static void main(String[] a) { System.out.println(a.length >= 2 && new 게시판(a.length > 2 ? a[2] : "금융/data").관리(a[0], a[1]) ? a[0]+" "+a[1] : "글번호와 일(가림 · 확인 · 지움)을 확인하세요"); }
}
