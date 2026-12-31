"""Telefon uygulamasını derler: jarvis/telefon.apk. Yalnız geliştirene gerekir, kullananlar bunu çalıştırmaz.

python -m jarvis.android.derle <araçlar> <iş klasörü> <imza klasörü> [sayfa]
Kurulum sayfası (docs):  python -m jarvis.android.derle site
araçlar: içinde jdk, tools (Android build-tools) ve platform klasörleri. "sayfa" denirse yalnız sayfanın dosyaları hazırlanır.
İmza klasörü saklanmalı ve paylaşılmamalı: güncellemeler aynı imzayı ister.
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QPainter, QPixmap, QPolygonF

from .. import about, logo, persona, reaktor, world

HERE = Path(__file__).parent
OUT = HERE.parent / "telefon.apk"


def art(size, paint) -> QPixmap:
    image = QPixmap(size, size)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    paint(p)
    p.end()
    return image


def page(to: Path):
    """Arayüzün dosyaları; renkler, tarzlar ve reaktör bilgisayardakinin aynısıdır."""
    (to / "img").mkdir(parents=True)
    for f in HERE.iterdir():
        if f.suffix in (".js", ".html"):
            shutil.copy(f, to)
    who = {p.id: {k: getattr(p, k) for k in ("id", "name", "main", "accent", "bg", "card", "line", "text", "dim", "live", "style")} for p in persona.ALL.values()}
    info = f"Geliştiriciler: {' ve '.join(about.MAKERS)}. İlham kaynağı: Alp Ünlü. Kod Claude Code ile yazıldı. Reklam yok, satılamaz."
    kara = [n for dot in json.loads((Path(world.__file__).parent / "kara.json").read_text("utf-8")) for n in dot[:2]]      # Ultron'un dünyası: enlem, boylam
    (to / "veri.js").write_text("'use strict';\n" + "".join(f"const {k} = {json.dumps(v, ensure_ascii=False)};\n" for k, v in (
        ("KISILER", who), ("INSAN", persona.HUMAN), ("KIMLIK", about.IDENTITY), ("HAKKINDA", info), ("SURUM", about.VERSION), ("DAVET", about.INVITE), ("KARA", kara))), "utf-8")
    for n in range(reaktor.LAST + 1):      # reaktör yalnız Jarvis'indir; Friday'in çiçeğini ve Ultron'un dünyasını kadran.js çizer
        plate = reaktor.plate(n, 320, persona.ALL["jarvis"])
        image = art(640, lambda q: q.drawPixmap(QRectF(0, 0, 640, 640), plate, QRectF(plate.rect())))
        if not image.save(str(to / "img" / f"jarvis-{n}.webp"), "WEBP", 86):
            sys.exit("WebP yazılamadı.")
    logo.pixmap(192).save(str(to / "img" / "logo.webp"), "WEBP", 92)
    code(about.GET, to / "img" / "davet.png")


def code(text: str, to: Path):
    """QR kod; kenar boşluğu okunması için gerekir."""
    import cv2
    q = cv2.copyMakeBorder(cv2.QRCodeEncoder.create().encode(text), 3, 3, 3, 3, cv2.BORDER_CONSTANT, value=255)
    to.write_bytes(cv2.imencode(".png", cv2.resize(q, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST))[1].tobytes())


def site(to: Path):
    """GitHub Pages: kurulum sayfası ve kurmadan, tarayıcıda çalışan Jarvis."""
    if to.exists():
        shutil.rmtree(to)                      # yalnız bu işlevin yazdığı klasör
    page(to / "uygulama")
    app = to / "uygulama" / "index.html"
    app.write_text(app.read_text("utf-8").replace("<title>", '<link rel="manifest" href="manifest.json">\n<link rel="apple-touch-icon" href="img/simge.png">\n<meta name="apple-mobile-web-app-title" content="Jarvis">\n<meta name="theme-color" content="#01050b">\n<title>', 1), "utf-8")
    (to / "uygulama" / "manifest.json").write_text(json.dumps({"name": "Jarvis", "short_name": "Jarvis", "lang": "tr", "start_url": "./", "display": "standalone", "background_color": "#01050b", "theme_color": "#01050b",
                                                              "icons": [{"src": "img/simge.png", "sizes": "512x512", "type": "image/png"}]}, ensure_ascii=False), "utf-8")
    s = persona.ALL["jarvis"]
    art(512, lambda p: (p.fillRect(0, 0, 512, 512, QColor("#07172b")), logo.draw(p, 258, 260, 210, s))).save(str(to / "uygulama" / "img" / "simge.png"))
    logo.pixmap(256).save(str(to / "logo.png"))
    code(about.GET, to / "kod.png")
    for f in (HERE / "site").iterdir():
        text = f.read_text("utf-8")
        for k, v in (("@REPO@", about.REPO), ("@SITE@", about.SITE), ("@YAPAN@", " ve ".join(about.MAKERS))):
            text = text.replace(k, v)
        (to / ("index.html" if f.name == "giris.html" else f.name)).write_text(text, "utf-8", newline="\n")
    for name, words in (("telefon", "Telefon için Jarvis"), ("bilgisayar", "Bilgisayar için Jarvis")):
        sign(words).save(str(to / f"dugme-{name}.png"))


def sign(words: str) -> QPixmap:
    """README'deki büyük düğme."""
    image = QPixmap(760, 150)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#2fa8ff"))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in ((0, 0), (732, 0), (760, 28), (760, 150), (28, 150), (0, 122))]))
    n = QFontDatabase.addApplicationFont(r"C:\Windows\Fonts\bahnschrift.ttf")      # ekransız çalışırken yazı tipleri yüklü gelmez
    font = QFont(QFontDatabase.applicationFontFamilies(n)[0])
    font.setPixelSize(58)
    font.setWeight(QFont.Weight.DemiBold)
    p.setFont(font)
    p.setPen(QColor("#01050b"))
    p.drawText(QRectF(0, 0, 760, 150), Qt.AlignmentFlag.AlignCenter, words)
    p.end()
    return image


