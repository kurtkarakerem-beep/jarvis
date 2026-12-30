"""Mac katmanı (yalnız macOS'ta yüklenir): Windows'a özgü parçaların Mac karşılıkları.

install() Windows kitaplıklarının yerine geçer; adapt() bilgisayarı yöneten işlevleri Mac'e göre değiştirir.
Mac'te karşılığı olmayan iş sessizce yapılmış sayılmaz: "Mac'te henüz yok" der.
"""
from __future__ import annotations

import ctypes
import importlib.abc
import importlib.machinery
import os
import plistlib
import re
import subprocess
import sys
import tempfile
import threading
import time
import types
import urllib.parse
from pathlib import Path

FAKE = {"win32api", "win32con", "win32gui", "win32process", "win32ui", "win32crypt", "win32clipboard", "win32event", "win32com", "win32print",
        "pythoncom", "pywintypes", "comtypes", "pycaw", "winreg", "winsound", "msvcrt"}
QUIET = {"CoInitialize", "CoInitializeEx", "CoUninitialize"}


def run(*args, text=None, timeout=15) -> str:
    """Mac komutunu çalıştırır, çıktısını verir. Hata olursa ToolError."""
    from .tools import ToolError
    try:
        done = subprocess.run(args, input=text, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        raise ToolError("Mac bu işi yapamadı.") from None
    if done.returncode:
        raise ToolError("Mac bu işe izin vermedi ya da yapamadı.")
    return done.stdout.strip()


def script(line: str) -> str:
    return run("osascript", "-e", line)


def absent(name):
    def call(*_, **__):
        from .tools import ToolError
        raise ToolError("Bu özellik Mac'te henüz yok.")
    call.__name__ = name
    return call


# ------------------------------------------------------------ pencereler (Quartz)
class Error(Exception):
    pass


def _list() -> list[dict]:
    """Ekrandaki pencereler, önden arkaya: {no, pid, uygulama, başlık, yer}."""
    import Quartz as Q
    found = Q.CGWindowListCopyWindowInfo(Q.kCGWindowListOptionOnScreenOnly | Q.kCGWindowListExcludeDesktopElements, Q.kCGNullWindowID) or []
    out = []
    for w in found:
        if w.get("kCGWindowLayer", 0) == 0:
            b = w["kCGWindowBounds"]
            l, t = round(b["X"]), round(b["Y"])
            out.append({"no": int(w["kCGWindowNumber"]), "pid": int(w["kCGWindowOwnerPID"]), "app": str(w.get("kCGWindowOwnerName") or ""),
                        "title": str(w.get("kCGWindowName") or ""), "rect": (l, t, l + round(b["Width"]), t + round(b["Height"]))})
    return out


def _one(no) -> dict:
    return next((w for w in _list() if w["no"] == no), {"no": 0, "pid": 0, "app": "", "title": "", "rect": (0, 0, 0, 0)})


def front_pid() -> int:
    from AppKit import NSWorkspace
    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    return int(app.processIdentifier()) if app else 0


def _front() -> int:
    pid = front_pid()
    return next((w["no"] for w in _list() if w["pid"] == pid), 0)


def _app(no):
    from AppKit import NSRunningApplication
    app = NSRunningApplication.runningApplicationWithProcessIdentifier_(_one(no)["pid"])
    if app is None:
        raise Error("pencere yok")
    return app


def _under(spot) -> int:
    x, y = spot
    return next((w["no"] for w in _list() if w["rect"][0] <= x < w["rect"][2] and w["rect"][1] <= y < w["rect"][3]), 0)


def _each(visit, extra):
    for w in _list():
        visit(w["no"], extra)


def _close(no, message, *_):
    if message != 16:
        absent("PostMessage")()
    _app(no).terminate()          # kaydedilmemiş iş varsa uygulama kendisi sorar


def _displays() -> list[dict]:
    import Quartz as Q
    main, out = Q.CGMainDisplayID(), []
    for display in Q.CGGetActiveDisplayList(16, None, None)[1]:
        b = Q.CGDisplayBounds(display)
        l, t, r, d = round(b.origin.x), round(b.origin.y), round(b.origin.x + b.size.width), round(b.origin.y + b.size.height)
        out.append({"Monitor": (l, t, r, d), "Work": (l, t + 25, r, d), "Flags": int(display == main)})
    return out


def cursor() -> tuple[int, int]:
    import Quartz as Q
    spot = Q.CGEventGetLocation(Q.CGEventCreate(None))
    return round(spot.x), round(spot.y)


# ------------------------------------------------------------ kasa (Anahtar Zinciri)
_cipher = None


def cipher():
    """Kasanın anahtarı Mac'in Anahtar Zinciri'nde durur; dosya onsuz açılmaz."""
    global _cipher
    if _cipher is None:
        import keyring
        from cryptography.fernet import Fernet
        key = keyring.get_password("Jarvis", "kasa")
        if not key:
            key = Fernet.generate_key().decode()
            keyring.set_password("Jarvis", "kasa", key)
        _cipher = Fernet(key.encode())
    return _cipher


REAL = {
    "win32gui": lambda: dict(
        error=Error, GetForegroundWindow=_front, GetWindowText=lambda no: _one(no)["title"] or _one(no)["app"], GetWindowRect=lambda no: _one(no)["rect"],
        IsWindowVisible=lambda no: bool(_one(no)["no"]), IsWindow=lambda no: bool(_one(no)["no"]), IsIconic=lambda no: False, GetAncestor=lambda no, _: no,
        GetWindowLong=lambda no, _: 0, GetClassName=lambda no: "", WindowFromPoint=_under, EnumWindows=_each, ShowWindow=lambda no, _: None,
        SetForegroundWindow=lambda no: _app(no).activateWithOptions_(2), PostMessage=_close),
    "win32process": lambda: dict(GetWindowThreadProcessId=lambda no: (0, _one(no)["pid"])),
    "win32api": lambda: dict(GetCursorPos=cursor, EnumDisplayMonitors=lambda *_: [(m, None, m["Monitor"]) for m in _displays()], GetMonitorInfo=lambda m: m),
    "win32con": lambda: dict(WM_CLOSE=16),
    "win32crypt": lambda: dict(CryptProtectData=lambda raw, *_: cipher().encrypt(raw), CryptUnprotectData=lambda data, *_: ("Jarvis", cipher().decrypt(data))),
    "winreg": lambda: dict(OpenKey=_no_key, HKEY_CURRENT_USER=1, HKEY_LOCAL_MACHINE=2),
    "comtypes": lambda: dict(IUnknown=object, GUID=lambda words="": words, COMMETHOD=lambda *a, **k: None),
}


def _no_key(*_):
    raise FileNotFoundError("Mac'te kayıt defteri yok")


class Stub(types.ModuleType):
    """Windows kitaplığının yerine geçer: sabitler 0'dır, karşılığı olmayan işlev "Mac'te henüz yok" der."""
    __path__: list = []

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        if name in ("error", "com_error"):
            return Error
        if name in QUIET:
            return lambda *_: None
        return 0 if name.isupper() else absent(name)


class Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        return importlib.machinery.ModuleSpec(name, self, is_package=True) if name.split(".")[0] in FAKE else None

    def create_module(self, spec):
        module = Stub(spec.name)
        module.__dict__.update(REAL.get(spec.name, dict)())
        return module

    def exec_module(self, module):
        pass


class Library:
    """user32 gibi bir Windows kitaplığı: yalnız görünüşe ait çağrılar buradan geçer, hepsi 0 döner."""

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        call = types.FunctionType((lambda *_, **__: 0).__code__, {}, name)
        setattr(self, name, call)
        return call


class Libraries:
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        setattr(self, name, Library())
        return self.__dict__[name]


def install() -> None:
    if any(isinstance(f, Finder) for f in sys.meta_path):
        return
    sys.meta_path.insert(0, Finder())
    ctypes.windll = ctypes.oledll = Libraries()
    ctypes.WinDLL = lambda *_, **__: Library()
    ctypes.HRESULT = ctypes.c_long
    ctypes.WINFUNCTYPE = ctypes.CFUNCTYPE
    ctypes.get_last_error = lambda: 0
    subprocess.CREATE_NO_WINDOW = 0
    os.startfile = open_any
    os.environ.setdefault("SystemDrive", "")
    os.environ.setdefault("OPENCV_AVFOUNDATION_SKIP_AUTH", "1")        # kamera iznini ask_access ister


def open_any(target, *_) -> None:
    done = subprocess.run(["open", str(target)], capture_output=True, timeout=15)
    if done.returncode:
        raise OSError("açılamadı")


# ------------------------------------------------------------ klavye ve fare
KEYS = {**dict(zip("ASDFHGZXCV", range(10))), "B": 11, "Q": 12, "W": 13, "E": 14, "R": 15, "Y": 16, "T": 17, "1": 18, "2": 19, "3": 20, "4": 21, "6": 22,
        "5": 23, "9": 25, "7": 26, "8": 28, "0": 29, "O": 31, "U": 32, "I": 34, "P": 35, "L": 37, "J": 38, "K": 40, "N": 45, "M": 46}
CODES = {**{ord(k): v for k, v in KEYS.items()}, 0x0D: 36, 0x09: 48, 0x20: 49, 0x08: 51, 0x1B: 53, 0x2E: 117, 0x24: 115, 0x23: 119, 0x21: 116, 0x22: 121,
         0x25: 123, 0x27: 124, 0x28: 125, 0x26: 126, 0x10: 56, 0x12: 58, 0x11: 55, 0x5B: 55,
         **{0x70 + i: code for i, code in enumerate((122, 120, 99, 118, 96, 97, 98, 100, 101, 109, 103, 111))}}
HELD = {0x10: 1 << 17, 0x12: 1 << 19, 0x11: 1 << 20, 0x5B: 1 << 20}       # Windows'taki Ctrl kısayolları Mac'te Command ile yapılır
MEDIA = {0xB3: 16, 0xB0: 17, 0xB1: 18}
COMBOS = {"alt+tab": "win+tab", "alt+f4": "win+w", "win+l": None, "win+d": None}


class Hands:
    """tools._send yerine: Windows tuş ve fare olaylarını Mac olaylarına çevirir."""

    def __init__(self):
        self.flags, self.down, self.last, self.count = 0, None, (0.0, (0, 0), 0), 1

    @staticmethod
    def allowed():
        import Quartz as Q
        if not Q.CGPreflightPostEventAccess():
            Q.CGRequestPostEventAccess()
            from .tools import ToolError
            raise ToolError("Mac'te izin gerekiyor: Sistem Ayarları, Gizlilik ve Güvenlik, Erişilebilirlik bölümünde Jarvis'i aç.")

    def __call__(self, *inputs):
        self.allowed()
        for event in inputs:
            self.key(event.ki) if event.type == 1 else self.mouse(event.mi)

    def post(self, event):
        import Quartz as Q
        Q.CGEventPost(Q.kCGHIDEventTap, event)

    def key(self, k):
        import Quartz as Q
        up = bool(k.dwFlags & 2)
        if k.dwFlags & 4:                      # harfin kendisi: klavye düzeninden bağımsız
            event = Q.CGEventCreateKeyboardEvent(None, 0, not up)
            letter = chr(k.wScan)
            Q.CGEventKeyboardSetUnicodeString(event, len(letter), letter)
            Q.CGEventSetFlags(event, 0)
            return self.post(event)
        if k.wVk in MEDIA:
            from AppKit import NSEvent
            state = 0xB if up else 0xA
            event = NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
                14, (0, 0), state << 8, 0, 0, None, 8, MEDIA[k.wVk] << 16 | state << 8, -1)
            return self.post(event.CGEvent())
        if k.wVk not in CODES:
            return absent("tuş")()
        if k.wVk in HELD:
            self.flags = self.flags & ~HELD[k.wVk] if up else self.flags | HELD[k.wVk]
        event = Q.CGEventCreateKeyboardEvent(None, CODES[k.wVk], not up)
        Q.CGEventSetFlags(event, self.flags)
        self.post(event)

    def move(self, x, y, dx=0, dy=0):
        import Quartz as Q
        self.allowed()
        kind, button = {None: (Q.kCGEventMouseMoved, 0), "left": (Q.kCGEventLeftMouseDragged, 0), "right": (Q.kCGEventRightMouseDragged, 1)}[self.down]
        event = Q.CGEventCreateMouseEvent(None, kind, (x, y), button)
        if dx or dy:
            Q.CGEventSetIntegerValueField(event, Q.kCGMouseEventDeltaX, int(dx))
            Q.CGEventSetIntegerValueField(event, Q.kCGMouseEventDeltaY, int(dy))
        self.post(event)

    def mouse(self, m):
        import Quartz as Q
        flags, spot = m.dwFlags, cursor()
        if flags & 0x0800:
            turn = ctypes.c_int32(m.mouseData & 0xFFFFFFFF).value
            return self.post(Q.CGEventCreateScrollWheelEvent(None, Q.kCGScrollEventUnitPixel, 1, round(turn * .5)))
        if flags & 1:
            return self.move(spot[0] + m.dx, spot[1] + m.dy, m.dx, m.dy)
        button = "left" if flags & 6 else "right"
        press = bool(flags & 0x0A)
        if press:
            at, where, which = self.last
            again = time.monotonic() - at < .45 and where == spot and which == button
            self.count, self.last = self.count + 1 if again else 1, (time.monotonic(), spot, button)
        kind = {("left", True): Q.kCGEventLeftMouseDown, ("left", False): Q.kCGEventLeftMouseUp,
                ("right", True): Q.kCGEventRightMouseDown, ("right", False): Q.kCGEventRightMouseUp}[button, press]
        event = Q.CGEventCreateMouseEvent(None, kind, spot, 0 if button == "left" else 1)
        Q.CGEventSetIntegerValueField(event, Q.kCGMouseEventClickState, self.count)
        self.down = button if press else None
        self.post(event)


