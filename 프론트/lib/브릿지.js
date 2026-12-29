// 웹↔앱 브릿지 — 같은 웹 코드가 브라우저에서도, Java(Android) 앱의 WebView 안에서도 돈다.
//   네이티브 앱이 window.판정브릿지 를 주입하면 그걸 쓰고, 없으면 브라우저 API(지오로케이션·진동·localStorage)로 폴백.
//   패턴: 어댑터(네이티브↔웹 API 를 한 얼굴로)·퍼사드(센서 접근 창구 하나).
const N = () => (typeof window !== "undefined" ? window.판정브릿지 : null); // Android @JavascriptInterface

export const 네이티브 = () => !!N();

export function 진동(ms = 40) {
  const n = N();
  try { if (n && n.진동) n.진동(ms); else if (typeof navigator !== "undefined" && navigator.vibrate) navigator.vibrate(ms); } catch {}
}

export function 저장(키, 값) {
  const n = N();
  try { if (n && n.저장) n.저장(키, JSON.stringify(값)); else if (typeof localStorage !== "undefined") localStorage.setItem(키, JSON.stringify(값)); } catch {}
}
export function 불러(키, 기본) {
  const n = N();
  try { const s = n && n.불러 ? n.불러(키) : (typeof localStorage !== "undefined" ? localStorage.getItem(키) : null); return s ? JSON.parse(s) : 기본; } catch { return 기본; }
}

// 위치 구독: cb({lat, lon, heading}) 를 반복 호출. 반환값은 해지 함수.
export function 위치구독(cb) {
  const n = N();
  if (n && n.위치시작) {
    window.__판정__ = window.__판정__ || {};
    window.__판정__.위치 = (lat, lon, heading) => cb({ lat, lon, heading });
    try { n.위치시작(); } catch {}
    return () => { if (window.__판정__) window.__판정__.위치 = null; try { n.위치정지 && n.위치정지(); } catch {} };
  }
  // 브라우저 폴백: geolocation + deviceorientation(heading)
  let 머리 = 0, id = null;
  function ori(e) { const h = e.webkitCompassHeading != null ? e.webkitCompassHeading : (e.alpha != null ? 360 - e.alpha : null); if (h != null) 머리 = h; }
  if (typeof window !== "undefined") window.addEventListener("deviceorientation", ori, true);
  if (typeof navigator !== "undefined" && navigator.geolocation) {
    id = navigator.geolocation.watchPosition(
      (p) => cb({ lat: p.coords.latitude, lon: p.coords.longitude, heading: p.coords.heading != null && !isNaN(p.coords.heading) ? p.coords.heading : 머리 }),
      () => {}, { enableHighAccuracy: true, maximumAge: 2000 }
    );
    // heading 만 바뀌어도 반영
    const t = setInterval(() => cb({ heading: 머리 }), 200);
    return () => { if (id != null) navigator.geolocation.clearWatch(id); clearInterval(t); window.removeEventListener("deviceorientation", ori, true); };
  }
  // 위치도 없으면 heading 만 (데모)
  const t = setInterval(() => cb({ heading: 머리 }), 200);
  return () => { clearInterval(t); window.removeEventListener("deviceorientation", ori, true); };
}

// 두 좌표의 방위(도)와 거리(m) — 하버사인/구면 방위
export function 방위거리(lat1, lon1, lat2, lon2) {
  const R = 6371000, d = Math.PI / 180;
  const φ1 = lat1 * d, φ2 = lat2 * d, Δλ = (lon2 - lon1) * d, Δφ = (lat2 - lat1) * d;
  const a = Math.sin(Δφ / 2) ** 2 + Math.cos(φ1) * Math.cos(φ2) * Math.sin(Δλ / 2) ** 2;
  const 거리 = 2 * R * Math.asin(Math.sqrt(a));
  const y = Math.sin(Δλ) * Math.cos(φ2), x = Math.cos(φ1) * Math.sin(φ2) - Math.sin(φ1) * Math.cos(φ2) * Math.cos(Δλ);
  const 방위 = (Math.atan2(y, x) / d + 360) % 360;
  return { 방위, 거리 };
}
