// [초보 안내] 판정틀 웹 화면의 동작. 바깥 라이브러리 없이 브라우저 기본 기능(fetch·canvas·dialog)만 쓴다.
// 두 가지 모드:
//   서버 모드   — python -m 웹.서버 가 내준 화면. API 로 읽고 쓰기(CRUD)·시나리오 실행까지 된다.
//   스냅샷 모드 — 웹/스냅샷.py 가 만든 HTML 한 파일. 자료가 파일 안에 들어 있어 읽기만 된다 (CRUD 단추 숨김).
// 보안: 서버에서 온 글은 늘 textContent 로만 넣는다 (innerHTML 금지 → 글 속에 스크립트가 있어도 실행되지 않음).
"use strict";

// ── 기본 도구 ─────────────────────────────────────────────────────
// 모드와 토큰 (서버가 index.html 의 <meta> 에 넣어 줌)
const 모드 = (document.querySelector('meta[name="pangjeong-mode"]') || {}).content || "서버";
const 토큰 = (document.querySelector('meta[name="pangjeong-token"]') || {}).content || "";
const 스냅샷 = 모드 === "스냅샷";
// 스냅샷 자료 (주소 → 값)
const 스냅샷자료 = 스냅샷 ? JSON.parse(document.getElementById("snapshot-data").textContent) : null;

// $(선택자): 요소 하나
const $ = (s, 안 = document) => 안.querySelector(s);

// el(태그, 속성, ...자식): 요소 만들기 — 글은 textContent 로만 들어간다
function el(태그, 속성 = {}, ...자식) {
  const e = document.createElement(태그);
  for (const [k, v] of Object.entries(속성)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k === "style") e.style.cssText = v;   // CSSOM 으로 넣음 (CSP 는 style 속성 글은 막지만 CSSOM 은 허용)
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "dataset") Object.assign(e.dataset, v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of 자식.flat()) {
    if (c === null || c === undefined || c === false) continue;
    e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return e;
}

// 알림
function 알림(말) {
  const t = $("#toast");
  t.textContent = 말;
  t.classList.add("show");
  clearTimeout(알림.타이머);
  알림.타이머 = setTimeout(() => t.classList.remove("show"), 2600);
}

// api(방법, 주소, 본문): 서버에 요청 (스냅샷이면 파일 안 자료에서)
async function api(방법, 주소, 본문) {
  if (스냅샷) {
    if (방법 !== "GET") throw new Error("스냅샷(읽기 전용)에서는 바꿀 수 없습니다");
    if (!(주소 in 스냅샷자료)) throw new Error("스냅샷에 없는 자료: " + 주소);
    return 스냅샷자료[주소];
  }
  const 머리 = {};
  if (방법 !== "GET") 머리["X-Pangjeong-Token"] = 토큰;
  if (본문 !== undefined) 머리["Content-Type"] = "application/json";
  const r = await fetch(주소, { method: 방법, headers: 머리, body: 본문 === undefined ? undefined : JSON.stringify(본문) });
  const 값 = await r.json().catch(() => ({ 오류: "응답이 JSON 이 아님" }));
  if (r.status === 401) { 나 = null; 인증표시(); 인증열기("login", 값.오류); }
  if (!r.ok) throw new Error(값.오류 || ("HTTP " + r.status));
  return 값;
}

// 나: 로그인한 사용자 (없으면 null). 서버의 /api/me 로 알아낸다
let 나 = null;

// css(이름): CSS 변수 값 (캔버스 색칠용 — 밝은/어두운 모드를 따라감)
const css = (이름) => getComputedStyle(document.documentElement).getPropertyValue(이름).trim();

// 숫자 모양
const 수 = (x, 자리 = 3) => (x === null || x === undefined ? "—" : Number(x).toFixed(자리));

// 결과 종류 → 상태 등급 (색 + 글로 함께 보여 줌)
const 결과등급 = {
  "안전명령": ["good", "통과"], "제약정지": ["warning", "제약정지"], "센서고장": ["serious", "센서고장"],
  "비상정지": ["critical", "비상정지"], "계산불일치": ["critical", "계산불일치"], "시간초과": ["critical", "시간초과"],
  "끊김": ["neutral", "끊김(패킷 없음)"], "센서거부": ["serious", "센서거부"], "시각거부": ["serious", "시각거부"], "목표거부": ["serious", "목표거부"],
};
const 등급색 = { good: "--status-good", warning: "--status-warning", serious: "--status-serious", critical: "--status-critical", neutral: "--neutral" };
function 결과표시(종류) {
  const [등급, 글] = 결과등급[종류] || ["serious", 종류];
  return el("span", { class: "status " + 등급 }, 글);
}

// 캔버스 준비: 화면 크기 × 기기 배율로 맞춰 선명하게
function 캔버스(c, 높이) {
  const 배 = window.devicePixelRatio || 1;
  const w = c.clientWidth || c.parentElement.clientWidth;
  const h = 높이 || c.clientHeight;
  c.width = Math.round(w * 배);
  c.height = Math.round(h * 배);
  const g = c.getContext("2d");
  g.setTransform(배, 0, 0, 배, 0, 0);
  g.clearRect(0, 0, w, h);
  return { g, w, h };
}

// ── 탭 ───────────────────────────────────────────────────────────
const 탭들 = ["overview", "scenarios", "player", "research", "oracle", "board", "storage", "plans", "requirements", "sources", "admin"];
const 불러옴 = {};
function 탭열기(이름) {
  for (const b of document.querySelectorAll("nav.tabs button[data-tab]")) b.setAttribute("aria-selected", String(b.dataset.tab === 이름));
  for (const t of 탭들) $("#tab-" + t).hidden = t !== 이름;
  const 열기 = { overview: 개요, scenarios: 목록새로, player: 재생목록, requirements: 요구사항, sources: 출처, research: () => 연구(), oracle: () => 오라클(), board: 게시판, storage: 저장소, plans: 요금제, admin: 관리자 };
  // 계정에 따라 바뀌는 탭은 열 때마다 새로 읽는다
  if (!불러옴[이름] || ["board", "storage", "plans", "admin", "scenarios", "research"].includes(이름)) { 불러옴[이름] = true; 열기[이름](); }
  if (location.hash.slice(1) !== 이름 && !스냅샷) history.replaceState(null, "", "#" + 이름);
  if (이름 === "player" && 재생.자료) 재생그리기();
  if (이름 === "overview" && 개요.자료) 시간그래프(개요.자료);
}
for (const b of document.querySelectorAll("nav.tabs button[data-tab]")) b.addEventListener("click", () => 탭열기(b.dataset.tab));

// ── 개요 ─────────────────────────────────────────────────────────
async function 개요() {
  let v;
  try { v = await api("GET", "/api/verification"); } catch (e) { $("#tiles").append(el("div", { class: "card" }, String(e.message))); return; }
  개요.자료 = v;
  const 전체 = v.전체 || [];
  const 통과 = 전체.filter((x) => x.통과).length;
  const 요약 = v.요약 || {};
  let 요구 = null;
  try { 요구 = await api("GET", "/api/requirements"); } catch (_) { /* 없어도 개요는 보임 */ }
  const 요구통과 = 요구 ? 요구.요구사항.filter((x) => x.통과).length : null;
  const 타일 = [
    ["전체검증", `${통과}/${전체.length}`, 통과 === 전체.length ? "모두 통과" : "실패 있음", 통과 === 전체.length],
    ["요구사항 근거", 요구 ? `${요구통과}/${요구.요구사항.length}` : "—", "판정.db 의 증거로 확인", 요구 && 요구통과 === 요구.요구사항.length],
    ["Rust 변이 시험", 요약["로봇러스트변이"] ? `${(요약["로봇러스트변이"].점수 * 100).toFixed(1)}%` : "—",
      요약["로봇러스트변이"] ? `잡음 ${요약["로봇러스트변이"].잡음 ?? ""} · 검토 필요 ${요약["로봇러스트변이"].검토필요 ?? "?"}` : "", null],
    ["공간 모델 변이 시험", 요약["로봇공간변이"] ? `${(요약["로봇공간변이"].점수 * 100).toFixed(1)}%` : "—",
      요약["로봇공간변이"] ? `${요약["로봇공간변이"].시험이잡음}/${요약["로봇공간변이"].돌린변이} 잡음 · 나머지는 등가` : "", null],
    ["공간 HIL", 요약["로봇공간HIL"] ? `${요약["로봇공간HIL"].회수}회` : "—", 요약["로봇공간HIL"] ? (요약["로봇공간HIL"].모두통과 ? `장치 위반 ${요약["로봇공간HIL"].장치위반}` : "실패 있음") : "", null],
  ];
  const 칸 = $("#tiles");
  for (const [라벨, 값, 메모, 좋음] of 타일) {
    칸.append(el("div", { class: "tile" }, el("div", { class: "label" }, 라벨), el("div", { class: "value" }, 값),
      el("div", { class: "note" }, 좋음 === true ? el("span", { class: "status good" }, 메모) : 좋음 === false ? el("span", { class: "status critical" }, 메모) : 메모)));
  }
  // 표
  const t = $("#verif-table");
  t.replaceChildren(el("thead", {}, el("tr", {}, el("th", {}, "스크립트"), el("th", {}, "결과"), el("th", { class: "num" }, "초"), el("th", {}, "요약"))));
  const 몸 = el("tbody");
  for (const x of 전체) {
    몸.append(el("tr", {}, el("td", { class: "mono" }, x.이름), el("td", {}, el("span", { class: "status " + (x.통과 ? "good" : "critical") }, x.통과 ? "통과" : "실패")),
      el("td", { class: "num" }, 수(x.초, 1)), el("td", { class: "muted" }, x.요약 || "")));
  }
  t.append(몸);
  $("#time-note").textContent = `합계 ${(전체.reduce((a, x) => a + (x.초 || 0), 0) / 60).toFixed(1)}분`;
  시간그래프(v);
}

// 시간그래프: 스크립트별 걸린 시간 (가로 막대, 한 계열)
function 시간그래프(v) {
  const 줄 = [...(v.전체 || [])].sort((a, b) => b.초 - a.초);
  const c = $("#time-chart");
  const 칸높이 = 18, 위 = 6, 아래 = 22, 왼 = 210;
  const 높이 = 위 + 아래 + 줄.length * 칸높이;
  c.style.height = 높이 + "px";   // CSSOM (허용)
  const { g, w } = 캔버스(c, 높이);
  const 최대 = Math.max(1, ...줄.map((x) => x.초));
  const 너비 = w - 왼 - 50;
  g.font = "12px " + css("--font");
  // 눈금
  g.strokeStyle = css("--grid"); g.fillStyle = css("--text-secondary"); g.lineWidth = 1;
  const 단계 = 최대 > 200 ? 60 : 최대 > 60 ? 30 : 10;
  g.textAlign = "center";
  for (let x = 0; x <= 최대; x += 단계) {
    const px = 왼 + (x / 최대) * 너비;
    g.beginPath(); g.moveTo(px + 0.5, 위); g.lineTo(px + 0.5, 높이 - 아래); g.stroke();
    g.fillText(x + "초", px, 높이 - 6);
  }
  // 막대
  const 영역 = [];
  줄.forEach((x, i) => {
    const y = 위 + i * 칸높이;
    g.fillStyle = css("--text-secondary"); g.textAlign = "right";
    g.fillText(x.이름.length > 28 ? x.이름.slice(0, 27) + "…" : x.이름, 왼 - 8, y + 13);
    const bw = Math.max(1, (x.초 / 최대) * 너비);
    g.fillStyle = x.통과 ? css("--series-1") : css("--status-critical");
    둥근막대(g, 왼, y + 3, bw, 칸높이 - 6, 4);
    if (x.초 >= 30) { g.fillStyle = css("--text-primary"); g.textAlign = "left"; g.fillText(수(x.초, 0) + "초", 왼 + bw + 6, y + 13); }
    영역.push({ y0: y, y1: y + 칸높이, x });
  });
  const tip = $("#time-tip");
  c.onmousemove = (ev) => {
    const r = c.getBoundingClientRect();
    const my = ev.clientY - r.top;
    const 맞음 = 영역.find((a) => my >= a.y0 && my < a.y1);
    if (!맞음) { tip.style.display = "none"; return; }
    tip.replaceChildren(el("b", {}, 맞음.x.이름), el("div", {}, `${수(맞음.x.초, 1)}초 · ${맞음.x.통과 ? "통과" : "실패"}`));
    tip.style.display = "block";
    tip.style.left = Math.min(ev.clientX - r.left + 12, r.width - 260) + "px";
    tip.style.top = (my + 10) + "px";
  };
  c.onmouseleave = () => { tip.style.display = "none"; };
}

