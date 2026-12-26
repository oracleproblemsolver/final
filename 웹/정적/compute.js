// 연구 · 오라클 화면과 이중 인증. app.js 의 el·api·알림 을 쓴다. 서버에서 온 글은 여기서도 textContent 로만 넣는다.
"use strict";

// ── 아주 작은 마크다운: 제목·목록·표·코드·굵게 (HTML 은 해석하지 않는다) ──
function 글조각(글) {
  return 글.split(/(\*\*[^*]+\*\*|`[^`]+`)/).filter(Boolean).map((s) =>
    s.startsWith("**") ? el("b", {}, s.slice(2, -2)) : s.startsWith("`") ? el("code", {}, s.slice(1, -1)) : s);
}
function 마크다운(글) {
  const 나온 = el("div", { class: "doc" }), 줄 = 글.split("\n");
  for (let i = 0; i < 줄.length;) {
    const l = 줄[i];
    if (l.startsWith("```")) {
      const 안 = [];
      for (i++; i < 줄.length && !줄[i].startsWith("```"); i++) 안.push(줄[i]);
      i++; 나온.append(el("pre", {}, 안.join("\n"))); continue;
    }
    if (l.startsWith("|") && /^\|[\s:|-]+\|?\s*$/.test(줄[i + 1] || "")) {
      const 칸 = (x) => x.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((s) => s.trim().replace(/\\\|/g, "|"));
      const 몸 = el("tbody"), t = el("table", {}, el("thead", {}, el("tr", {}, 칸(l).map((c) => el("th", {}, 글조각(c))))), 몸);
      for (i += 2; i < 줄.length && 줄[i].startsWith("|"); i++) 몸.append(el("tr", {}, 칸(줄[i]).map((c) => el("td", {}, 글조각(c)))));
      나온.append(el("div", { class: "table-wrap" }, t)); continue;
    }
    const 제 = l.match(/^(#{1,6})\s+(.*)/), 목 = l.match(/^(\s*)([-*]|\d+\.)\s+(.*)/);
    if (제) 나온.append(el("h" + Math.min(6, 제[1].length + 2), {}, 글조각(제[2])));
    else if (목) 나온.append(el("div", { class: "doc-li", style: `margin-left:${8 + 목[1].length * 8}px` }, /\d/.test(목[2]) ? 목[2] + " " : "· ", 글조각(목[3])));
    else if (/^(-{3,}|\*{3,})$/.test(l.trim())) 나온.append(el("hr"));
    else if (l.trim()) 나온.append(el("p", { class: l.startsWith(">") ? "muted" : null }, 글조각(l.replace(/^>\s?/, ""))));
    i++;
  }
  return 나온;
}

let 차림 = null;
const 차림표 = async () => (차림 = 차림 || await api("GET", "/api/compute"));
async function 돌리기(단추, 주소, 본문, 그리기) {
  if (!나) return 인증열기("login", "계산을 돌리려면 로그인하세요");
  const 옛 = 단추.textContent;
  단추.disabled = true; 단추.textContent = "계산 중…";
  try { 그리기(await api("POST", 주소, 본문)); 계산기록그리기(); } catch (e) { 알림(e.message); }
  단추.disabled = false; 단추.textContent = 옛;
}

// ── 연구 ──
async function 연구() {
  let c;
  try { c = await 차림표(); } catch (e) { return 알림(e.message); }
  $("#research-list").replaceChildren(el("div", { class: "card" },
    el("div", { class: "section-head" }, el("h3", {}, "개념 지도 · 보안 적용")),
    el("p", { class: "muted" }, "일곱 문제에 겹쳐 나오는 개념을 한 뜻으로 모으고, 그 개념이 이 웹서비스의 어느 코드에 쓰였는지 보여 줍니다."),
    el("div", { class: "row" }, el("button", { class: "btn small primary", onclick: 지도보이기 }, "지도 보기"))),
  ...c.연구.map((t) => el("div", { class: "card" },
    el("div", { class: "section-head" }, el("h3", {}, t.이름)), el("p", { class: "muted" }, t.설명),
    el("div", { class: "row" }, el("button", { class: "btn small", onclick: () => 연구문서(t) }, "문서 읽기"),
      el("button", { class: "btn small", onclick: () => 명제표보이기(t) }, "명제·해석·적용"),
      t.실행.map((x) => el("button", { class: "btn small primary", onclick: (e) => 돌리기(e.target, `/api/research/${t.번호}/run`, { 실행: x }, (r) => 출력보이기(`${t.이름} — ${x}`, r)) }, x))),
    el("p", { class: "muted small" }, "명령줄 전체 실행: ", el("code", {}, t.전체실행)))));
  계산기록그리기();
}
async function 연구문서(t) {
  try { 보이기(t.이름, 마크다운((await api("GET", `/api/research/${t.번호}`)).문서)); } catch (e) { 알림(e.message); }
}
// ── 명제표: 명제(지위) · 해석법 · 같이 쓰는 뜻(함께) · 오일러 분해 · 변수 · 적용법 · 응용법 · 보안 적용 · 부족한 점 ──
const 지위색 = { "증명된 정리": "good", "형식 증명": "good", "외부 형식 증명": "", "미해결": "bad", "통계적 경향": "", "수치 근거": "", "해석 틀": "", "저자 입장": "", "외부 주장": "" };
const 칩 = (글, 색) => el("span", { class: "chip " + (색 || "") }, 글);
const 소제목 = (글) => el("h4", {}, 글);
function 짝표(사전, 머리) { return 표그리기(머리, Object.entries(사전).map(([k, v]) => [k, v])); }
async function 명제표보이기(t) {
  let r;
  try { r = (await api("GET", `/api/research/${t.번호}`)).명제표; } catch (e) { return 알림(e.message); }
  if (!r) return 보이기(t.이름, el("p", { class: "muted" }, t.이름.startsWith("텐서")
    ? "텐서 주제는 밀레니엄 난제가 아니라 여섯 난제에 공통인 바탕(Σ · 헤시안 · 불확정)입니다. 문제마다의 '같이 쓰는 뜻' 은 각 난제의 명제표에 있습니다."
    : "칼럼은 밀레니엄 난제가 아니라 다른 문서들의 바탕입니다. 칼럼의 개념은 'P vs NP' 와 '개념 지도' 에 들어 있습니다."));
  보이기(`${r.이름} — 명제·해석·적용`, el("div", { class: "doc" },
    el("p", {}, el("b", {}, "클레이 질문 "), r.클레이, " ", 칩(r.상태, r.상태 === "해결됨" ? "good" : "bad")),
    소제목("명제와 지위"), 표그리기(["명제", "지위"], r.명제.map(([m, 지]) => [m, 칩(지, 지위색[지])])),
    (r.최근 || []).length ? [소제목("최근 — 2026-12 검토 기준 (출처: 연구/검토_밀레니엄.md)"), 표그리기(["날짜", "사건", "지위"], r.최근.map(([날, 일, 지]) => [날, 일, 칩(지, 지위색[지])]))] : null,
    (r.코드선택 || []).length ? [소제목("코드 선택 — 경향을 읽고 고르는 유리한 계산법"),
      el("p", { class: "muted" }, "생성 라이브러리(생성/)가 이 칸과 통계적 경향을 읽어 코드를 만들고, 가둠 안에서 시험해 통과한 것만 내놓습니다 — 주제 카드의 '유리한 코드 생성' 단추."),
      표그리기(["방향", "까닭", "이 저장소"], r.코드선택.map((c) => [c.방향, c.까닭, c["이 저장소"] === "—" ? "—" : el("code", {}, c["이 저장소"])]))] : null,
    소제목("해석 — 세 관점 (증명 아님)"), el("p", { class: "muted" }, "수치해석 · 선형대수 · 산술 텐서 기하로 읽은 해석입니다. 증명이 아니며, 수치와 경향은 추측의 근거입니다."),
    짝표(r.해석법, ["관점", "해석"]),
    r.함께 && Object.keys(r.함께).length ? [소제목("같이 쓰는 뜻 — 선형대수 × 산술 텐서 기하"),
      el("p", { class: "muted" }, "산술 텐서 기하가 비선형을 높이(로그)로 매핑해 곱 Π 를 합 Σ 로 펴고, 선형대수가 편 뒤의 Σ 를 계산합니다. 둘 다 지우지 못하는 몫이 불확정입니다 — '텐서' 주제."),
      짝표({ "매핑 (산술 텐서 기하)": r.함께["산술 텐서 기하"], "계산 (선형대수)": r.함께["선형대수"], "남는 것 (불확정의 몫)": r.함께["남는 것"] }, ["쪽", "서술"])] : null,
    Object.keys(r.분기 || {}).length ? [소제목("if — 분기 (가우스 프로세스 · 바이어슈트라스)"), 짝표(r.분기, ["칸", "내용"])] : null,
    Object.keys(r.덧붙임 || {}).length ? [소제목("덧붙임 — 세 관점 밖"), 짝표(r.덧붙임, ["관점", "해석"])] : null,
    Object.keys(r.오일러).length ? [소제목("오일러 항등식 분해"), 짝표(r.오일러, ["기호", "이 문제에서의 역할"])] : null,
    Object.keys(r.변수).length ? [소제목("변수 구분 — 전역상수(미분연산자) · 매개변수(초기조건) · 비교(비교자료형) · 종속변수(상속함수)"), 짝표(r.변수, ["층", "이 문제에서"])] : null,
    r.적용법.length ? [소제목("적용법 — 직접 재현하기"), 표그리기(["무엇을", "어떻게"], r.적용법)] : null,
    r.응용법.length ? [소제목("응용법 — 다른 분야로"), ...r.응용법.map((x) => el("div", { class: "doc-li" }, "· ", x))] : null,
    r.보안적용.length ? [소제목("보안 적용 — 이 웹서비스의 코드"), 표그리기(["개념", "코드", "설명", "종류"], r.보안적용.map((a) => [a.개념, el("code", {}, `${a.파일} · ${a.기호}`), a.설명, 칩(a.종류, a.종류 === "실제 코드" ? "good" : "")]))] : null,
    소제목("부족했던 점과 보완"), 표그리기(["부족", "보완", "상태"], r.부족한점.map((b) => [b.부족, b.보완, [칩(b.상태, b.상태 === "보완함" ? "good" : ""), b.사유 ? " " + b.사유 : ""]])),
    r.경향키 ? el("p", { class: "muted" }, "통계적 경향은 주제 카드의 '통계적 경향' 단추로 직접 돌려 볼 수 있습니다. 경향은 근거이지 증명이 아닙니다.") : null));
}
async function 지도보이기() {
  let m;
  try { m = await api("GET", "/api/research/map"); } catch (e) { return 알림(e.message); }
  const 난제들 = Object.keys(m.오일러);
  보이기("개념 지도 · 보안 적용", el("div", { class: "doc" },
    소제목("개념 — 뜻은 한 곳에, 쓰는 곳은 거꾸로"), 표그리기(["개념", "뜻", "쓰는 곳"], Object.entries(m.개념).map(([c, v]) => [el("b", {}, c), v.뜻, v.쓰는곳.join(" · ")])),
    소제목("오일러 항등식 분해 — 문제마다의 역할"), 표그리기(["기호", ...난제들], ["i", "π", "e", "0과 1"].map((k) => [k, ...난제들.map((n) => m.오일러[n][k] || "—")])),
    소제목("포인터 추상화 — 점화식의 항은 직전 상태를 가리키는 포인터"), el("p", { class: "muted" }, "포인터는 C 에만 있으므로, 다른 언어로 옮길 때 무엇으로 바꿨는지를 따로 적어 둡니다."),
    표그리기(["언어", ...m.포인터.연산, "주의"], Object.entries(m.포인터.언어표).map(([언, v]) => [el("b", {}, 언), ...m.포인터.연산.map((연) => v[연]), v.주의])),
    표그리기(["점화식", "언어", "포인터가 바뀐 것", "과거", "현재", "미래", "코드"], m.포인터.점화식.map((x) => [x.이름, x.언어, x.포인터, x.과거, x.현재, x.미래, el("code", {}, `${x.파일} · ${x.기호}`)])),
    소제목("보안 적용 — 모든 연결"), 표그리기(["난제", "개념", "코드", "설명", "종류"], m.보안.map((a) => [a.난제, a.개념, el("code", {}, `${a.파일} · ${a.기호}`), a.설명, 칩(a.종류, a.종류 === "실제 코드" ? "good" : "")])),
    소제목("명제의 지위 — 문제마다 몇 개씩"), 표그리기(["난제", "상태", ...Object.keys(Object.values(m.지위)[0])], Object.entries(m.지위).map(([n, v]) => [n, 칩(m.상태[n], m.상태[n] === "해결됨" ? "good" : "bad"), ...Object.values(v).map(String)]))));
}
function 보이기(제목, 알맹이) {
  $("#job-title").textContent = 제목;
  $("#job-body").replaceChildren(알맹이);
  $("#job-dialog").showModal();
  $("#job-body").scrollTop = 0;
}
function 출력보이기(제목, r) {
  보이기(`${제목} · ${r.초}초`, el("div", {}, r.오류 ? el("p", { class: "danger" }, r.오류) : null, el("pre", {}, r.출력 || "")));
}

// ── 오라클 ──
const 층설명 = { 지도: "모든 층을 기본 설정으로 한꺼번에", 계산: "고정소수 exp — 유리수 구간으로 판정", 정렬: "NaN·동점·±0 을 포함한 전수", 중앙값: "거짓 보고자가 섞인 가중 중앙값",
  머클: "머클 구현과 명세 자체의 단사성", 곡선: "타원곡선 점 덧셈의 군 공리", 시세: "환율 사이클의 일관성" };
const 칸설명 = { scale: "배율 10^", tol: "허용 오차", max_n: "보고자 수", max: "잎 수", spec_len: "명세 길이" };
async function 오라클() {
  let c;
  try { c = await 차림표(); } catch (e) { return 알림(e.message); }
  const 고르기 = $("#oracle-layer");
  if (!고르기.options.length) {
    고르기.append(...Object.keys(c.오라클).map((k) => el("option", { value: k }, `${k} — ${층설명[k]}`)));
    고르기.addEventListener("change", 오라클칸);
    $("#oracle-run").addEventListener("click", (e) => {
      const 본문 = { 층: 고르기.value };
      for (const i of document.querySelectorAll("#oracle-params input")) 본문[i.name] = Number(i.value);
      if (고르기.value === "시세") 본문.글 = $("#oracle-feeds").value;
      돌리기(e.target, "/api/oracle", 본문, (r) => 오라클결과(본문.층, r));
    });
    $("#oracle-feeds").value = c.시세예시;
  }
  오라클칸();
}
function 오라클칸() {
  const 층 = $("#oracle-layer").value;
  $("#oracle-params").replaceChildren(...Object.entries(차림.오라클[층]).map(([k, [기본, lo, hi]]) =>
    el("label", { class: "field inline" }, `${칸설명[k]} (${lo}~${hi}) `, el("input", { type: "number", name: k, value: 기본, min: lo, max: hi }))));
  $("#oracle-feeds-row").hidden = 층 !== "시세";
}
const 판정칩 = (v) => el("span", { class: "chip " + ({ 증명: "good", 반례: "bad" }[v] || "") }, v);
function 표그리기(머리, 줄들) {
  return el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, 머리.map((h) => el("th", {}, h)))),
    el("tbody", {}, 줄들.map((r) => el("tr", {}, r.map((c) => el("td", {}, c)))))));
}
function 오라클결과(층, r) {
  const v = r.결과 || {}, 곳 = $("#oracle-result");
  곳.replaceChildren(el("div", { class: "section-head" }, el("h3", {}, `결과 — ${층}`), el("span", { class: "muted" }, `${r.초}초`)));
  if (r.오류) 곳.append(el("p", { class: "danger" }, r.오류));
  if (v.map) {
    곳.append(el("p", {}, v.gate.passed ? "관문 통과 — 원본 구현이 모두 증명되었습니다" : "관문 실패: " + v.gate.failures.join(", ")),
      표그리기(["층", "원본", "검증기가 잡은 버그", "흔한 시험이 잡은 버그", "검사한 경우"], v.map.map((m) =>
        [m.layer, 판정칩(m.original), m.mutants ? `${m.verifier_kills}/${m.mutants}` : "—", m.mutants ? `${m.baseline_kills}/${m.mutants}` : "—", m.cases.toLocaleString("ko-KR")])));
  }
  if (v.verifier) {
    const 흔한 = Object.fromEntries((v.baseline || []).map((b) => [b.implementation, b.label]));
    곳.append(표그리기(["구현", "판정", "흔한 시험", "경우", "반례 — 어디서 · 왜"], v.verifier.map((x) => {
      const c = x.verdict.counterexample;
      return [x.implementation, 판정칩(x.label), 흔한[x.implementation] || "—", x.verdict.cases_checked.toLocaleString("ko-KR"), c ? `${c.where} · ${c.why}` : "—"];
    })));
  }
  if (v.report) {
    const d = v.report.verdict, c = d.counterexample;
    곳.append(el("p", {}, 판정칩(d.proved ? "증명" : d.refuted ? "반례" : "미결"), " ", d.scope), ...d.notes.map((n) => el("p", { class: "muted" }, n)));
    if (c) 곳.append(표그리기(["항목", "내용"], [["누가", c.who], ["무엇을", c.what], ["언제", c.when], ["어디서", c.where], ["왜", c.why], ["어떻게", c.how]]));
  }
  곳.append(el("details", {}, el("summary", {}, "원자료 (JSON)"), el("pre", {}, JSON.stringify(v, null, 1))));
}

