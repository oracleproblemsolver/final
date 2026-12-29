// [초보 안내] 횡스크롤 성장 데모 (브라우저 혼자 도는 판). 규칙은 게임/규칙.py 를 그대로 옮겼다 (포인터 추상화: 파이썬 정수 → JS BigInt).
//   공식 서버판은 게임/서버.py — 거기서는 손님이 입력만 보내고 서버가 계산한다. 이 화면은 학습·시연용이라 브라우저가 계산한다.
//   누적 경험치는 BigInt 로 센다: 165레벨에서 int32, 407레벨에서 double(2^53) 을 넘기 때문 (게임/스케일링.py 의 넘침 판정).
// 순서: 전역상수(default) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"use strict";

class 규칙 {
  // ── 전역상수 (default) ──
  static 기본 = 15; static 지수 = 2.6; static 경계 = 100; static 지수율 = 0.065; static 최대 = 600;
  static 피해상한 = 99999999; static 방어상수 = 100;

  static 필요(L) {
    if (L < 1 || L > 규칙.최대) throw new RangeError("레벨 범위 밖");
    if (L <= 규칙.경계) return Math.round(규칙.기본 * L ** 규칙.지수);
    return Math.round(규칙.기본 * 규칙.경계 ** 규칙.지수 * (1 + 규칙.지수율) ** (L - 규칙.경계));
  }
  static 곡선(L, 기본, 지수, 율) {
    if (L <= 규칙.경계) return Math.round(기본 * L ** 지수);
    return Math.round(기본 * 규칙.경계 ** 지수 * (1 + 율) ** (L - 규칙.경계));
  }
  static 몹체력(L) { return 규칙.곡선(L, 50, 1.8, 0.05); }
  static 몹경험(L) { return 규칙.곡선(L, 4, 1.9, 0.055); }
  static 피해(공격, 숙련, 방어) {
    for (const v of [공격, 숙련, 방어]) if (!Number.isFinite(v) || v < 0) throw new RangeError("피해 입력");
    const 값 = 공격 * (1 + 숙련 / 100) * 규칙.방어상수 / (규칙.방어상수 + 방어);
    return Math.floor(Math.min(규칙.피해상한, Math.max(1, 값)));
  }
}

class 놀이판 {
  // ── 전역상수 (default) ──
  static 넓이 = 2400; static 바닥 = 360; static 중력 = 0.7; static 속도 = 4.2;
  static 발판 = [[300, 270, 220], [700, 210, 200], [1150, 260, 260], [1600, 200, 220], [2000, 270, 240]];

  // ── 매개변수 (초기조건) ──
  constructor(판) {
    this.판 = 판; this.그 = 판.getContext("2d");
    this.나 = { x: 80, y: 놀이판.바닥, vy: 0, 보는쪽: 1, 레벨: 1, 경험: 0n, 누적: 0n, 공격: 40, 숙련: 10, 사냥: 0, 쿨: 0 };
    this.몹들 = []; this.숫자들 = []; this.키 = new Set(); this.카메라 = 0;
    for (let i = 0; i < 7; i++) this.몹낳기(500 + i * 280);
    addEventListener("keydown", e => { if (["ArrowLeft", "ArrowRight", "ArrowUp", " "].includes(e.key)) e.preventDefault(); this.키.add(e.key); });
    addEventListener("keyup", e => this.키.delete(e.key));
  }

  몹낳기(x) {
    const L = Math.max(1, this.나.레벨 + Math.floor(Math.random() * 3) - 1);
    this.몹들.push({ x, y: 놀이판.바닥, L, 체력: 규칙.몹체력(L), 최대: 규칙.몹체력(L), 방향: Math.random() < .5 ? -1 : 1, 흔들: Math.random() * 6 });
  }