// 둥근막대: 끝(오른쪽)만 4px 둥글게, 바닥(왼쪽)은 기준선에 붙임
function 둥근막대(g, x, y, w, h, r) {
  r = Math.min(r, w, h / 2);
  g.beginPath(); g.moveTo(x, y); g.lineTo(x + w - r, y); g.quadraticCurveTo(x + w, y, x + w, y + r);
  g.lineTo(x + w, y + h - r); g.quadraticCurveTo(x + w, y + h, x + w - r, y + h); g.lineTo(x, y + h); g.closePath(); g.fill();
}

// ── 팔 · 시나리오 CRUD ───────────────────────────────────────────
const 상태 = { 팔: [], 설정: [], 시나리오: [], 실행: [], meta: null };

async function 목록새로() {
  try {
    [상태.팔, 상태.설정, 상태.시나리오, 상태.실행, 상태.meta] = await Promise.all([api("GET", "/api/arms"), api("GET", "/api/profiles"), api("GET", "/api/scenarios"), api("GET", "/api/runs"), api("GET", "/api/meta")]);
  } catch (e) { 알림(e.message); return; }
  $("#login-hint").hidden = 스냅샷 || !!나;
  팔표(); 설정표(); 시나리오표(); 실행표();
}

function 팔표() {
  const t = $("#arm-table");
  t.replaceChildren(el("thead", {}, el("tr", {}, el("th", {}, "이름"), el("th", { class: "num" }, "관절"), el("th", {}, "종류"), el("th", {}, "설명"), el("th", {}, ""))));
  const 몸 = el("tbody");
  for (const a of 상태.팔) {
    const 종류 = a.정의.종류.map((k) => (k === 0 ? "R" : "P")).join(" ");
    몸.append(el("tr", {},
      el("td", {}, a.이름, a.기본 ? el("span", { class: "chip ml6" }, "기본") : null),
      el("td", { class: "num" }, a.정의.축.length), el("td", { class: "mono" }, 종류), el("td", { class: "muted" }, a.설명),
      el("td", { class: "row end" },
        el("button", { class: "btn small crud", onclick: () => 팔편집(a, true) }, "복사"),
        a.기본 ? null : el("button", { class: "btn small crud", onclick: () => 팔편집(a, false) }, "고치기"),
        a.기본 ? null : el("button", { class: "btn small danger crud", onclick: () => 지우기("arms", a.id, a.이름) }, "지우기"))));
  }
  t.append(몸);
  숨김적용();
}

function 시나리오표() {
  const t = $("#sc-table");
  t.replaceChildren(el("thead", {}, el("tr", {}, el("th", {}, "이름"), el("th", {}, "팔"), el("th", {}, "안전설정"), el("th", { class: "num" }, "주기"), el("th", {}, "고장"), el("th", { class: "num" }, "금지구"), el("th", { class: "num" }, "실행"), el("th", {}, ""))));
  const 몸 = el("tbody");
  for (const s of 상태.시나리오) {
    몸.append(el("tr", {},
      el("td", {}, s.이름, s.기본 ? el("span", { class: "chip ml6" }, "기본") : null, s.메모 ? el("div", { class: "muted small" }, s.메모) : null),
      el("td", {}, s.팔이름), el("td", { class: "muted" }, s.안전설정이름), el("td", { class: "num" }, s.정의.주기수),
      el("td", {}, s.정의.고장.length ? s.정의.고장.map((g) => el("span", { class: "chip" }, `${g.종류} ${g.시작}–${g.끝}`)) : el("span", { class: "muted" }, "없음")),
      el("td", { class: "num" }, s.정의.금지구.length), el("td", { class: "num" }, s.실행수),
      el("td", { class: "row end" },
        el("button", { class: "btn small primary crud", onclick: (ev) => 실행하기(s, ev.currentTarget) }, "실행"),
        s.기본 ? el("button", { class: "btn small crud", onclick: () => 시나리오편집(s, true) }, "복사")
               : el("button", { class: "btn small crud", onclick: () => 시나리오편집(s) }, "고치기"),
        s.기본 ? null : el("button", { class: "btn small danger crud", onclick: () => 지우기("scenarios", s.id, s.이름) }, "지우기"))));
  }
  t.append(몸);
  숨김적용();
}

function 실행표() {
  const t = $("#run-table");
  t.replaceChildren(el("thead", {}, el("tr", {}, el("th", {}, "시각"), el("th", {}, "시나리오"), el("th", {}, "첫 정지"), el("th", { class: "num" }, "끝–목표 거리"), el("th", { class: "num" }, "참 상태 위반"), el("th", {}, ""))));
  const 몸 = el("tbody");
  for (const r of 상태.실행) {
    const y = r.요약;
    몸.append(el("tr", { class: "clickable", onclick: () => { 탭열기("player"); 재생열기(r.id); } },
      el("td", { class: "mono" }, new Date(r.시각 * 1000).toLocaleString("ko-KR")), el("td", {}, y.시나리오),
      el("td", {}, y.첫정지 ? [결과표시(y.첫정지.결과), el("span", { class: "muted" }, ` 주기 ${y.첫정지.주기}`)] : el("span", { class: "status good" }, "정지 없음")),
      el("td", { class: "num" }, y.거리 === null ? "—" : 수(y.거리, 4) + " m"),
      el("td", { class: "num" }, el("span", { class: y.위반합 ? "bad-text" : "ok-text" }, y.위반합)),
      el("td", { class: "row end" }, r.주인_id === null ? el("span", { class: "chip" }, "기본") : el("button", { class: "btn small danger crud", onclick: (ev) => { ev.stopPropagation(); 지우기("runs", r.id, "실행 " + r.id); } }, "지우기"))));
  }
  if (!상태.실행.length) 몸.append(el("tr", {}, el("td", { colspan: 6, class: "muted" }, "아직 실행 기록이 없습니다.")));
  t.append(몸);
  숨김적용();
}

// 스냅샷이면 CRUD 단추를 숨긴다
function 숨김적용() { if (스냅샷) for (const b of document.querySelectorAll(".crud, .crud-login")) b.hidden = true; }

async function 지우기(종류, id, 이름) {
  if (!confirm(`'${이름}' 을(를) 지울까요? 되돌릴 수 없습니다.`)) return;
  try { await api("DELETE", `/api/${종류}/${id}`); 알림("지웠습니다"); await 목록새로(); 재생.목록 = null; } catch (e) { 알림(e.message); }
}

async function 실행하기(s, 단추) {
  if (!나) return 인증열기("login", "로그인해야 실행할 수 있습니다");
  단추.disabled = true; 단추.textContent = "실행 중…";
  try {
    const r = await api("POST", `/api/scenarios/${s.id}/run`);
    알림(`실행 완료: ${r.요약.주기수}주기, ${r.요약.초}초`);
    await 목록새로();
    재생.목록 = null;
    탭열기("player");
    await 재생목록(r.id);
  } catch (e) { 알림(e.message); } finally { 단추.disabled = false; 단추.textContent = "실행"; }
}

// 쉼표 숫자 목록
function 숫자들(글) {
  const t = 글.trim();
  if (!t) return [];
  return t.split(/[,\s]+/).filter(Boolean).map((x) => { const v = Number(x); if (!Number.isFinite(v)) throw new Error(`숫자가 아님: ${x}`); return v; });
}

// 팔 편집 창
let 팔대상 = null;
function 팔편집(a, 복사) {
  if (!나) return 인증열기("login", "로그인해야 팔을 만듭니다");
  팔대상 = 복사 || !a ? null : a;
  const d = a ? a.정의 : { 축: [[0, 0, 1], [0, 1, 0]], 종류: [0, 0], 링크: [[0, 0, 0.2], [0.25, 0, 0]], 관절하한: [-2.6, -2.6], 관절상한: [2.6, 2.6], 작업하한: [0.05, -0.45, -0.2], 작업상한: [0.75, 0.45, 0.55], 표면높이: -0.1 };
  $("#arm-d-title").textContent = 팔대상 ? "팔 고치기" : "새 팔";
  $("#arm-name").value = a ? (복사 ? a.이름 + " 복사" : a.이름) : "";
  $("#arm-desc").value = a ? a.설명 : "";
  $("#arm-wlo").value = d.작업하한.join(", ");
  $("#arm-whi").value = d.작업상한.join(", ");
  $("#arm-surf").value = d.표면높이;
  const 몸 = $("#arm-joints");
  몸.replaceChildren();
  d.축.forEach((ax, j) => 관절줄추가(ax, d.종류[j], d.링크[j], d.관절하한[j], d.관절상한[j]));
  $("#arm-err").textContent = "";
  $("#arm-dialog").showModal();
}
function 축이름(ax) {
  const e = [[1, 0, 0], [0, 1, 0], [0, 0, 1]].findIndex((v) => v.every((x, i) => Math.abs(x - ax[i]) < 1e-12));
  return e;
}
function 관절줄추가(ax = [0, 0, 1], 종류 = 0, 링크 = [0.1, 0, 0], lo = -2.6, hi = 2.6) {
  const 몸 = $("#arm-joints");
  const e = 축이름(ax);
  const 벡터 = el("input", { type: "text", value: ax.map((x) => +x.toFixed(6)).join(", "), disabled: e >= 0 });
  const 축선택 = el("select", { onchange: () => { 벡터.disabled = 축선택.value !== "v"; } },
    ...[["0", "x"], ["1", "y"], ["2", "z"], ["v", "벡터"]].map(([v, t]) => el("option", { value: v, selected: (e >= 0 ? String(e) : "v") === v }, t)));
  const 종류선택 = el("select", {}, el("option", { value: "0", selected: 종류 === 0 }, "회전"), el("option", { value: "1", selected: 종류 === 1 }, "직동"));
  const 수칸 = (v) => el("input", { type: "number", step: "0.01", value: v });
  const tr = el("tr", {}, el("td", { class: "muted" }, ""), el("td", {}, 종류선택), el("td", {}, 축선택), el("td", {}, 벡터),
    el("td", {}, 수칸(링크[0])), el("td", {}, 수칸(링크[1])), el("td", {}, 수칸(링크[2])), el("td", {}, 수칸(lo)), el("td", {}, 수칸(hi)),
    el("td", {}, el("button", { class: "btn small danger", onclick: () => { tr.remove(); 번호매기기(); } }, "빼기")));
  몸.append(tr);
  번호매기기();
}
function 번호매기기() { [...$("#arm-joints").children].forEach((tr, i) => { tr.firstChild.textContent = i + 1; }); }
$("#arm-add-joint").addEventListener("click", () => 관절줄추가());
$("#arm-new").addEventListener("click", () => 팔편집(null, false));
$("#arm-save").addEventListener("click", async () => {
  try {
    const 축 = [], 종류 = [], 링크 = [], 하 = [], 상 = [];
    for (const tr of $("#arm-joints").children) {
      const [종, 축선, 벡, lx, ly, lz, lo, hi] = tr.querySelectorAll("select, input");
      종류.push(Number(종.value));
      축.push(축선.value === "v" ? 숫자들(벡.value) : Number(축선.value));
      링크.push([Number(lx.value), Number(ly.value), Number(lz.value)]);
      하.push(Number(lo.value)); 상.push(Number(hi.value));
    }
    const 본문 = { 이름: $("#arm-name").value, 설명: $("#arm-desc").value,
      정의: { 축, 종류, 링크, 관절하한: 하, 관절상한: 상, 작업하한: 숫자들($("#arm-wlo").value), 작업상한: 숫자들($("#arm-whi").value), 표면높이: Number($("#arm-surf").value) } };
    if (팔대상) await api("PUT", `/api/arms/${팔대상.id}`, 본문); else await api("POST", "/api/arms", 본문);
    $("#arm-dialog").close(); 알림("저장했습니다"); await 목록새로();
  } catch (e) { $("#arm-err").textContent = e.message; }
});

