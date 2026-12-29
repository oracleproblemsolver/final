// 일괄 — 화면마다의 계산을 파일의 모든 줄에 한 번씩 돌린다. 화면이 없어 브라우저와 서버(Lambda)가 같은 코드를 쓴다.
import { 파일검증 } from "./파일검증.js";
import { 난제계산 } from "./난제계산.js";
import { 성장계산 } from "./성장계산.js";
import { 로봇판정 } from "./로봇판정.js";
import { 참조범위, 범위맵 } from "./참조범위.js";
import { 변환목록, 변환맵 } from "./변환.js";
import { 대CHF, 환율값 } from "./환율.js";
import { 결합판정 } from "./화학판정.js";
import { 원소들 } from "./원소.js";
import { sha256hex } from "./sha256.js";
import { 루트 } from "./머클.js";
import { 실험맵 } from "./실험.js";

const 수 = 파일검증.수, 못함 = (말) => { throw new Error(말); };
const 숫자 = (글, 이름) => { const x = 수(글); return Number.isFinite(x) ? x : 못함(`${이름}이(가) 숫자가 아님`); };
const 같 = (s) => String(s ?? "").trim().toLowerCase().replace(/\s/g, "");
const 통화 = (s) => { const t = 같(s).toUpperCase(); return 대CHF[t] ? t : 못함(`모르는 통화 ${s}`); };
const 원소 = (s) => 원소들.find((e) => 같(e.기호) === 같(s) || e.이름 === String(s).trim() || String(e.z) === String(s).trim()) || 못함(`모르는 원소 ${s}`);
const 범위 = (r, q) => ({ 기준: `${r.하한}~${r.상한}${r.단위}`, 여유: Math.min(q - r.하한, r.상한 - q), 판정: 파일검증.판정(q, r.하한, r.상한) });
const 문제 = {
  리만: (T) => { const r = 난제계산.리만(T); return { 결과값: r.영점.length, 견줄값: r.예상, 판정: r.판정 }; },
  bsd: (a, b, X) => { const r = 난제계산.타원곡선(a, b, X); return { 결과값: r.최대비, 견줄값: 1, 판정: r.판정 }; },
  양밀스: (b, L) => { const r = 난제계산.양밀스(b, L); return { 결과값: r.간극, 견줄값: 0, 판정: r.판정 }; },
  나비에스톡스: (n, T) => { const r = 난제계산.유체(n, T); return { 결과값: r.끝, 견줄값: r.처음, 판정: r.판정 }; },
  호지: (d) => { const r = 난제계산.호지(d); return { 결과값: r.h11, 견줄값: r.뇌터, 판정: r.판정 }; },
};