  // 한틱: 입력 → 비교(충돌·발판) → 종속변수(위치·피해·경험치)
  한틱() {
    const 나 = this.나;
    if (this.키.has("ArrowLeft")) { 나.x -= 놀이판.속도; 나.보는쪽 = -1; }
    if (this.키.has("ArrowRight")) { 나.x += 놀이판.속도; 나.보는쪽 = 1; }
    if (this.키.has("ArrowUp") && this.땅위(나)) 나.vy = -12;
    나.vy += 놀이판.중력; 나.y += 나.vy;
    this.발판에(나);
    나.x = Math.max(20, Math.min(놀이판.넓이 - 20, 나.x));
    if (나.쿨 > 0) 나.쿨--;
    if (this.키.has(" ") && 나.쿨 === 0) { this.때리기(); 나.쿨 = 14; }
    for (const m of this.몹들) {
      m.흔들 += 0.12; m.x += m.방향 * 0.6;
      if (Math.random() < 0.01) m.방향 *= -1;
      m.x = Math.max(20, Math.min(놀이판.넓이 - 20, m.x));
    }
    this.숫자들 = this.숫자들.filter(s => (s.y -= 0.8, --s.남음 > 0));
    this.카메라 = Math.max(0, Math.min(놀이판.넓이 - this.판.width, 나.x - this.판.width / 2));
  }

  땅위(o) { return o.vy >= 0 && (o.y >= 놀이판.바닥 || 놀이판.발판.some(([x, y, w]) => Math.abs(o.y - y) < 1 && o.x > x && o.x < x + w)); }
  발판에(o) {
    if (o.y >= 놀이판.바닥) { o.y = 놀이판.바닥; o.vy = 0; return; }
    for (const [x, y, w] of 놀이판.발판)
      if (o.vy > 0 && o.x > x && o.x < x + w && o.y >= y && o.y - o.vy <= y) { o.y = y; o.vy = 0; }
  }

  때리기() {
    const 나 = this.나;
    for (const m of this.몹들) {
      const 앞 = (m.x - 나.x) * 나.보는쪽;
      if (앞 < -10 || 앞 > 90 || Math.abs(m.y - 나.y) > 40) continue;
      const d = 규칙.피해(나.공격, 나.숙련, m.L * 2);
      m.체력 -= d;
      this.숫자들.push({ x: m.x, y: m.y - 50, 글: d.toLocaleString(), 남음: 50 });
      if (m.체력 <= 0) this.쓰러짐(m);
      break;
    }
  }

  // 쓰러짐: 점화식 — 다음 필요치는 지금 레벨 한 칸만 가리키면 된다
  쓰러짐(m) {
    const 나 = this.나;
    const e = BigInt(규칙.몹경험(m.L));
    나.사냥++; 나.경험 += e; 나.누적 += e;
    while (나.레벨 < 규칙.최대 && 나.경험 >= BigInt(규칙.필요(나.레벨))) {
      나.경험 -= BigInt(규칙.필요(나.레벨)); 나.레벨++; 나.공격 = Math.round(나.공격 * 1.08);
      this.숫자들.push({ x: 나.x, y: 나.y - 80, 글: "레벨 업!", 남음: 70, 색: "#d27a00" });
    }
    this.몹들.splice(this.몹들.indexOf(m), 1);
    this.몹낳기((나.x + 500 + Math.random() * 700) % 놀이판.넓이);
  }

