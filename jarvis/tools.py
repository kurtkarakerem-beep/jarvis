"""Bilgisayarı kontrol eden işlevler (Windows)."""
from __future__ import annotations

import base64
import ctypes
import difflib
import functools
import io
import math
import json
import os
import re
import subprocess
import threading
import time
import urllib.parse
import webbrowser
import xml.etree.ElementTree as ET
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

import comtypes
import mss
import psutil
import requests
import win32api
import win32con
import win32gui
import win32process
from PIL import Image

from . import dil

_NO_WINDOW = subprocess.CREATE_NO_WINDOW
_FOLD = str.maketrans("ıİIşŞğĞüÜöÖçÇâÂîÎûÛ", "iiissgguuooccaaiiuu")


# Gemini bozuk bir araç çağrısını iş yerine söz diye verebilir: "<ctrl46>", "call:uygulama_ac{...}"
LEAK = re.compile(r"<\s*/?\s*ctrl\s*\d|\bctrl[\s-]*\d{2,3}\b|\b(?:control|kontrol)[\s-]+(?:46|kırk ?altı|forty[\s-]?six)\b"
                  r"|\bdefault_api\b|\btool_code\b|\bcall\s*:\s*\w+\s*\{|<\s*(?:start|end)_function_", re.I)


def fold(text: str) -> str:
    """Türkçe harfleri sadeleştirir; metnin uzunluğu değişmez."""
    return "".join(c.lower() if len(c.lower()) == 1 else c for c in text.translate(_FOLD))


class ToolError(Exception):
    """Kullanıcıya olduğu gibi söylenebilecek hata."""


class NotFound(ToolError):
    """Uygulama ya da pencere bulunamadı; söz başka bir şey demek olabilir."""


# --------------------------------------------------------------- klavye / fare
VK = {
    "ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B, "enter": 0x0D, "tab": 0x09, "esc": 0x1B,
    "space": 0x20, "bosluk": 0x20, "backspace": 0x08, "delete": 0x2E, "sil": 0x2E, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "sol": 0x25, "yukari": 0x26, "sag": 0x27, "asagi": 0x28,
    "play": 0xB3, "next": 0xB0, "prev": 0xB1,
    **{f"f{i}": 0x6F + i for i in range(1, 13)},
}
_EXTENDED = {0x2E, 0x24, 0x23, 0x21, 0x22, 0x25, 0x26, 0x27, 0x28, 0x5B, 0xB3, 0xB0, 0xB1}


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _UNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT), ("mi", _MOUSEINPUT)]


class _INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _UNION)]


def _send(*inputs: _INPUT) -> None:
    array = (_INPUT * len(inputs))(*inputs)
    ctypes.windll.user32.SendInput(len(inputs), array, ctypes.sizeof(_INPUT))


def _key(vk: int, up: bool = False) -> _INPUT:
    flags = (2 if up else 0) | (1 if vk in _EXTENDED else 0)
    return _INPUT(type=1, ki=_KEYBDINPUT(vk, 0, flags, 0, 0))


def game_key(vk: int, up: bool = False) -> _INPUT:
    """Oyunlar tuşun adına değil klavyedeki yerine bakar; ikisi de gönderilir."""
    place = ctypes.windll.user32.MapVirtualKeyW(vk, 0)
    return _INPUT(type=1, ki=_KEYBDINPUT(vk, place, (2 if up else 0) | (1 if vk in _EXTENDED else 0) | (8 if place else 0), 0, 0))


def parse_hotkey(combo: str) -> list[int]:
    codes = []
    for part in re.split(r"[+\s]+", fold(combo).strip()):
        part = {"control": "ctrl", "kontrol": "ctrl", "windows": "win", "escape": "esc", "return": "enter"}.get(part, part)
        if part in VK:
            codes.append(VK[part])
        elif len(part) == 1 and part.isalnum():
            codes.append(ord(part.upper()))
        else:
            raise ToolError(f"'{part}' tuşunu tanımıyorum.")
    return codes


def leave_self() -> None:
    """Yazı kutusundan verilen "yaz" ve kısayol komutları asistanın kendisine değil, arkadaki pencereye gitsin."""
    front = win32gui.GetForegroundWindow()
    if not front or win32process.GetWindowThreadProcessId(front)[1] != os.getpid():
        return
    behind = next((h for h, *_ in windows() if not win32gui.IsIconic(h)), None)
    if behind is None:
        raise ToolError("Yazacak açık bir pencere göremiyorum.")
    try:
        win32gui.SetForegroundWindow(behind)
        time.sleep(0.15)
    except win32gui.error:
        raise ToolError("Arkadaki pencereye geçemedim, önce ona tıkla.") from None


def hotkey(combo: str) -> str:
    codes = parse_hotkey(combo)
    if not set(codes) & {0x5B, 0xB3, 0xB0, 0xB1} and codes != [0x12, 0x09]:     # Windows ve medya tuşları odağa bakmaz
        leave_self()
    _send(*[_key(c) for c in codes], *[_key(c, True) for c in reversed(codes)])
    return f"{combo} tuşuna bastım."


ORDER = r"yaz(?:ar m[ıi]s[ıi]n|abilir misin|sana|[ıi]ver|[ıi]n)?"
WRITE_FIRST = re.compile(rf"^(?:(?:hey )?(?:jarvis|friday|ultron)[ ,]+)?(?:(?:şunu|sunu|bunu|buraya|oraya|ekrana|mesaja) )*{ORDER}\b\s*(?P<mark>[:,])?\s*", re.I)
WRITE_LAST = re.compile(rf"[\s,.;:]+(?P<said>diye )?{ORDER}[\s.!?]*$", re.I)


def dictated(text: str, spoken: str = "") -> str:
    """Yazılacak metinden komut sözünü ayırır: "yaz: geliyorum" ve "geliyorum yaz" -> "geliyorum".

    spoken: kullanıcının sözünün tamamı. Komut sözü yalnız metin, sözün başını ya da sonunu olduğu gibi taşıyorsa atılır; "çok sıcak bir yaz" bozulmaz."""
    bare = lambda x: " ".join(re.findall(r"\w+", fold(x)))
    whole, out = bare(spoken), text.strip()
    first = WRITE_FIRST.match(out)
    if first and (first["mark"] or whole.startswith(bare(out)) and not SUMMER.match(fold(out))):
        out = out[first.end():]
    last = WRITE_LAST.search(out)
    if last and (last["said"] or whole and whole.endswith(bare(out)) and not re.search(r"\b(?:bir|bu|her|gecen|gelecek|onumuzdeki|butun|tum)$", fold(out[:last.start()]))):
        out = out[:last.start()]
    if fold(out).strip(" .!?") in ("yaz", "diye yaz", "sunu yaz", "bunu yaz"):
        return ""
    return out.strip()