def look(res: Path):
    """Simge, bildirim resmi ve pencere teması."""
    for d in ("mipmap-xxxhdpi", "mipmap-anydpi-v26", "drawable-xxhdpi", "values"):
        (res / d).mkdir(parents=True)
    s = persona.ALL["jarvis"]
    art(432, lambda p: logo.draw(p, 218, 220, 158, s)).save(str(res / "mipmap-xxxhdpi" / "simge_on.png"))

    def mark(p):
        p.translate(36, 36)
        p.scale(34, 34)
        p.fillPath(logo.body(), QColor("white"))
    art(72, mark).save(str(res / "drawable-xxhdpi" / "bildirim.png"))
    (res / "mipmap-anydpi-v26" / "simge.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">'
        '<background android:drawable="@color/zemin"/><foreground android:drawable="@mipmap/simge_on"/></adaptive-icon>', "utf-8")
    (res / "values" / "hepsi.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<resources><string name="depo">' + about.REPO + '</string><color name="zemin">#07172b</color><color name="koyu">#01050b</color>'
        '<style name="Koyu" parent="@android:style/Theme.Material.NoActionBar"><item name="android:windowBackground">@color/koyu</item><item name="android:statusBarColor">@color/koyu</item>'
        '<item name="android:navigationBarColor">@color/koyu</item></style></resources>', "utf-8")


def run(*args, env=None):
    done = subprocess.run([str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if done.returncode:
        sys.exit(f"{Path(str(args[0])).name} olmadı:\n{done.stdout[-3000:]}\n{done.stderr[-3000:]}")
    return done.stdout


def main(kit: Path, work: Path, keys: Path, only=False):
    if work.exists():
        sys.exit("İş klasörü boş ve yeni olmalı.")
    work.mkdir(parents=True)
    page(work / "assets")
    if only:
        return
    java, tools, sdk = next((kit / "jdk").glob("*/bin")), next((kit / "tools").iterdir()), next((kit / "platform").iterdir()) / "android.jar"
    look(work / "res")
    aapt = tools / "aapt2.exe"
    run(aapt, "compile", "--dir", work / "res", "-o", work / "res.zip")
    a, b, c = (int(x) for x in about.VERSION.split("."))          # telefon da bilgisayarla aynı sürüm sayısını taşır
    run(aapt, "link", "--version-name", about.VERSION, "--version-code", a * 10000 + b * 100 + c, "-I", sdk, "--manifest", HERE / "AndroidManifest.xml", "-A", work / "assets", "-0", ".webp", "--java", work / "gen", "-o", work / "bos.apk", work / "res.zip")
    (work / "sinif").mkdir()
    (work / "dex").mkdir()
    run(java / "javac.exe", "-encoding", "UTF-8", "-source", "8", "-target", "8", "-Xlint:-options", "-bootclasspath", f"{sdk}{os.pathsep}{tools / 'core-lambda-stubs.jar'}",
        "-d", work / "sinif", *HERE.glob("*.java"), *(work / "gen").rglob("*.java"))
    run(java / "java.exe", "-cp", tools / "lib" / "d8.jar", "com.android.tools.r8.D8", "--release", "--min-api", "26", "--lib", sdk, "--output", work / "dex", *(work / "sinif").rglob("*.class"))
    with zipfile.ZipFile(work / "bos.apk", "a", zipfile.ZIP_DEFLATED) as z:
        z.write(work / "dex" / "classes.dex", "classes.dex")
    run(tools / "zipalign.exe", "-f", "4", work / "bos.apk", work / "dizili.apk")
    store, word = keys / "jarvis.p12", keys / "sifre.txt"
    if not store.exists():
        keys.mkdir(parents=True, exist_ok=True)
        word.write_text(secrets.token_urlsafe(24), "ascii")
        run(java / "keytool.exe", "-genkeypair", "-keystore", store, "-storetype", "PKCS12", "-storepass:file", word, "-alias", "jarvis", "-keyalg", "RSA", "-keysize", "3072", "-validity", "12000", "-dname", "CN=Jarvis")
    run(java / "java.exe", "-jar", tools / "lib" / "apksigner.jar", "sign", "--ks", store, "--ks-pass", f"file:{word}", "--out", work / "telefon.apk", work / "dizili.apk")
    print(run(java / "java.exe", "-jar", tools / "lib" / "apksigner.jar", "verify", "--verbose", work / "telefon.apk").splitlines()[0])
    shutil.copy(work / "telefon.apk", OUT)
    print(OUT.name, OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QGuiApplication([])
    if sys.argv[1:] == ["site"]:
        site(HERE.parent.parent / "docs")
        sys.exit(0)
    main(*map(Path, sys.argv[1:4]), "sayfa" in sys.argv[4:])
    site(HERE.parent.parent / "docs")          # telefon uygulamasıyla aynı sürümde kalsın
