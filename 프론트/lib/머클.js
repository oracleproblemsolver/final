// 머클 — 잎 다발을 한 루트로 묶고, 경로로 포함을 확인한다 (식별.java 와 같은 규칙).
import { sha256hex } from "./sha256.js";

const 잎 = (id) => sha256hex("잎|" + id);
const 마디 = (a, b) => sha256hex(a + "|" + b);

export function 루트(ids) {
  if (!ids.length) return sha256hex("빈장부");
  let 층 = [...ids].sort().map(잎);
  while (층.length > 1) {
    const 다음 = [];
    for (let i = 0; i < 층.length; i += 2) 다음.push(마디(층[i], i + 1 < 층.length ? 층[i + 1] : 층[i]));
    층 = 다음;
  }
  return 층[0];
}
export function 경로(ids, 대상) {
  const 정렬 = [...ids].sort(); let idx = 정렬.indexOf(대상); const 길 = [];
  if (idx < 0) return 길;
  let 층 = 정렬.map(잎);
  while (층.length > 1) {
    const 다음 = [];
    for (let i = 0; i < 층.length; i += 2) 다음.push(마디(층[i], i + 1 < 층.length ? 층[i + 1] : 층[i]));
    const 형제 = idx % 2 === 0 ? Math.min(idx + 1, 층.length - 1) : idx - 1;
    길.push([층[형제], idx % 2 === 0]); idx = idx >> 1; 층 = 다음;
  }
  return 길;
}
export function 확인(대상, 길, 루트값) {
  let 누적 = 잎(대상);
  for (const [형제, 내가왼쪽] of 길) 누적 = 내가왼쪽 ? 마디(누적, 형제) : 마디(형제, 누적);
  return 누적 === 루트값;
}

