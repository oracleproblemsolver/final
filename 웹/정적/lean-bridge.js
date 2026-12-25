// LeanJ 편집기와 이 서버를 잇는 다리. 안드로이드 앱에서 LeanJBridge(Java)가 하던 일을 여기서는 서버 요청으로 한다.
"use strict";
(() => {
  const 토큰 = document.querySelector('meta[name="pangjeong-token"]').content;
  const 답 = (id, 값, 상태 = 200) => window.__bridgeResolve(id, 상태, JSON.stringify(값));
  let 마지막코드 = null, 목표타이머 = null;

  async function 검사(본문) {
    const r = await fetch("/api/lean/check", { method: "POST", headers: { "Content-Type": "application/json", "X-Pangjeong-Token": 토큰 }, body: JSON.stringify(본문) });
    const v = await r.json().catch(() => ({ 오류: "서버의 답을 읽을 수 없습니다" }));
    if (r.status === 401) return { 오류: "로그인이 필요합니다 — 왼쪽 위 '← 판정틀' 에서 로그인한 뒤 다시 오세요" };
    return v;
  }
  window.__NATIVE__ = true;
  window.__ENGINE__ = "lean";
  window.LeanJBridge = {
    async call(id, 길, 본문) {
      try {
        if (길 === "/api/lean/status") return 답(id, { installed: true, engine: "lean", version: "4.15.0 (서버의 격리된 공간)", mathlib: false, project: "" });
        if (길 === "/api/check") {
          const v = await 검사({ 코드: 본문 });
          if (v.오류) return 답(id, { error: v.오류 });
          마지막코드 = 본문;
          return 답(id, v.결과.검사);
        }
        if (길 === "/api/goal") {                         // 커서가 멈춘 뒤에만 한 번 묻는다
          const q = JSON.parse(본문);
          clearTimeout(목표타이머);
          목표타이머 = setTimeout(async () => {
            const v = await 검사({ 코드: 마지막코드, 줄: q.line, 칸: q.col });
            답(id, v.오류 ? { error: v.오류 } : v.결과.목표 || {});
          }, 900);
          return;
        }
        if (길 === "/api/ping" || 길 === "/api/initial") return 답(id, {});
        window.__bridgeResolve(id, 404, "이 서버에는 Init 라이브러리만 있습니다 (Mathlib 은 쓸 수 없음)");
      } catch (e) { 답(id, { error: "서버에 닿지 못했습니다" }); }
    },
    save(이름, 글) {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([글], { type: "text/plain" }));
      a.download = 이름;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    },
  };

  // CSP 가 막는 style="…" 글 대신 data-style 을 CSSOM 으로 넣는다
  const 입히기 = (e) => { if (e.dataset && e.dataset.style) { e.style.cssText = e.dataset.style; delete e.dataset.style; } };
  const 모두입히기 = (곳) => { 입히기(곳); if (곳.querySelectorAll) 곳.querySelectorAll("[data-style]").forEach(입히기); };
  모두입히기(document.body);
  new MutationObserver((줄들) => { for (const m of 줄들) m.addedNodes.forEach(모두입히기); }).observe(document.body, { childList: true, subtree: true });
  document.getElementById("helpClose").addEventListener("click", () => { document.getElementById("help").style.display = "none"; });
})();