// ── 내 계산 기록 ──
async function 계산기록그리기() {
  if (!나) return;
  let 줄;
  try { 줄 = await api("GET", "/api/jobs"); } catch (e) { return; }
  $("#job-table").replaceChildren(el("thead", {}, el("tr", {}, ["종류", "요청", "때", ""].map((h) => el("th", {}, h)))), el("tbody", {}, 줄.map((j) => el("tr", {},
    el("td", {}, j.종류), el("td", { class: "muted" }, j.요청.slice(0, 60)), el("td", { class: "muted" }, new Date(j.시각 * 1000).toLocaleString("ko-KR")),
    el("td", {}, el("button", { class: "btn small", onclick: () => 기록열기(j.id) }, "보기"), " ",
      el("button", { class: "btn small", onclick: async () => { try { await api("DELETE", `/api/jobs/${j.id}`); 계산기록그리기(); } catch (e) { 알림(e.message); } } }, "지우기"))))));
}
async function 기록열기(id) {
  try {
    const r = await api("GET", `/api/jobs/${id}`);
    출력보이기(`${r.종류} 기록 ${id}`, { ...r, 출력: r.출력 !== undefined ? r.출력 : JSON.stringify(r.결과, null, 1) });
  } catch (e) { 알림(e.message); }
}
$("#job-close").addEventListener("click", () => $("#job-dialog").close());