hands = Hands()


# ------------------------------------------------------------ ses, uygulama, güç
class Level:
    """Windows'taki ses ayarı nesnesinin Mac karşılığı. kind: "output" (hoparlör) ya da "input" (mikrofon)."""

    def __init__(self, kind):
        self.kind = kind

    def GetMasterVolumeLevelScalar(self):
        words = script(f"{self.kind} volume of (get volume settings)")
        if not words.isdigit():
            from .tools import ToolError
            raise ToolError("Bu aygıtın ses düzeyi Mac'ten değişmiyor.")
        return int(words) / 100

    def SetMasterVolumeLevelScalar(self, value, _=None):
        script(f"set volume {self.kind} volume {round(value * 100)}")

    def GetMute(self):
        return int(self.kind == "output" and script("output muted of (get volume settings)") == "true")

    def SetMute(self, on, _=None):
        if self.kind == "output":
            script(f"set volume output muted {'true' if on else 'false'}")


PLACES = (Path("/Applications"), Path("/System/Applications"), Path("/System/Applications/Utilities"), Path.home() / "Applications")
ALIASES = {"not defteri": "/System/Applications/TextEdit.app", "notepad": "/System/Applications/TextEdit.app", "hesap makinesi": "/System/Applications/Calculator.app",
           "dosya gezgini": "/System/Library/CoreServices/Finder.app", "dosyalar": "/System/Library/CoreServices/Finder.app",
           "gorev yoneticisi": "/System/Applications/Utilities/Activity Monitor.app", "ayarlar": "/System/Applications/System Settings.app",
           "terminal": "/System/Applications/Utilities/Terminal.app"}
