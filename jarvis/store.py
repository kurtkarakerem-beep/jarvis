"""Ayarlar, şifreler ve kişisel veriler.

Kişisel veriler (geçmiş, notlar, API anahtarı) Windows DPAPI ile şifrelenir:
dosyalar yalnızca bu bilgisayardaki bu Windows hesabıyla açılabilir.
"""
from __future__ import annotations

import copy
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from pathlib import Path

import win32crypt

# Kısa ve sabit yol: proje klasörü taşınsa da veriler, modeller ve Python ortamı yerinde kalır.
# Eski kurulumlar .atlas klasöründe kalır; taşınırsa Python ortamı bozulur.
HOME = next((h for h in (Path.home() / ".jarvis", Path.home() / ".atlas") if (h / "kurulum-tamam").exists()), Path.home() / ".jarvis")
DATA = HOME / "veri"
MODELS = HOME / "models"

DEFAULTS = {
    "asistan_adi": "Jarvis",
    "kullanici_adi": "Efendim",
    "hitap": "",                # Jarvis sana ne desin: "reisim", "efendim"...; boşsa adın
    "dil": "tr",                # konuşma, dinleme ve ekran dili (jarvis/dil.py)
    "telefon_onerildi": False,  # telefon uygulaması bir kez önerilir
    "tanisildi": False,         # dil, ad ve hitap bir kez sorulur
    "sehir": "",
    "konusma_acik": True,
    "surekli_dinle": False,
    "sesle_ac": True,           # mikrofon kapalıyken yalnızca "mikrofonu aç Jarvis" sözünü bekle
    "uyandirma": False,         # Jarvis kapalıyken de "Jarvis uyan" sözünü bekle (Windows açılınca başlar)
    "siber": True,              # sade ekranda akan kod ve nabız
    "alkisla_ac": True,         # mikrofon kapalıyken iki kez el çırpınca uyan
    "kamera_no": 0,
    "gemini_model": "gemini-3.5-flash-lite",
    "canli_ses": True,          # Gemini Live ile doğal konuşma
    "canli_izin": False,        # mikrofon sesinin Google'a gitmesine izin verildi mi
    "canli_ses_adi": "Charon",
    "kisilik": "jarvis",        # jarvis, friday ya da ultron
    "sormadan": True,           # istenen işi onay sormadan yap; geri dönüşsüz ve şüpheli adımlar yine sorulur
    "telefon_acik": False,      # telefondan kumanda için ev ağını dinle
    "izle_ekran": True,         # canlı konuşma açıkken ekranı sürekli gör
    "ses_ayikla": True,        # video, reklam ve müzik sesini kullanıcının sesi sanma
    "soz_kes": True,           # asistan konuşurken kullanıcı söze girince sussun
    "gorsel_izin": False,      # görsel tarifi Pollinations servisine gidebilir
    "izle_hep": False,         # kullanıcı susarken de görüntü yolla (Gemini sınırını hızlı doldurur)
    "acma_sozleri": [],        # ses tanıtmada duyulan yazılışlar; ses kaydı değil
    "bekci": True,              # pil ve bellek sıkışınca haber ver
    "son_sohbet": 0.0,         # son konuşmanın zamanı; uzun aradan sonra hâli değişir
    "son_selam": "",            # günün ilk açılışında uzun karşılama
    "el_hedef": "bilgisayar",   # el neyi yönetir: bilgisayar (gerçek fare, pencereler) ya da jarvis (kartlar, haberler, hologram)
    "tepki": True,              # el sallama, gülme, dil çıkarmaya kendiliğinden karşılık ver
    "kamera_hep": False,        # açılışta kamerayı da aç
    "asistan_ses": 100,         # Jarvis'in kendi ses düzeyi, yüzde
    "arka_ses": True,           # hafif arka ses
    "arka_duzey": 35,
    "video_kis": True,          # video çalarken kullanıcı konuşunca öteki programları kısa süre kıs
    "yuz_takip": False,         # yüzü izle, konuşurken ona bak
    "yuz_kilit": False,         # yabancı yüz görünce kilitle
    "yuz_yok": True,            # yüz kilidi açıkken, sahibi kameradan çıkınca da kilitle
    "izin_soruldu": False,      # ilk açılıştaki izin ekranı
    "bluetooth_seri": "",       # Bluetooth'la bağlanmaya hazırlanan telefonun seri numarası; boşsa kapalı
    "kablosuz_ad": "",          # kablosuz bağlanan telefonun adb adı; boşsa kablosuz kapalı
    "mesaj_haber": False,       # yeni mesaj gelince kimden geldiğini söyle
    "sade": True,               # sade ana ekran; False: iki yan ekranlı komuta masası
    "hata_alarmi": True,        # hata olunca kırmızı ekran ve alarm
    "acilis": True,             # açılış gösterisi
    "kartlar": [],              # sade ekranda ayrıca açık duran kartlar
    "ust_ekran": 0,             # "yukarıdaki ekran" hangisi; 0 kendisi bulur
}


def call(settings) -> str:
    """Kullanıcıya nasıl seslenilecek."""
    name = settings["hitap"].strip() or settings["kullanici_adi"].strip() or "Efendim"
    return "efendim" if name == "Efendim" else name