SUMMER = re.compile(r"yaz (?:mevsimi|tatili|ayi|aylari|okulu|saati|gunu|gunleri|gelince|geldi|bitti|sicagi|kis|basinda|sonunda|boyunca)")


def type_text(text: str) -> str:
    leave_self()
    raw = text.replace("\r\n", "\n").encode("utf-16-le")
    for i in range(0, len(raw), 2):
        unit = int.from_bytes(raw[i:i + 2], "little")
        if unit == 10:
            _send(_key(0x0D), _key(0x0D, True))
        else:
            _send(_INPUT(type=1, ki=_KEYBDINPUT(0, unit, 4, 0, 0)), _INPUT(type=1, ki=_KEYBDINPUT(0, unit, 6, 0, 0)))
        time.sleep(0.004)
    return "Yazdım."


tap_icon = visit = lambda what: False        # control.show_hands doldurur: işleri fareyle, görünür biçimde yapar
go_to = lambda hwnd, spot="orta": None
go_to_tray = lambda words: None


class Taken(ToolError):
    """Kullanıcı fareyi eline aldı."""


class Mouse:
    _FLAGS = {"left": (2, 4), "right": (8, 16)}

    @staticmethod
    def move(x: float, y: float) -> None:
        ctypes.windll.user32.SetCursorPos(int(x), int(y))

    @staticmethod
    def where() -> tuple[int, int]:
        spot = wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(spot))
        return spot.x, spot.y

    def glide(self, x: float, y: float) -> None:
        """Fareyi görünür biçimde götürür. Yolda kullanıcı fareyi çekerse Taken ile bırakır."""
        x0, y0 = self.where()
        far = ((x - x0) ** 2 + (y - y0) ** 2) ** .5
        steps, path, strange = max(4, min(28, int(far / 45) + 5)), [(x0, y0)] * 4, 0
        for k in range(1, steps + 1):
            here = self.where()             # Windows arada bir önceki adımın yerini söyler; o, kullanıcı değildir
            strange += min(math.dist(here, p) for p in path) > 45
            if strange > 1:
                raise Taken("Fareyi sen aldın, kontrolü bıraktım.")
            share = k / steps
            share = share * share * (3 - 2 * share)
            self.move(x0 + (x - x0) * share, y0 + (y - y0) * share)
            path = [*path[1:], self.where()]
            time.sleep(.012)
        time.sleep(.05)

    @staticmethod
    def _event(flags: int, data: int = 0) -> None:
        _send(_INPUT(type=0, mi=_MOUSEINPUT(0, 0, data & 0xFFFFFFFF, flags, 0, 0)))

    def down(self, button="left"):
        self._event(self._FLAGS[button][0])

    def up(self, button="left"):
        self._event(self._FLAGS[button][1])

    def click(self, button="left"):
        self.down(button)
        self.up(button)

    @staticmethod
    def slide(x, y) -> None:
        """Çizerken kullanılan hareket: Windows ara noktaları birleştirip atmaz."""
        metric = ctypes.windll.user32.GetSystemMetrics
        left, top, wide, high = (metric(k) for k in (76, 77, 78, 79))
        spot = (round((int(v) - low + .5) * 65536 / size) for v, low, size in ((x, left, wide), (y, top, high)))
        _send(_INPUT(type=0, mi=_MOUSEINPUT(*spot, 0, 0x0001 | 0x2000 | 0x4000 | 0x8000, 0, 0)))

    def trace(self, points, button="left", pace=10.0, alive=lambda: True) -> None:
        """Düğmeyi basılı tutup noktalardan geçer. Kullanıcı fareyi çekerse ya da alive() biterse bırakır; düğme hiç basılı kalmaz."""
        points = [(float(x), float(y)) for x, y in points]
        self.glide(*points[0]) if abs(self.where()[0] - points[0][0]) + abs(self.where()[1] - points[0][1]) > 90 else self.move(*points[0])
        time.sleep(.012)
        self.down(button)
        try:
            time.sleep(.015)
            path, strange = [points[0]] * 8, 0
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                count = max(1, math.ceil(math.dist((x0, y0), (x1, y1)) / pace))
                for k in range(1, count + 1):
                    now = self.where()              # imleç az önceki noktalardan birinde değilse fareyi kullanıcı çekiyor
                    strange = strange + 1 if min(math.dist(now, p) for p in path) > 50 else 0
                    if strange > 2:
                        raise Taken("Fareyi sen aldın, kontrolü bıraktım.")
                    if not alive():
                        return
                    path = [*path[1:], (x0 + (x1 - x0) * k / count, y0 + (y1 - y0) * k / count)]
                    self.slide(*path[-1])
                    time.sleep(.004)
            for _ in range(40):                     # gönderilen hareketler yerine ulaşsın, yoksa sonraki adım yanlış yerden başlar
                if math.dist(self.where(), points[-1]) < 6:
                    break
                time.sleep(.01)
            time.sleep(.012)
        finally:
            self.up(button)

    def turn(self, dx, dy) -> None:
        """İmlecin yerinden bağımsız hareket: 3 boyutlu oyunlarda kamerayı çevirir."""
        _send(_INPUT(type=0, mi=_MOUSEINPUT(round(dx), round(dy), 0, 1, 0, 0)))

    def scroll(self, amount: int):
        self._event(0x0800, int(amount))


mouse = Mouse()


# ------------------------------------------------------------ ses / parlaklık
_audio = threading.local()


def _endpoint():
    """Şu anki hoparlörün ses ayarı. Aygıt her seferinde yeniden sorulur (kulaklık takılmış olabilir), pahalı kısım bir kez kurulur."""
    from comtypes import CLSCTX_ALL, GUID
    from pycaw.api.endpointvolume import IAudioEndpointVolume
    from pycaw.api.mmdeviceapi import IMMDeviceEnumerator
    if not hasattr(_audio, "devices"):
        comtypes.CoInitialize()
        _audio.devices = comtypes.CoCreateInstance(GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"), IMMDeviceEnumerator, comtypes.CLSCTX_INPROC_SERVER)
    return _audio.devices.GetDefaultAudioEndpoint(0, 1).Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None).QueryInterface(IAudioEndpointVolume)