PROCESSES = {"not defteri": "textedit", "hesap makinesi": "calculator", "tarayici": "google chrome", "chrome": "google chrome", "dosya gezgini": "finder",
             "visual studio code": "code", "vs code": "code"}


def browser_app() -> str:
    from .tools import ToolError
    for name in ("Google Chrome", "Safari", "Firefox"):
        if any((place / f"{name}.app").exists() for place in PLACES):
            return name
    raise ToolError("Tarayıcı bulamadım.")


def _tools(t) -> dict:
    """tools.py'deki işlevlerin Mac karşılıkları."""
    ToolError, plain, pending = t.ToolError, t.hotkey, []

    def hotkey(combo):
        key = re.sub(r"[+\s]+", "+", t.fold(combo).strip())
        if key in COMBOS and COMBOS[key] is None:
            raise ToolError("Bu kısayolun Mac'te karşılığı yok.")
        plain(COMBOS.get(key, combo))
        return f"{combo} tuşuna bastım."

    def browse(url):
        run("open", "-a", browser_app(), url)

    def installed_apps():
        with t._apps_lock:
            if not t._apps:
                t._apps.extend((p.stem, str(p)) for place in PLACES if place.exists() for p in sorted(place.glob("*.app")) if not t._FORBIDDEN_BROWSERS.search(p.stem))
            return list(t._apps)

    def open_app(name):
        key = t.fold(name).strip()
        if key in ("tarayici", "internet", "edge", "microsoft edge"):
            run("open", "-a", browser_app())
            return f"{browser_app()} açılıyor."
        folder = t.special_folder(re.sub(r"\s*klasoru$", "", key))
        if folder:
            run("open", str(folder))
            return f"{name} klasörünü açtım."
        apps = dict(reversed(installed_apps()))
        match = t.best_match(name, list(apps))
        path = ALIASES.get(key) or (apps[match] if match and (key not in t.SITES or t.fold(match) == key) else None)
        if path:
            run("open", path)
        elif key in t.SITES:
            browse(t.SITES[key])
        else:
            raise t.NotFound(f"{name} adında bir uygulama bulamadım.")
        return f"{name} açılıyor."

    def windows():
        return [(w["no"], w["title"] or w["app"], w["app"]) for w in _list() if w["pid"] != os.getpid() and w["rect"][2] - w["rect"][0] > 60]

    def focus_window(name):
        hits = t._find_windows(name)
        if not hits:
            raise t.NotFound(f"Açık bir {name} penceresi bulamadım.")
        _app(hits[0][0]).activateWithOptions_(2)
        return f"{name} önde."

    def front_is(name):
        return name in t.fold(_one(_front())["app"])

    def screenshot_image(area=None):
        import Quartz as Q
        if not Q.CGPreflightScreenCaptureAccess():
            Q.CGRequestScreenCaptureAccess()
            raise ToolError("Mac'te izin gerekiyor: Sistem Ayarları, Gizlilik ve Güvenlik, Ekran Kaydı bölümünde Jarvis'i aç, sonra beni yeniden başlat.")
        with t.mss.mss() as grabber:
            box = grabber.monitors[1]
            area = area or (box["left"], box["top"], box["left"] + box["width"], box["top"] + box["height"])
            shot = grabber.grab(tuple(area))
            image, size = t.Image.frombytes("RGB", shot.size, shot.rgb), (area[2] - area[0], area[3] - area[1])
            return image if image.size == size else image.resize(size)        # Retina: fare noktalarıyla aynı ölçek

    def copy_image(image):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "resim.png"
            image.convert("RGB").save(path)
            script(f'set the clipboard to (read (POSIX file "{path}") as «class PNGf»)')

    def lock_pc():
        import Quartz as Q
        hands.allowed()
        for down in (True, False):             # Control + Command + Q
            event = Q.CGEventCreateKeyboardEvent(None, KEYS["Q"], down)
            Q.CGEventSetFlags(event, 1 << 18 | 1 << 20)
            hands.post(event)
        return "Bilgisayarı kilitledim."

    def power(action):
        if action == "iptal":
            waiting = [p for p in pending if p.is_alive()]
            for timer in waiting:
                timer.cancel()
            pending.clear()
            return "Kapatmayı iptal ettim." if waiting else "Bekleyen bir kapatma yok."
        if action == "uyku":
            threading.Timer(2, run, ("pmset", "sleepnow")).start()
            return "Uyku moduna geçiyorum."
        timer = threading.Timer(20, script, (f'tell application "System Events" to {"shut down" if action == "kapat" else "restart"}',))
        pending.append(timer)
        timer.start()
        return "20 saniye içinde " + ("kapanıyor" if action == "kapat" else "yeniden başlıyor") + ". Vazgeçersen 'kapatmayı iptal et' de."

    return dict(hotkey=hotkey, browse=browse, browser=browser_app, installed_apps=installed_apps, open_app=open_app, windows=windows, focus_window=focus_window,
                _front_is=front_is, screenshot_image=screenshot_image, copy_image=copy_image, lock_pc=lock_pc, power=power, _send=hands,
                _endpoint=lambda: Level("output"), _mic_endpoint=lambda: Level("input"), _opens_in_edge=lambda path: False,
                get_brightness=absent("parlaklık"), set_brightness=absent("parlaklık"), powershell=absent("powershell"))


