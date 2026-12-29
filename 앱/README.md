# 판정틀 앱 (Android · Java)

웹(Next 프론트)을 WebView 로 띄우고, 네이티브 센서(카메라·GPS·나침반·진동)를 JS 브릿지로 연결한다.
AR 레이더·도감이 브라우저에서는 브라우저 API 로, 앱에서는 네이티브 센서로 — **같은 웹 코드**가 둘 다에서 돈다.

## 웹 ↔ 앱 연동 규약

| 방향 | 호출 | 하는 일 |
|---|---|---|
| 웹 → 앱 | `window.판정브릿지.진동(ms)` | 햅틱 |
| 웹 → 앱 | `window.판정브릿지.저장(키, 값)` / `불러(키)` | 도감 등 영구 저장 (SharedPreferences) |
| 웹 → 앱 | `window.판정브릿지.위치시작()` / `위치정지()` | GPS + 나침반 구독 시작/정지 |
| 웹 → 앱 | `window.판정브릿지.동기(json)` | 도감 JSON 보관(서버 전송 자리) |
| 앱 → 웹 | `window.__판정__.위치(lat, lon, heading)` | 센서 갱신마다 네이티브가 웹으로 밀어넣음 |

웹 쪽 구현은 `프론트/lib/브릿지.js`. 이 파일이 `window.판정브릿지` 가 있으면 네이티브를, 없으면 브라우저 API 를 쓴다(어댑터·퍼사드 패턴). 그래서 앱 없이도 웹은 그대로 동작한다.

## 구성

```
앱/
  settings.gradle · build.gradle · gradle.properties
  app/
    build.gradle
    src/main/AndroidManifest.xml          (INTERNET·CAMERA·ACCESS_FINE_LOCATION·VIBRATE)
    src/main/res/values/strings.xml
    src/main/res/xml/network_security_config.xml   (개발용 로컬 http 허용)
    src/main/java/com/pangjeong/app/
      MainActivity.java        WebView 설정 + 권한 + 브릿지 등록, 사이트 로드
      PangjeongBridge.java     @JavascriptInterface — 진동·저장·불러·위치시작/정지·동기, 센서→웹 푸시
```

## 빌드 · 실행

Android Studio(또는 CLI)와 Android SDK 34 가 필요하다. (이 저장소에는 소스만 있고 SDK 는 포함하지 않는다.)

```bash
cd 앱
# Android Studio 로 열어 실행하거나:
./gradlew assembleDebug      # app/build/outputs/apk/debug/app-debug.apk
```

로드할 주소는 `MainActivity.주소` 에서 바꾼다.
- 배포 사이트: `https://.../` (기본값)
- 로컬 Next dev: 에뮬레이터에서 PC 는 `http://10.0.2.2:3000/`
- 번들(오프라인): `프론트` 를 `npm run build` 해 나온 `out/` 를 `app/src/main/assets/out/` 에 넣고 `file:///android_asset/out/index.html` 로드

## 권한

카메라(AR 배경)·위치(주변 스폰)·진동(포획 햅틱). 처음 실행 때 런타임 권한을 묻고, WebView 의 카메라·지오로케이션 권한도 자동 허용한다. 거부해도 웹이 데모 모드로 떨어져 동작은 한다.
