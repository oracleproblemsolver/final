package com.pangjeong.app;

import android.Manifest;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.webkit.GeolocationPermissions;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;

import androidx.annotation.NonNull;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.app.ActivityCompat;

/**
 * 판정틀 앱 — 웹(Next 프론트)을 WebView 로 띄우고, 네이티브 센서(카메라·GPS·나침반·진동)를
 * JS 브릿지(window.판정브릿지)로 연결한다. 웹의 lib/브릿지.js 가 이 인터페이스를 감지해 쓴다.
 *
 * 연동 규약(웹↔앱):
 *   - 웹 → 앱:  window.판정브릿지.진동(ms) · 저장(k,v) · 불러(k) · 위치시작() · 위치정지() · 동기(json)
 *   - 앱 → 웹:  window.__판정__.위치(lat, lon, heading)  (네이티브가 센서 갱신마다 호출)
 */
public class MainActivity extends AppCompatActivity {

    // 배포 사이트 또는 개발 서버. 로컬 Next dev 는 PC 의 10.0.2.2:3000 (에뮬레이터), 번들은 file:///android_asset/out/index.html
    private static final String 주소 = "https://oracleproblemsolver.github.io/final/";
    private WebView 웹;
    private PangjeongBridge 브릿지;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        웹 = new WebView(this);
        setContentView(웹);

        WebSettings s = 웹.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);                 // localStorage 폴백용
        s.setGeolocationEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false); // 카메라/오디오
        s.setAllowFileAccess(true);

        브릿지 = new PangjeongBridge(this, 웹);
        웹.addJavascriptInterface(브릿지, "판정브릿지");

        웹.setWebChromeClient(new WebChromeClient() {
            @Override public void onPermissionRequest(final PermissionRequest r) { r.grant(r.getResources()); } // 카메라 등 WebView 권한 허용
            @Override public void onGeolocationPermissionsShowPrompt(String o, GeolocationPermissions.Callback cb) { cb.invoke(o, true, false); }
        });

        확인요청();
        웹.loadUrl(주소);
    }

    private void 확인요청() {
        String[] 권한 = { Manifest.permission.CAMERA, Manifest.permission.ACCESS_FINE_LOCATION };
        for (String p : 권한) {
            if (ActivityCompat.checkSelfPermission(this, p) != PackageManager.PERMISSION_GRANTED) {
                ActivityCompat.requestPermissions(this, 권한, 1);
                break;
            }
        }
    }

    @Override
    public void onRequestPermissionsResult(int code, @NonNull String[] p, @NonNull int[] r) {
        super.onRequestPermissionsResult(code, p, r);
        // 위치 권한이 방금 허가됐으면, 웹이 이미 위치시작()을 불렀을 수 있으니 센서를 다시 건다.
        브릿지.다시걸기();
    }

    @Override protected void onDestroy() { 브릿지.위치정지(); if (웹 != null) 웹.destroy(); super.onDestroy(); }
    @Override public void onBackPressed() { if (웹.canGoBack()) 웹.goBack(); else super.onBackPressed(); }
}