# ------------------------------------------------------------ açılış: uygulama paketi, uyandırma
APP = Path.home() / "Applications" / "Jarvis.app"
AGENT = Path.home() / "Library" / "LaunchAgents" / "jarvis.uyandirma.plist"
WHY = {"NSMicrophoneUsageDescription": "Jarvis seni duymak için mikrofonu kullanır.", "NSCameraUsageDescription": "Jarvis el hareketlerini ve yüzünü görmek için kamerayı kullanır.",
       "NSAppleEventsUsageDescription": "Jarvis istediğin işleri yapmak için öteki uygulamaları yönetir."}


def make_app(root: Path, app: Path = APP) -> Path:
    """Jarvis.app: çift tıklanınca Jarvis'i açar, izinleri Mac'e doğru adla sordurur."""
    from .about import VERSION
    inside = app / "Contents"
    (inside / "MacOS").mkdir(parents=True, exist_ok=True)
    (inside / "Resources").mkdir(exist_ok=True)
    icon = inside / "Resources" / "jarvis.icns"
    try:
        from PIL import Image
        with Image.open(root / "jarvis" / "jarvis.ico") as image:
            image.convert("RGBA").resize((512, 512)).save(icon)
    except (OSError, ValueError) as e:
        print("Simge yapılamadı:", type(e).__name__)
    (inside / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleName": "Jarvis", "CFBundleDisplayName": "Jarvis", "CFBundleIdentifier": "tr.jarvis.masaustu", "CFBundleExecutable": "Jarvis",
        "CFBundleIconFile": "jarvis", "CFBundlePackageType": "APPL", "CFBundleShortVersionString": VERSION, "NSHighResolutionCapable": True, **WHY}))
    quote = lambda path: "'" + str(path).replace("'", "'\\''") + "'"
    from .store import DATA
    start = inside / "MacOS" / "Jarvis"
    start.write_text(f"#!/bin/bash\ncd {quote(root)} || exit 1\nmkdir -p {quote(DATA)}\n[ $# -eq 0 ] && set -- main.py\n"
                     f"exec {quote(sys.executable)} \"$@\" >> {quote(DATA / 'hata.log')} 2>&1\n", "utf-8", newline="\n")
    start.chmod(0o755)
    return app