export class 일괄 {
  // ── 전역상수: 열 = [이름, 받아 줄 다른 이름들, 없어도 되나] · 셈 = 한 줄 계산 ──
  static 일들 = {
    참조: { 열: [["항목", ["이름", "item"]], ["값", ["측정값", "value"]]], 최대줄: 50000, 셈: ([이름, 값]) => { const r = 참조범위.find((x) => 같(x.이름) === 같(이름) || x.slug === 같(이름)) || 못함(`모르는 항목 ${이름}`); return 범위(r, 숫자(값, "값")); } },
    변환: { 열: [["값", ["value"]], ["에서", ["from", "단위"]], ["으로", ["to", "바꿀단위"]]], 최대줄: 50000, 셈: ([값, a, b]) => { const v = 숫자(값, "값"), 곧 = 변환목록.find((c) => 같(c.from) === 같(a) && 같(c.to) === 같(b)), 거꾸로 = 변환목록.find((c) => 같(c.to) === 같(a) && 같(c.from) === 같(b)); return { 결과: 곧 ? v * 곧.factor + 곧.offset : 거꾸로 ? (v - 거꾸로.offset) / 거꾸로.factor : 못함(`${a} → ${b} 변환이 없음`) }; } },
    변환하나: { 열: [["값", ["value"], true]], 첫숫자열: true, 최대줄: 200000, 셈: ([값], c) => ({ [c.to]: 숫자(값, "값") * c.factor + c.offset }), 준비: (m) => 변환맵[m] || 못함("없는 변환") },
    환율: { 열: [["금액", ["amount", "값"]], ["에서", ["from", "통화"]], ["으로", ["to"]]], 최대줄: 50000, 셈: ([값, a, b]) => { const r = 환율값(통화(a), 통화(b)); return { 환율: r, 결과: 숫자(값, "금액") * r }; } },
    결합: { 열: [["원소1", ["a", "가"]], ["원소2", ["b", "나"]]], 최대줄: 50000, 셈: ([a, b]) => { const r = 결합판정(원소(a), 원소(b)); return { "ΔEN": r.delta, "이온성(%)": r.이온율 ?? null, 유형: r.유형 }; } },
    원소: { 열: [["원소", ["기호", "이름", "symbol"]], ["개수", ["수", "count"], true]], 최대줄: 50000, 셈: ([a, n]) => { const e = 원소(a), k = String(n ?? "").trim() === "" ? 1 : 숫자(n, "개수"); return { 이름: e.이름, 원자량: e.질량, 질량: e.질량 * k, 전기음성도: e.전기음성도 }; } },
    난제: { 열: [["문제", ["이름"]], ["값1", ["a"]], ["값2", ["b"], true], ["값3", ["c"], true]], 최대줄: 200, 셈: ([이름, ...v]) => { const f = 문제[같(이름).replace(/[–—·-]/g, "")] || 못함("문제는 리만 · BSD · 양밀스 · 나비에스톡스 · 호지 중 하나"); return f(...v.slice(0, f.length).map((x, i) => 숫자(x, `값${i + 1}`))); } },
    성장: { 열: [["레벨", ["level", "lv"]], ["누적", ["누적경험치", "경험치", "exp"]]], 최대줄: 600, 셈: ([L, x]) => { const r = new 성장계산().돌리기(숫자(L, "레벨")), v = 숫자(x, "누적"); return { 맞는값: r.합, 하한: r.하한, 상한: r.상한, 판정: v >= r.하한 && v <= r.상한 ? "참" : "거짓" }; } },
    수수료: { 열: [["통화", ["currency"], true], ["금액", ["amount"]], ["수수료", ["fee"]]], 최대줄: 200000, 셈: ([, 금액, 낸]) => { const v = 숫자(금액, "금액"), f = 숫자(낸, "수수료"); if (!(v > 0)) 못함("금액은 0 보다 커야 함"); const 맞 = Math.max(1, Math.ceil(v * 0.01)); return { 맞는수수료: 맞, 차이: f - 맞, 판정: f === 맞 ? "참" : "거짓" }; } },
    판매: { 열: [["이름", ["상품"], true], ["가격", ["price"]], ["건수", ["수량", "count"]], ["마진율", ["요율"], true]], 최대줄: 200000, 셈: ([, 가격, n, r]) => { const 거래 = 숫자(가격, "가격") * 숫자(n, "건수"); return { 거래액: 거래, 마진: String(r ?? "").trim() === "" ? null : (거래 * 숫자(r, "마진율")) / 100 }; } },
  };
  static 색인 = (머리, [이름, 별명]) => { const h = 머리.map((x) => x.trim().toLowerCase()); return [이름, ...별명].map((x) => h.indexOf(x.toLowerCase())).find((i) => i >= 0) ?? -1; };

