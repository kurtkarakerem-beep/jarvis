package com.kurtkara.jarvis;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.graphics.Bitmap;
import android.graphics.PixelFormat;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.Image;
import android.media.ImageReader;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.util.Base64;
import android.util.DisplayMetrics;
import android.view.WindowManager;

import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;

/** Ekranı izler: saniyede bir bakar, değişen kareyi sayfaya verir. Kareler diske yazılmaz; bildirimden durdurulur. */
public class Izle extends Service {
    private MediaProjection izin;
    private VirtualDisplay ekran;
    private ImageReader okur;
    private HandlerThread is;
    private Handler sira;
    private int[] onceki;

    @Override
    public IBinder onBind(Intent i) {
        return null;
    }

    @Override
    public int onStartCommand(Intent i, int bayrak, int no) {
        if (i == null || "dur".equals(i.getAction()) || izin != null) {
            if (i == null || "dur".equals(i.getAction())) stopSelf();
            return START_NOT_STICKY;
        }
        getSystemService(NotificationManager.class).createNotificationChannel(new NotificationChannel("izle", "Ekranı izleme", NotificationManager.IMPORTANCE_LOW));
        PendingIntent dur = PendingIntent.getService(this, 1, new Intent(this, Izle.class).setAction("dur"), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent ac = PendingIntent.getActivity(this, 2, new Intent(this, Ana.class), PendingIntent.FLAG_IMMUTABLE);
        Notification b = new Notification.Builder(this, "izle").setSmallIcon(R.drawable.bildirim).setContentTitle("Jarvis ekranını izliyor")
                .setContentText("Görüntü Google Gemini'ye gider. Bırakmak için Durdur'a bas.").setContentIntent(ac).setOngoing(true)
                .addAction(new Notification.Action.Builder(null, "Durdur", dur).build()).build();
        if (Build.VERSION.SDK_INT >= 30) {
            startForeground(1, b, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION | (i.getBooleanExtra("ses", false) ? ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE : 0));
        } else if (Build.VERSION.SDK_INT == 29) {
            startForeground(1, b, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
        } else {
            startForeground(1, b);
        }
        Intent veri = i.getParcelableExtra("izin");
        izin = veri == null ? null : getSystemService(MediaProjectionManager.class).getMediaProjection(i.getIntExtra("kod", 0), veri);
        if (izin == null) {
            stopSelf();
            return START_NOT_STICKY;
        }
        is = new HandlerThread("ekran");
        is.start();
        sira = new Handler(is.getLooper());
        izin.registerCallback(new MediaProjection.Callback() {
            @Override
            public void onStop() {
                stopSelf();
            }
        }, sira);
        DisplayMetrics o = new DisplayMetrics();
        getSystemService(WindowManager.class).getDefaultDisplay().getRealMetrics(o);
        float k = Math.min(1f, 960f / Math.max(o.widthPixels, o.heightPixels));
        int en = Math.round(o.widthPixels * k) / 2 * 2, boy = Math.round(o.heightPixels * k) / 2 * 2;
        okur = ImageReader.newInstance(en, boy, PixelFormat.RGBA_8888, 2);
        ekran = izin.createVirtualDisplay("jarvis", en, boy, o.densityDpi, DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, okur.getSurface(), null, sira);
        sira.postDelayed(this::bak, 400);
        if (Ana.acik != null) Ana.acik.soyle("izleBasladi()");
        return START_NOT_STICKY;
    }

    private void bak() {
        if (okur == null) return;
        try (Image g = okur.acquireLatestImage()) {          // ekran değişmediyse yeni kare gelmez
            if (g != null) {
                Image.Plane p = g.getPlanes()[0];
                ByteBuffer d = p.getBuffer();
                int satir = p.getRowStride() / p.getPixelStride();
                Bitmap tam = Bitmap.createBitmap(satir, g.getHeight(), Bitmap.Config.ARGB_8888);
                tam.copyPixelsFromBuffer(d);
                Bitmap kare = Bitmap.createBitmap(tam, 0, 0, g.getWidth(), g.getHeight());
                if (degisti(kare) && Ana.acik != null) {
                    ByteArrayOutputStream out = new ByteArrayOutputStream();
                    kare.compress(Bitmap.CompressFormat.JPEG, 62, out);
                    Ana.acik.soyle("ekranKaresi('" + Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP) + "')");
                }
                if (kare != tam) kare.recycle();
                tam.recycle();
            }
        } catch (RuntimeException e) {
            android.util.Log.w("Jarvis", "Kare alınamadı: " + e.getClass().getSimpleName());
        }
        sira.postDelayed(this::bak, 1000);
    }

    /** Saat ya da imleç gibi ufak oynamalar sayılmaz. */
    private boolean degisti(Bitmap kare) {
        Bitmap ufak = Bitmap.createScaledBitmap(kare, 24, 40, true);
        int[] simdi = new int[960];
        ufak.getPixels(simdi, 0, 24, 0, 0, 24, 40);
        ufak.recycle();
        long fark = 0;
        for (int n = 0; n < 960; n++) {
            simdi[n] = ((simdi[n] >> 16 & 255) * 3 + (simdi[n] >> 8 & 255) * 6 + (simdi[n] & 255)) / 10;
            if (onceki != null) fark += Math.abs(simdi[n] - onceki[n]);
        }
        boolean yeni = onceki == null || fark > 960;
        if (yeni) onceki = simdi;
        return yeni;
    }

    @Override
    public void onDestroy() {
        if (sira != null) sira.removeCallbacksAndMessages(null);
        if (ekran != null) ekran.release();
        if (izin != null) izin.stop();
        if (is != null) is.quitSafely();
        okur = null;
        if (Ana.acik != null) Ana.acik.soyle("izleBitti()");
        super.onDestroy();
    }
}