_locks: dict = {}


def _lock_file(name) -> Path:
    from .store import DATA
    DATA.mkdir(parents=True, exist_ok=True)
    return DATA / f"{name}.kilit"


def claim(name):
    import fcntl
    file = open(_lock_file(name), "w")
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        file.close()
        return None
    _locks[name] = file
    return file


def held(name) -> bool:
    import fcntl
    if name in _locks:
        return True
    with open(_lock_file(name), "w") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return False
        except OSError:
            return True


def _uyan(u) -> dict:
    def link(folder, name, words=(), note=""):
        app = make_app(u.ROOT)
        spot = Path.home() / "Desktop" / "Jarvis"
        if folder == "Desktop" and not spot.exists() and not spot.is_symlink():
            spot.symlink_to(app)
        return app

    def keep(on):
        if not on:
            AGENT.unlink(missing_ok=True)
            return
        app = make_app(u.ROOT)
        AGENT.parent.mkdir(parents=True, exist_ok=True)
        AGENT.write_bytes(plistlib.dumps({"Label": "jarvis.uyandirma", "RunAtLoad": True, "ProgramArguments": [str(app / "Contents/MacOS/Jarvis"), "-m", "jarvis.uyan"]}))
        if not u.held(u.WAITING):
            u.run_quiet(u.command("-m", "jarvis.uyan"))

    return dict(link=link, keep=keep, startup=lambda: AGENT, claim=claim, held=held, command=lambda *extra: [sys.executable, *extra],
                run_quiet=lambda args: subprocess.Popen(args, cwd=u.ROOT, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))