def get_volume() -> int:
    return round(_endpoint().GetMasterVolumeLevelScalar() * 100)


def set_volume(percent: int) -> str:
    percent = max(0, min(100, int(percent)))
    ep = _endpoint()
    ep.SetMute(0, None)
    ep.SetMasterVolumeLevelScalar(percent / 100, None)
    if threading.current_thread().name != "kamera":     # elle ses ayarlarken fareyi elden kapma
        go_to_tray("birim|ses|volume|speaker|hoparlor")
    return f"Ses yüzde {percent}."


def change_volume(delta: int) -> str:
    return set_volume(get_volume() + int(delta))


MIC_LEAST = 40        # bundan kısık mikrofon Jarvis'i sağır eder; kapatmak ayrı bir iştir


def _mic_endpoint():
    comtypes.CoInitialize()
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    device = AudioUtilities.GetMicrophone()
    if device is None:
        raise ToolError("Bağlı bir mikrofon bulamadım.")
    return device.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None).QueryInterface(IAudioEndpointVolume)


def mic_level() -> int:
    """Windows'taki mikrofon düzeyi; sessize alınmışsa 0."""
    level = _mic_endpoint()
    return 0 if level.GetMute() else round(level.GetMasterVolumeLevelScalar() * 100)


def mic_volume(percent: int | None = None, delta: int = 0) -> str:
    """Windows'taki mikrofon düzeyi. percent verilmezse şimdikine delta eklenir."""
    level = _mic_endpoint()
    want = round(level.GetMasterVolumeLevelScalar() * 100) + delta if percent is None else percent
    low, want = int(want) < MIC_LEAST, max(MIC_LEAST, min(100, int(want)))
    level.SetMute(0, None)
    level.SetMasterVolumeLevelScalar(want / 100, None)
    return f"Mikrofon düzeyi yüzde {want}." + (" Daha kısık olursa seni duyamam. Kapatmak istersen “mikrofonu kapat” de." if low else "")


def mute(on: bool) -> str:
    _endpoint().SetMute(1 if on else 0, None)
    return "Sesi kapattım." if on else "Sesi açtım."


_FORBIDDEN_BROWSERS = re.compile(r"msedge|microsoft[-. ]?edge|iexplore", re.I)


def browser() -> str:
    """Chrome'un yolu; yoksa kurulu başka bir tarayıcı. Microsoft Edge hiçbir zaman kullanılmaz."""
    import winreg
    found = []
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(root, r"SOFTWARE\Clients\StartMenuInternet") as k:
                names = [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
            found += [winreg.QueryValue(root, rf"SOFTWARE\Clients\StartMenuInternet\{n}\shell\open\command") for n in names]
        except OSError:
            pass
    paths = [m.group(1) for m in (re.match(r'"?(.+?\.exe)', f, re.I) for f in found) if m]
    paths = [p for p in paths if not _FORBIDDEN_BROWSERS.search(p) and Path(p).exists()]
    if not paths:
        raise ToolError("Chrome'u bulamadım. Edge kullanmıyorum, Chrome'u kurarsan sayfaları orada açarım.")
    return min(paths, key=lambda p: "chrome" not in p.lower())


def browse(url: str) -> None:
    if url.startswith("http") and visit(url):
        return
    subprocess.Popen([browser(), url], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


try:    # sonradan yazılan özellikler de webbrowser ile Edge'i açamasın
    webbrowser.register("asistan", None, webbrowser.BackgroundBrowser(browser()), preferred=True)
except ToolError:
    pass


def _opens_in_edge(path: Path) -> bool:
    """Bu dosya türünün Windows'taki varsayılanı Edge mi? (PDF ve HTML'de sık görülür)"""
    size = wintypes.DWORD(520)
    name = ctypes.create_unicode_buffer(size.value)
    ctypes.windll.shlwapi.AssocQueryStringW(0, 2, path.suffix, None, name, ctypes.byref(size))
    return bool(_FORBIDDEN_BROWSERS.search(name.value))


def powershell(command: str, timeout: int = 30) -> tuple[int, str]:
    command = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; $ProgressPreference='SilentlyContinue'; " + command
    encoded = base64.b64encode(command.encode("utf-16-le")).decode()
    try:
        done = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            capture_output=True, timeout=timeout, creationflags=_NO_WINDOW, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise ToolError("Komut çok uzun sürdü, durdurdum.") from None
    return done.returncode, (done.stdout or done.stderr).decode("utf-8", "replace").strip()


def _screen_light(kind: str):
    """Ekran parlaklığının Windows'taki yeri; PowerShell açmadan, doğrudan."""
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    try:
        return next(iter(win32com.client.GetObject("winmgmts:root/WMI").InstancesOf(kind)))
    except (pythoncom.com_error, StopIteration):
        raise ToolError("Bu ekranın parlaklığı yazılımla değişmiyor.") from None


def get_brightness() -> int:
    return int(_screen_light("WmiMonitorBrightness").CurrentBrightness)


def set_brightness(percent: int) -> str:
    percent = max(5, min(100, int(percent)))
    import pythoncom
    try:
        light = _screen_light("WmiMonitorBrightnessMethods")
        order = light.Methods_("WmiSetBrightness").InParameters.SpawnInstance_()
        order.Properties_("Timeout").Value, order.Properties_("Brightness").Value = 1, percent
        light.ExecMethod_("WmiSetBrightness", order)
    except pythoncom.com_error:
        raise ToolError("Bu ekranın parlaklığı yazılımla değişmiyor.") from None
    go_to_tray("birim|ses|volume|guc|battery")
    return f"Parlaklık yüzde {percent}."


# ------------------------------------------------------- uygulama / pencere
SITES = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com", "gmail": "https://mail.google.com",
    "instagram": "https://www.instagram.com", "whatsapp web": "https://web.whatsapp.com", "github": "https://github.com",
    "netflix": "https://www.netflix.com", "twitter": "https://x.com", "haritalar": "https://maps.google.com",
    "twitch": "https://www.twitch.tv", "claude": "https://claude.ai",
}
ALIASES = {
    "not defteri": "notepad.exe", "notepad": "notepad.exe", "hesap makinesi": "calc.exe", "paint": "mspaint.exe",
    "dosya gezgini": "explorer.exe", "dosyalar": "explorer.exe", "gorev yoneticisi": "taskmgr.exe",
    "ayarlar": "ms-settings:", "bluetooth ayarlari": "ms-settings:bluetooth", "wifi ayarlari": "ms-settings:network-wifi",
    "terminal": "wt.exe", "komut istemi": "cmd.exe",
}
PROCESS_ALIASES = {"not defteri": "notepad", "hesap makinesi": "calculatorapp", "tarayici": "chrome", "edge": "msedge",
                   "visual studio code": "code", "vs code": "code", "dosya gezgini": "explorer"}
FOLDERS = {"indirilenler": "Downloads", "masaustu": "Desktop", "belgeler": "Documents", "resimler": "Pictures",
           "muzik": "Music", "muzikler": "Music", "videolar": "Videos"}

_apps: list[tuple[str, str]] = []
_apps_lock = threading.Lock()


def installed_apps() -> list[tuple[str, str]]:
    with _apps_lock:
        if not _apps:
            code, out = powershell("Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress")
            if not code and out:
                items = json.loads(out)
                items = items if isinstance(items, list) else [items]
                _apps.extend((i["Name"], i["AppID"]) for i in items if i.get("Name") and i.get("AppID") and not _FORBIDDEN_BROWSERS.search(i["Name"] + i["AppID"]))
        return list(_apps)


def best_match(name: str, choices: list[str], cutoff: float = 0.72) -> str | None:
    want = fold(name).strip()
    if not want:
        return None
    folded = {}
    for c in choices:
        folded.setdefault(fold(c), c)
    if want in folded:
        return folded[want]
    words = [k for k in folded if re.search(rf"\b{re.escape(want)}", k)]
    if words:
        return folded[min(words, key=len)]
    close = difflib.get_close_matches(want, folded, n=1, cutoff=cutoff)
    return folded[close[0]] if close else None


def special_folder(name: str) -> Path | None:
    sub = FOLDERS.get(fold(name))
    if not sub:
        return None
    # OneDrive klasörleri taşımış olabilir; gerçek yeri Windows'a sor.
    key = {"Downloads": "{374DE290-123F-4565-9164-39C4925E467B}", "Documents": "Personal", "Pictures": "My Pictures",
           "Music": "My Music", "Videos": "My Video"}.get(sub, sub)
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            return Path(os.path.expandvars(winreg.QueryValueEx(k, key)[0]))
    except OSError:
        return Path.home() / sub


ON_DESK = re.compile(r"^masa ?ustu(?:m|n)?(?:de|den|ndeki|mdeki|nde|nden|deki)?\s+")


def _desktop(name: str, loose: bool = False) -> Path | None:
    """Masaüstündeki kısayol. loose: adın bir parçası da yeter ("beka" -> "BEKA Masaüstü"), dosya ve klasör de olur."""
    folders = [special_folder("masaustu"), Path(os.environ["PUBLIC"]) / "Desktop" if os.environ.get("PUBLIC") else None]
    items = {}
    for place in folders:
        for item in sorted(place.iterdir()) if place and place.is_dir() else ():
            link = item.suffix.lower() in (".lnk", ".url")
            label = fold(re.sub(r"\s*\(\d+\)$| - (kısayol|shortcut)$", "", item.stem if link or item.is_file() else item.name, flags=re.I)).strip()
            if label.startswith("jarvis") or not link and (not loose or item.name.startswith(".") or item.suffix.lower() in (".ini", ".exe", ".msi", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".scr", ".com", ".py", ".pyw")):
                continue
            items.setdefault((label, not link), item)
    for want in _name_forms(name):
        hits = [k for k in items if k[0] == want] or loose and [k for k in items if re.search(rf"\b{re.escape(want)}\b", k[0])]
        if hits:
            return items[min(hits, key=lambda k: (k[1], len(k[0])))]
    return None


def _edge_link(item: Path) -> bool:
    """Kısayol Microsoft Edge ile mi açılıyor? Edge hiçbir zaman kullanılmaz."""
    if item.suffix.lower() != ".lnk":
        return False
    try:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        return bool(_FORBIDDEN_BROWSERS.search(win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(item)).TargetPath + item.stem))
    except Exception as e:
        print("Kısayol okunamadı:", type(e).__name__)
        return False


