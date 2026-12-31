"""Yayın paketini hazırlar:  python yayin.py   ->  yayin/jarvis-<sürüm>.zip

Zip'i, yanındaki jarvis-telefon.apk'yı ve jarvis-bilgisayar.zip'i (kurulum sayfası bunu indirir) GitHub'da "Releases" bölümüne v<sürüm> etiketiyle yükle; bilgisayardaki ve telefondaki Jarvis'ler onu bulur.
Eski sürümün dosyalarını değiştirmek kimseye haber vermez: her güncellemede VERSION büyümeli.
Pakete yalnız program dosyaları girer. İçinde anahtar ya da kişisel bilgi kalıbı görürse paketi yapmaz.
"""
import re
import shutil
import sys
import zipfile
from pathlib import Path

from jarvis.about import REPO, VERSION
from jarvis.update import PARTS, ROOT

SECRET = re.compile(rb"AIza[\w-]{30,}|AQ\.[\w-]{30,}|sk-[\w-]{20,}|gh[pousr]_\w{30,}|github_pat_\w{30,}|-----BEGIN [A-Z ]*PRIVATE KEY")
PRIVATE = re.compile(rb"[\w.+-]+@(?:gmail|hotmail|outlook|icloud)\.com|C:\\+Users\\+(?!Public|<)[\w.-]+", re.I)
SKIP = {"__pycache__"}


def files(root=ROOT) -> list[Path]:
    out = []
    for part in PARTS:
        place = root / part
        out += [p for p in sorted(place.rglob("*")) if p.is_file() and not SKIP & set(p.parts)] if place.is_dir() else [place] if place.is_file() else []
    return out


def problems(paths, root=ROOT) -> list[str]:
    out = []
    for path in paths:
        data = path.read_bytes()
        for rule, words in ((SECRET, "anahtar"), (PRIVATE, "kişisel bilgi")):
            if rule.search(data):
                out.append(f"{path.relative_to(root).as_posix()}: içinde {words} var gibi")
    return out


def build(root=ROOT, out=None) -> Path:
    paths = files(root)
    bad = problems(paths, root)
    if bad:
        raise SystemExit("Paket yapılmadı.\n" + "\n".join(bad))
    out = out or root / "yayin"
    out.mkdir(exist_ok=True)
    target = out / f"jarvis-{VERSION}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as pack:
        for path in paths:
            name = path.relative_to(root).as_posix()
            if path.suffix != ".command":
                pack.write(path, name)
                continue
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))      # Mac'te çift tıklanabilsin
            info.create_system, info.external_attr, info.compress_type = 3, 0o100755 << 16, zipfile.ZIP_DEFLATED
            pack.writestr(info, path.read_bytes().replace(b"\r\n", b"\n"))
    return target


def phone(root=ROOT) -> Path:
    """Telefon uygulaması aynı sürüm sayısını taşımalı; yoksa telefonlar aynı güncellemeyi durmadan ister."""
    apk = root / "jarvis" / "telefon.apk"
    with zipfile.ZipFile(apk) as z:
        if f'SURUM = "{VERSION}"' not in z.read("assets/veri.js").decode("utf-8"):
            raise SystemExit("Telefon uygulaması eski sürümde. Önce jarvis.android.derle ile yeniden derle.")
    return apk


if __name__ == "__main__":
    app = phone()
    made = build()
    shutil.copy(app, made.parent / "jarvis-telefon.apk")
    shutil.copy(made, made.parent / "jarvis-bilgisayar.zip")      # kurulum sayfasının değişmeyen bağlantısı
    print(f"Hazır: {made} ({made.stat().st_size / 1e6:.1f} MB)")
    if not REPO:
        print("Not: jarvis/about.py içindeki REPO boş. GitHub adresini oraya yazmadan yayınlarsan öteki Jarvis'ler güncelleme bulamaz.")
    sys.exit(0)
