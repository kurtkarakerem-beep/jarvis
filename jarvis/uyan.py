"""Jarvis kapalıyken "Jarvis uyan" sözünü bekleyen küçük yardımcı:  pythonw -m jarvis.uyan

Yalnız kullanıcı "kapalıyken uyan" iznini verdiyse çalışır. Ses bu bilgisayarda çözülür, saklanmaz, internete çıkmaz.
Jarvis açıkken ve Windows kilitliyken mikrofonu bırakır. Konuşma yokken ses tanıma modelini bellekte tutmaz.
"""
from __future__ import annotations

import gc
import hashlib
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import dil
from .store import DATA, Settings

ROOT = Path(__file__).resolve().parent.parent
MARK = hashlib.sha256(str(DATA).encode()).hexdigest()[:16]
OPEN, WAITING = f"jarvis-acik-{MARK}", f"jarvis-bekliyor-{MARK}"
REST = 45            # bu kadar konuşulmazsa ses tanıma modeli bellekten çıkar
LONGEST = 3.4        # saniye; "Jarvis uyan" kısadır, uzun konuşma hiç çözülmez


def claim(name):
    """Adı alır; başka bir kopya almışsa None. Dönen değer elde tutulduğu sürece ad bizimdir."""
    import win32api
    import win32event
    handle = win32event.CreateMutex(None, False, name)
    if win32api.GetLastError() == 183:
        win32api.CloseHandle(handle)
        return None
    return handle


def held(name) -> bool:
    import pywintypes
    import win32api
    import win32event
    try:
        win32api.CloseHandle(win32event.OpenMutex(0x100000, False, name))
        return True
    except pywintypes.error:
        return False


def command(*extra) -> list[str]:
    python = Path(sys.executable)
    quiet = python.with_name("pythonw.exe")
    return [str(quiet if quiet.exists() else python), *extra]


def run_quiet(args):
    subprocess.Popen(args, cwd=ROOT, creationflags=0x00000008 | 0x00000200, close_fds=True)      # bu program kapanınca kapanmasın


def free(path: Path, place) -> Path:
    """Aynı adda başka bir programın kısayolu varsa ona dokunmaz, "Jarvis Asistan" adını verir."""
    ours = lambda p: not p.exists() or Path(place(p) or ".") == ROOT
    return path if path.stem != "Jarvis" or ours(path) else path.with_stem("Jarvis Asistan")


def link(folder: str, name: str, words=("main.py",), note="") -> Path:
    """folder: "Desktop", "Programs" ya da "Startup". Kısayolu yazar."""
    import pythoncom
    from win32com.client import Dispatch
    pythoncom.CoInitialize()
    shell = Dispatch("WScript.Shell")
    path = free(Path(shell.SpecialFolders(folder)) / f"{name}.lnk", lambda p: shell.CreateShortcut(str(p)).WorkingDirectory)
    short = shell.CreateShortcut(str(path))
    target, *more = command(*words)
    short.TargetPath, short.Arguments, short.IconLocation = target, " ".join(more), f"{ROOT / 'jarvis' / 'jarvis.ico'},0"
    short.WorkingDirectory, short.Description = str(ROOT), note
    short.Save()
    return path


def startup() -> Path:
    import pythoncom
    from win32com.client import Dispatch
    pythoncom.CoInitialize()
    return Path(Dispatch("WScript.Shell").SpecialFolders("Startup")) / "Jarvis uyandırma.lnk"


def keep(on: bool):
    """İzne göre: Windows açılışındaki kısayolu yazar ya da siler, bekleyeni başlatır. Kapanınca bekleyen kendiliğinden çıkar."""
    if on:
        link("Startup", "Jarvis uyandırma", ("-m", "jarvis.uyan"), "“Jarvis uyan” deyince Jarvis'i açar")
        if not held(WAITING):
            run_quiet(command("-m", "jarvis.uyan"))
    else:
        startup().unlink(missing_ok=True)


class Ear:
    """Ses tanıma modelini gerekince yükler, uzun süre konuşulmazsa bırakır."""

    def __init__(self, listener):
        self.listener, self.used = listener, 0.0

    def load(self):
        self.used = time.monotonic()
        return self.listener.load()

    def rest(self):
        if self.listener.model is not None and time.monotonic() - self.used > REST:
            self.listener.model = None
            gc.collect()


def wanted(settings_file=None) -> bool:
    return bool((Settings(settings_file) if settings_file else Settings())["uyandirma"])


def listen(word, ear, alive, names, claps) -> bool:
    """Uyandırma sözünü ya da iki alkışı bekler; True: uyandırıldı."""
    from . import voice
    word.claps = lambda: claps
    for audio in word._phrases(voice.Segmenter(silence=.45, max_seconds=4.0, min_speech=.35), alive, lambda: None):
        if audio is voice.CLAPPED:
            return True
        if audio is None or len(audio) > LONGEST * voice.RATE:
            continue
        said = word.hear(audio)
        ear.used = time.monotonic()
        if voice.wakes(said, *names) or voice.opens_mic(said, *names):
            return True
    return False


def main() -> int:
    mine = claim(WAITING)
    if mine is None:
        return 0
    if sys.stdout is None or Path(sys.executable).name.lower() == "pythonw.exe":
        DATA.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(DATA / "uyandirma.log", "w", encoding="utf-8", buffering=1)
    from .guardian import windows_locked
    from .voice import Listener, WakeWord
    ear, looked, go = Ear(Listener({}, None, None, None, None)), 0.0, True
    while True:
        settings = Settings()
        if not settings["uyandirma"]:
            return 0
        if held(OPEN) or windows_locked():
            ear.used = -REST
            ear.rest()
            time.sleep(1.5)
            continue

        def alive():
            nonlocal looked, go
            now = time.monotonic()
            if now - looked > 1:
                looked = now
                ear.rest()
                go = not held(OPEN) and not windows_locked() and wanted()
            return go
        looked, go = time.monotonic(), True
        names = [settings["asistan_adi"], "Jarvis"]
        dil.use(settings["dil"])
        try:
            word = WakeWord(ear, lambda: names, lambda: False, lambda: None)
            if listen(word, ear, alive, names, settings["alkisla_ac"]):
                print(time.strftime("%H:%M"), "uyandırıldı")
                run_quiet(command("main.py", "--uyandi"))
                for _ in range(40):               # açılana dek yeniden açma
                    if held(OPEN):
                        break
                    time.sleep(1)
        except Exception as e:                    # mikrofon başka programda ya da takılı değil
            print(time.strftime("%H:%M"), "Dinlenemedi:", type(e).__name__, str(e)[:160])
            time.sleep(15)


if __name__ == "__main__":
    if sys.platform == "darwin":
        from jarvis import mac, uyan
        mac.adapt()
        sys.exit(uyan.main())
    sys.exit(main())