def open_site(address: str) -> str:
    """Gemini'nin "instagram.com" dediği yerin masaüstünde kısayolu varsa o açılır."""
    m = re.fullmatch(r"(?:https?://)?(?:www\.|web\.|open\.)?([\w-]+)\.\w+(?:\.\w+)?/?", address.strip())
    return open_app(m[1]) if m and _desktop(m[1]) else open_url(address)


def open_app(name: str) -> str:
    """Önce masaüstündeki kısayol, sonra kurulu uygulama, en son site."""
    name, asked = re.sub(r"['’`]\w*", "", name).strip(), bool(ON_DESK.match(fold(name)))
    if asked:
        name = " ".join(name.split()[2 if fold(name).startswith("masa ") else 1:])
    forms = _name_forms(name) or [fold(name).strip()]
    item = _desktop(name, loose=asked)
    edge = bool(item and _edge_link(item))
    if item and not edge:
        os.startfile(item)
        return f"{name} açılıyor."
    key = next((f for f in forms if f in ALIASES or f in SITES), SPOKEN.get(fold(name).strip(), fold(name).strip()))
    if key in ("vs code", "vscode", "visual studio"):
        name, key = "Visual Studio Code", "visual studio code"
    if key in ("tarayici", "internet", "edge", "microsoft edge", "internet explorer"):
        subprocess.Popen([browser()])
        return "Chrome açılıyor." if "e" != key[:1] and "mic" != key[:3] else "Edge kullanmıyorum, Chrome'u açıyorum."
    folder = special_folder(re.sub(r"\s*klasoru$", "", key))
    if folder:
        os.startfile(folder)
        return f"{name} klasörünü açtım."
    if key in ALIASES:
        if not tap_icon(name):
            os.startfile(ALIASES[key])
        return f"{name} açılıyor."
    apps = {a: i for a, i in reversed(installed_apps()) if not (edge and fold(a) in forms)}
    match = best_match(key if key in SPOKEN.values() else name, list(apps))
    if match and (key not in SITES or fold(match) == key):
        if not tap_icon(match):
            subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{apps[match]}"])
        return f"{match} açılıyor."
    if key in SITES:
        browse(SITES[key])
        return f"{name} açılıyor."
    item = _desktop(name, loose=True)
    if item and not _edge_link(item):
        os.startfile(item)
        return f"{name} açılıyor."
    raise NotFound(f"{name} adında bir uygulama bulamadım.")