  // ── 그리기 (그림은 모두 도형으로 새로 그림) ──
  그리기() {
    const g = this.그, W = this.판.width, H = this.판.height, c = this.카메라;
    g.clearRect(0, 0, W, H);
    g.fillStyle = "#d8efe0";
    for (let i = 0; i < 8; i++) { const x = i * 420 - c * 0.3; g.beginPath(); g.ellipse(x, 330, 260, 120, 0, Math.PI, 0); g.fill(); }
    g.save(); g.translate(-c, 0);
    g.fillStyle = "#7cbf6a"; g.fillRect(0, 놀이판.바닥, 놀이판.넓이, H - 놀이판.바닥);
    g.fillStyle = "#9a6b3f"; g.fillRect(0, 놀이판.바닥 + 14, 놀이판.넓이, H);
    for (const [x, y, w] of 놀이판.발판) { g.fillStyle = "#a9794a"; g.fillRect(x, y, w, 14); g.fillStyle = "#7cbf6a"; g.fillRect(x, y - 4, w, 6); }
    for (const m of this.몹들) this.방울몹(m);
    this.주인공(this.나);
    for (const s of this.숫자들) {
      g.font = "bold 20px system-ui"; g.textAlign = "center"; g.lineWidth = 4; g.strokeStyle = "#fff";
      g.strokeText(s.글, s.x, s.y); g.fillStyle = s.색 || "#e2552f"; g.fillText(s.글, s.x, s.y);
    }
    g.restore();
  }

  주인공(p) {
    const g = this.그;
    g.save(); g.translate(p.x, p.y); g.scale(p.보는쪽, 1);
    g.fillStyle = "#3a5a8c"; g.fillRect(-11, -30, 22, 26);                       // 몸
    g.fillStyle = "#2b2b2b"; g.fillRect(-10, -5, 8, 5); g.fillRect(2, -5, 8, 5);   // 발
    g.fillStyle = "#ffe0bd"; g.beginPath(); g.arc(0, -46, 17, 0, Math.PI * 2); g.fill();  // 머리
    g.fillStyle = "#5a3b22"; g.beginPath(); g.arc(-2, -52, 17, Math.PI, 0); g.fill();     // 머리카락
    g.fillStyle = "#222"; g.fillRect(7, -47, 3, 5);                               // 눈
    if (this.나.쿨 > 8) { g.strokeStyle = "#c9d3dc"; g.lineWidth = 5; g.beginPath(); g.moveTo(10, -22); g.lineTo(46, -34); g.stroke(); }
    g.restore();
  }