// 시나리오 편집 창
let 시나리오대상 = null;
function 시나리오편집(s, 복사 = false) {
  if (!나) return 인증열기("login", "로그인해야 시나리오를 만듭니다");
  시나리오대상 = s && !복사 ? s : null;
  const 팔 = s ? 상태.팔.find((a) => a.id === s.팔_id) : 상태.팔[0];
  $("#sc-profile").replaceChildren(...상태.설정.map((p) => el("option", { value: p.id, selected: s ? p.id === s.안전설정_id : p === 상태.설정[0] }, p.이름)));
  const d = s ? s.정의 : { 시작: 팔.정의.관절하한.map((lo, j) => +((lo + 팔.정의.관절상한[j]) / 2 + 0.3).toFixed(3)), 목표: null, 주기수: 300, 고장: [], 금지구: [], 접촉: false, 추적기: false, 편향: false, 씨앗: 0 };
  $("#sc-d-title").textContent = 시나리오대상 ? "시나리오 고치기" : "새 시나리오";
  $("#sc-name").value = s ? (복사 ? s.이름 + " 복사" : s.이름) : "";
  const 선택 = $("#sc-arm");
  선택.replaceChildren(...상태.팔.map((a) => el("option", { value: a.id, selected: a.id === 팔.id }, `${a.이름} (${a.정의.축.length}관절)`)));
  $("#sc-cycles").value = d.주기수; $("#sc-seed").value = d.씨앗;
  $("#sc-start").value = d.시작.join(", ");
  $("#sc-target").value = d.목표 ? d.목표.map((x) => +x.toFixed(4)).join(", ") : "";
  $("#sc-contact").checked = d.접촉; $("#sc-tracker").checked = d.추적기; $("#sc-bias").checked = d.편향;
  $("#sc-memo").value = s ? s.메모 : "";
  $("#sc-faults").replaceChildren(); d.고장.forEach((g) => 고장줄(g));
  $("#sc-spheres").replaceChildren(); d.금지구.forEach((c) => 구줄(c));
  $("#sc-err").textContent = "";
  $("#sc-dialog").showModal();
}
function 고장줄(g = { 종류: "고착", 시작: 50, 끝: 200 }) {
  const 종류 = el("select", {}, ...상태.meta.고장종류.map((k) => el("option", { value: k, selected: k === g.종류 }, k)));
  const tr = el("tr", {}, el("td", {}, 종류), el("td", {}, el("input", { type: "number", step: "1", value: g.시작 })), el("td", {}, el("input", { type: "number", step: "1", value: g.끝 })),
    el("td", {}, el("button", { class: "btn small danger", onclick: () => tr.remove() }, "빼기")));
  $("#sc-faults").append(tr);
}
function 구줄(c = { x: 0.45, y: 0, z: 0.05, r: 0.03 }) {
  const 칸 = (v) => el("td", {}, el("input", { type: "number", step: "0.01", value: +Number(v).toFixed(4) }));
  const tr = el("tr", {}, 칸(c.x), 칸(c.y), 칸(c.z), 칸(c.r), el("td", {}, el("button", { class: "btn small danger", onclick: () => tr.remove() }, "빼기")));
  $("#sc-spheres").append(tr);
}
$("#sc-add-fault").addEventListener("click", () => 고장줄());
$("#sc-add-sphere").addEventListener("click", () => 구줄());
$("#sc-sphere-mid").addEventListener("click", () => {
  try {
    const 팔 = 상태.팔.find((a) => a.id === Number($("#sc-arm").value));
    const p = 순기구학(팔.정의, 숫자들($("#sc-start").value)).끝;
    const t = 숫자들($("#sc-target").value);
    if (t.length !== 3) throw new Error("목표를 먼저 넣으세요");
    구줄({ x: (p[0] + t[0]) / 2, y: (p[1] + t[1]) / 2, z: (p[2] + t[2]) / 2, r: 0.03 });
  } catch (e) { $("#sc-err").textContent = e.message; }
});
$("#sc-new").addEventListener("click", () => 시나리오편집(null));
$("#sc-save").addEventListener("click", async () => {
  try {
    const 목표 = 숫자들($("#sc-target").value);
    const 본문 = { 이름: $("#sc-name").value, 팔_id: Number($("#sc-arm").value), 안전설정_id: Number($("#sc-profile").value), 메모: $("#sc-memo").value,
      정의: { 시작: 숫자들($("#sc-start").value), 목표: 목표.length ? 목표 : null, 주기수: Number($("#sc-cycles").value), 씨앗: Number($("#sc-seed").value),
        접촉: $("#sc-contact").checked, 추적기: $("#sc-tracker").checked, 편향: $("#sc-bias").checked,
        고장: [...$("#sc-faults").children].map((tr) => { const [k, a, b] = tr.querySelectorAll("select, input"); return { 종류: k.value, 시작: Number(a.value), 끝: Number(b.value) }; }),
        금지구: [...$("#sc-spheres").children].map((tr) => { const [x, y, z, r] = [...tr.querySelectorAll("input")].map((i) => Number(i.value)); return { x, y, z, r }; }) } };
    if (시나리오대상) await api("PUT", `/api/scenarios/${시나리오대상.id}`, 본문); else await api("POST", "/api/scenarios", 본문);
    $("#sc-dialog").close(); 알림("저장했습니다"); await 목록새로();
  } catch (e) { $("#sc-err").textContent = e.message; }
});
for (const b of document.querySelectorAll("dialog [data-close]")) b.addEventListener("click", () => b.closest("dialog").close());

// ── 순기구학 (모델3.끝위치 와 같은 식 — 화면에서 팔 마디 위치를 그리려고) ─────
// 출처: [S20] 로드리게스 회전 공식 — 대각 a² + (1−a²)c
function 회전행렬(a, c, s) {
  const [x, y, z] = a, t = 1 - c;
  return [[x * x + (1 - x * x) * c, t * x * y - s * z, t * x * z + s * y],
          [t * x * y + s * z, y * y + (1 - y * y) * c, t * y * z - s * x],
          [t * x * z - s * y, t * y * z + s * x, z * z + (1 - z * z) * c]];
}
const 곱 = (A, B) => A.map((r) => [0, 1, 2].map((k) => r[0] * B[0][k] + r[1] * B[1][k] + r[2] * B[2][k]));
const 돌림 = (R, v) => R.map((r) => r[0] * v[0] + r[1] * v[1] + r[2] * v[2]);
function 순기구학(정의, q) {
  let R = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  let p = [0, 0, 0];
  const 마디 = [[0, 0, 0]];
  정의.축.forEach((ax, j) => {
    if (정의.종류[j] === 0) R = 곱(R, 회전행렬(ax, Math.cos(q[j]), Math.sin(q[j])));
    else { const a = 돌림(R, ax); p = p.map((x, i) => x + q[j] * a[i]); 마디.push(p.slice()); }
    const w = 돌림(R, 정의.링크[j]);
    p = p.map((x, i) => x + w[i]);
    마디.push(p.slice());
  });
  return { 마디, 끝: p };
}

// ── 재생 ─────────────────────────────────────────────────────────
const 재생 = { 자료: null, 목록: null, k: 0, 재생중: false, 시점: { 방위: -0.9, 기울: 0.45, 확대: 1 }, 캐시: null };

async function 재생목록(고를 = null) {
  if (!재생.목록) { try { 재생.목록 = await api("GET", "/api/runs"); } catch (e) { 알림(e.message); return; } }
  const s = $("#run-select");
  s.replaceChildren(...재생.목록.map((r) => el("option", { value: r.id }, `#${r.id} ${r.요약.시나리오} · ${new Date(r.시각 * 1000).toLocaleTimeString("ko-KR")}`)));
  $("#player-empty").hidden = 재생.목록.length > 0;
  $("#player").hidden = 재생.목록.length === 0;
  if (!재생.목록.length) return;
  const id = 고를 ?? (재생.자료 ? 재생.자료.id : 재생.목록[0].id);
  s.value = id;
  await 재생열기(id);
}
$("#run-select").addEventListener("change", (e) => 재생열기(Number(e.target.value)));

async function 재생열기(id) {
  if (!재생.목록) return 재생목록(id);
  let r;
  try { r = await api("GET", `/api/runs/${id}`); } catch (e) { 알림(e.message); return; }
  $("#run-select").value = id;
  $("#player-empty").hidden = true; $("#player").hidden = false;
  재생보이기(r);
}

// 재생보이기(r): 실행 기록 하나를 재생 화면에 올린다 (내 실행·게시판 공유 실행 모두)
function 재생보이기(r) {
  $("#player-empty").hidden = true; $("#player").hidden = false;
  재생.자료 = r; 재생.k = 0; 정지();
  const 장 = r.궤적.장면, 주 = r.궤적.주기;
  const 정의 = { 축: 장.축, 종류: 장.종류, 링크: 장.링크 };
  // 마디 위치·끝 속도는 한 번만 계산해 둔다
  재생.캐시 = 주.map((x, i) => ({ 마디: 순기구학(정의, x.q).마디, 끝속도: i ? Math.hypot(...x.끝.map((v, j) => v - 주[i - 1].끝[j])) / 장.주기 : 0 }));
  const y = r.요약;
  $("#run-summary").textContent = `${y.시나리오} · ${y.팔} · ${y.주기수}주기 · 계산 ${y.초}초 · ` + (y.거리 === null ? "목표 없음" : `끝–목표 ${수(y.거리, 4)} m`) + ` · 참 상태 위반 ${y.위반합}`;
  const sc = $("#scrub"); sc.max = 주.length - 1; sc.value = 0;
  사건표();
  재생그리기();
  const 내것 = 나 && r.주인_id === 나.id;
  $("#run-export").hidden = 스냅샷 || !내것; $("#run-share").hidden = 스냅샷 || !내것;
}

function 사건표() {
  const 주 = 재생.자료.궤적.주기;
  const t = $("#event-table");
  t.replaceChildren(el("thead", {}, el("tr", {}, el("th", { class: "num" }, "주기 구간"), el("th", { class: "num" }, "시작 시각(초)"), el("th", {}, "결과"), el("th", {}, "사유"), el("th", {}, "걸린 고장"))));
  // 1) 같은 결과·같은 고장이 이어지는 구간으로 묶는다
  const 구간 = [];
  for (const x of 주) {
    const 열쇠 = x.결과 + "|" + x.고장.join(",");
    const 끝 = 구간[구간.length - 1];
    if (끝 && 끝.열쇠 === 열쇠) { 끝.끝 = x.k; 끝.수 += 1; } else 구간.push({ 열쇠, 시작: x.k, 끝: x.k, 수: 1, x });
  }
  // 2) 두 결과가 짧게(3주기 이하) 번갈아 나오는 구간은 '교대' 한 줄로 합친다 (예: 통과 ↔ 제약정지 — 경계에서 멈췄다 다시 시도)
  const 줄 = [];
  for (let i = 0; i < 구간.length; i++) {
    const a = 구간[i], b = 구간[i + 1];
    if (b && a.수 <= 3 && b.수 <= 3 && a.x.고장.join() === b.x.고장.join()) {
      let j = i + 2;
      while (j < 구간.length && 구간[j].수 <= 3 && 구간[j].열쇠 === 구간[j - 2].열쇠) j++;
      if (j - i >= 4) { 줄.push({ 교대: [a, b], 시작: a.시작, 끝: 구간[j - 1].끝, 번: j - i }); i = j - 1; continue; }
    }
    줄.push({ 하나: a, 시작: a.시작, 끝: a.끝 });
  }
  const 몸 = el("tbody");
  for (const r of 줄) {
    const x = r.하나 ? r.하나.x : r.교대[1].x.결과 !== "안전명령" ? r.교대[1].x : r.교대[0].x;
    const 결과칸 = r.하나 ? 결과표시(x.결과) : el("span", {}, 결과표시(r.교대[0].x.결과), " ↔ ", 결과표시(r.교대[1].x.결과), el("span", { class: "muted" }, ` 교대 ${r.번}번`));
    몸.append(el("tr", { class: "clickable", onclick: () => 이동(r.시작) },
      el("td", { class: "num" }, r.시작 === r.끝 ? r.시작 : `${r.시작}–${r.끝}`), el("td", { class: "num" }, 수(주[r.시작].t, 2)), el("td", {}, 결과칸),
      el("td", { class: "muted" }, x.사유), el("td", {}, x.고장.map((g) => el("span", { class: "chip" }, g)))));
  }
  t.append(몸);
}

