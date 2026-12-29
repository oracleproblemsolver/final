// 사운드 — WebAudio 비프(스캔음·포획음). AudioContext 는 한 개만 공유(플라이웨이트). 사용자 제스처 후에만 울린다.
let ctx = null;
function AC() { if (typeof window === "undefined") return null; if (!ctx) { const C = window.AudioContext || window.webkitAudioContext; if (C) ctx = new C(); } if (ctx && ctx.state === "suspended") ctx.resume().catch(() => {}); return ctx; }
function 삐(freq, dur = 0.12, type = "sine", vol = 0.2) {
  const a = AC(); if (!a) return; const o = a.createOscillator(), g = a.createGain();
  o.type = type; o.frequency.value = freq; g.gain.value = vol;
  g.gain.setValueAtTime(vol, a.currentTime); g.gain.exponentialRampToValueAtTime(0.0001, a.currentTime + dur);
  o.connect(g); g.connect(a.destination); o.start(); o.stop(a.currentTime + dur);
}
export const 소리 = {
  스캔() { 삐(660, 0.05, "triangle", 0.06); },
  조준() { 삐(880, 0.06, "sine", 0.1); },
  포획(종류) { const f = { 참: 1046, 거짓: 392, 미결: 659 }[종류] || 784; 삐(f, 0.1, "sine", 0.22); setTimeout(() => 삐(f * 1.5, 0.12, "sine", 0.18), 90); },
};
