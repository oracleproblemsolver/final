package com.pangjeong.finance;
/** 회원 — 스위스식 번호 계좌. 이름 없이 계좌번호로만 식별(디스크리션). 비번은 scrypt 해시만 보관. */
public class 회원 {
    public final String 계좌번호; public final String 비번해시; public final long 가입때;
    public 회원(String 계좌번호, String 비번해시) { this.계좌번호=계좌번호; this.비번해시=비번해시; this.가입때=System.currentTimeMillis(); }
}