function 이동(k) { 재생.k = Math.max(0, Math.min(k, 재생.자료.궤적.주기.length - 1)); $("#scrub").value = 재생.k; 재생그리기(); }
$("#scrub").addEventListener("input", (e) => { 정지(); 이동(Number(e.target.value)); });
function 정지() { 재생.재생중 = false; $("#play").textContent = "▶"; $("#play").setAttribute("aria-label", "재생"); }
$("#play").addEventListener("click", () => {
  if (재생.재생중) return 정지();
  if (재생.k >= 재생.자료.궤적.주기.length - 1) 재생.k = 0;
  재생.재생중 = true; $("#play").textContent = "❚❚"; $("#play").setAttribute("aria-label", "멈춤");
  let 지난 = performance.now(), 남음 = 0;
  const 걸음 = (지금) => {
    if (!재생.재생중) return;
    남음 += (지금 - 지난) / 1000 * Number($("#speed").value) / 재생.자료.궤적.장면.주기; 지난 = 지금;
    const 칸 = Math.floor(남음); 남음 -= 칸;
    if (칸) 이동(재생.k + 칸);
    if (재생.k >= 재생.자료.궤적.주기.length - 1) return 정지();
    requestAnimationFrame(걸음);
  };
  requestAnimationFrame(걸음);
});
window.addEventListener("resize", () => { if (재생.자료 && !$("#tab-player").hidden) 재생그리기(); if (개요.자료 && !$("#tab-overview").hidden) 시간그래프(개요.자료); });

function 재생그리기() {
  if (!재생.자료) return;
  const x = 재생.자료.궤적.주기[재생.k];
  const 장 = 재생.자료.궤적.장면;
  $("#cur-title").textContent = `주기 ${x.k} / ${재생.자료.궤적.주기.length - 1}`;
  $("#cur-result").replaceChildren(결과표시(x.결과));
  $("#cur-t").textContent = 수(x.t, 2) + " 초";
  $("#cur-s").textContent = x.배율 === null ? "— (제동·정지)" : 수(x.배율, 4);
  $("#cur-why").textContent = x.사유 || "—";
  $("#cur-tip").textContent = x.끝.map((v) => 수(v, 4)).join(", ");
  $("#cur-f").textContent = `${수(x.힘, 2)} N (최대 ${장.최대힘} N)`;
  $("#cur-fault").replaceChildren(...(x.고장.length ? x.고장.map((g) => el("span", { class: "chip" }, g)) : [el("span", { class: "muted" }, "없음")]));
  $("#cur-viol").replaceChildren(x.위반.length ? el("span", { class: "status critical" }, x.위반.join(", ")) : el("span", { class: "status good" }, "없음"));
  // 가능표: 실제로 낸 속도로 다시 계산한 값 + 판정기가 '명령으로는 안 된다' 고 막은 제약(→ 제동으로 바꿈)
  const 막힘 = new Set(x.막힘 || []);
  $("#cur-flags").replaceChildren(...장.제약이름.map((이름, i) => {
    const ok = x.표 ? x.표[i] : null;
    const [등급, 글] = ok === false ? ["critical", "실제 속도도 불가"] : 막힘.has(이름) ? ["warning", "명령은 불가 → 제동"] : ok === null ? ["neutral", "—"] : ["good", "가능"];
    return el("div", { class: "flag" + (등급 === "critical" ? " no" : "") }, el("span", { class: "status " + 등급 }, ""), el("b", {}, 이름), el("span", { class: "muted" }, 글));
  }));
  const 입 = x.입력;
  $("#cur-input").replaceChildren(...(입 ? [["시각", 수(입.시각, 3)], ["엔코더 A", 입.qa.map((v) => (typeof v === "number" ? v.toFixed(4) : v)).join(" ")],
    ["엔코더 B", 입.qb.map((v) => (typeof v === "number" ? v.toFixed(4) : v)).join(" ")], ["타코 적분", 입.타코.map((v) => (typeof v === "number" ? v.toFixed(4) : v)).join(" ")],
    ["힘 센서", 수(입.힘, 3) + " N"], ["끝 추적기", 입.끝 ? 입.끝.map((v) => 수(v, 4)).join(" ") : "없음"], ["적용 번호", 입.적용], ["목표", 입.목표 ? 입.목표.map((v) => 수(v, 3)).join(" ") : "없음"]]
    : [["패킷", "없음 (끊김 — 장치가 스스로 제동)"]]).flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, String(v))]));
  그리기3d();
  그래프들();
}

// 3차원 보기: 방위·기울기로 돌린 정사영 (z 가 위)
function 투영(p, 틀) {
  const { 방위, 기울, 확대 } = 재생.시점;
  const ca = Math.cos(방위), sa = Math.sin(방위), cb = Math.cos(기울), sb = Math.sin(기울);
  const x = p[0] - 틀.중심[0], y = p[1] - 틀.중심[1], z = p[2] - 틀.중심[2];
  const x1 = ca * x - sa * y, y1 = sa * x + ca * y;
  const 깊이 = cb * y1 + sb * z, 위 = -sb * y1 + cb * z;
  return [틀.w / 2 + x1 * 틀.배 * 확대, 틀.h / 2 - 위 * 틀.배 * 확대, 깊이];
}
function 그리기3d() {
  const c = $("#view3d");
  const { g, w, h } = 캔버스(c, 440);
  const 장 = 재생.자료.궤적.장면, 주 = 재생.자료.궤적.주기;
  const lo = 장.작업하한, hi = 장.작업상한;
  const 반 = Math.max(hi[0] - Math.min(lo[0], 0), hi[1] - lo[1], hi[2] - Math.min(lo[2], 장.표면높이)) * 0.62 + 0.05;
  const 틀 = { w, h, 배: Math.min(w, h) / (2 * 반), 중심: [(Math.min(lo[0], 0) + hi[0]) / 2, (lo[1] + hi[1]) / 2, (Math.min(lo[2], 장.표면높이) + hi[2]) / 2] };
  const 선 = (a, b) => { const p = 투영(a, 틀), q = 투영(b, 틀); g.beginPath(); g.moveTo(p[0], p[1]); g.lineTo(q[0], q[1]); g.stroke(); };
  // 표면 (격자)
  g.strokeStyle = css("--grid"); g.lineWidth = 1;
  const z0 = 장.표면높이;
  for (let i = 0; i <= 10; i++) {
    const t = i / 10;
    선([lo[0] + t * (hi[0] - lo[0]) - 0.1, lo[1] - 0.1, z0], [lo[0] + t * (hi[0] - lo[0]) - 0.1, hi[1] + 0.1, z0]);
    선([lo[0] - 0.1, lo[1] + t * (hi[1] - lo[1]), z0], [hi[0] + 0.1, lo[1] + t * (hi[1] - lo[1]), z0]);
  }
  // 작업 공간 상자 (점선)
  g.strokeStyle = css("--axis"); g.setLineDash([4, 4]);
  const 꼭 = []; for (const a of [lo[0], hi[0]]) for (const b of [lo[1], hi[1]]) for (const cc of [lo[2], hi[2]]) 꼭.push([a, b, cc]);
  for (let i = 0; i < 8; i++) for (let j = i + 1; j < 8; j++) { const d = [0, 1, 2].filter((k) => 꼭[i][k] !== 꼭[j][k]).length; if (d === 1) 선(꼭[i], 꼭[j]); }
  g.setLineDash([]);
  // 좌표축 표시
  g.lineWidth = 1.5; g.font = "11px " + css("--font");
  [["x", [0.12, 0, 0]], ["y", [0, 0.12, 0]], ["z", [0, 0, 0.12]]].forEach(([n, v]) => { g.strokeStyle = css("--text-secondary"); 선([0, 0, 0], v); const p = 투영(v, 틀); g.fillStyle = css("--text-secondary"); g.fillText(n, p[0] + 3, p[1] - 3); });
  // 금지구
  for (const s of 장.금지구) {
    const p = 투영([s.x, s.y, s.z], 틀);
    g.beginPath(); g.arc(p[0], p[1], s.r * 틀.배 * 재생.시점.확대, 0, Math.PI * 2);
    g.fillStyle = css("--status-critical") + "33"; g.fill(); g.strokeStyle = css("--status-critical"); g.lineWidth = 1.5; g.stroke();
  }
  // 목표
  if (장.목표) {
    const p = 투영(장.목표, 틀);
    g.strokeStyle = css("--text-primary"); g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(p[0] - 6, p[1] - 6); g.lineTo(p[0] + 6, p[1] + 6); g.moveTo(p[0] + 6, p[1] - 6); g.lineTo(p[0] - 6, p[1] + 6); g.stroke();
    g.fillStyle = css("--text-secondary"); g.fillText("목표", p[0] + 8, p[1] + 4);
  }
  // 끝 궤적 (지금까지)
  g.strokeStyle = css("--series-1"); g.lineWidth = 2; g.beginPath();
  for (let i = 0; i <= 재생.k; i++) { const p = 투영(주[i].끝, 틀); if (i) g.lineTo(p[0], p[1]); else g.moveTo(p[0], p[1]); }
  g.stroke();
  // 팔
  const 마디 = 재생.캐시[재생.k].마디;
  g.strokeStyle = css("--text-primary"); g.lineWidth = 4; g.lineCap = "round"; g.lineJoin = "round";
  g.beginPath(); 마디.forEach((m, i) => { const p = 투영(m, 틀); if (i) g.lineTo(p[0], p[1]); else g.moveTo(p[0], p[1]); }); g.stroke();
  g.fillStyle = css("--surface-1"); g.lineWidth = 2;
  for (const m of 마디.slice(0, -1)) { const p = 투영(m, 틀); g.beginPath(); g.arc(p[0], p[1], 4, 0, Math.PI * 2); g.fill(); g.stroke(); }
  // 끝 (결과 색)
  const 끝 = 투영(마디[마디.length - 1], 틀), x = 주[재생.k];
  g.beginPath(); g.arc(끝[0], 끝[1], 6, 0, Math.PI * 2); g.fillStyle = css(등급색[(결과등급[x.결과] || ["serious"])[0]]); g.fill();
  g.strokeStyle = css("--surface-1"); g.lineWidth = 2; g.stroke();
}
// 끌어서 돌리기·휠 확대
(function () {
  const c = $("#view3d");
  let 끌기 = null;
  c.addEventListener("pointerdown", (e) => { 끌기 = [e.clientX, e.clientY, 재생.시점.방위, 재생.시점.기울]; c.setPointerCapture(e.pointerId); });
  c.addEventListener("pointermove", (e) => { if (!끌기 || !재생.자료) return; 재생.시점.방위 = 끌기[2] - (e.clientX - 끌기[0]) * 0.01; 재생.시점.기울 = Math.max(-1.4, Math.min(1.4, 끌기[3] + (e.clientY - 끌기[1]) * 0.01)); 그리기3d(); });
  c.addEventListener("pointerup", () => { 끌기 = null; });
  c.addEventListener("wheel", (e) => { if (!재생.자료) return; e.preventDefault(); 재생.시점.확대 = Math.max(0.4, Math.min(4, 재생.시점.확대 * (e.deltaY < 0 ? 1.1 : 1 / 1.1))); 그리기3d(); }, { passive: false });
})();