// ── 이중 인증 ──
function 이중인증그리기() {
  const 곳 = $("#mfa-area"), 비번 = el("input", { type: "password", autocomplete: "current-password", placeholder: "지금 비밀번호" }), 코드 = el("input", { inputmode: "numeric", autocomplete: "one-time-code", placeholder: "6자리 코드", maxlength: 10 });
  const 말 = (e) => { $("#acct-err").textContent = e.message || e; };
  if (나 && 나.이중인증) {
    곳.replaceChildren(el("p", {}, "켜져 있습니다."), el("div", { class: "row" }, 비번, 코드, el("button", { class: "btn small", onclick: async () => {
      try { 말((await api("POST", "/api/me/mfa/disable", { 비밀번호: 비번.value, 코드: 코드.value })).안내); 나.이중인증 = false; 이중인증그리기(); } catch (e) { 말(e); }
    } }, "끄기")));
    return;
  }
  곳.replaceChildren(el("p", { class: "muted" }, "비밀번호가 새어도 휴대폰 코드가 없으면 들어오지 못합니다."), el("div", { class: "row" }, 비번, el("button", { class: "btn small primary", onclick: async () => {
    try {
      const r = await api("POST", "/api/me/mfa/start", { 비밀번호: 비번.value });
      곳.replaceChildren(el("p", {}, "인증 앱(Google Authenticator 등)에서 '설정 키 입력' 을 고르고 아래 키를 넣으세요."), el("pre", {}, r.비밀.match(/.{1,4}/g).join(" ")),
        el("div", { class: "row" }, 코드, el("button", { class: "btn small primary", onclick: async () => {
          try {
            const k = await api("POST", "/api/me/mfa/enable", { 코드: 코드.value });
            나.이중인증 = true;
            곳.replaceChildren(el("p", {}, "켰습니다. 휴대폰을 잃어버렸을 때 쓸 복구 코드입니다 — 지금만 보이니 적어 두세요."), el("pre", {}, k.복구코드.join("\n")));
          } catch (e) { 말(e); }
        } }, "확인하고 켜기")));
    } catch (e) { 말(e); }
  } }, "켜기")));
}