  // ── 매개변수(키, 표, 매개) → 비교(열이 있나) → 줄마다 셈 → return ──
  static 돌리기(키, 표, 매개) {
    if (키 === "일반") { const v = new 파일검증(표); return 일괄.검증꼴(v, v.판정하기(v.추천())); }
    if (키 === "참조하나") { const r = 범위맵[매개] || 못함("없는 항목"), v = new 파일검증(표); return 일괄.검증꼴(v, v.판정하기({ ...v.추천(), 기준: "직접", 하한: String(r.하한), 상한: String(r.상한) })); }
    if (키 === "로봇") { const r = new 로봇판정().로그(표); return 일괄.맺음(["줄", "q1", "q2", "w1", "w2", "배율", "막은제약", "판정"], r.줄들.map((x) => [x.줄, ...x.값.map((v) => (Number.isFinite(v) ? v : null)), x.배율 ?? null, x.사유?.join(" · ") || x.까닭 || "", x.판정]), 0, "배율"); }
    if (키 === "지문") return 일괄.지문(표);
    if (키 === "사이클") return 일괄.사이클(표);
    const 실 = 키 === "실험" ? (Object.hasOwn(실험맵, 매개) ? 실험맵[매개] : 못함("모르는 계산")) : null;
    if (실?.통째) { const 곳 = (실.열 || []).map((c) => 일괄.색인(표.머리, c)), 빠 = (실.열 || []).filter((c, i) => 곳[i] < 0 && !c[2]).map((c) => c[0]); if (빠.length) 못함(`머리글에 ${빠.join(", ")} 열이 필요합니다.`); if (표.행.length > 20000) 못함("이 계산은 20,000줄까지 됩니다."); const r = 실.통째(표, 곳); return { ...일괄.맺음(r.머리, r.행, 0, 실.경향), 말: r.말, 궤적: r.궤적 }; }
    const 일 = 실 ? { 열: 실.열, 최대줄: 2000, 셈: (r) => 실.셈(r.map((x, i) => 숫자(x, 실.열[i][0]))), 경향: 실.경향 } : Object.hasOwn(일괄.일들, 키) ? 일괄.일들[키] : 못함("모르는 계산"), 준 = 일.준비?.(매개);
    if (표.행.length > 일.최대줄) 못함(`이 계산은 ${일.최대줄.toLocaleString()}줄까지 됩니다.`);
    let 곳 = 일.열.map((c) => 일괄.색인(표.머리, c)); if (일.첫숫자열 && 곳[0] < 0) 곳 = [new 파일검증(표).추천().값열];
    const 빠짐 = 일.열.filter((c, i) => 곳[i] < 0 && !c[2]).map((c) => c[0]); if (빠짐.length) 못함(`머리글에 ${빠짐.join(", ")} 열이 필요합니다.`);
    const 나옴 = [], 줄들 = 표.행.map((r, i) => { const 줄 = 표.줄번호?.[i] ?? i + 표.첫줄; try { const 답 = 일.셈(곳.map((c) => (c < 0 ? undefined : r[c])), 준); for (const k of Object.keys(답)) if (!나옴.includes(k)) 나옴.push(k); return [줄, r, 답, ""]; } catch (e) { return [줄, r, null, e.message]; } });
    if (줄들.every((x) => !x[2])) 못함(`계산된 줄이 없습니다. 첫 줄: ${줄들[0][3]}`);
    const 틀 = 줄들.some((x) => x[3]), 판 = 나옴.includes("판정"), 값열 = 나옴.filter((k) => k !== "판정"), 쓴 = 곳.map((c) => (c < 0 ? null : c)).filter((c) => c != null);
    return 일괄.맺음(["줄", ...쓴.map((c) => 표.머리[c]), ...값열, ...(판 ? ["판정"] : []), ...(틀 ? ["까닭"] : [])], 줄들.map(([줄, r, 답, 말]) => [줄, ...쓴.map((c) => { const v = 수(r[c]); return Number.isFinite(v) ? v : r[c] ?? ""; }), ...값열.map((k) => 답?.[k] ?? null), ...(판 ? [답 ? 답.판정 : "기각"] : []), ...(틀 ? [말] : [])]), 줄들.filter((x) => !x[2]).length, 일.경향 || 값열.find((k) => 줄들.some((x) => typeof x[2]?.[k] === "number")));
  }
  static 검증꼴(v, r) { return { ...일괄.맺음(["줄", v.표.머리[r.값열], "하한", "상한", "여유", "판정"], r.줄들.map((x) => [x.줄, Number.isFinite(x.값) ? x.값 : x.원문, x.하한, x.상한, x.여유, x.판정]), 0, v.표.머리[r.값열]), 통과율: r.통과율, 공통: r.공통 }; }