// 시간 그래프들 (공통 가로축 = 주기). 지금 주기에 세로선, 누르면 그 주기로 이동, 올리면 값 표시
const 여백 = { 왼: 46, 오른: 12, 위: 8, 아래: 18 };
function 그래프틀(c, 높이) {
  const { g, w, h } = 캔버스(c, 높이);
  const n = 재생.자료.궤적.주기.length;
  const x = (k) => 여백.왼 + (k / Math.max(1, n - 1)) * (w - 여백.왼 - 여백.오른);
  return { g, w, h, n, x };
}
function 선그래프(id, 계열들, 참조, 높이 = 120, 단위 = "") {
  const c = $(id);
  const { g, w, h, n, x } = 그래프틀(c, 높이);
  const 값들 = 계열들.flatMap((s) => s.값.filter((v) => v !== null));
  let 최대 = Math.max(참조 ?? 0, ...값들, 1e-9) * 1.1, 최소 = Math.min(0, ...값들);
  const y = (v) => 여백.위 + (1 - (v - 최소) / (최대 - 최소)) * (h - 여백.위 - 여백.아래);
  g.font = "11px " + css("--font"); g.fillStyle = css("--text-secondary"); g.strokeStyle = css("--grid"); g.lineWidth = 1;
  for (let i = 0; i <= 3; i++) { const v = 최소 + (i / 3) * (최대 - 최소); const py = Math.round(y(v)) + 0.5; g.beginPath(); g.moveTo(여백.왼, py); g.lineTo(w - 여백.오른, py); g.stroke(); g.textAlign = "right"; g.fillText(v.toFixed(최대 < 2 ? 2 : 0), 여백.왼 - 6, py + 4); }
  g.strokeStyle = css("--axis"); g.beginPath(); g.moveTo(여백.왼, h - 여백.아래 + 0.5); g.lineTo(w - 여백.오른, h - 여백.아래 + 0.5); g.stroke();
  g.textAlign = "center"; for (let i = 0; i <= 4; i++) { const k = Math.round(i / 4 * (n - 1)); g.fillText(String(k), x(k), h - 4); }
  if (참조 !== null && 참조 !== undefined) { g.strokeStyle = css("--status-critical"); g.setLineDash([5, 4]); g.lineWidth = 1.5; g.beginPath(); g.moveTo(여백.왼, y(참조)); g.lineTo(w - 여백.오른, y(참조)); g.stroke(); g.setLineDash([]); }
  for (const s of 계열들) {
    g.strokeStyle = css(s.색); g.lineWidth = 2; g.beginPath(); let 펜 = false;
    s.값.forEach((v, k) => { if (v === null) { 펜 = false; return; } if (펜) g.lineTo(x(k), y(v)); else { g.moveTo(x(k), y(v)); 펜 = true; } });
    g.stroke();
  }
  커서(g, x(재생.k), h);
  상호작용(c, x, n, (k) => 계열들.map((s) => `${s.이름} ${s.값[k] === null ? "—" : 수(s.값[k], 3) + 단위}`));
}
function 커서(g, px, h) { g.strokeStyle = css("--text-primary"); g.lineWidth = 1; g.beginPath(); g.moveTo(Math.round(px) + 0.5, 여백.위 - 4); g.lineTo(Math.round(px) + 0.5, h - 여백.아래); g.stroke(); }
function 상호작용(c, x, n, 글들) {
  const tip = $("#chart-tip");
  const 주기 = (ev) => { const r = c.getBoundingClientRect(); const px = ev.clientX - r.left; let k = Math.round((px - 여백.왼) / (r.width - 여백.왼 - 여백.오른) * (n - 1)); return Math.max(0, Math.min(n - 1, k)); };
  c.onmousemove = (ev) => {
    const k = 주기(ev); const x0 = 재생.자료.궤적.주기[k];
    tip.replaceChildren(el("b", {}, `주기 ${k} · ${수(x0.t, 2)}초`), ...글들(k).map((t) => el("div", {}, t)));
    const 부모 = c.closest(".charts").getBoundingClientRect(), r = c.getBoundingClientRect();
    tip.style.display = "block"; tip.style.left = Math.min(ev.clientX - 부모.left + 14, 부모.width - 220) + "px"; tip.style.top = (r.top - 부모.top + 8) + "px";
  };
  c.onmouseleave = () => { tip.style.display = "none"; };
  c.onclick = (ev) => { 정지(); 이동(주기(ev)); };
}
function 그래프들() {
  const 주 = 재생.자료.궤적.주기, 장 = 재생.자료.궤적.장면;
  // 결과 띠
  const c = $("#c-strip");
  const { g, w, h, n, x } = 그래프틀(c, 34);
  const 칸 = (w - 여백.왼 - 여백.오른) / Math.max(1, n);
  주.forEach((p, k) => { g.fillStyle = css(등급색[(결과등급[p.결과] || ["serious"])[0]]); g.fillRect(여백.왼 + k * 칸, 6, Math.max(1, 칸 - (칸 > 4 ? 1 : 0)), h - 12); });
  커서(g, x(재생.k) , h + 여백.아래 - 4);
  상호작용(c, x, n, (k) => [`결과 ${(결과등급[주[k].결과] || [0, 주[k].결과])[1]}`, 주[k].사유 ? 주[k].사유.slice(0, 60) : ""]);
  const 나온 = [...new Set(주.map((p) => p.결과))];
  $("#strip-legend").replaceChildren(...나온.map((k) => el("span", { class: "swatch c-" + (결과등급[k] || ["serious"])[0] }, (결과등급[k] || [0, k])[1])));
  선그래프("#c-s", [{ 이름: "배율", 값: 주.map((p) => p.배율), 색: "--series-1" }], null);
  선그래프("#c-f", [{ 이름: "접촉힘", 값: 주.map((p) => p.힘), 색: "--series-2" }], 장.최대힘, 120, " N");
  선그래프("#c-v", [{ 이름: "끝 속도", 값: 재생.캐시.map((p) => p.끝속도), 색: "--series-1" }], 장.최대끝속도, 120, " m/s");
}

// ── 요구사항 ─────────────────────────────────────────────────────
async function 요구사항() {
  let r;
  try { r = await api("GET", "/api/requirements"); } catch (e) { $("#req-table").append(el("tr", {}, el("td", {}, e.message))); return; }
  const 그리기 = () => {
    const 찾 = $("#req-filter").value.trim();
    const 줄 = r.요구사항.filter((x) => !찾 || (x.번호 + x.문구 + x.위해.join(" ") + x.위해.map((h) => r.위해[h] || "").join(" ")).includes(찾));
    $("#req-count").textContent = `${줄.length}개 · 근거 모두 통과 ${줄.filter((x) => x.통과).length}개`;
    const t = $("#req-table");
    t.replaceChildren(el("thead", {}, el("tr", {}, el("th", {}, "번호"), el("th", {}, "요구사항"), el("th", {}, "막는 위해"), el("th", {}, "검증 근거"), el("th", {}, "상태"))));
    const 몸 = el("tbody");
    for (const x of 줄) {
      몸.append(el("tr", {}, el("td", { class: "mono" }, x.번호), el("td", { class: "wide" }, x.문구),
        el("td", {}, x.위해.map((h) => el("span", { class: "chip", title: r.위해[h] || "" }, `${h} ${r.위해[h] || ""}`))),
        el("td", {}, x.근거.map((g) => el("div", { class: "status small " + (g.통과 ? "good" : "critical") }, g.설명))),
        el("td", {}, el("span", { class: "status " + (x.통과 ? "good" : "critical") }, x.통과 ? "근거 통과" : "근거 부족"))));
    }
    t.append(몸);
  };
  $("#req-filter").addEventListener("input", 그리기);
  그리기();
}