# ------------------------------------------------------------ öteki parçalar
def screen_locked() -> bool:
    import Quartz as Q
    return bool((Q.CGSessionCopyCurrentDictionary() or {}).get("CGSSessionScreenIsLocked"))


def say(self, text, generation):
    """Doğal ses gelmezse Mac'in kendi Türkçe sesi (Yelda)."""
    voices = run("say", "-v", "?")
    turkish = next((line.split()[0] for line in voices.splitlines() if "tr_TR" in line), None)
    speaking = subprocess.Popen(["say", *(["-v", turkish] if turkish else []), "-f", "-"], stdin=subprocess.PIPE)
    speaking.stdin.write(text.encode())
    speaking.stdin.close()
    while speaking.poll() is None:
        if generation != self._generation:
            speaking.terminate()
            return
        self.on_level(.45)
        time.sleep(.08)


NOTE = "\n\nBu bilgisayar bir Mac (macOS). Windows'a özgü ayar, tuş ya da PowerShell önerme; kısayollar Command ile yapılır."


def ask_access() -> None:
    """Kamera iznini ister. Mikrofon ve ekran izni ilk kullanımda sorulur."""
    try:
        from AVFoundation import AVCaptureDevice, AVMediaTypeVideo
        if AVCaptureDevice.authorizationStatusForMediaType_(AVMediaTypeVideo) == 0:
            AVCaptureDevice.requestAccessForMediaType_completionHandler_(AVMediaTypeVideo, lambda ok: None)
    except Exception as e:
        print("Kamera izni istenemedi:", type(e).__name__)


