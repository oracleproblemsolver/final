package com.pangjeong.finance;
import java.util.*;
/** 아주 작은 JSON — 평평한 객체 {"k":"v","n":123,"b":true} 읽기/쓰기만. (백엔드 주고받기용) */
public class 제이슨 {
    public static Map<String,String> 읽기(String s) {
        Map<String,String> m = new HashMap<>(); if (s==null) return m;
        int i=0, n=s.length();
        while (i<n) {
            int q=s.indexOf('"', i); if (q<0) break; int q2=s.indexOf('"', q+1); if (q2<0) break;
            String key=s.substring(q+1,q2); int c=s.indexOf(':', q2); if (c<0) break;
            int j=c+1; while (j<n && Character.isWhitespace(s.charAt(j))) j++;
            String val;
            if (j<n && s.charAt(j)=='"') { StringBuilder v=new StringBuilder(); int e=j+1; for (; e<n && s.charAt(e)!='"'; e++) { char ch=s.charAt(e); if (ch=='\\' && e+1<n) { ch=s.charAt(++e); if (ch=='n') ch='\n'; else if (ch=='t') ch='\t'; } v.append(ch); } if (e>=n) break; val=v.toString(); i=e+1; }
            else { int e=j; while (e<n && ",}".indexOf(s.charAt(e))<0) e++; val=s.substring(j,e).trim(); i=e; }
            m.put(key, val);
        }
        return m;
    }
    static String esc(String s){ StringBuilder b=new StringBuilder(); for (char c : s.toCharArray()) { if (c=='"'||c=='\\') b.append('\\').append(c); else if (c<32) b.append(String.format("\\u%04x",(int)c)); else b.append(c); } return b.toString(); }
    public static String 쓰기(Object... kv) {
        StringBuilder b=new StringBuilder("{"); for (int i=0;i<kv.length;i+=2){ if(i>0)b.append(','); b.append('"').append(esc(String.valueOf(kv[i]))).append("\":");
            Object v=kv[i+1]; if(v instanceof Number||v instanceof Boolean) b.append(v); else b.append('"').append(esc(String.valueOf(v))).append('"'); } return b.append('}').toString();
    }
}