// ── 출처 ─────────────────────────────────────────────────────────
async function 출처() {
  let r;
  try { r = await api("GET", "/api/sources"); } catch (e) { $("#src-body").append(el("div", { class: "card" }, e.message)); return; }
  const 몸 = $("#src-body");
  const 절들 = [...new Set(r.기존.map((x) => x.절))];
  // 마크다운의 `코드`·*기울임* 표시는 떼고 글로만 넣는다
  const 맨글 = (s) => s.replace(/`/g, "").replace(/\*/g, "");
  for (const 절 of 절들) {
    const t = el("table", {}, el("thead", {}, el("tr", {}, el("th", {}, "번호"), el("th", {}, "출처"), el("th", {}, "이 프로젝트에서 쓴 것"), el("th", {}, "쓰인 곳"))));
    const tb = el("tbody");
    for (const x of r.기존.filter((y) => y.절 === 절)) tb.append(el("tr", {}, el("td", { class: "mono" }, x.번호), el("td", { class: "wide2" }, 맨글(x.출처)), el("td", {}, 맨글(x.쓴것)), el("td", { class: "mono muted" }, 맨글(x.쓰인곳))));
    t.append(tb);
    몸.append(el("div", { class: "card src-sec" }, el("h3", {}, 절), el("div", { class: "table-wrap" }, t)));
  }
  몸.append(el("div", { class: "card src-sec" }, el("h3", {}, "이 프로젝트에서 구성한 것 (선행기술 조사 미완 — 새롭다고 단정하지 않음)"),
    el("ol", {}, r.고유.map((x) => el("li", { class: "li6" }, 맨글(x.replace(/^\d+\.\s*/, "")).replace(/\*\*/g, ""))))));
}


// ── 안전설정 (한계 · 판정기 허용치 · 센서 모델) ─────────────────────
// 설정표(): 안전설정 목록을 표로 그린다 (기본 설정은 '복사'만, 내 설정은 고치기·지우기도)
function 설정표() {
  const t = $("#pf-table");
  t.replaceChildren(el("thead", {}, el("tr", {}, el("th", {}, "이름"), el("th", { class: "num" }, "최대힘"), el("th", { class: "num" }, "끝 속도"), el("th", { class: "num" }, "관절 속도"),
    el("th", { class: "num" }, "가속 / 제동"), el("th", { class: "num" }, "엔코더 잡음"), el("th", {}, "설명"), el("th", {}, ""))));
  const 몸 = el("tbody");
  for (const p of 상태.설정) {
    const 한 = p.정의.한계, 센 = p.정의.센서;
    몸.append(el("tr", {},
      el("td", {}, p.이름, p.기본 ? el("span", { class: "chip ml6" }, "기본") : null),
      el("td", { class: "num" }, 수(한.최대힘, 1) + " N"), el("td", { class: "num" }, 수(한.최대끝속도, 2) + " m/s"), el("td", { class: "num" }, 수(한.최대관절속도, 2)),
      el("td", { class: "num" }, `${수(한.최대가속, 1)} / ${수(한.제동가속, 1)}`), el("td", { class: "num" }, 센.엔코더잡음.toExponential(1)),
      el("td", { class: "muted" }, p.설명),
      el("td", { class: "row end" },
        el("button", { class: "btn small crud", onclick: () => 설정편집(p, true) }, "복사"),
        p.기본 ? null : el("button", { class: "btn small crud", onclick: () => 설정편집(p, false) }, "고치기"),
        p.기본 ? null : el("button", { class: "btn small danger crud", onclick: () => 지우기("profiles", p.id, p.이름) }, "지우기"))));
  }
  t.append(몸);
  숨김적용();
}
let 설정대상 = null;
// 설정칸채우기(정의): meta 의 칸 설명(범위·뜻)으로 숫자 입력칸을 만들고 정의의 값을 넣는다
//   '자동' 칸은 체크하면 비워 두고(null) 서버가 관계식으로 정한다
function 설정칸채우기(정의) {
  const m = 상태.meta;
  const 칸 = (묶음, 이름, [lo, hi, 설명], 값, 자동) => {
    const 입력 = el("input", { type: "number", step: "any", min: lo, max: hi, value: 값 ?? "", dataset: { 묶음, 이름 }, disabled: 자동 && 값 === null });
    const 상자 = 자동 ? el("label", { class: "check small" }, el("input", { type: "checkbox", checked: 값 === null, onchange: (e) => { 입력.disabled = e.target.checked; } }), "자동") : null;
    return el("label", { class: "field", title: `${lo} ~ ${hi}` }, `${이름} — ${설명}`, 입력, 상자);
  };
  $("#pf-limits").replaceChildren(...Object.entries(m.한계칸).map(([k, v]) => 칸("한계", k, v, 정의.한계[k], false)));
  $("#pf-judge").replaceChildren(...Object.entries(m.판정기칸).map(([k, v]) => 칸("판정기", k, v, 정의.판정기[k], m.자동칸.includes(k))));
  $("#pf-sensor").replaceChildren(...Object.entries(m.센서칸).map(([k, v]) => 칸("센서", k, v, 정의.센서[k], false)));
}
// 설정편집(p, 복사): 안전설정 대화상자를 연다 (p 없으면 새로, 복사면 이름 뒤에 '복사')
function 설정편집(p, 복사) {
  if (!나) return 인증열기("login", "로그인해야 안전설정을 만듭니다");
  설정대상 = p && !복사 ? p : null;
  $("#pf-d-title").textContent = 설정대상 ? "안전설정 고치기" : "새 안전설정";
  $("#pf-name").value = p ? (복사 ? p.이름 + " 복사" : p.이름) : "";
  $("#pf-desc").value = p ? p.설명 : "";
  설정칸채우기(p ? p.정의 : 상태.meta.기본안전설정);
  $("#pf-err").textContent = "";
  $("#pf-dialog").showModal();
}
$("#pf-new").addEventListener("click", () => 설정편집(null, false));
$("#pf-reset").addEventListener("click", () => 설정칸채우기(상태.meta.기본안전설정));
$("#pf-save").addEventListener("click", async () => {
  try {
    const 정의 = { 한계: {}, 판정기: {}, 센서: {} };
    for (const i of document.querySelectorAll("#pf-dialog input[data-묶음]")) {
      const v = i.disabled ? null : Number(i.value);
      if (v !== null && (i.value === "" || !Number.isFinite(v))) throw new Error(`${i.dataset.이름}: 숫자를 넣으세요`);
      정의[i.dataset.묶음][i.dataset.이름] = v;
    }
    const 본문 = { 이름: $("#pf-name").value, 설명: $("#pf-desc").value, 정의 };
    const r = 설정대상 ? await api("PUT", `/api/profiles/${설정대상.id}`, 본문) : await api("POST", "/api/profiles", 본문);
    $("#pf-dialog").close();
    알림(r.경고 && r.경고.length ? "저장했습니다 · 경고: " + r.경고.join(" / ") : "저장했습니다");
    await 목록새로();
  } catch (e) { $("#pf-err").textContent = e.message; }
});

// ── 계정 (로그인 · 회원가입 · 재설정 · 내 계정) ──────────────────────
// 인증표시(): 머리줄의 로그인 단추 / '아이디 · 요금제' 를 그리고, 로그인했을 때만 보일 칸을 켜고 끈다
function 인증표시() {
  const 칸 = $("#auth-area");
  칸.replaceChildren();
  if (스냅샷) return;
  if (나) {
    칸.append(el("span", { class: "who" }, `${나.아이디} · ${나.요금제}${나.역할 === "관리자" ? " · 관리자" : ""}`),
      el("button", { class: "btn small", onclick: 계정열기 }, "내 계정"));
  } else {
    칸.append(el("button", { class: "btn small primary", onclick: () => 인증열기("login") }, "로그인 · 회원가입"));
  }
  $("#tab-admin-btn").hidden = !(나 && 나.역할 === "관리자");
  for (const e of document.querySelectorAll("[data-logged-in]")) e.hidden = !나;
  for (const e of document.querySelectorAll("[data-need-login]")) e.hidden = !!나;
  for (const e of document.querySelectorAll(".crud-login")) e.hidden = !나;
  if ($("#login-hint")) $("#login-hint").hidden = !!나;
}
let 인증모드 = "login";
// 인증열기(모드, 말): 로그인·회원가입·재설정 대화상자를 연다 (말: 위에 보일 안내)
function 인증열기(모드 = "login", 말 = "") {
  if (스냅샷) return;
  인증모드 = 모드;
  for (const b of document.querySelectorAll("#auth-tabs button")) b.setAttribute("aria-selected", String(b.dataset.auth === 모드));
  for (const p of document.querySelectorAll("[data-auth-pane]")) p.hidden = p.dataset.authPane !== 모드;
  $("#auth-go").textContent = { login: "로그인", signup: "가입하기", reset: "비밀번호 바꾸기" }[모드];
  $("#auth-err").textContent = 말;
  if (!$("#auth-dialog").open) $("#auth-dialog").showModal();
}
for (const b of document.querySelectorAll("#auth-tabs button")) b.addEventListener("click", () => 인증열기(b.dataset.auth));
for (const b of document.querySelectorAll("[data-open-auth]")) b.addEventListener("click", () => 인증열기("login"));
// 로그인됨(사용자, 말): 로그인·가입이 끝났을 때 — 화면을 그 사람 기준으로 다시 읽는다
async function 로그인됨(사용자, 말) {
  나 = 사용자;
  $("#auth-dialog").close();
  인증표시();
  알림(말);
  // 계정에 따라 달라지는 탭만 다시 읽게 표시한다 (개요·요구사항·출처는 누구에게나 같다)
  for (const k of ["scenarios", "player", "research", "board", "storage", "plans", "admin"]) 불러옴[k] = false;
  재생.목록 = null;
  // 보고 있던 탭(주소의 #뒤)을 그대로 다시 연다
  const 지금 = 탭들.includes(location.hash.slice(1)) ? location.hash.slice(1) : "overview";
  탭열기(지금);
}
$("#auth-go").addEventListener("click", async () => {
  try {
    if (인증모드 === "login") {
      const r = await api("POST", "/api/auth/login", { 아이디: $("#li-id").value, 비밀번호: $("#li-pw").value, 코드: $("#li-code").value });
      $("#li-pw").value = $("#li-code").value = "";
      await 로그인됨(r.사용자, `${r.사용자.아이디} 님, 반갑습니다`);
    } else if (인증모드 === "signup") {
      if ($("#su-pw").value !== $("#su-pw2").value) throw new Error("비밀번호 확인이 다릅니다");
      const r = await api("POST", "/api/auth/signup", { 아이디: $("#su-id").value, 이메일: $("#su-email").value, 비밀번호: $("#su-pw").value });
      $("#su-pw").value = $("#su-pw2").value = "";
      await 로그인됨(r.사용자, "가입했습니다 — 무료 요금제로 시작합니다");
    } else {
      const r = await api("POST", "/api/auth/reset", { 토큰: $("#rs-token").value.trim(), 새비밀번호: $("#rs-pw").value });
      $("#rs-pw").value = "";
      인증열기("login", r.안내);
    }
  } catch (e) { $("#auth-err").textContent = e.message; }
});
$("#rs-request").addEventListener("click", async () => {
  try { const r = await api("POST", "/api/auth/reset-request", { 이메일: $("#rs-email").value }); $("#auth-err").textContent = r.안내; }
  catch (e) { $("#auth-err").textContent = e.message; }
});
// 계정열기(): 내 계정 대화상자 (정보·비밀번호 바꾸기·탈퇴·로그아웃)
async function 계정열기() {
  let r;
  try { r = await api("GET", "/api/me"); } catch (e) { return 알림(e.message); }
  if (!r.사용자) { 나 = null; 인증표시(); return 인증열기("login"); }
  나 = r.사용자;
  const u = r.사용자;
  $("#acct-info").replaceChildren(...[["아이디", u.아이디], ["이메일", u.이메일], ["요금제", u.요금제], ["역할", u.역할],
    ["가입", new Date(u.만든때 * 1000).toLocaleDateString("ko-KR")]].flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)]));
  $("#acct-err").textContent = "";
  이중인증그리기();
  $("#acct-dialog").showModal();
}
$("#ac-change").addEventListener("click", async () => {
  try { const r = await api("PUT", "/api/me/password", { 지금비밀번호: $("#ac-pw").value, 새비밀번호: $("#ac-new").value }); $("#ac-pw").value = $("#ac-new").value = ""; $("#acct-err").textContent = r.안내; }
  catch (e) { $("#acct-err").textContent = e.message; }
});
$("#ac-delete").addEventListener("click", async () => {
  if (!confirm("정말 탈퇴할까요? 내 자료가 모두 지워지고 되돌릴 수 없습니다.")) return;
  try { const r = await api("DELETE", "/api/me", { 비밀번호: $("#ac-del-pw").value }); $("#acct-dialog").close(); 나 = null; 인증표시(); 알림(r.안내); 탭열기("overview"); }
  catch (e) { $("#acct-err").textContent = e.message; }
});
$("#ac-logout").addEventListener("click", async () => {
  try { await api("POST", "/api/auth/logout", {}); } catch (_) { /* 이미 끊김 */ }
  $("#acct-dialog").close(); 나 = null; 인증표시(); 알림("로그아웃했습니다");
  for (const k of ["scenarios", "player", "research", "board", "storage", "plans", "admin"]) 불러옴[k] = false;
  재생.목록 = null; 재생.자료 = null;
  탭열기("overview");
});

// ── 실행: 입력 보기 · 내보내기 · 공유 ───────────────────────────────
$("#run-inputs").addEventListener("click", () => {
  $("#inputs-pre").textContent = JSON.stringify(재생.자료.입력, null, 2);
  $("#inputs-dialog").showModal();
});
$("#inputs-copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("#inputs-pre").textContent); 알림("복사했습니다"); } catch (_) { 알림("복사가 막혀 있습니다 — 직접 골라 복사하세요"); }
});
$("#run-export").addEventListener("click", async () => {
  try { await api("POST", `/api/runs/${재생.자료.id}/export`, {}); 알림("저장소에 JSON 파일로 내보냈습니다"); 불러옴.storage = false; } catch (e) { 알림(e.message); }
});
$("#run-share").addEventListener("click", () => 글편집(null, 재생.자료.id));

// ── 게시판 ─────────────────────────────────────────────────────────
const 판 = { 쪽: 1, 찾기: "", 분류: "", 글: null };
// 게시판(): 게시판 탭을 열 때 — 분류 고르기를 채우고 글 목록을 읽는다
async function 게시판() {
  if (!$("#board-cat").options.length || $("#board-cat").options.length === 1) {
    const m = 상태.meta || (상태.meta = await api("GET", "/api/meta"));
    $("#board-cat").replaceChildren(el("option", { value: "" }, "모든 분류"), ...m.분류.map((c) => el("option", { value: c }, c)));
  }
  $("#post-new").hidden = 스냅샷;
  return 글목록();
}
// 글목록(): 지금 쪽·찾기·분류로 글 목록을 서버에서 읽어 표와 쪽 단추를 그린다
async function 글목록() {
  $("#board-list-view").hidden = false; $("#board-post-view").hidden = true;
  let r;
  try { r = 스냅샷 ? { 글들: [], 전체: 0, 쪽: 1, 쪽수: 1 } : await api("GET", `/api/posts?page=${판.쪽}&q=${encodeURIComponent(판.찾기)}&cat=${encodeURIComponent(판.분류)}`); } catch (e) { return 알림(e.message); }
  $("#board-count").textContent = 스냅샷 ? "스냅샷에는 게시판이 없습니다" : `${r.전체}개`;
  const t = $("#board-table");
  t.replaceChildren(el("thead", {}, el("tr", {}, el("th", {}, "분류"), el("th", {}, "제목"), el("th", {}, "글쓴이"), el("th", { class: "num" }, "조회"), el("th", {}, "날짜"))));
  const 몸 = el("tbody");
  for (const g of r.글들) {
    몸.append(el("tr", { class: "clickable", onclick: () => 글보기(g.id) },
      el("td", {}, el("span", { class: "chip" }, g.분류)),
      el("td", {}, g.고정 ? el("span", { class: "chip" }, "고정") : null, g.제목, g.댓글수 ? el("span", { class: "muted" }, ` [${g.댓글수}]`) : null, g.실행_id ? el("span", { class: "chip ml6" }, "실행 첨부") : null),
      el("td", {}, g.작성자), el("td", { class: "num" }, g.조회수), el("td", { class: "muted" }, new Date(g.만든때 * 1000).toLocaleDateString("ko-KR"))));
  }
  if (!r.글들.length) 몸.append(el("tr", {}, el("td", { colspan: 5, class: "muted" }, "글이 없습니다.")));
  t.append(몸);
  const 쪽칸 = $("#board-pages");
  쪽칸.replaceChildren(...Array.from({ length: Math.min(r.쪽수, 10) }, (_, i) => {
    const n = Math.max(1, Math.min(r.쪽 - 4, r.쪽수 - 9)) + i;
    return el("button", { class: "btn small", "aria-current": String(n === r.쪽), onclick: () => { 판.쪽 = n; 글목록(); } }, n);
  }));
  쪽칸.classList.add("pages");
}
$("#board-search").addEventListener("click", () => { 판.찾기 = $("#board-q").value; 판.분류 = $("#board-cat").value; 판.쪽 = 1; 글목록(); });
$("#board-q").addEventListener("keydown", (e) => { if (e.key === "Enter") $("#board-search").click(); });
$("#board-cat").addEventListener("change", () => $("#board-search").click());
$("#post-back").addEventListener("click", () => 글목록());
// 글보기(id): 글 하나와 댓글을 보인다. 본문은 textContent 로만 넣어 HTML 이 실행되지 않는다
async function 글보기(id) {
  let g;
  try { g = await api("GET", `/api/posts/${id}`); } catch (e) { return 알림(e.message); }
  판.글 = g;
  $("#board-list-view").hidden = true; $("#board-post-view").hidden = false;
  $("#post-cat").textContent = g.분류;
  $("#post-title").textContent = g.제목;
  $("#post-meta").textContent = `${g.작성자} · ${new Date(g.만든때 * 1000).toLocaleString("ko-KR")}${g.고친때 > g.만든때 + 1 ? " (고침)" : ""} · 조회 ${g.조회수 + 1}`;
  $("#post-body").textContent = g.본문;
  $("#post-run").replaceChildren(g.실행_id ? el("button", { class: "btn", onclick: () => 공유재생(g.id) }, `첨부된 실행 #${g.실행_id} 재생하기`) : "");
  $("#post-actions").replaceChildren(...(g.내것 && 나 && g.작성자_id === 나.id ? [el("button", { class: "btn small", onclick: () => 글편집(g) }, "고치기")] : []),
    ...(g.내것 ? [el("button", { class: "btn small danger", onclick: async () => { if (!confirm("글을 지울까요?")) return; try { await api("DELETE", `/api/posts/${g.id}`); 알림("지웠습니다"); 글목록(); } catch (e) { 알림(e.message); } } }, "지우기")] : []));
  $("#cmt-count").textContent = `${g.댓글.length}개`;
  $("#cmt-list").replaceChildren(...g.댓글.map((c) => el("div", { class: "comment" },
    el("div", { class: "row" }, el("b", {}, c.작성자), el("span", { class: "muted small" }, new Date(c.만든때 * 1000).toLocaleString("ko-KR")), el("span", { class: "spacer" }),
      c.내것 && 나 && c.작성자_id === 나.id ? el("button", { class: "btn small", onclick: async () => { const t = prompt("댓글 고치기", c.본문); if (t === null) return; try { await api("PUT", `/api/comments/${c.id}`, { 본문: t }); 글보기(g.id); } catch (e) { 알림(e.message); } } }, "고치기") : null,
      c.내것 ? el("button", { class: "btn small danger", onclick: async () => { if (!confirm("댓글을 지울까요?")) return; try { await api("DELETE", `/api/comments/${c.id}`); 글보기(g.id); } catch (e) { 알림(e.message); } } }, "지우기") : null),
    el("div", { class: "body" }, c.본문))));
  $("#cmt-form").hidden = !나;
}
$("#cmt-send").addEventListener("click", async () => {
  try { await api("POST", `/api/posts/${판.글.id}/comments`, { 본문: $("#cmt-text").value }); $("#cmt-text").value = ""; 글보기(판.글.id); } catch (e) { 알림(e.message); }
});
// 공유재생(글id): 글에 붙은 실행을 받아 재생 탭에서 보인다 (남의 실행도 글에 붙어 있으면 볼 수 있음)
async function 공유재생(글id) {
  try { const r = await api("GET", `/api/posts/${글id}/run`); 탭열기("player"); 재생보이기(r); } catch (e) { 알림(e.message); }
}
let 글대상 = null;
// 글편집(g, 실행id): 글쓰기·고치기 대화상자. 공지 분류와 고정은 관리자에게만 보인다
async function 글편집(g, 실행id = null) {
  if (!나) return 인증열기("login", "로그인해야 글을 씁니다");
  글대상 = g;
  const m = 상태.meta || (상태.meta = await api("GET", "/api/meta"));
  const 관리자 = 나.역할 === "관리자";
  $("#pd-cat").replaceChildren(...m.분류.filter((c) => 관리자 || c !== "공지").map((c) => el("option", { value: c, selected: g ? g.분류 === c : c === (실행id ? "공유" : "자유") }, c)));
  let 내실행 = [];
  try { 내실행 = (await api("GET", "/api/runs")).filter((r) => r.주인_id === 나.id); } catch (_) { /* 없음 */ }
  const 고른 = g ? g.실행_id : 실행id;
  $("#pd-run").replaceChildren(el("option", { value: "" }, "없음"), ...내실행.map((r) => el("option", { value: r.id, selected: r.id === 고른 }, `#${r.id} ${r.요약.시나리오}`)));
  $("#pd-pin-wrap").hidden = !관리자; $("#pd-pin").checked = !!(g && g.고정);
  $("#pd-title").value = g ? g.제목 : (실행id ? `실행 #${실행id} 공유` : "");
  $("#pd-body").value = g ? g.본문 : "";
  $("#post-d-title").textContent = g ? "글 고치기" : "글쓰기";
  $("#pd-err").textContent = "";
  $("#post-dialog").showModal();
}
$("#post-new").addEventListener("click", () => 글편집(null));
$("#pd-save").addEventListener("click", async () => {
  try {
    const 본문 = { 분류: $("#pd-cat").value, 제목: $("#pd-title").value, 본문: $("#pd-body").value, 고정: $("#pd-pin").checked, 실행_id: $("#pd-run").value ? Number($("#pd-run").value) : null };
    const g = 글대상 ? await api("PUT", `/api/posts/${글대상.id}`, 본문) : await api("POST", "/api/posts", 본문);
    $("#post-dialog").close(); 알림("올렸습니다");
    if ($("#tab-board").hidden) 탭열기("board");
    글보기(g.id);
  } catch (e) { $("#pd-err").textContent = e.message; }
});

// ── 저장소 ─────────────────────────────────────────────────────────
const 크기글 = (b) => (b >= 1048576 ? (b / 1048576).toFixed(1) + " MB" : b >= 1024 ? (b / 1024).toFixed(1) + " KB" : b + " B");
// 계량(...): 사용량 타일 하나 (막대가 85% 를 넘으면 경고색)
function 계량(라벨, 쓴, 한, 단위글) {
  const 비율 = Math.min(1, 쓴 / Math.max(1, 한));
  const 막대 = el("div", { class: "meter" + (비율 > 0.85 ? " hot" : "") }, el("i"));
  막대.firstChild.style.width = (비율 * 100).toFixed(1) + "%";
  return el("div", { class: "tile" }, el("div", { class: "label" }, 라벨), el("div", { class: "value" }, 단위글), 막대);
}
// 저장소(): 사용량 타일과 내 파일 표를 그린다
async function 저장소() {
  인증표시();
  if (!나 || 스냅샷) return;
  let r;
  try { r = await api("GET", "/api/files"); } catch (e) { return 알림(e.message); }
  const u = r.사용량, h = r.한도;
  $("#storage-tiles").replaceChildren(계량("저장 용량", u.저장바이트, h.저장MB * 1048576, `${크기글(u.저장바이트)} / ${h.저장MB} MB`),
    계량("이번 달 실행", u.이번달실행, h.월실행, `${u.이번달실행} / ${h.월실행}회`), 계량("시나리오", u.시나리오, h.시나리오, `${u.시나리오} / ${h.시나리오}개`),
    el("div", { class: "tile" }, el("div", { class: "label" }, "파일 하나 최대"), el("div", { class: "value" }, h.파일MB + " MB"), el("div", { class: "note" }, `${나.요금제} 요금제`)));
  const t = $("#file-table");
  t.replaceChildren(el("thead", {}, el("tr", {}, el("th", {}, "이름"), el("th", { class: "num" }, "크기"), el("th", {}, "설명"), el("th", {}, "올린 때"), el("th", {}, ""))));
  const 몸 = el("tbody");
  for (const f of r.파일들) {
    몸.append(el("tr", {}, el("td", { class: "mono" }, f.이름), el("td", { class: "num" }, 크기글(f.크기)), el("td", { class: "muted" }, f.설명),
      el("td", { class: "muted" }, new Date(f.만든때 * 1000).toLocaleString("ko-KR")),
      el("td", { class: "row end" },
        el("a", { class: "btn small", href: `/api/files/${f.id}/download`, download: f.이름 }, "내려받기"),
        f.종류 === "application/json" ? el("button", { class: "btn small", onclick: async () => { try { const s = await api("POST", `/api/files/${f.id}/import`, {}); 알림(`시나리오 '${s.이름}' 을(를) 만들었습니다`); 불러옴.scenarios = false; } catch (e) { 알림(e.message); } } }, "시나리오로 가져오기") : null,
        el("button", { class: "btn small danger", onclick: () => 지우기파일(f) }, "지우기"))));
  }
  if (!r.파일들.length) 몸.append(el("tr", {}, el("td", { colspan: 5, class: "muted" }, "파일이 없습니다. 재생 탭의 '저장소로 내보내기' 나 위의 '파일 올리기' 로 넣으세요.")));
  t.append(몸);
}
async function 지우기파일(f) {
  if (!confirm(`'${f.이름}' 을(를) 지울까요?`)) return;
  try { await api("DELETE", `/api/files/${f.id}`); 저장소(); } catch (e) { 알림(e.message); }
}
// 파일 올리기: JSON 이 아니라 파일 내용 그대로(octet-stream) 보내고, 이름은 머리글에 퍼센트 부호화해 싣는다
$("#file-input").addEventListener("change", async (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  try {
    const r = await fetch("/api/files", { method: "POST", body: f, headers: { "X-Pangjeong-Token": 토큰, "Content-Type": "application/octet-stream", "X-File-Name": encodeURIComponent(f.name) } });
    const v = await r.json();
    if (!r.ok) throw new Error(v.오류 || "올리기 실패");
    알림("올렸습니다"); 저장소();
  } catch (err) { 알림(err.message); }
});

// ── 요금제 · 구독 · 결제 ──────────────────────────────────────────
// 요금제(): 요금제 카드, 내 구독, 결제 기록을 그린다
async function 요금제() {
  인증표시();
  let 표, 내 = null;
  try { 표 = 스냅샷 ? null : await api("GET", "/api/plans"); if (나 && !스냅샷) 내 = await api("GET", "/api/billing"); } catch (e) { return 알림(e.message); }
  if (!표) { $("#plan-cards").replaceChildren(el("div", { class: "card muted" }, "스냅샷에는 요금제 정보가 없습니다.")); return; }
  const m = 상태.meta || (상태.meta = await api("GET", "/api/meta"));
  $("#pay-mode-note").textContent = m.결제수단 === "모의" ? "지금은 모의 결제 모드입니다 — 돈이 오가지 않습니다." : "실제 결제(토스페이먼츠)가 켜져 있습니다.";
  $("#plan-cards").replaceChildren(...Object.entries(표).map(([이름, p]) => {
    const 지금 = 나 && 나.요금제 === 이름;
    return el("div", { class: "plan" + (지금 ? " current" : "") },
      el("div", { class: "row" }, el("b", {}, 이름), 지금 ? el("span", { class: "chip ml6" }, "지금 요금제") : null),
      el("div", { class: "price" }, p.가격 ? `${p.가격.toLocaleString("ko-KR")}원` : "0원", el("span", { class: "muted small" }, p.가격 ? " / 30일 (예시)" : "")),
      el("div", { class: "muted small" }, p.설명),
      el("ul", {}, el("li", {}, `한 달 실행 ${p.월실행.toLocaleString("ko-KR")}회`), el("li", {}, `실행 한 번 최대 ${p.최대주기}주기`), el("li", {}, `저장 ${p.저장MB.toLocaleString("ko-KR")}MB`),
        el("li", {}, `시나리오 ${p.시나리오.toLocaleString("ko-KR")}개`), el("li", {}, `파일 하나 ${p.파일MB}MB`)),
      p.가격 ? el("button", { class: "btn " + (지금 ? "" : "primary"), onclick: () => 결제시작(이름) }, 지금 ? "30일 더 연장" : "이 요금제로 구독") : null);
  }));
  if (!내) return;
  const s = 내.구독;
  $("#my-sub").replaceChildren(s
    ? el("div", { class: "row" }, el("span", {}, `${s.요금제} · ${s.상태 === "활성" ? "이용 중" : "해지 예정"} · ${new Date(s.끝 * 1000).toLocaleDateString("ko-KR")} 까지`), el("span", { class: "spacer" }),
        s.상태 === "활성" ? el("button", { class: "btn small danger", onclick: async () => { if (!confirm("해지할까요? 남은 기간까지는 계속 쓰고, 끝나면 무료로 돌아갑니다.")) return; try { await api("POST", "/api/billing/cancel", {}); 요금제(); } catch (e) { 알림(e.message); } } }, "해지")
          : el("button", { class: "btn small", onclick: async () => { try { await api("POST", "/api/billing/resume", {}); 요금제(); } catch (e) { 알림(e.message); } } }, "해지 취소"))
    : el("span", { class: "muted" }, "무료 요금제를 쓰고 있습니다. 자동 갱신은 없고, 기간이 끝나면 무료로 돌아갑니다."));
  const t = $("#pay-table");
  t.replaceChildren(el("thead", {}, el("tr", {}, el("th", {}, "주문번호"), el("th", {}, "요금제"), el("th", { class: "num" }, "금액"), el("th", {}, "상태"), el("th", {}, "수단"), el("th", {}, "때"))));
  const 몸 = el("tbody");
  for (const p of 내.결제) {
    몸.append(el("tr", {}, el("td", { class: "mono" }, p.주문번호), el("td", {}, p.요금제), el("td", { class: "num" }, p.금액.toLocaleString("ko-KR") + "원"),
      el("td", {}, el("span", { class: "status " + ({ 완료: "good", 대기: "neutral", 실패: "critical", 취소: "neutral" })[p.상태] }, p.상태)),
      el("td", {}, p.수단), el("td", { class: "muted" }, new Date((p.완료때 || p.만든때) * 1000).toLocaleString("ko-KR"))));
  }
  if (!내.결제.length) 몸.append(el("tr", {}, el("td", { colspan: 6, class: "muted" }, "결제 기록이 없습니다.")));
  t.append(몸);
  크레딧그리기(내);
}

// 크레딧그리기(내): 잔액 칩 · 충전 팩 카드 · 크레딧 사용/충전 기록
function 크레딧그리기(내) {
  $("#credit-balance").textContent = `잔액 ${(내.크레딧 || 0).toLocaleString("ko-KR")} 크레딧`;
  $("#credit-cards").replaceChildren(...Object.entries(내.크레딧팩들 || {}).map(([이름, p]) =>
    el("div", { class: "plan" },
      el("div", { class: "row" }, el("b", {}, 이름), el("span", { class: "chip ml6" }, `${p.크레딧.toLocaleString("ko-KR")} 크레딧`)),
      el("div", { class: "price" }, `${p.가격.toLocaleString("ko-KR")}원`),
      el("div", { class: "muted small" }, p.설명),
      el("button", { class: "btn primary", onclick: () => 결제시작("크레딧", 이름) }, "충전"))));
  const t = $("#credit-ledger");
  t.replaceChildren(el("thead", {}, el("tr", {}, el("th", {}, "변화"), el("th", { class: "num" }, "잔액"), el("th", {}, "사유"), el("th", {}, "때"))));
  const 몸 = el("tbody");
  for (const r of (내.크레딧기록 || [])) {
    몸.append(el("tr", {}, el("td", { class: r.변화 >= 0 ? "good" : "" }, (r.변화 >= 0 ? "+" : "") + r.변화),
      el("td", { class: "num" }, r.잔액), el("td", {}, r.사유), el("td", { class: "muted" }, new Date(r.시각 * 1000).toLocaleString("ko-KR"))));
  }
  if (!(내.크레딧기록 || []).length) 몸.append(el("tr", {}, el("td", { colspan: 4, class: "muted" }, "크레딧 기록이 없습니다.")));
  t.append(몸);
}
let 주문 = null;
// 결제시작(종류, 대상): 서버에 주문을 만들고 결제 확인창을 연다. 종류 생략 시 요금제 구독, "크레딧"이면 크레딧 충전.
//   모의 결제면 '결제하기' 가 모의 승인을 부르고, 토스가 켜져 있으면 결제창 연결이 필요하다고 알린다
async function 결제시작(종류, 대상) {
  if (!나) return 인증열기("login", "로그인해야 결제할 수 있습니다");
  const 크레딧충전 = 종류 === "크레딧";
  const 요금제이름 = 크레딧충전 ? null : 종류;              // 요금제 구독은 첫 인자가 요금제 이름
  try {
    주문 = 크레딧충전
      ? await api("POST", "/api/billing/credits", { 팩: 대상 })
      : await api("POST", "/api/billing/checkout", { 요금제: 요금제이름 });
  } catch (e) { return 알림(e.message); }
  $("#pay-info").replaceChildren(...[["상품", 주문.주문명], ["금액", 주문.금액.toLocaleString("ko-KR") + "원"], ["주문번호", 주문.주문번호], ["결제 수단", 주문.수단]].flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)]));
  $("#pay-note").textContent = 주문.수단 === "모의"
    ? "모의 결제입니다 — 실제로 돈이 나가지 않고, 승인 단계만 성공으로 처리합니다. 실제 결제는 토스페이먼츠 가맹 계약 후 시크릿 키(판정틀_토스_시크릿키)와 결제창 클라이언트 키를 넣으면 켜집니다."
    : "토스페이먼츠 결제창은 클라이언트 키 설정 뒤에 붙습니다. 지금 빌드에는 결제창 스크립트가 들어 있지 않습니다.";
  $("#pay-go").disabled = 주문.수단 !== "모의";
  $("#pay-err").textContent = "";
  $("#pay-dialog").showModal();
}
$("#pay-go").addEventListener("click", async () => {
  try {
    const r = await api("POST", "/api/billing/mock-pay", { orderId: 주문.주문번호, amount: 주문.금액 });
    const me = await api("GET", "/api/me"); 나 = me.사용자; 인증표시();
    $("#pay-dialog").close();
    알림(주문.종류 === "크레딧" ? `크레딧을 충전했습니다 — 잔액 ${(r.크레딧 || 0).toLocaleString("ko-KR")}` : `${나.요금제} 요금제가 시작되었습니다`);
    요금제();
  } catch (e) { $("#pay-err").textContent = e.message; }
});

