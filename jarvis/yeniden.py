"""Güncellemeden sonra: açık Jarvis kapanınca BASLAT dosyasını çalıştırır.  python -m jarvis.yeniden <pid>

Ayrı bir programdır, çünkü yeni kitaplıklar ancak eski Jarvis kapanınca yazılabilir.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def wait(pid: int, limit: float = 60) -> bool:
    """Program kapandıysa True."""
    if sys.platform == "win32":
        import ctypes
        kernel = ctypes.WinDLL("kernel32")
        kernel.OpenProcess.restype = ctypes.c_void_p
        handle = kernel.OpenProcess(0x00100000, False, pid)      # SYNCHRONIZE
        if not handle:
            return True
        done = kernel.WaitForSingleObject(ctypes.c_void_p(handle), int(limit * 1000)) == 0
        kernel.CloseHandle(ctypes.c_void_p(handle))
        return done
    end = time.monotonic() + limit
    while time.monotonic() < end:
        try:
            os.kill(pid, 0)
        except OSError:
            return True
        time.sleep(.3)
    return False


def start(root: Path = ROOT, show: bool = False) -> None:
    if sys.platform == "darwin":
        subprocess.Popen(["open", str(root / "BASLAT.command")])
        return
    subprocess.Popen(["cmd", "/c", str(root / "BASLAT.bat")], cwd=root, stdin=subprocess.DEVNULL,
                     creationflags=subprocess.CREATE_NEW_CONSOLE if show else subprocess.CREATE_NO_WINDOW)      # kitaplık inecekse pencere görünsün


def after(pid: int, show: bool) -> None:
    """Jarvis'ten çağrılır; bekleyeni başlatıp hemen döner."""
    flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {"start_new_session": True}
    subprocess.Popen([sys.executable, "-m", "jarvis.yeniden", str(pid), "goster" if show else ""], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **flags)


if __name__ == "__main__":
    if wait(int(sys.argv[1])):
        start(show="goster" in sys.argv[2:])