def can_open(name: str) -> bool:
    """Bu adda gerçekten bir uygulama, site ya da klasör var mı?"""
    if ON_DESK.match(fold(name)):
        return bool(_desktop(ON_DESK.sub("", fold(name)), loose=True))
    return bool(_desktop(name)) or any(f in ALIASES or f in SITES or f in FOLDERS or best_match(f, [a for a, _ in installed_apps()], .85) for f in _name_forms(name))


def windows() -> list[tuple[int, str, str]]:
    """Görünür pencereler: (hwnd, başlık, süreç adı). JARVIS'ın kendisi hariç."""
    found = []

    def visit(hwnd, _):
        title = win32gui.GetWindowText(hwnd)
        if not win32gui.IsWindowVisible(hwnd) or not title:
            return
        cloaked = wintypes.DWORD()
        ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
        pid = win32process.GetWindowThreadProcessId(hwnd)[1]
        if cloaked.value or pid == os.getpid() or title == "Program Manager":
            return
        try:
            process = psutil.Process(pid).name().removesuffix(".exe")
        except psutil.Error:
            process = ""
        found.append((hwnd, title, process))

    win32gui.EnumWindows(visit, None)
    return found


# Ses tanımanın yazdığı -> gerçek ad
SPOKEN = {"krom": "chrome", "krome": "chrome", "crome": "chrome", "kroum": "chrome", "google krom": "chrome", "google chrome": "chrome", "vatsap": "whatsapp", "vatsapp": "whatsapp",
          "watsap": "whatsapp", "watsapp": "whatsapp", "whatsap": "whatsapp", "yutup": "youtube", "yutub": "youtube", "youtup": "youtube", "yutube": "youtube", "spotifay": "spotify",
          "sipotifay": "spotify", "ispotifay": "spotify", "insta": "instagram", "diskort": "discord", "diskord": "discord", "stim": "steam", "feysbuk": "facebook", "netfliks": "netflix"}


def _name_forms(name: str) -> list[str]:
    """'hesap makinesini' -> ['hesap makinesini', 'hesap makinesi', ...]: ekli söylenen adların olası kökleri."""
    want = re.sub(r"['’`]\w*", "", fold(name)).strip()
    forms = [want] + [want[:-len(s)] for s in ("ni", "nu", "yi", "yu", "i", "u", "e", "a") if want.endswith(s)]
    return [f for f in dict.fromkeys(SPOKEN.get(f, f) for f in forms) if len(f) > 2]


def _find_windows(name: str, strict: bool = False) -> list[tuple[int, str, str]]:
    """strict: başlıkta geçmesi yetmez, uygulamanın kendi adı olmalı (yanlış pencere kapanmasın)."""
    items = windows()
    for want in _name_forms(name):
        process = PROCESS_ALIASES.get(want, want)
        hits = [w for w in items if fold(w[2]) == process]
        hits = hits or [w for w in items if re.search(rf"\b{re.escape(want)}\b", re.split(r" [-–—] ", fold(w[1]))[-1])]
        if not hits and not strict:
            hits = [w for w in items if re.search(rf"\b{re.escape(want)}", fold(w[1]))]
        if hits:
            return hits
    return []


def close_app(name: str) -> str:
    hits = _find_windows(name, strict=True)
    if not hits:
        raise NotFound(f"Açık bir {name} penceresi bulamadım.")
    for hwnd, *_ in hits:
        go_to(hwnd, "carpi")
        win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)  # kaydedilmemiş iş varsa uygulama kendisi sorar
    return f"{name} kapatılıyor."


def close_tab() -> str:
    """Öndeki pencere ne olursa olsun tarayıcının açık sekmesini kapatır."""
    page = next((w for w in windows() if w[2].lower() in ("chrome", "firefox", "brave", "opera", "vivaldi")), None)
    if page is None:
        raise ToolError("Açık bir tarayıcı göremiyorum.")
    _bring(page[0])
    if win32gui.GetForegroundWindow() != page[0]:
        raise ToolError("Tarayıcıyı öne getiremedim, sekmeyi kapatmadım.")
    hotkey("ctrl+w")
    return "Sekmeyi kapattım."


def _bring(hwnd) -> None:
    if win32gui.IsIconic(hwnd):
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
    _send(_key(0x12), _key(0x12, True))  # Windows, son girdiyi yapan sürece öne getirme izni verir
    try:
        win32gui.SetForegroundWindow(hwnd)
    except win32gui.error:
        raise ToolError("Windows pencereyi öne getirmeme izin vermedi.") from None
    time.sleep(.1)


def focus_window(name: str) -> str:
    hits = _find_windows(name)
    if not hits:
        raise NotFound(f"Açık bir {name} penceresi bulamadım.")
    hwnd = hits[0][0]
    _bring(hwnd)
    go_to(hwnd)
    return f"{name} önde."


def window_action(action: str) -> str:
    hotkey({"masaustu": "win+d", "degistir": "alt+tab"}[action])
    return "Tamam."


# ---------------------------------------------------------------- internet
def open_url(url: str) -> str:
    if not re.match(r"^https?://", url):
        if re.match(r"^[a-z][a-z0-9+.-]*:(?!\d)", url, re.I):
            raise ToolError("Yalnızca web adresi açabilirim.")
        url = "https://" + url
    browse(url)
    return "Sayfayı açtım."


def web_search(query: str) -> str:
    browse("https://www.google.com/search?q=" + urllib.parse.quote_plus(query))
    return f"{query} için arama açtım."


def youtube(query: str, play: bool = True) -> str:
    search = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)
    if play:
        try:
            page = requests.get(search, timeout=8, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "tr"}).text
            found = re.search(r'"videoRenderer":\{"videoId":"([\w-]{11})"', page)
            if found:
                browse("https://www.youtube.com/watch?v=" + found.group(1))
                return f"YouTube'da {query} açılıyor."
        except requests.RequestException:
            pass
    browse(search)
    return f"YouTube'da {query} sonuçlarını açtım."


_WEATHER = {0: "açık", 1: "çoğunlukla açık", 2: "parçalı bulutlu", 3: "kapalı", 45: "sisli", 48: "sisli",
            51: "hafif çiseli", 53: "çiseli", 55: "yoğun çiseli", 61: "hafif yağmurlu", 63: "yağmurlu", 65: "şiddetli yağmurlu",
            71: "hafif karlı", 73: "karlı", 75: "yoğun karlı", 77: "kar taneli", 80: "sağanak yağışlı", 81: "sağanak yağışlı",
            82: "şiddetli sağanak yağışlı", 85: "kar sağanaklı", 86: "kar sağanaklı", 95: "gök gürültülü fırtınalı",
            96: "dolulu fırtınalı", 99: "dolulu fırtınalı"}


