// 파일읽기 — 올린 파일(CSV·TSV·TXT·JSON·XLSX)을 {머리, 행, 첫줄} 표로 바꾼다. 브라우저 안에서만 돌고 어디에도 보내지 않는다.
export class 파일읽기 {
  // ── 전역상수 ──
  static 최대크기 = 20 * 1024 * 1024;
  static 최대줄 = 200000;
  static 최대풀림 = 200 * 1024 * 1024;

  // ── 매개변수 → 비교 → 종속변수 → return ──
  static async 읽기(바이트, 이름) {
    const 꼬리 = (이름.match(/\.([^.]+)$/)?.[1] || "").toLowerCase();
    if (!바이트.length) throw new Error("빈 파일입니다.");
    if (바이트.length > 파일읽기.최대크기) throw new Error("20MB 이하 파일만 볼 수 있습니다.");
    if (꼬리 === "xls") throw new Error("옛 엑셀(.xls)은 읽지 못합니다. 엑셀에서 .xlsx 나 CSV 로 저장해 주세요.");
    if (꼬리 === "xlsx") return 파일읽기.표로(await 파일읽기.엑셀(바이트));
    if (!["csv", "tsv", "txt", "json"].includes(꼬리)) throw new Error("CSV·TSV·TXT·JSON·XLSX 파일만 볼 수 있습니다.");
    const 글 = 파일읽기.글자(바이트);
    return 파일읽기.표로(꼬리 === "json" ? 파일읽기.제이슨(글) : { 줄들: 파일읽기.나누기(글) });
  }

  // UTF-8 이 아니면 한국 엑셀이 저장하는 EUC-KR(CP949) 로 읽는다
  static 글자(b) {
    if (b[0] === 0xff && b[1] === 0xfe) return new TextDecoder("utf-16le").decode(b);
    try { return new TextDecoder("utf-8", { fatal: true }).decode(b); } catch { return new TextDecoder("euc-kr").decode(b); }
  }

  static 나누기(글) {
    글 = 글.replace(/^\ufeff/, "");
    const 첫 = 글.split(/\r?\n/, 1)[0];
    const 구분 = ["\t", ";", ","].map((c) => [c, 첫.split(c).length]).sort((a, b) => b[1] - a[1])[0][0];
    const 줄들 = []; let 줄 = [], 칸 = "", 안 = false;
    const 줄끝 = () => { 줄.push(칸.trim()); 칸 = ""; if (줄.some((x) => x !== "")) 줄들.push(줄); 줄 = []; };
    for (let i = 0; i < 글.length; i++) {
      const c = 글[i];
      if (안) { if (c !== '"') 칸 += c; else if (글[i + 1] === '"') { 칸 += c; i++; } else 안 = false; }
      else if (c === '"' && 칸.trim() === "") { 안 = true; 칸 = ""; }
      else if (c === 구분) { 줄.push(칸.trim()); 칸 = ""; }
      else if (c === "\n") 줄끝();
      else if (c !== "\r") 칸 += c;
    }
    if (칸 !== "" || 줄.length) 줄끝();
    return 줄들;
  }

  static 제이슨(글) {
    let v; try { v = JSON.parse(글); } catch { throw new Error("JSON 형식이 깨져 있습니다."); }
    if (!Array.isArray(v)) v = Object.values(v || {}).find(Array.isArray);
    if (!v?.length) throw new Error("JSON 안에서 목록(배열)을 찾지 못했습니다.");
    const 글로 = (x) => (x == null ? "" : typeof x === "object" ? JSON.stringify(x) : String(x));
    if (Array.isArray(v[0])) return { 줄들: v.map((r) => [].concat(r).map(글로)) };
    if (typeof v[0] !== "object") return { 줄들: [["값"], ...v.map((x) => [글로(x)])] };
    const 머리 = [...new Set(v.flatMap((o) => Object.keys(o || {})))];
    return { 줄들: [머리, ...v.map((o) => 머리.map((k) => 글로(o?.[k])))] };
  }

