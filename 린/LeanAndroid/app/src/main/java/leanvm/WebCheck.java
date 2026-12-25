package leanvm;

import java.io.*;
import java.nio.charset.StandardCharsets;

/** 웹 서비스용 진입점: 표준 입력의 Lean 코드를 한 번 검사하고 {"검사":…,"목표":…} 를 낸다. 인자: 데이터폴더 [줄 칸] */
public final class WebCheck {
    public static void main(String[] a) throws Exception {
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        byte[] b = new byte[8192]; int n;
        while ((n = System.in.read(b)) > 0) bo.write(b, 0, n);
        String src = new String(bo.toByteArray(), StandardCharsets.UTF_8);
        System.setProperty("leanj.root", a[0]);
        PrintStream out = System.out;
        System.setOut(System.err);              // 사용자의 출력이 결과 JSON 에 섞이지 않게
        VM.runBig(() -> {
            String check, goal = "null";
            try {
                LeanEngine e = new LeanEngine(new File(a[0]));
                check = e.checkForEditor(src);
                if (a.length >= 3) goal = e.goalsAt(Integer.parseInt(a[1]), Integer.parseInt(a[2]));
            } catch (Throwable t) { check = "{\"error\":" + LeanEngine.jstrPublic("검사할 수 없습니다: " + t.getMessage()) + "}"; }
            byte[] r = ("{\"검사\":" + check + ",\"목표\":" + (goal == null || goal.isEmpty() ? "null" : goal) + "}").getBytes(StandardCharsets.UTF_8);
            out.write(r, 0, r.length);
            out.flush();
            Runtime.getRuntime().halt(0);
        });
    }
}