  방울몹(m) {
    const g = this.그, 출렁 = Math.sin(m.흔들) * 3;
    g.fillStyle = `hsl(${(m.L * 37) % 360} 60% 62%)`;
    g.beginPath(); g.ellipse(m.x, m.y - 16 - 출렁 / 2, 22 + 출렁, 18 - 출렁 / 2, 0, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#222"; g.fillRect(m.x - 8, m.y - 22, 3, 4); g.fillRect(m.x + 5, m.y - 22, 3, 4);
    g.fillStyle = "#0005"; g.fillRect(m.x - 22, m.y - 46, 44, 5);
    g.fillStyle = "#e2552f"; g.fillRect(m.x - 22, m.y - 46, 44 * Math.max(0, m.체력) / m.최대, 5);
    g.fillStyle = "#24313a"; g.font = "11px system-ui"; g.textAlign = "center"; g.fillText("Lv." + m.L, m.x, m.y - 50);
  }

  표쓰기() {
    const 나 = this.나, 필 = BigInt(규칙.필요(나.레벨));
    document.getElementById("레벨").textContent = 나.레벨;
    document.getElementById("공격").textContent = 나.공격.toLocaleString();
    document.getElementById("사냥").textContent = 나.사냥;
    document.getElementById("경험글").textContent = `${나.경험.toLocaleString()} / ${필.toLocaleString()}`;
    document.getElementById("경험막대").style.width = `${Number(나.경험 * 1000n / 필) / 10}%`;
    document.getElementById("구간").textContent = 나.레벨 <= 규칙.경계 ? "구간: 앞 (다항 L^2.6 — 선형 쪽)" : "구간: 뒤 (지수 ×1.065 — 비선형 쪽)";
  }
}

class 곡선판 {
  // 높이 매핑: y = log10(필요(L)). 앞 구간은 L^2.6 이라 굽고, 뒤 구간은 직선 — 경계선에서 기울기가 이어진다
  constructor(판, 보기, 글) {
    this.판 = 판; this.그 = 판.getContext("2d"); this.보기 = 보기; this.글 = 글;
    보기.addEventListener("input", () => this.그리기());
    this.그리기();
  }
  그리기() {
    const g = this.그, W = this.판.width, H = this.판.height, 최대 = 규칙.최대;
    const 높 = L => Math.log10(규칙.필요(L)), 위 = 높(최대), x = L => 40 + (W - 60) * (L - 1) / (최대 - 1), y = v => H - 24 - (H - 44) * v / 위;
    g.clearRect(0, 0, W, H);
    g.strokeStyle = "#ccc"; g.lineWidth = 1; g.beginPath(); g.moveTo(x(규칙.경계), 10); g.lineTo(x(규칙.경계), H - 24); g.stroke();
    g.fillStyle = "#52606b"; g.font = "12px system-ui"; g.textAlign = "left";
    g.fillText("경계 100", x(규칙.경계) + 4, 22); g.fillText("레벨 →", W - 60, H - 6); g.fillText("log₁₀ 필요", 4, 14);
    g.strokeStyle = "#2f6f9f"; g.lineWidth = 2; g.beginPath();
    for (let L = 1; L <= 최대; L++) (L === 1 ? g.moveTo : g.lineTo).call(g, x(L), y(높(L)));
    g.stroke();
    const L = +this.보기.value; let 누적 = 0n;
    for (let k = 1; k < L; k++) 누적 += BigInt(규칙.필요(k));
    g.fillStyle = "#e0a33a"; g.beginPath(); g.arc(x(L), y(높(L)), 5, 0, Math.PI * 2); g.fill();
    const 넘음 = 누적 > 2n ** 53n ? " — double 로는 정확히 못 담음" : 누적 > 2n ** 31n - 1n ? " — int32 를 넘음" : "";
    this.글.textContent = `레벨 ${L}: 필요 ${규칙.필요(L).toLocaleString()} · 누적 ${누적.toLocaleString()}${넘음}`;
  }
}

const 판 = new 놀이판(document.getElementById("판"));
new 곡선판(document.getElementById("곡선"), document.getElementById("보기"), document.getElementById("보기글"));
(function 돌기() { 판.한틱(); 판.그리기(); 판.표쓰기(); requestAnimationFrame(돌기); })();

// ── 판정 패널: 게임 판정기 결과(게임/판정.py → /static/게임판정.json)를 표로 그린다 (서버가 만든 자료, 직접 계산 안 함) ──
class 판정패널 {
  constructor(몸, 주) { this.몸 = 몸; this.주 = 주; }
  색(판정) { return ({ "증명": "증명", "통과": "증명", "경향 일치": "경향", "반례": "반례", "어긋남": "반례" })[판정] || "미결"; }
  그리기(행들) {
    for (const r of 행들) {
      const tr = document.createElement("tr");
      const 항 = document.createElement("td"); 항.textContent = r.항목;
      const 대 = document.createElement("td"); 대.textContent = r.대상; 대.title = r.설명;
      const 판 = document.createElement("td");
      const 뱃 = document.createElement("span"); 뱃.className = "뱃지 " + this.색(r.판정); 뱃.textContent = r.판정;
      판.appendChild(뱃);
      tr.append(항, 대, 판); this.몸.appendChild(tr);
    }
    const 반례 = 행들.filter(r => r.판정 === "반례").length;
    this.주.textContent = `대상 ${행들.length}개 · 반례 ${반례}개(오버플로·발산) → 두 자리 분해로 고쳐 증명. 기준은 '정답'이 아니라 '의도한 식'.`;
  }
}

fetch("/static/게임판정.json")
  .then(r => r.ok ? r.json() : Promise.reject(r.status))
  .then(행들 => new 판정패널(document.getElementById("판정몸"), document.getElementById("판정주")).그리기(행들))
  .catch(() => { const p = document.getElementById("판정주"); if (p) p.textContent = "판정 결과를 불러오지 못했습니다 (python 게임/판정.py --json 으로 생성)."; });