def dress() -> None:
    """Windows yazı tiplerinin Mac karşılıkları."""
    from PyQt6.QtGui import QFont
    for name, others in (("Bahnschrift", ["DIN Alternate", "Avenir Next Condensed"]), ("Segoe UI Variable Text", ["Helvetica Neue"]),
                         ("Segoe UI", ["Helvetica Neue"]), ("Consolas", ["Menlo"])):
        QFont.insertSubstitutions(name, others)


def swap(module, changes: dict) -> None:
    """İşlevi değiştirir; onu adıyla almış öteki Jarvis dosyalarında da yenisini koyar."""
    for name, new in changes.items():
        old = getattr(module, name)
        setattr(module, name, new)
        for other in [m for n, m in list(sys.modules.items()) if n.startswith("jarvis.") and m is not module]:
            for key, value in list(vars(other).items()):
                if value is old and callable(old):
                    setattr(other, key, new)


_ready = False


def adapt() -> None:
    global _ready
    if _ready:
        return
    _ready = True
    from . import brain, control, core, droid, guard, guardian, loopback, phone, radar, tools, uyan, voice, watch
    tools.ALIASES.clear()
    tools.ALIASES.update(ALIASES)
    tools.PROCESS_ALIASES.update(PROCESSES)
    tools.RISKY_TYPES |= {".app", ".command", ".sh", ".pkg", ".dmg", ".scpt", ".workflow"}
    swap(tools, _tools(tools))
    tools.Mouse.move = staticmethod(lambda x, y: hands.move(int(x), int(y)))
    tools.Mouse.slide = staticmethod(lambda x, y: hands.move(x, y))
    tools.Mouse.where = staticmethod(cursor)
    swap(uyan, _uyan(uyan))
    swap(watch, dict(cloak=lambda on: True))                     # Mac'te Jarvis'in penceresi ekran görüntüsünde de görünür
    swap(guardian, dict(windows_locked=screen_locked))
    swap(guard, dict(protection=lambda: (None, None)))
    swap(phone, dict(public_network=lambda: False))
    swap(control, dict(show_hands=lambda: None))
    voice.Speaker._windows_voice = say
    loopback.Loopback.start = lambda self: None                  # Mac öteki programların sesini vermez
    droid.Droid.start = lambda self: None

    def no_radar(self):
        self.trouble = "Radar Mac'te henüz yok"
    radar.Radar.start = no_radar

    plain_prompt, plain_face = brain.Brain.prompt, core.Core.set_face
    brain.Brain.prompt = lambda self, *a, **k: plain_prompt(self, *a, **k) + NOTE

    def set_face(self, follow=None, guard=None, away=None):
        if guard:                               # kilidi açacak parola penceresi Windows'a özgü: kullanıcı dışarıda kalmasın
            return "Yüz kilidi Mac'te henüz yok."
        return plain_face(self, follow, False if follow is not None else guard, away)
    core.Core.set_face = set_face
    core.Core._face_wanted = lambda self: (bool(self.settings["yuz_takip"]) and not self.closing and not self.sealed and core.face.ready(), False)
