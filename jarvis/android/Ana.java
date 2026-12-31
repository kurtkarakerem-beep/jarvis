package com.kurtkara.jarvis;

import android.Manifest;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Color;
import android.graphics.Insets;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;
import android.media.projection.MediaProjectionManager;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Bundle;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.provider.AlarmClock;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.security.KeyStore;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/** Jarvis'in telefondaki penceresi. Arayüz uygulamanın içindeki sayfadır; dışarıdan sayfa yüklenmez. */
public class Ana extends Activity {
    static final String YER = "https://jarvis.local/";
    static Ana acik;                       // Izle hizmeti kareleri buraya verir
    private WebView web;
    private SharedPreferences defter;
    private PermissionRequest bekleyen;
    private ValueCallback<Uri[]> dosya;
    private String gelen;                  // bilgisayardan kabloyla gelen anahtar; kullanıcı onaylayana kadar kullanılmaz
    private boolean hazir;

    @Override
    protected void onCreate(Bundle eski) {
        super.onCreate(eski);
        acik = this;
        defter = getSharedPreferences("jarvis", MODE_PRIVATE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        FrameLayout kutu = new FrameLayout(this);
        kutu.setBackgroundColor(Color.rgb(1, 5, 11));
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(1, 5, 11));
        kutu.addView(web);
        setContentView(kutu);
        kutu.setOnApplyWindowInsetsListener((v, i) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                Insets p = i.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                v.setPadding(p.left, p.top, p.right, p.bottom);
                return WindowInsets.CONSUMED;
            }
            v.setPadding(i.getSystemWindowInsetLeft(), i.getSystemWindowInsetTop(), i.getSystemWindowInsetRight(), i.getSystemWindowInsetBottom());
            return i.consumeSystemWindowInsets();
        });
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setTextZoom(100);
        web.addJavascriptInterface(new Kopru(), "Telefon");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                return r.getUrl().toString().startsWith(YER) ? parca(r.getUrl().getPath()) : null;
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                if (!r.getUrl().toString().startsWith(YER)) ac(new Intent(Intent.ACTION_VIEW, r.getUrl()));      // dış adres köprüye ulaşamaz
                return !r.getUrl().toString().startsWith(YER);
            }

            @Override
            public void onPageFinished(WebView v, String adres) {
                hazir = true;
                if (gelen != null) soyle("gelenAnahtar()");
                if (guncelle) guncelleBasla();
                else Guncelle.bak(Ana.this, false);
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onPermissionRequest(PermissionRequest r) {
                runOnUiThread(() -> izin(r));
            }

            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cevap, FileChooserParams p) {
                if (dosya != null) dosya.onReceiveValue(null);
                dosya = cevap;
                try {
                    startActivityForResult(new Intent(Intent.ACTION_GET_CONTENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE), 2);
                } catch (RuntimeException e) {
                    dosya = null;
                    return false;
                }
                return true;
            }
        });
        al(getIntent());
        Guncelle.kur(this);
        web.loadUrl(YER + "index.html");
    }

    /** Uygulamanın içindeki dosya. */
    private WebResourceResponse parca(String yol) {
        String ad = yol == null || yol.length() < 2 ? "index.html" : yol.substring(1);
        String tur = ad.endsWith(".html") ? "text/html" : ad.endsWith(".js") ? "text/javascript" : ad.endsWith(".webp") ? "image/webp" : ad.endsWith(".png") ? "image/png" : "application/octet-stream";
        try {
            if (ad.contains("..")) throw new IOException();
            return new WebResourceResponse(tur, "utf-8", getAssets().open(ad));
        } catch (IOException e) {
            return new WebResourceResponse("text/plain", "utf-8", 404, "Yok", new HashMap<>(), new ByteArrayInputStream(new byte[0]));
        }
    }

    private void izin(PermissionRequest r) {
        if (!"https".equals(r.getOrigin().getScheme()) || !"jarvis.local".equals(r.getOrigin().getHost())) {
            r.deny();
            return;
        }
        List<String> eksik = new ArrayList<>();
        for (String k : r.getResources()) {
            String ad = k.equals(PermissionRequest.RESOURCE_AUDIO_CAPTURE) ? Manifest.permission.RECORD_AUDIO : k.equals(PermissionRequest.RESOURCE_VIDEO_CAPTURE) ? Manifest.permission.CAMERA : null;
            if (ad == null) {
                r.deny();
                return;
            }
            if (checkSelfPermission(ad) != PackageManager.PERMISSION_GRANTED) eksik.add(ad);
        }
        if (eksik.isEmpty()) {
            r.grant(r.getResources());
            return;
        }
        if (bekleyen != null) bekleyen.deny();
        bekleyen = r;
        requestPermissions(eksik.toArray(new String[0]), 1);
    }

    @Override
    public void onRequestPermissionsResult(int no, String[] adlar, int[] cevap) {
        if (no != 1 || bekleyen == null) return;
        boolean tamam = cevap.length > 0;
        for (int c : cevap) tamam &= c == PackageManager.PERMISSION_GRANTED;
        PermissionRequest r = bekleyen;
        bekleyen = null;
        if (tamam) r.grant(r.getResources());
        else r.deny();
    }

    @Override
    protected void onActivityResult(int no, int sonuc, Intent veri) {
        super.onActivityResult(no, sonuc, veri);
        if (no == 2 && dosya != null) {
            dosya.onReceiveValue(sonuc == RESULT_OK && veri != null && veri.getData() != null ? new Uri[]{veri.getData()} : null);
            dosya = null;
        } else if (no == 3) {
            if (sonuc != RESULT_OK || veri == null) {
                soyle("izleBitti()");
                return;
            }
            Intent i = new Intent(this, Izle.class).putExtra("kod", sonuc).putExtra("izin", veri)
                    .putExtra("ses", checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED);
            startForegroundService(i);
        }
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        al(i);
    }

    private boolean guncelle, izinBekle;       // bildirimdeki Güncelle'ye basıldı; kurma izni ekranından dönülecek

    private void guncelleBasla() {
        guncelle = false;
        if (getPackageManager().canRequestPackageInstalls()) {
            Guncelle.yukle(this);
            return;
        }
        izinBekle = true;
        soyle("guncelDurum('izin')");
        if (!ac(new Intent(android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.fromParts("package", getPackageName(), null)))) izinBekle = false;
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (!izinBekle) return;
        izinBekle = false;
        if (getPackageManager().canRequestPackageInstalls()) Guncelle.yukle(this);
        else soyle("guncelDurum('izinyok')");
    }

    private void al(Intent i) {
        if (i != null && "guncelle".equals(i.getAction())) {
            i.setAction(Intent.ACTION_MAIN);
            guncelle = true;
            if (hazir) guncelleBasla();
        }
        String k = i == null ? null : i.getStringExtra("anahtar");
        if (k == null || !k.matches("[\\w.-]{20,200}")) return;
        i.removeExtra("anahtar");
        gelen = k;
        if (hazir) soyle("gelenAnahtar()");
    }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("geri()", v -> {
            if (!"true".equals(v)) moveTaskToBack(true);
        });
    }

    @Override
    protected void onDestroy() {
        if (acik == this) acik = null;
        hoparlorAc(false);
        hat.shutdownNow();
        stopService(new Intent(this, Izle.class));
        web.destroy();
        super.onDestroy();
    }

    /** Sayfaya yalnız bu dosyalardaki sabit çağrılar gider; dışarıdan gelen söz tırnaklanır. */
    void soyle(String js) {
        runOnUiThread(() -> web.evaluateJavascript(js, null));
    }

    private boolean ac(Intent i) {
        try {
            startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            return true;
        } catch (RuntimeException e) {
            return false;
        }
    }

    private static SecretKey kilit() throws Exception {
        KeyStore k = KeyStore.getInstance("AndroidKeyStore");
        k.load(null);
        if (k.containsAlias("jarvis")) return (SecretKey) k.getKey("jarvis", null);
        KeyGenerator g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        g.init(new KeyGenParameterSpec.Builder("jarvis", KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return g.generateKey();
    }

    private boolean sakla(String ad, String soz) {
        try {
            if (soz.isEmpty()) {
                defter.edit().remove(ad).apply();
                return true;
            }
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.ENCRYPT_MODE, kilit());
            defter.edit().putString(ad, Base64.encodeToString(c.getIV(), Base64.NO_WRAP) + ":" + Base64.encodeToString(c.doFinal(soz.getBytes("UTF-8")), Base64.NO_WRAP)).apply();
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    private String cikar(String ad) {
        String[] p = defter.getString(ad, "").split(":");
        if (p.length != 2) return "";
        try {
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.DECRYPT_MODE, kilit(), new GCMParameterSpec(128, Base64.decode(p[0], Base64.NO_WRAP)));
            return new String(c.doFinal(Base64.decode(p[1], Base64.NO_WRAP)), "UTF-8");
        } catch (Exception e) {
            return "";
        }
    }

    /** Bilgisayardaki Jarvis'in QR kodu: yalnız ev ağındaki bir adres ve gizli kod. */
    private static final Pattern PC = Pattern.compile("http://((?:10|192\\.168|172\\.(?:1[6-9]|2\\d|3[01]))(?:\\.\\d{1,3}){2,3}):(\\d{2,5})/#([\\w-]{20,64})");
    private final ExecutorService hat = Executors.newCachedThreadPool();

    /** Ev ağındaki Jarvis'e tek istek. Bağlantı şifresizdir, bu yüzden internet adresine izin verilmez. */
    private void pcYolla(int no, String yol, String govde) {
        int kod = 0;
        byte[] cevap = new byte[0];
        Matcher m = PC.matcher(cikar("pc"));
        if (m.matches() && yol.matches("/api/(komut|fare|olaylar\\?no=(son|\\d{1,9}))")) {
            try (Socket s = new Socket()) {
                s.connect(new InetSocketAddress(InetAddress.getByName(m.group(1)), Integer.parseInt(m.group(2))), 4000);
                s.setSoTimeout(30000);
                s.setTcpNoDelay(true);
                byte[] g = govde.getBytes("UTF-8");
                ByteArrayOutputStream b = new ByteArrayOutputStream();
                b.write(((g.length > 0 ? "POST " : "GET ") + yol + " HTTP/1.0\r\nHost: jarvis\r\nX-Anahtar: " + m.group(3) + "\r\nContent-Type: application/json\r\nContent-Length: " + g.length + "\r\n\r\n").getBytes("UTF-8"));
                b.write(g);
                s.getOutputStream().write(b.toByteArray());
                InputStream i = s.getInputStream();
                ByteArrayOutputStream o = new ByteArrayOutputStream();
                byte[] t = new byte[8192];
                for (int n; o.size() < 2000000 && (n = i.read(t)) > 0; ) o.write(t, 0, n);
                String ham = o.toString("ISO-8859-1");
                int son = ham.indexOf("\r\n\r\n");
                if (son > 12) {
                    kod = Integer.parseInt(ham.substring(9, 12));
                    cevap = ham.substring(son + 4).getBytes("ISO-8859-1");
                }
            } catch (IOException | RuntimeException e) {
                kod = 0;
            }
        }
        soyle("pcCevap(" + no + "," + kod + ",'" + Base64.encodeToString(cevap, Base64.NO_WRAP) + "')");
    }

    private int aramaSesi = -1;

    /** Mikrofon açıkken Android sesi arama sesi sayar ve kısar: hoparlöre verilir ve düzeyi açılır, bitince eski hâline döner. */
    private void hoparlorAc(boolean acik) {
        AudioManager a = getSystemService(AudioManager.class);
        try {
            if (!acik) {
                if (aramaSesi >= 0) a.setStreamVolume(AudioManager.STREAM_VOICE_CALL, aramaSesi, 0);
                aramaSesi = -1;
                if (Build.VERSION.SDK_INT >= 31) a.clearCommunicationDevice();
                else a.setSpeakerphoneOn(false);
                return;
            }
            for (AudioDeviceInfo d : a.getDevices(AudioManager.GET_DEVICES_OUTPUTS)) {
                int t = d.getType();
                if (t == AudioDeviceInfo.TYPE_WIRED_HEADSET || t == AudioDeviceInfo.TYPE_WIRED_HEADPHONES || t == AudioDeviceInfo.TYPE_USB_HEADSET || t == AudioDeviceInfo.TYPE_BLUETOOTH_A2DP || t == AudioDeviceInfo.TYPE_BLUETOOTH_SCO) return;      // kulaklıkta yükseltilmez
            }
            if (Build.VERSION.SDK_INT >= 31) {
                for (AudioDeviceInfo d : a.getAvailableCommunicationDevices()) if (d.getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER) a.setCommunicationDevice(d);
            } else {
                a.setSpeakerphoneOn(true);
            }
            if (aramaSesi < 0) aramaSesi = a.getStreamVolume(AudioManager.STREAM_VOICE_CALL);
            a.setStreamVolume(AudioManager.STREAM_VOICE_CALL, a.getStreamMaxVolume(AudioManager.STREAM_VOICE_CALL), 0);
        } catch (RuntimeException e) {
            android.util.Log.w("Jarvis", "Hoparlör ayarlanamadı: " + e.getClass().getSimpleName());
        }
    }

    /** Sayfanın telefona yaptırabildikleri. Her biri kısa bir söz döner. */
    class Kopru {
        @JavascriptInterface
        public String anahtar() {
            return cikar("anahtar");
        }

        @JavascriptInterface
        public boolean pcVar() {
            return defter.contains("pc");
        }

        @JavascriptInterface
        public boolean pcKaydet(String link) {
            return PC.matcher(link).matches() && sakla("pc", link);
        }

        @JavascriptInterface
        public void pcSil() {
            sakla("pc", "");
        }

        @JavascriptInterface
        public void pcIste(int no, String yol, String govde) {
            hat.execute(() -> pcYolla(no, yol, govde));
        }

        @JavascriptInterface
        public void hoparlor(boolean acik) {       // WebView kendi ayarını yaptıktan sonra
            web.postDelayed(() -> hoparlorAc(acik), acik ? 700 : 0);
        }

        @JavascriptInterface
        public void guncelBak() {
            Guncelle.bak(Ana.this, true);
        }

        @JavascriptInterface
        public void guncelle() {
            runOnUiThread(Ana.this::guncelleBasla);
        }

        @JavascriptInterface
        public void bildirimIzni() {               // yeni sürüm haberi için; bir kez sorulur
            if (Build.VERSION.SDK_INT < 33 || defter.getBoolean("bildirimSoruldu", false)) return;
            defter.edit().putBoolean("bildirimSoruldu", true).apply();
            runOnUiThread(() -> requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 4));
        }

        @JavascriptInterface
        public boolean anahtarYaz(String soz) {
            return sakla("anahtar", soz.trim());
        }

        @JavascriptInterface
        public String pano() {                       // Yapıştır düğmesi; anahtara benzemeyen kopya sayfaya verilmez
            android.content.ClipData d = getSystemService(android.content.ClipboardManager.class).getPrimaryClip();
            CharSequence s = d == null || d.getItemCount() == 0 ? null : d.getItemAt(0).getText();
            String k = s == null ? "" : s.toString().trim();
            return k.matches("[\\w.-]{20,200}") ? k : "";
        }

        @JavascriptInterface
        public boolean gelenAl(boolean kullan) {
            String k = gelen;
            gelen = null;
            return kullan && k != null && sakla("anahtar", k);
        }

        @JavascriptInterface
        public String uygulamalar() {
            JSONArray l = new JSONArray();
            PackageManager p = getPackageManager();
            for (ResolveInfo r : p.queryIntentActivities(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0)) {
                try {
                    l.put(new JSONObject().put("ad", r.loadLabel(p).toString()).put("paket", r.activityInfo.packageName));
                } catch (Exception ignored) {
                }
            }
            return l.toString();
        }

        @JavascriptInterface
        public boolean uygulamaAc(String paket) {
            Intent i = getPackageManager().getLaunchIntentForPackage(paket);
            return i != null && ac(i);
        }

        @JavascriptInterface
        public boolean adresAc(String adres) {
            Uri u = Uri.parse(adres);
            String t = String.valueOf(u.getScheme());
            return (t.equals("https") || t.equals("http") || t.equals("geo") || t.equals("market")) && ac(new Intent(Intent.ACTION_VIEW, u));
        }

        @JavascriptInterface
        public boolean ara(String numara) {          // yalnız çevirici açılır; aramayı kullanıcı başlatır
            return ac(new Intent(Intent.ACTION_DIAL, Uri.fromParts("tel", numara.replaceAll("[^0-9+*#]", ""), null)));
        }

        @JavascriptInterface
        public boolean mesaj(String metin) {         // uygulamayı, kişiyi ve göndermeyi kullanıcı seçer
            return ac(Intent.createChooser(new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, metin), "Nereden gönderelim?"));
        }

        @JavascriptInterface
        public boolean alarm(int saat, int dakika, String ad) {
            return ac(new Intent(AlarmClock.ACTION_SET_ALARM).putExtra(AlarmClock.EXTRA_HOUR, saat).putExtra(AlarmClock.EXTRA_MINUTES, dakika).putExtra(AlarmClock.EXTRA_MESSAGE, ad).putExtra(AlarmClock.EXTRA_SKIP_UI, true));
        }

        @JavascriptInterface
        public boolean sayac(int saniye, String ad) {
            return ac(new Intent(AlarmClock.ACTION_SET_TIMER).putExtra(AlarmClock.EXTRA_LENGTH, saniye).putExtra(AlarmClock.EXTRA_MESSAGE, ad).putExtra(AlarmClock.EXTRA_SKIP_UI, true));
        }

        @JavascriptInterface
        public boolean fener(boolean yak) {
            CameraManager k = getSystemService(CameraManager.class);
            try {
                for (String no : k.getCameraIdList()) {
                    if (Boolean.TRUE.equals(k.getCameraCharacteristics(no).get(CameraCharacteristics.FLASH_INFO_AVAILABLE))) {
                        k.setTorchMode(no, yak);
                        return true;
                    }
                }
            } catch (Exception ignored) {
            }
            return false;
        }

        @JavascriptInterface
        public boolean ses(int yuzde) {
            AudioManager a = getSystemService(AudioManager.class);
            try {
                a.setStreamVolume(AudioManager.STREAM_MUSIC, Math.round(a.getStreamMaxVolume(AudioManager.STREAM_MUSIC) * Math.max(0, Math.min(100, yuzde)) / 100f), AudioManager.FLAG_SHOW_UI);
                if (aramaSesi >= 0) a.setStreamVolume(AudioManager.STREAM_VOICE_CALL, Math.max(1, Math.round(a.getStreamMaxVolume(AudioManager.STREAM_VOICE_CALL) * Math.min(100, yuzde) / 100f)), 0);
                return true;
            } catch (RuntimeException e) {           // rahatsız etme modu
                return false;
            }
        }

        @JavascriptInterface
        public void muzik(String ne) {
            int tus = ne.equals("sonraki") ? KeyEvent.KEYCODE_MEDIA_NEXT : ne.equals("onceki") ? KeyEvent.KEYCODE_MEDIA_PREVIOUS : KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE;
            AudioManager a = getSystemService(AudioManager.class);
            a.dispatchMediaKeyEvent(new KeyEvent(KeyEvent.ACTION_DOWN, tus));
            a.dispatchMediaKeyEvent(new KeyEvent(KeyEvent.ACTION_UP, tus));
        }

        @JavascriptInterface
        public String durum() {
            Intent p = registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
            android.app.ActivityManager.MemoryInfo b = new android.app.ActivityManager.MemoryInfo();
            getSystemService(android.app.ActivityManager.class).getMemoryInfo(b);
            android.os.StatFs d = new android.os.StatFs(getFilesDir().getPath());
            Map<String, Object> m = new HashMap<>();
            m.put("pil", p == null ? 0 : p.getIntExtra(BatteryManager.EXTRA_LEVEL, 0) * 100 / Math.max(1, p.getIntExtra(BatteryManager.EXTRA_SCALE, 100)));
            m.put("sarj", p != null && p.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) != 0);
            m.put("bellek", Math.round(100 - 100.0 * b.availMem / Math.max(1, b.totalMem)));
            m.put("disk", Math.round(100 - 100.0 * d.getAvailableBytes() / Math.max(1, d.getTotalBytes())));
            m.put("model", Build.MODEL);
            return new JSONObject(m).toString();
        }

        @JavascriptInterface
        public void titre(int ms) {
            getSystemService(Vibrator.class).vibrate(VibrationEffect.createOneShot(Math.max(1, Math.min(400, ms)), VibrationEffect.DEFAULT_AMPLITUDE));
        }

        @JavascriptInterface
        public void izle(boolean baslat) {           // Android her seferinde kullanıcıya sorar
            runOnUiThread(() -> {
                if (!baslat) {
                    stopService(new Intent(Ana.this, Izle.class));
                    return;
                }
                if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                    requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 4);
                }
                startActivityForResult(getSystemService(MediaProjectionManager.class).createScreenCaptureIntent(), 3);
            });
        }
    }
}
