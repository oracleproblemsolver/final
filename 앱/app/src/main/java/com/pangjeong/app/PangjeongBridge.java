package com.pangjeong.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.os.Build;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

/**
 * 웹에서 window.판정브릿지.* 로 부르는 네이티브 창구. 메서드 이름은 웹 lib/브릿지.js 와 정확히 맞춘다.
 * 센서 갱신마다 window.__판정__.위치(lat, lon, heading) 를 WebView 에 호출해 웹으로 밀어 넣는다.
 */
public class PangjeongBridge implements LocationListener, SensorEventListener {

    private final Context 앱;
    private final WebView 웹;
    private final SharedPreferences 창고;
    private final Vibrator 진동기;
    private final LocationManager 위치관리;
    private final SensorManager 센서관리;
    private final Sensor 회전센서;

    private double 위도 = Double.NaN, 경도 = Double.NaN, 머리 = 0;
    private boolean 켜짐 = false;

    public PangjeongBridge(Context c, WebView w) {
        앱 = c.getApplicationContext();
        웹 = w;
        창고 = 앱.getSharedPreferences("판정브릿지", Context.MODE_PRIVATE);
        진동기 = (Vibrator) 앱.getSystemService(Context.VIBRATOR_SERVICE);
        위치관리 = (LocationManager) 앱.getSystemService(Context.LOCATION_SERVICE);
        센서관리 = (SensorManager) 앱.getSystemService(Context.SENSOR_SERVICE);
        회전센서 = 센서관리 != null ? 센서관리.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR) : null;
    }

    // ── 웹 → 앱 ──
    @JavascriptInterface
    public void 진동(long ms) {
        if (진동기 == null || !진동기.hasVibrator()) return;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) 진동기.vibrate(VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE));
        else 진동기.vibrate(ms);
    }

    @JavascriptInterface
    public void 저장(String 키, String 값) { 창고.edit().putString(키, 값).apply(); }

    @JavascriptInterface
    public String 불러(String 키) { return 창고.getString(키, null); }

    @JavascriptInterface
    public void 위치시작() { 켜짐 = true; 센서걸기(); }

    @JavascriptInterface
    public void 위치정지() {
        켜짐 = false;
        try { if (위치관리 != null) 위치관리.removeUpdates(this); } catch (SecurityException ignored) {}
        if (센서관리 != null) 센서관리.unregisterListener(this);
    }

    /** 앱(서버) 동기 자리 — 도감 JSON 을 받아 보관/전송할 수 있다. 지금은 보관만. */
    @JavascriptInterface
    public String 동기(String json) { 창고.edit().putString("동기캐시", json).apply(); return "ok"; }

    // 권한이 늦게 허가됐을 때 MainActivity 가 부른다.
    void 다시걸기() { if (켜짐) 센서걸기(); }

    private void 센서걸기() {
        try {
            if (위치관리 != null) {
                if (위치관리.isProviderEnabled(LocationManager.GPS_PROVIDER))
                    위치관리.requestLocationUpdates(LocationManager.GPS_PROVIDER, 1500, 1, this);
                if (위치관리.isProviderEnabled(LocationManager.NETWORK_PROVIDER))
                    위치관리.requestLocationUpdates(LocationManager.NETWORK_PROVIDER, 1500, 1, this);
            }
        } catch (SecurityException e) { /* 위치 권한 대기 */ }
        if (센서관리 != null && 회전센서 != null) 센서관리.registerListener(this, 회전센서, SensorManager.SENSOR_DELAY_UI);
    }

    // ── 센서 콜백 → 앱 → 웹 ──
    @Override public void onLocationChanged(Location l) { 위도 = l.getLatitude(); 경도 = l.getLongitude(); 밀기(); }

    @Override public void onSensorChanged(SensorEvent e) {
        if (e.sensor.getType() != Sensor.TYPE_ROTATION_VECTOR) return;
        float[] R = new float[9], o = new float[3];
        SensorManager.getRotationMatrixFromVector(R, e.values);
        SensorManager.getOrientation(R, o);
        머리 = (Math.toDegrees(o[0]) + 360) % 360;   // 방위각
        밀기();
    }

    private void 밀기() {
        final String js = "window.__판정__ && window.__판정__.위치 && window.__판정__.위치("
                + (Double.isNaN(위도) ? "null" : 위도) + "," + (Double.isNaN(경도) ? "null" : 경도) + "," + 머리 + ")";
        웹.post(() -> 웹.evaluateJavascript(js, null));
    }

    @Override public void onAccuracyChanged(Sensor s, int a) {}
    @Override public void onProviderEnabled(String p) {}
    @Override public void onProviderDisabled(String p) {}
}
