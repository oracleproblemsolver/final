// 내구독 — 이 브라우저의 구독 하나 (저장은 브릿지: 웹 localStorage · 앱 저장소)
import { 구독 } from "./구독";
import { 저장, 불러 } from "./브릿지";
export const 내것 = new 구독({ 읽기: () => 불러("구독", null), 쓰기: (v) => 저장("구독", v) });