_kept: dict = {}


def keep(seconds: float, stale: float = 0):
    """İnternetten gelen cevabı kısa süre saklar; aynı soru hemen cevaplanır. Hata saklanmaz.
    stale: süresi geçen cevap bu kadar saniye daha hemen verilir, yenisi arkada alınır."""
    def wrap(fn):
        @functools.wraps(fn)
        def ask(*args):
            key, now = (fn.__name__, *args), time.monotonic()
            if key in _kept and now - _kept[key][0] < seconds:
                return _kept[key][1]

            def fetch():
                _kept[key] = time.monotonic(), fn(*args)
                return _kept[key][1]

            def quietly():
                try:
                    fetch()
                except Exception as e:
                    print("Arkada yenilenemedi:", type(e).__name__)
            if key in _kept and now - _kept[key][0] < seconds + stale:
                old = _kept[key][1]
                _kept[key] = now - seconds + 30, old        # arkada bir kez sorulsun
                threading.Thread(target=quietly, daemon=True, name="yenile").start()
                return old
            return fetch()
        return ask
    return wrap


def _get_json(url: str, **params):
    """Kısa kopmalarda bir kez daha dener."""
    for attempt in (1, 2):
        try:
            reply = requests.get(url, params=params, timeout=6, headers={"User-Agent": "desktop-assistant/1.0"})
            reply.raise_for_status()
            return reply.json()
        except requests.RequestException:
            if attempt == 2:
                raise


_MET = (("thunder", "gök gürültülü"), ("snow", "karlı"), ("sleet", "karla karışık yağmurlu"), ("rain", "yağmurlu"), ("fog", "sisli"),
        ("partlycloudy", "parçalı bulutlu"), ("cloudy", "kapalı"), ("fair", "çoğunlukla açık"), ("clear", "açık"))


def _weather_backup(place: dict) -> str:
    data = _get_json("https://api.met.no/weatherapi/locationforecast/2.0/compact",
                     lat=round(place["latitude"], 2), lon=round(place["longitude"], 2))["properties"]["timeseries"][0]["data"]
    code = data["next_1_hours"]["summary"]["symbol_code"]
    sky = next((text for key, text in _MET if key in code), "değişken")
    return f"{place['name']} şu an {round(data['instant']['details']['air_temperature'])} derece, {sky}."


city_spot: dict[str, tuple[float, float]] = {}     # son sorulan şehirlerin enlem, boylamı


@keep(86400)
def _place(city: str) -> list:
    return _get_json("https://geocoding-api.open-meteo.com/v1/search", name=city, count=1, language="tr").get("results")


@keep(600, 1800)
def weather(city: str) -> str:
    if not city:
        raise ToolError("Hangi şehir? 'Ankara hava durumu' diyebilir ya da ayarlardan şehrini yazabilirsin.")
    try:
        geo = _place(city)
        if not geo:
            raise ToolError(f"{city} adında bir şehir bulamadım.")
        city_spot[city] = geo[0]["latitude"], geo[0]["longitude"]
        try:
            data = _get_json("https://api.open-meteo.com/v1/forecast", latitude=geo[0]["latitude"], longitude=geo[0]["longitude"],
                             timezone="auto", forecast_days=1, current="temperature_2m,apparent_temperature,weather_code",
                             daily="temperature_2m_max,temperature_2m_min")
        except requests.RequestException:
            return _weather_backup(geo[0])
        now, day = data["current"], data["daily"]
    except (requests.RequestException, KeyError, ValueError):
        raise ToolError("Hava durumuna şu an ulaşamıyorum.") from None
    return (f"{geo[0]['name']} şu an {round(now['temperature_2m'])} derece, {_WEATHER.get(now['weather_code'], 'değişken')}. "
            f"Hissedilen {round(now['apparent_temperature'])}. Bugün en düşük {round(day['temperature_2m_min'][0])}, "
            f"en yüksek {round(day['temperature_2m_max'][0])} derece.")


def news_items(count: int = 20) -> list[tuple[str, str]]:
    """Son dakika haberleri: (başlık, adres)."""
    return (_headlines(dil.now) if dil.foreign() else _headlines())[:count]


@keep(180, 420)
def _headlines(lang="tr") -> list[tuple[str, str]]:
    """Son dakika haberleri: (başlık, adres). Türkçe dışında Google Haberler'in o dildeki başlıkları."""
    try:
        reply = requests.get("https://www.trthaber.com/sondakika.rss" if lang == "tr" else f"https://news.google.com/rss?hl={lang}", timeout=8, headers={"User-Agent": "Mozilla/5.0"})
        reply.raise_for_status()
        items = [((i.findtext("title") or "").strip(), (i.findtext("link") or "").strip())
                 for i in ET.fromstring(reply.content).iter("item")]
    except (requests.RequestException, ET.ParseError):
        raise ToolError("Haberlere şu an ulaşamıyorum.") from None
    items = [(t, link) for t, link in items if t][:40]
    if not items:
        raise ToolError("Haber başlığı bulamadım.")
    return items


def news(count: int = 4) -> str:
    return ("Haber başlıkları: " if dil.foreign() else "TRT Haber'den başlıklar: ") + ". ".join(t.rstrip(".") for t, _ in news_items(count)) + "."


def open_news(number: int) -> str:
    items = news_items()
    if not 1 <= number <= len(items) or not items[number - 1][1]:
        raise ToolError("Bu numarada bir haber yok.")
    open_url(items[number - 1][1])
    return f"Açıyorum: {items[number - 1][0]}"


# ------------------------------------------------------- müzik ve mesaj
def media(action: str) -> str:
    keys = {"oynat": "play", "duraklat": "play", "sonraki": "next", "onceki": "prev"}
    if action not in keys:
        raise ToolError("Oynat, duraklat, sonraki ya da önceki diyebilirsin.")
    hotkey(keys[action])
    return "Tamam."


def spotify(query: str) -> str:
    try:
        os.startfile("spotify:search:" + urllib.parse.quote(query))
    except OSError:
        raise ToolError("Spotify açılamadı, kurulu olmayabilir.") from None
    return f"Spotify'da {query} aramasını açtım, çalmak istediğini seç."


