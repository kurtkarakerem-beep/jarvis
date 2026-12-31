package com.kurtkara.jarvis;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;

/** GitHub'daki yeni sürüm: hangisi olduğu ve özeti doğrulanarak indirilmesi. Kurmayı Guncelle yapar. */
final class Surum {
    static final String DOSYA = "jarvis-telefon.apk";
    static final long EN_COK = 60_000_000;
    String surum, not, adres, ozet;
    long boyut;

    interface Ilerleme {
        void yuzde(int n);
    }

    /** 1.0.10, 1.0.9'dan yenidir. */
    static boolean yeniMi(String bu, String simdi) {
        String[] a = bu.replaceAll("[^0-9.]", "").split("\\."), b = simdi.replaceAll("[^0-9.]", "").split("\\.");
        for (int i = 0; i < 3; i++) {
            int x = i < a.length && !a[i].isEmpty() ? Integer.parseInt(a[i]) : 0, y = i < b.length && !b[i].isEmpty() ? Integer.parseInt(b[i]) : 0;
            if (x != y) return x > y;
        }
        return false;
    }

    private static HttpURLConnection baglan(String adres) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(adres).openConnection();
        c.setConnectTimeout(12000);
        c.setReadTimeout(30000);
        c.setRequestProperty("User-Agent", "jarvis-android");
        return c;
    }

    /** Yeni sürüm varsa onu, yoksa null döner. */
    static Surum bak(String depo, String simdi) throws Exception {
        HttpURLConnection c = baglan("https://api.github.com/repos/" + depo + "/releases/latest");
        try {
            c.setRequestProperty("Accept", "application/vnd.github+json");
            if (c.getResponseCode() == 404) return null;
            if (c.getResponseCode() != 200) throw new IOException("" + c.getResponseCode());
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            try (InputStream i = c.getInputStream()) {
                byte[] t = new byte[8192];
                for (int n; (n = i.read(t)) > 0; ) {
                    o.write(t, 0, n);
                    if (o.size() > 2_000_000) throw new IOException("uzun");
                }
            }
            return sec(new JSONObject(o.toString("UTF-8")), depo, simdi);
        } finally {
            c.disconnect();
        }
    }

    static Surum sec(JSONObject d, String depo, String simdi) {
        String ad = d.optString("tag_name");
        if (d.optBoolean("draft") || d.optBoolean("prerelease") || !ad.matches("v?\\d{1,4}(\\.\\d{1,4}){1,2}") || !yeniMi(ad, simdi)) return null;
        JSONArray l = d.optJSONArray("assets");
        for (int i = 0; l != null && i < l.length(); i++) {
            JSONObject f = l.optJSONObject(i);
            if (f == null || !DOSYA.equals(f.optString("name"))) continue;
            Surum s = new Surum();
            s.surum = ad.replace("v", "");
            s.not = d.optString("body");
            if (s.not.length() > 600) s.not = s.not.substring(0, 600);
            s.adres = f.optString("browser_download_url");
            s.boyut = f.optLong("size");
            String ozet = f.optString("digest");
            if (!ozet.matches("sha256:[0-9a-f]{64}") || s.boyut <= 0 || s.boyut > EN_COK || !s.adres.startsWith("https://github.com/" + depo + "/")) return null;
            s.ozet = ozet.substring(7);
            return s;
        }
        return null;
    }

    /** Dosyayı verilen yere yazar; boyu ya da özeti tutmazsa hata verir, o zaman kurulmaz. */
    void indir(OutputStream yer, Ilerleme il) throws Exception {
        HttpURLConnection c = baglan(adres);
        try (InputStream i = c.getInputStream()) {
            if (!"https".equals(c.getURL().getProtocol())) throw new IOException("adres");
            MessageDigest m = MessageDigest.getInstance("SHA-256");
            byte[] t = new byte[65536];
            long top = 0;
            int son = -1;
            for (int n; (n = i.read(t)) > 0; ) {
                top += n;
                if (top > boyut) throw new IOException("boy");
                m.update(t, 0, n);
                yer.write(t, 0, n);
                int y = (int) (top * 100 / boyut);
                if (y / 5 != son / 5 || son < 0) il.yuzde(son = y);
            }
            StringBuilder s = new StringBuilder();
            for (byte b : m.digest()) s.append(String.format("%02x", b));
            if (top != boyut || !s.toString().equals(ozet)) throw new IOException("ozet");
        } finally {
            c.disconnect();
        }
    }
}