def _write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    for wait in (.05, .1, .2, .4, 0):
        try:
            return os.replace(tmp, path)
        except PermissionError:     # virüs koruması dosyayı bir an tutabilir
            if not wait:
                raise
            time.sleep(wait)


def _set_aside(path: Path) -> None:
    """Okunamayan dosyayı silmek yerine kenara ayırır."""
    try:
        os.replace(path, path.with_name(f"{path.name}.bozuk-{int(time.time())}"))
    except OSError:
        pass


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = path or DATA / "ayarlar.json"
        self.values = dict(DEFAULTS)
        self._lock = threading.Lock()
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text("utf-8"))
                self.values.update({k: v for k, v in loaded.items() if k in DEFAULTS})
            except (ValueError, AttributeError):
                _set_aside(self.path)

    def __getitem__(self, key):
        return self.values[key]

    def update(self, **changes) -> None:
        with self._lock:    # ayarlar birkaç iş parçacığından değişir
            self.values.update(changes)
            _write_atomic(self.path, json.dumps(self.values, ensure_ascii=False, indent=2).encode("utf-8"))


class Vault:
    """DPAPI ile şifreli küçük JSON deposu."""

    MAX_HISTORY = 1000

    def __init__(self, path: Path | None = None):
        self.path = path or DATA / "kasa.bin"
        self._lock = threading.RLock()
        self.data = {"gecmis": [], "notlar": "", "hatiralar": [], "gemini_key": "", "ozellikler": [],
                     "takvim": [], "kisiler": {}, "modlar": {}, "telefon_anahtari": "", "zamanlayicilar": [], "modeller": {}, "yuzler": [], "posta": {}, "gorevler": [], "kitaplar": []}
        if self.path.exists():
            try:
                raw = win32crypt.CryptUnprotectData(self.path.read_bytes(), None, None, None, 0)[1]
                self.data.update(json.loads(raw.decode("utf-8")))
            except Exception:  # pywintypes.error ya da bozuk JSON
                _set_aside(self.path)

    def _save(self) -> None:
        raw = json.dumps(self.data, ensure_ascii=False).encode("utf-8")
        _write_atomic(self.path, win32crypt.CryptProtectData(raw, "Jarvis", None, None, None, 0))

    def get(self, key):
        with self._lock:
            value = self.data[key]
            return copy.deepcopy(value)

    def set(self, key, value) -> None:
        with self._lock:
            self.data[key] = value
            self._save()

    def log(self, command: str, result: str) -> None:
        with self._lock:
            self.data["gecmis"].append(
                {"zaman": time.strftime("%d.%m.%Y %H:%M"), "komut": command, "sonuc": result[:600]}
            )
            self.data["gecmis"] = self.data["gecmis"][-self.MAX_HISTORY:]
            self._save()

    def add_note(self, line: str) -> None:
        with self._lock:
            self.data["notlar"] = (self.data["notlar"].rstrip("\n") + "\n" + line).lstrip("\n")
            self._save()

    def remember(self, fact: str) -> None:
        with self._lock:
            if fact not in self.data["hatiralar"]:
                self.data["hatiralar"].append(fact)
                self._save()


class PinGate:
    """Şifre kontrolü. 5 yanlış denemeden sonra 30 saniye bekletir."""

    MAX_TRIES, LOCK_SECONDS = 5, 30
    FIRST: dict = {}        # yalnız denemeler doldurur; gerçek kurulumda kullanıcı seçene kadar kimsenin bilmediği rastgele şifre durur

    def __init__(self, path: Path | None = None, clock=time.monotonic):
        self.path = path or DATA / "sifreler.json"
        self.clock = clock
        self._fails: dict[str, int] = {}
        self._locked_until: dict[str, float] = {}
        self._pins = {}
        if self.path.exists():
            try:
                self._pins = json.loads(self.path.read_text("utf-8"))
            except ValueError:
                _set_aside(self.path)
        for name in ("ozel", "kerem"):
            if name not in self._pins:
                self.change(name, self.FIRST.get(name) or str(secrets.randbelow(9 * 10 ** 11) + 10 ** 11))

    @staticmethod
    def _hash(pin: str, salt: bytes) -> str:
        return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 60_000).hex()

    def change(self, name: str, pin: str) -> None:
        salt = os.urandom(16)
        self._pins[name] = {"salt": salt.hex(), "hash": self._hash(pin, salt), "uzunluk": len(pin)}
        _write_atomic(self.path, json.dumps(self._pins, indent=2).encode())

    def length(self, name: str) -> int:
        return self._pins[name]["uzunluk"]

    def matches(self, name: str, pin: str) -> bool:
        """Deneme sayacına dokunmadan karşılaştırır (komut kutusu için)."""
        entry = self._pins[name]
        if len(pin) != entry["uzunluk"]:
            return False
        return hmac.compare_digest(self._hash(pin, bytes.fromhex(entry["salt"])), entry["hash"])

    def wait_seconds(self, name: str) -> int:
        return max(0, int(self._locked_until.get(name, 0) - self.clock() + 0.999))

    def check(self, name: str, pin: str) -> bool:
        if self.wait_seconds(name):
            return False
        if self.matches(name, pin):
            self._fails[name] = 0
            return True
        self._fails[name] = self._fails.get(name, 0) + 1
        if self._fails[name] >= self.MAX_TRIES:
            self._fails[name] = 0
            self._locked_until[name] = self.clock() + self.LOCK_SECONDS
        return False
