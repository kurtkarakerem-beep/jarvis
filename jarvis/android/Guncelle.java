package com.kurtkara.jarvis;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageInstaller;
import android.content.pm.PackageManager;
import android.os.Build;

import org.json.JSONObject;

import java.io.OutputStream;
import java.util.concurrent.atomic.AtomicBoolean;

/** Birkaç saatte bir GitHub'a bakar, yeni sürüm varsa bildirir. Kurulum ancak kullanıcı Güncelle'ye basınca başlar. */
public class Guncelle extends JobService {
    private static final int IS = 7, BILDIRIM = 7;
    private static final AtomicBoolean suruyor = new AtomicBoolean();

    static String surum(Context c) {
        try {
            return c.getPackageManager().getPackageInfo(c.getPackageName(), 0).versionName;
        } catch (PackageManager.NameNotFoundException e) {
            return "0";
        }
    }

    static void kur(Context c) {
        JobScheduler s = c.getSystemService(JobScheduler.class);
        try {                                  // Android 14 ağ isteyen işte ACCESS_NETWORK_STATE arar; iş kurulamazsa da uygulama açılmalı
            if (s.getPendingJob(IS) != null) return;
            s.schedule(new JobInfo.Builder(IS, new ComponentName(c, Guncelle.class)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPeriodic(6 * 3600_000L).setPersisted(true).build());
        } catch (RuntimeException e) {
            android.util.Log.w("Jarvis", "Güncelleme bakışı kurulamadı: " + e.getClass().getSimpleName());
        }
    }

    @Override
    public boolean onStartJob(JobParameters p) {
        new Thread(() -> {
            boolean olmadi = false;
            try {
                Surum y = Surum.bak(getString(R.string.depo), surum(this));
                SharedPreferences d = getSharedPreferences("jarvis", MODE_PRIVATE);
                if (y != null && !y.surum.equals(d.getString("bildirilen", "")) && bildir(this, "Jarvis güncellemesi geldi", y.surum + " sürümü hazır. Güncelle'ye bas, gerisini Jarvis yapsın.", true)) {
                    d.edit().putString("bildirilen", y.surum).apply();
                }
            } catch (Exception e) {
                olmadi = true;
            }
            jobFinished(p, olmadi);
        }, "guncelleme").start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters p) {
        return true;
    }

    /** İzin yoksa false: sürüm bildirilmiş sayılmaz. */
    private static boolean bildir(Context c, String bas, String soz, boolean dugme) {
        if (Build.VERSION.SDK_INT >= 33 && c.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return false;
        NotificationManager m = c.getSystemService(NotificationManager.class);
        m.createNotificationChannel(new NotificationChannel("guncelleme", "Güncellemeler", NotificationManager.IMPORTANCE_DEFAULT));
        PendingIntent ac = PendingIntent.getActivity(c, 3, new Intent(c, Ana.class), PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b = new Notification.Builder(c, "guncelleme").setSmallIcon(R.drawable.bildirim).setContentTitle(bas).setContentText(soz).setStyle(new Notification.BigTextStyle().bigText(soz)).setContentIntent(ac).setAutoCancel(true);
        if (dugme) b.addAction(new Notification.Action.Builder(null, "Güncelle", PendingIntent.getActivity(c, 4, new Intent(c, Ana.class).setAction("guncelle"), PendingIntent.FLAG_IMMUTABLE)).build());
        m.notify(BILDIRIM, b.build());
        return true;
    }

    /** Sayfa açıkken bakar; sesli: kullanıcı kendisi sordu, sonuç yoksa da söylenir. */
    static void bak(Ana a, boolean sesli) {
        new Thread(() -> {
            try {
                Surum y = Surum.bak(a.getString(R.string.depo), surum(a));
                if (y != null) a.soyle("guncelVar(" + JSONObject.quote(y.surum) + "," + JSONObject.quote(y.not) + ")");
                else if (sesli) a.soyle("guncelDurum('guncel')");
            } catch (Exception e) {
                if (sesli) a.soyle("guncelDurum('baglanti')");
            }
        }, "guncelleme").start();
    }

    /** İndirir, özetini doğrular, Android'in kurulum ekranına verir. İmza aynı değilse Android kurmaz. */
    static void yukle(Ana a) {
        if (!suruyor.compareAndSet(false, true)) return;
        new Thread(() -> {
            PackageInstaller k = a.getPackageManager().getPackageInstaller();
            int no = -1;
            try {
                Surum y = Surum.bak(a.getString(R.string.depo), surum(a));
                if (y == null) {
                    a.soyle("guncelDurum('guncel')");
                    return;
                }
                PackageInstaller.SessionParams p = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
                p.setAppPackageName(a.getPackageName());
                p.setSize(y.boyut);
                if (Build.VERSION.SDK_INT >= 31) p.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED);      // kullanıcı Güncelle'ye bastı; telefon yine de sorabilir
                no = k.createSession(p);
                try (PackageInstaller.Session s = k.openSession(no)) {
                    try (OutputStream o = s.openWrite("jarvis", 0, y.boyut)) {
                        y.indir(o, n -> a.soyle("guncelDurum('iniyor'," + n + ")"));
                        s.fsync(o);
                    }
                    a.soyle("guncelDurum('kuruluyor')");
                    a.getSharedPreferences("jarvis", MODE_PRIVATE).edit().putBoolean("yenilendi", true).apply();
                    s.commit(PendingIntent.getBroadcast(a, 5, new Intent(a, Sonuc.class).setAction("sonuc"), PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0)).getIntentSender());
                    no = -1;
                }
            } catch (Exception e) {
                android.util.Log.w("Jarvis", "Güncelleme olmadı: " + e.getClass().getSimpleName() + " " + e.getMessage());
                a.soyle("guncelDurum('" + ("ozet".equals(e.getMessage()) || "boy".equals(e.getMessage()) ? "bozuk" : "baglanti") + "')");
            } finally {
                if (no >= 0) {
                    try {
                        k.abandonSession(no);
                    } catch (RuntimeException ignored) {
                    }
                }
                suruyor.set(false);
            }
        }, "guncelleme").start();
    }

    /** Kurulumun sonucu ve güncellendikten sonraki ilk haber. */
    public static class Sonuc extends BroadcastReceiver {
        @Override
        public void onReceive(Context c, Intent i) {
            if (Intent.ACTION_MY_PACKAGE_REPLACED.equals(i.getAction())) {
                kur(c);
                c.getSystemService(NotificationManager.class).cancel(BILDIRIM);
                SharedPreferences d = c.getSharedPreferences("jarvis", MODE_PRIVATE);
                if (d.getBoolean("yenilendi", false)) bildir(c, "Jarvis güncellendi", surum(c) + " sürümü kuruldu. Açmak için dokun.", false);
                d.edit().remove("yenilendi").apply();
                return;
            }
            if (!"sonuc".equals(i.getAction())) return;
            int s = i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
            if (s == PackageInstaller.STATUS_SUCCESS) return;
            if (s == PackageInstaller.STATUS_PENDING_USER_ACTION) {
                Intent sor = i.getParcelableExtra(Intent.EXTRA_INTENT);
                if (sor != null) c.startActivity(sor.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                return;
            }
            c.getSharedPreferences("jarvis", MODE_PRIVATE).edit().remove("yenilendi").apply();
            if (Ana.acik != null) Ana.acik.soyle("guncelDurum('" + (s == PackageInstaller.STATUS_FAILURE_ABORTED ? "vazgecti" : s == PackageInstaller.STATUS_FAILURE_STORAGE ? "yer" : "kurulmadi") + "')");
        }
    }
}