// ── 관리자 ─────────────────────────────────────────────────────────
// 관리자(): 사용자 표 — 역할·상태·요금제를 고르면 바로 서버에 반영
async function 관리자() {
  if (!나 || 나.역할 !== "관리자") return;
  let 줄;
  try { 줄 = await api("GET", "/api/admin/users"); } catch (e) { return 알림(e.message); }
  const 고르기 = (값, 목록, 바꿀) => el("select", { onchange: async (e) => { try { await api("PUT", `/api/admin/users/${바꿀}`, { [값[0]]: e.target.value }); 알림("바꿨습니다"); } catch (err) { 알림(err.message); 관리자(); } } },
    ...목록.map((v) => el("option", { value: v, selected: v === 값[1] }, v)));
  const t = $("#user-table");
  t.replaceChildren(el("thead", {}, el("tr", {}, el("th", { class: "num" }, "id"), el("th", {}, "아이디"), el("th", {}, "이메일"), el("th", {}, "역할"), el("th", {}, "상태"), el("th", {}, "요금제"),
    el("th", { class: "num" }, "시나리오"), el("th", { class: "num" }, "실행"), el("th", {}, "마지막 로그인"))));
  const 몸 = el("tbody");
  for (const u of 줄) {
    몸.append(el("tr", {}, el("td", { class: "num" }, u.id), el("td", {}, u.아이디), el("td", { class: "muted" }, u.이메일),
      el("td", {}, 고르기(["역할", u.역할], ["사용자", "관리자"], u.id)), el("td", {}, 고르기(["상태", u.상태], ["정상", "정지"], u.id)),
      el("td", {}, 고르기(["요금제", u.요금제], ["무료", "프로", "팀"], u.id)), el("td", { class: "num" }, u.시나리오수), el("td", { class: "num" }, u.실행수),
      el("td", { class: "muted" }, u.마지막로그인 ? new Date(u.마지막로그인 * 1000).toLocaleString("ko-KR") : "—")));
  }
  t.append(몸);
  // 서버 지표 (옵저버 패턴이 센 숫자)
  let m;
  try { m = await api("GET", "/api/admin/metrics"); } catch (e) { return; }
  const 타일 = (라벨, 값, 설명) => el("div", { class: "tile" }, el("div", { class: "label" }, 라벨), el("div", { class: "value" }, 값), el("div", { class: "note" }, 설명));
  $("#metric-tiles").replaceChildren(타일("요청", m.요청.toLocaleString("ko-KR"), "서버가 켜진 뒤"),
    타일("캐시 적중", `${m.캐시.적중} / ${m.캐시.적중 + m.캐시.놓침}`, `${m.캐시.개수}개 · ${크기글(m.캐시.바이트)}`),
    타일("차수 0 · 1 · 2", `${m.차수["0"] || 0} · ${m.차수["1"] || 0} · ${m.차수["2"] || 0}`, "읽기 · 쓰기 · 계산"),
    타일("작업열 대기", m.작업열대기, `관찰 실패 ${m.관찰실패}`));
  const 길표 = $("#metric-table");
  길표.replaceChildren(el("thead", {}, el("tr", {}, el("th", {}, "길"), el("th", { class: "num" }, "횟수"), el("th", { class: "num" }, "평균 ms"))));
  const 길몸 = el("tbody");
  for (const [길, v] of Object.entries(m.길).sort((a, b) => b[1].횟수 - a[1].횟수)) {
    길몸.append(el("tr", {}, el("td", {}, 길), el("td", { class: "num" }, v.횟수), el("td", { class: "num" }, v.평균ms)));
  }
  길표.append(길몸);
}

// ── 시작 ─────────────────────────────────────────────────────────
for (const e of document.querySelectorAll(".server-only")) e.hidden = 스냅샷;
$("#mode-badge").textContent = 스냅샷 ? "스냅샷 · 읽기 전용" : "서버";
window.addEventListener("DOMContentLoaded", async () => {      // compute.js 까지 읽은 뒤에 시작한다
  if (!스냅샷) { try { 나 = (await api("GET", "/api/me")).사용자; } catch (_) { 나 = null; } }
  인증표시();
  const 해시 = location.hash.slice(1);
  if (해시 === "reset" && !스냅샷) { 탭열기("overview"); 인증열기("reset"); return; }
  탭열기(탭들.includes(해시) ? 해시 : "overview");
});