def phone_number(text: str) -> str:
    """'0532 123 45 67' -> '905321234567'"""
    digits = re.sub(r"\D", "", text)
    if digits.startswith("00"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = "90" + digits[1:]
    elif len(digits) == 10 and digits.startswith("5"):
        digits = "90" + digits
    if not 10 <= len(digits) <= 15:
        raise ToolError("Telefon numarası eksik ya da yanlış görünüyor.")
    return digits


def copy_image(image: Image.Image) -> None:
    import win32clipboard
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, "BMP")
    for wait in (.05, .1, .2, .4, 0):       # panoyu o an başka bir program tutuyor olabilir
        try:
            win32clipboard.OpenClipboard()
            break
        except win32clipboard.error:
            if not wait:
                raise ToolError("Pano meşgul, fotoğrafı kopyalayamadım. Bir daha dener misin?") from None
            time.sleep(wait)
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(win32con.CF_DIB, buffer.getvalue()[14:])
    finally:
        win32clipboard.CloseClipboard()


def _front_is(name: str) -> bool:
    hwnd = win32gui.GetForegroundWindow()
    try:
        process = psutil.Process(win32process.GetWindowThreadProcessId(hwnd)[1]).name()
    except (psutil.Error, ValueError):
        process = ""
    # Tarayıcıdaki "WhatsApp" başlıklı bir sekme sayılmaz; Mağaza uygulamaları ortak bir süreçte görünür.
    return name in fold(process) or "applicationframehost" in fold(process) and name in fold(win32gui.GetWindowText(hwnd))


def whatsapp(number: str, message: str, image: Image.Image | None = None) -> str:
    """Sohbeti mesaj yazılı halde açar, varsa fotoğrafı yapıştırır ve gönderir. Çağırmadan önce kullanıcı onayı alınmış olmalı."""
    try:
        os.startfile(f"whatsapp://send?phone={phone_number(number)}&text={urllib.parse.quote(message)}")
    except OSError:
        raise ToolError("WhatsApp açılamadı, bilgisayarda kurulu olmayabilir.") from None
    deadline = time.monotonic() + 15
    while not _front_is("whatsapp") and time.monotonic() < deadline:
        time.sleep(0.3)
    time.sleep(3)  # sohbetin yüklenmesi
    if not _front_is("whatsapp"):
        return "Mesajı WhatsApp'ta hazırladım ama pencere öne gelmedi. Göndermek için Enter'a sen bas."
    if image is not None:
        copy_image(image)
        hotkey("ctrl+v")
        time.sleep(2.5)  # önizleme açılsın
        if not _front_is("whatsapp"):
            return "Fotoğrafı WhatsApp'a yapıştırdım ama pencere öne gelmedi. Göndermek için Enter'a sen bas."
    hotkey("enter")
    return "Mesajı WhatsApp'ta yazıp gönder tuşuna bastım. Gittiğini pencereden kontrol et."


# ------------------------------------------------------------------ sistem
_DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
_MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def time_text() -> str:
    return f"Saat {datetime.now():%H:%M}."


def date_text() -> str:
    n = datetime.now()
    return f"Bugün {n.day} {_MONTHS[n.month - 1]} {n.year}, {_DAYS[n.weekday()]}."


def system_status() -> str:
    battery = psutil.sensors_battery()
    load = psutil.cpu_percent() or psutil.cpu_percent(.1)       # ekrandaki gösterge sürekli ölçüyor, beklemeye gerek yok
    text = (f"İşlemci yüzde {round(load)}, bellek yüzde {round(psutil.virtual_memory().percent)}, "
            f"diskte {round(psutil.disk_usage(os.environ.get('SystemDrive', 'C:') + os.sep).free / 1e9)} gigabayt boş.")
    if battery:
        text += f" Pil yüzde {round(battery.percent)}{', şarjda' if battery.power_plugged else ''}."
    return text


def screenshot_image(area: tuple | None = None) -> Image.Image:
    """area: (sol, üst, sağ, alt); verilmezse ana ekran."""
    with mss.mss() as grabber:
        shot = grabber.grab(area or grabber.monitors[1])
        return Image.frombytes("RGB", shot.size, shot.rgb)


def picture_path(kind: str, ending: str) -> Path:
    folder = (special_folder("resimler") or Path.home()) / "Jarvis"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{kind}-{datetime.now():%Y%m%d-%H%M%S}.{ending}"


def save_screenshot() -> str:
    from .watch import cloak
    path = picture_path("ekran", "png")
    cloak(False)        # kullanıcının istediği görüntüde asistan da görünsün
    time.sleep(0.08)
    screenshot_image().save(path)
    return f"Ekran görüntüsünü Resimler içindeki Jarvis klasörüne kaydettim: {path.name}"


_view = (0, 0, 1920, 1080)  # son gönderilen görüntünün ekrandaki yeri: sol, üst, genişlik, yükseklik


def jpeg_base64(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=80)
    return base64.b64encode(buffer.getvalue()).decode()


def screen_for_model(area: tuple | None = None, mark=None) -> tuple[str, int, int]:
    """Küçültülmüş ekran görüntüsü (base64 JPEG) ve boyutu."""
    global _view
    image = screenshot_image(area)
    scale = max(1.0, image.width / 1280)
    _view = (*(area or (0, 0))[:2], image.width, image.height)
    image = image.resize((round(image.width / scale), round(image.height / scale)), Image.LANCZOS)
    if mark:                                # son tıklanan yer (0-1000)
        from PIL import ImageDraw
        x, y, pen = mark[0] * image.width / 1000, mark[1] * image.height / 1000, ImageDraw.Draw(image)
        for color, wide in (("white", 5), ("magenta", 2)):
            pen.line((x - 11, y - 11, x + 11, y + 11), fill=color, width=wide)
            pen.line((x - 11, y + 11, x + 11, y - 11), fill=color, width=wide)
    return jpeg_base64(image), image.width, image.height


def click_at(x: int, y: int, button: str = "left", double: bool = False) -> str:
    """x, y: son görüntüde 0-1000 arası (Gemini yerleri bu ölçekte verir)."""
    if not (0 <= x <= 1000 and 0 <= y <= 1000):
        raise ToolError("Koordinatlar 0 ile 1000 arasında olmalı.")
    left, top, width, height = _view
    mouse.glide(left + x / 1000 * (width - 1), top + y / 1000 * (height - 1))
    for _ in range(2 if double else 1):
        mouse.click("right" if button == "right" else "left")
    return "Tıkladım."