  // 셈 요약: 판정별 개수와 숫자 열의 합·평균
  static 맺음(머리, 행, 실패 = 0, 경향열) {
    const 판 = 머리.indexOf("판정"), 셈 = {}; if (판 >= 0) for (const r of 행) 셈[r[판]] = (셈[r[판]] || 0) + 1;
    const 숫자열 = 머리.map((h, i) => i).filter((i) => i > 0 && 행.some((r) => typeof r[i] === "number"));
    const 요약 = 숫자열.map((i) => { const t = 파일검증.통계(행.map((r) => (typeof r[i] === "number" ? r[i] : NaN))); return { 이름: 머리[i], 합: t.평균 * t.개수, 평균: t.평균, 최소: t.최소, 최대: t.최대 }; });
    return { 머리, 행, 셈, 요약, 실패, 경향열: 요약.some((x) => x.이름 === 경향열) ? 경향열 : 요약[0]?.이름 };
  }
  // 보안: 줄마다 잎을 만들고 하나의 루트로 묶는다. 한 글자만 바뀌어도 루트가 달라진다
  static 지문(표) {
    if (표.행.length > 20000) 못함("지문은 20,000줄까지 됩니다.");
    const 글 = 표.행.map((r) => JSON.stringify(r)), 잎 = 글.map((x) => sha256hex("잎|" + x)), 뿌리 = 루트(글), 바꿈 = 루트([글[0] + " ", ...글.slice(1)]);
    return { ...일괄.맺음(["줄", "잎 지문", "1인 비트 수"], 잎.map((h, i) => [표.줄번호?.[i] ?? i + 표.첫줄, h, [...h].reduce((n, c) => n + [0, 1, 1, 2, 1, 2, 2, 3, 1, 2, 2, 3, 2, 3, 3, 4][parseInt(c, 16)], 0)])), 말: [`Merkle 루트 ${뿌리}`, `첫 줄에 빈칸 하나를 더하면 ${바꿈.slice(0, 16)}… 로 바뀝니다`, "256비트 중 1의 수는 128 근처에서 경향 없이 흩어져야 정상입니다"] };
  }
  // 환율표: 세 통화를 한 바퀴 돈 곱이 1 에서 0.5%(50bp) 안인가 — 오라클 검증기 feeds 와 같은 허용
  static 사이클(표) {
    const 열 = [["에서", ["from"]], ["으로", ["to"]], ["환율", ["rate", "값"]]].map((c) => 일괄.색인(표.머리, c)); if (열.some((c) => c < 0)) 못함("머리글에 에서, 으로, 환율 열이 필요합니다.");
    const m = new Map(), 이름 = new Set(); for (const r of 표.행) { const [a, b] = [r[열[0]], r[열[1]]].map((x) => String(x ?? "").trim().toUpperCase()), v = 수(r[열[2]]); if (!a || !b || a === b || !(v > 0)) continue; 이름.add(a).add(b); m.set(a + ">" + b, v); if (!m.has(b + ">" + a)) m.set(b + ">" + a, 1 / v); }
    const n = [...이름]; if (n.length > 40) 못함("통화는 40개까지 됩니다."); const 행 = [];
    for (let i = 0; i < n.length; i++) for (let j = i + 1; j < n.length; j++) for (let k = j + 1; k < n.length; k++) { const 길 = [[i, j], [j, k], [k, i]].map(([a, b]) => m.get(n[a] + ">" + n[b])); if (길.every(Boolean)) { const 곱 = 길[0] * 길[1] * 길[2], bp = Math.abs(곱 - 1) * 1e4; 행.push([행.length + 1, `${n[i]}→${n[j]}→${n[k]}→${n[i]}`, 곱, bp, bp <= 50 ? "참" : "거짓"]); } }
    return 행.length ? 일괄.맺음(["번호", "한 바퀴", "곱", "어긋남(bp)", "판정"], 행, 0, "어긋남(bp)") : 못함("세 통화를 한 바퀴 도는 길이 없습니다.");
  }
}