  // ── 엑셀: zip 안의 XML 을 그대로 읽는다 (외부 라이브러리 없음) ──
  static async 엑셀(b) {
    const 깨짐 = new Error("엑셀 파일이 깨졌거나 암호가 걸려 있습니다.");
    const d = new DataView(b.buffer, b.byteOffset, b.byteLength); const 목록 = {};
    let e = b.length - 22; while (e >= 0 && d.getUint32(e, true) !== 0x06054b50) e--;
    if (e < 0) throw 깨짐;
    const 풀기 = async (이름) => {
      const f = 목록[이름]; if (!f) return "";
      const 시작 = f.곳 + 30 + d.getUint16(f.곳 + 26, true) + d.getUint16(f.곳 + 28, true), 속 = b.subarray(시작, 시작 + f.크기);
      if (f.방식 === 0) return new TextDecoder().decode(속);
      const r = new Blob([속]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader(), 해독 = new TextDecoder(); let s = "", n = 0;
      for (;;) { const { done, value } = await r.read(); if (done) return s + 해독.decode(); n += value.length; if (n > 파일읽기.최대풀림) throw new Error("엑셀 파일이 너무 큽니다."); s += 해독.decode(value, { stream: true }); }
    };
    let 표시 = "";
    try {
      for (let i = 0, p = d.getUint32(e + 16, true); i < d.getUint16(e + 10, true); i++) {
        const n = d.getUint16(p + 28, true);
        목록[new TextDecoder().decode(b.subarray(p + 46, p + 46 + n))] = { 방식: d.getUint16(p + 10, true), 크기: d.getUint32(p + 20, true), 곳: d.getUint32(p + 42, true) };
        p += 46 + n + d.getUint16(p + 30, true) + d.getUint16(p + 32, true);
      }
      표시 = await 풀기("xl/workbook.xml");
    } catch { throw 깨짐; }
    const 속성 = (t, k) => t.match(new RegExp(`\\s${k}="([^"]*)"`))?.[1];
    const 되돌림 = (s) => s.replace(/&(lt|gt|quot|apos|amp|#x?[0-9a-fA-F]+);/g, (m, k) => ({ lt: "<", gt: ">", quot: '"', apos: "'", amp: "&" })[k] ?? String.fromCodePoint(k[1] === "x" ? parseInt(k.slice(2), 16) : +k.slice(1)));
    const 글자들 = (s) => 되돌림([...s.replace(/<rPh[\s\S]*?<\/rPh>/g, "").matchAll(/<t(?:\s[^>]*)?>([\s\S]*?)<\/t>/g)].map((m) => m[1]).join(""));
    const 시트 = 표시.match(/<sheet\s[^>]*>/)?.[0]; if (!시트) throw 깨짐;
    const 관계 = [...(await 풀기("xl/_rels/workbook.xml.rels")).matchAll(/<Relationship\s[^>]*>/g)].map((m) => m[0]).find((t) => 속성(t, "Id") === 속성(시트, "r:id"));
    const 길 = (관계 ? 속성(관계, "Target") : "worksheets/sheet1.xml").replace(/^\/?(xl\/)?/, "xl/");
    const 공유 = [...(await 풀기("xl/sharedStrings.xml")).matchAll(/<si>([\s\S]*?)<\/si>/g)].map((m) => 글자들(m[1]));
    const 줄들 = [], 줄번호 = [];
    for (const r of (await 풀기(길)).matchAll(/<row(\s[^>]*)?>([\s\S]*?)<\/row>/g)) {
      const 줄 = [];
      for (const c of r[2].matchAll(/<c(\s[^>]*?)?(?:\/>|>([\s\S]*?)<\/c>)/g)) {
        const 글 = (속성(c[1] || "", "r") || "").replace(/\d/g, ""), 열 = 글 ? [...글].reduce((a, x) => a * 26 + x.charCodeAt(0) - 64, 0) - 1 : 줄.length;
        const 종류 = 속성(c[1] || "", "t"), v = (c[2] || "").match(/<v[^>]*>([\s\S]*?)<\/v>/)?.[1] ?? "";
        while (줄.length < 열) 줄.push("");
        줄[열] = 종류 === "s" ? 공유[+v] ?? "" : 종류 === "inlineStr" ? 글자들(c[2]) : 되돌림(v);
      }
      if (줄.some((x) => x !== "")) { 줄들.push(줄); 줄번호.push(+속성(r[1] || "", "r") || 줄들.length); }
    }
    return { 줄들, 줄번호, 시트: 되돌림(속성(시트, "name") || "") };
  }

  static 표로({ 줄들, 줄번호, 시트 }) {
    if (!줄들.length) throw new Error("파일에 내용이 없습니다.");
    const 숫자뿐 = 줄들[0].every((x) => x !== "" && Number.isFinite(Number(x.replace(/,/g, ""))));
    const 폭 = 줄들.reduce((a, r) => Math.max(a, r.length), 0);
    const 머리 = Array.from({ length: 폭 }, (_, i) => (!숫자뿐 && 줄들[0][i]) || `${i + 1}열`);
    const 행 = 숫자뿐 ? 줄들 : 줄들.slice(1);
    if (!행.length) throw new Error("머리글만 있고 데이터 줄이 없습니다.");
    if (행.length > 파일읽기.최대줄) throw new Error("20만 줄까지만 볼 수 있습니다.");
    return { 머리, 행, 첫줄: 숫자뿐 ? 1 : 2, 줄번호: 줄번호 && (숫자뿐 ? 줄번호 : 줄번호.slice(1)), 시트 };
  }
}