def _spot(x, y) -> tuple[float, float]:
    """Son görüntüdeki 0-1000 noktasının ekrandaki yeri."""
    if not (0 <= x <= 1000 and 0 <= y <= 1000):
        raise ToolError("Koordinatlar 0 ile 1000 arasında olmalı.")
    left, top, width, height = _view
    return left + x / 1000 * (width - 1), top + y / 1000 * (height - 1)


def drag(x1, y1, x2, y2, button: str = "left") -> str:
    """Basılı tutup götürür, bırakmadan önce hedefte biraz bekler (dosya taşıma, kaydırıcı, seçim)."""
    (ax, ay), (bx, by) = _spot(x1, y1), _spot(x2, y2)
    mouse.glide(ax, ay)
    mouse.trace([(ax, ay), (bx, by), (bx + 2, by), (bx, by), (bx, by)], button, pace=14)
    return "Sürükledim."


def scribble(lines: str) -> str:
    """"x,y x,y x,y; x,y x,y": her noktalı virgül arası, fare kaldırılmadan çekilen bir çizgidir (0-1000)."""
    paths = [[_spot(float(x), float(y)) for x, y in re.findall(r"(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)", part)] for part in lines.split(";")]
    paths = [p for p in paths if p][:200]
    if not paths:
        raise ToolError("Çizilecek nokta yok.")
    for path in paths:
        mouse.trace(path if len(path) > 1 else path * 2)
    return f"{len(paths)} çizgi çizdim."


def hover(x, y) -> str:
    mouse.glide(*_spot(x, y))
    return "Fareyi götürdüm."


def lock_pc() -> str:
    ctypes.windll.user32.LockWorkStation()
    return "Bilgisayarı kilitledim."


def power(action: str) -> str:
    if action == "iptal":
        done = subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=_NO_WINDOW)
        return "Kapatmayı iptal ettim." if done.returncode == 0 else "Bekleyen bir kapatma yok."
    if action == "uyku":
        threading.Timer(2, lambda: win32api.SetSystemPowerState(True, False)).start()
        return "Uyku moduna geçiyorum."
    subprocess.run(["shutdown", {"kapat": "/s", "yeniden": "/r"}[action], "/t", "20"], creationflags=_NO_WINDOW)
    return "20 saniye içinde " + ("kapanıyor" if action == "kapat" else "yeniden başlıyor") + ". Vazgeçersen 'kapatmayı iptal et' de."


def find_files(query: str, limit: int = 10) -> list[Path]:
    """Kullanıcı klasörlerinde ada göre arar; en fazla 6 saniye sürer."""
    want, hits, deadline = fold(query).split(), [], time.monotonic() + 6
    roots = {special_folder(n) for n in ("masaustu", "belgeler", "indirilenler", "resimler", "muzik", "videolar")}
    for root in filter(None, roots):
        for folder, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith((".", "$")) and d not in ("node_modules", "__pycache__")]
            for name in files + dirs:
                if all(w in fold(name) for w in want):
                    hits.append(Path(folder) / name)
                    if len(hits) >= limit:
                        return hits
            if time.monotonic() > deadline:
                return hits
    return hits


RISKY_TYPES = {".exe", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".msi", ".scr", ".lnk", ".reg", ".hta", ".wsf", ".com", ".jar"}


def open_path(path: str) -> str:
    target = Path(path)
    if str(path).startswith(("\\\\", "//")) or not target.exists():
        raise ToolError("Bu dosyayı bulamadım.")
    if target.suffix.lower() in RISKY_TYPES:
        raise ToolError("Program dosyalarını bu yolla açmıyorum.")
    if target.is_file() and _opens_in_edge(target):
        browse(target.resolve().as_uri())
    else:
        os.startfile(target)
    return f"{target.name} açılıyor."


class Timers:
    """Hatırlatmalar ve gecikmeli komutlar. Kasada durur: uygulama kapanıp açılsa da, bilgisayar uyusa da kaybolmaz."""
    LATE = 120      # saniye; vakti bundan çok geçmiş komut artık yapılmaz, yalnızca söylenir

    def __init__(self, on_fire, on_do=None, vault=None):
        self.on_fire, self.on_do, self.vault = on_fire, on_do, vault
        self._items: list[dict] = []
        self._bell = threading.Condition()
        self._thread = None

    def _save(self):
        if self.vault:
            self.vault.set("zamanlayicilar", self._items)

    def _wake(self):
        if self._items and not self._thread:
            self._thread = threading.Thread(target=self._run, daemon=True, name="zamanlayici")
            self._thread.start()
        self._bell.notify_all()

    def add(self, seconds: float, message: str, do: bool = False) -> None:
        """do: süre dolunca söylenmez, komut olarak yapılır."""
        with self._bell:
            self._items.append({"mesaj": message, "an": time.time() + seconds, "toplam": seconds, "yap": bool(do)})
            self._save()
            self._wake()

    def restore(self) -> None:
        """Önceki açılıştan kalanları sürdürür."""
        with self._bell:
            self._items = [*self.vault.get("zamanlayicilar"), *self._items]
            self._wake()

    def _run(self):
        while True:
            with self._bell:
                now = time.time()
                due = [i for i in self._items if i["an"] <= now]
                if due:
                    self._items = [i for i in self._items if i["an"] > now]
                    self._save()
                elif not self._items:
                    self._thread = None
                    return
                else:       # duvar saatine bakılır: uykuda geçen süre de sayılır
                    self._bell.wait(min(5.0, min(i["an"] for i in self._items) - now))
            for i in due:
                late = now - i["an"] > self.LATE
                try:
                    if i["yap"] and self.on_do and not late:
                        self.on_do(i["mesaj"])
                    elif i["yap"]:
                        self.on_fire(f"{i['mesaj']}. Vakti geçtiği için yapmadım.")
                    else:
                        self.on_fire(i["mesaj"].rstrip(".") + ". Sen yokken süresi doldu." if late else i["mesaj"])
                except Exception as e:
                    print("Hatırlatma söylenemedi:", type(e).__name__, e)

    def next(self) -> tuple[float, float, str] | None:
        """Sıradaki zamanlayıcı: (kalan saniye, toplam, mesaj)."""
        with self._bell:
            first = min(self._items, key=lambda i: i["an"], default=None)
        return first and (max(0.0, first["an"] - time.time()), first["toplam"], first["mesaj"])

    def cancel_all(self) -> int:
        with self._bell:
            count, self._items = len(self._items), []
            self._save()
            self._wake()
        return count

    def stop(self) -> None:
        """Uygulama kapanıyor: kayıtlar kasada kalır."""
        with self._bell:
            self._items = []
            self._wake()
