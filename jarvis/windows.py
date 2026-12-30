"""Pencereleri ekranlar arasında taşır, yana yaslar, elle tutulan pencereyi sürükler. Tüm koordinatlar fiziksel pikseldir."""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes
from dataclasses import dataclass

import win32api
import win32con
import win32gui

from . import tools
from .tools import ToolError

ACTIONS = ("sol", "sag", "yukari", "asagi", "diger", "birinci", "ikinci", "buyut", "kucult", "geri", "orta")
_MOVE = win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | win32con.SWP_ASYNCWINDOWPOS
_DESKTOP = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


@dataclass(frozen=True)
class Screen:
    no: int
    rect: tuple      # sol, üst, sağ, alt
    work: tuple      # görev çubuğu hariç
    primary: bool = False

    def holds(self, x, y):
        return self.rect[0] <= x < self.rect[2] and self.rect[1] <= y < self.rect[3]


def screens() -> list[Screen]:
    found = [win32api.GetMonitorInfo(h) for h, _, _ in win32api.EnumDisplayMonitors()]
    found.sort(key=lambda m: (not m["Flags"] & 1, m["Monitor"]))
    return [Screen(i + 1, tuple(m["Monitor"]), tuple(m["Work"]), bool(m["Flags"] & 1)) for i, m in enumerate(found)]


def screen_at(x, y, all_screens=None) -> Screen:
    """Noktanın ekranı; hiçbirinde değilse en yakını."""
    all_screens = all_screens or screens()

    def far(s):
        dx = max(s.rect[0] - x, 0, x - s.rect[2] + 1)
        dy = max(s.rect[1] - y, 0, y - s.rect[3] + 1)
        return dx * dx + dy * dy
    return min(all_screens, key=far)


def neighbor(all_screens, now: Screen, way: str, upper: int = 0) -> Screen | None:
    """İstenen yöndeki ekran. Windows ekranları yan yana sayıyorsa "yukarıdaki ekran" ayardan, yoksa ikinci ekrandan alınır."""
    others = [s for s in all_screens if s.no != now.no]
    if not others:
        return None
    if way == "diger":
        return others[now.no % len(others)] if len(others) > 1 else others[0]
    if way in ("birinci", "ikinci"):
        return next((s for s in others if s.no == (1 if way == "birinci" else 2)), None)
    axis, sign = {"sol": (0, -1), "sag": (0, 1), "yukari": (1, -1), "asagi": (1, 1)}[way]
    gap = lambda a, b: sign * ((b.rect[axis] + b.rect[axis + 2]) - (a.rect[axis] + a.rect[axis + 2])) / 2
    beyond = lambda a, b: b.rect[axis] >= a.rect[axis + 2] - 1 if sign > 0 else b.rect[axis + 2] <= a.rect[axis] + 1
    if axis == 1:
        stacked = any(b.rect[1] >= a.rect[3] - 1 for a in all_screens for b in all_screens)
        if upper or not stacked:
            top = next((s for s in all_screens if s.no == upper), None) or next(s for s in all_screens if not s.primary)
            if sign < 0:
                return top if now.no != top.no else None
            return next(s for s in all_screens if s.no != top.no) if now.no == top.no else None
    near = [s for s in others if beyond(now, s)]
    return min(near, key=lambda s: gap(now, s)) if near else None


def carry(rect, a: Screen, b: Screen, keep=False) -> tuple:
    """Pencere dikdörtgenini a ekranından b ekranına oranını koruyarak taşır."""
    aw, ah, bw, bh = a.work[2] - a.work[0], a.work[3] - a.work[1], b.work[2] - b.work[0], b.work[3] - b.work[1]
    w, h = rect[2] - rect[0], rect[3] - rect[1]
    fx, fy = (rect[0] - a.work[0]) / aw, (rect[1] - a.work[1]) / ah
    if not keep:
        w, h = w * bw / aw, h * bh / ah
    w, h = min(w, bw), min(h, bh)
    x = min(max(b.work[0] + fx * bw, b.work[0]), b.work[2] - w)
    y = min(max(b.work[1] + fy * bh, b.work[1]), b.work[3] - h)
    return tuple(round(v) for v in (x, y, x + w, y + h))


def half(s: Screen, way: str) -> tuple:
    left, top, right, bottom = s.work
    middle = (left + right) // 2
    return (left, top, middle, bottom) if way == "sol" else (middle, top, right, bottom)


# ------------------------------------------------------------------ Win32
def _visible(hwnd) -> tuple:
    """Pencerenin gözle görülen sınırı (Windows'un görünmez kenar payı hariç)."""
    r = wintypes.RECT()
    if ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) == 0 and r.right > r.left:
        return r.left, r.top, r.right, r.bottom
    return win32gui.GetWindowRect(hwnd)


def _put(hwnd, rect) -> None:
    outer, seen = win32gui.GetWindowRect(hwnd), _visible(hwnd)
    l, t, r, b = (rect[i] + outer[i] - seen[i] for i in range(4))
    try:
        win32gui.SetWindowPos(hwnd, 0, l, t, r - l, b - t, _MOVE)
    except win32gui.error:
        raise ToolError("Windows bu pencereyi taşımama izin vermiyor (yönetici olarak açılmış olabilir).") from None


def _zoomed(hwnd) -> bool:
    return win32gui.GetWindowPlacement(hwnd)[1] == win32con.SW_SHOWMAXIMIZED


def _restore(hwnd) -> None:
    if ctypes.windll.user32.IsHungAppWindow(hwnd):
        raise ToolError("Bu pencere yanıt vermiyor.")
    if _zoomed(hwnd) or win32gui.IsIconic(hwnd):
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)


def top_window() -> int | None:
    """Kullanıcının en üstteki penceresi (asistanın kendi pencereleri hariç)."""
    for hwnd, *_ in tools.windows():
        l, t, r, b = win32gui.GetWindowRect(hwnd)
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        if not win32gui.IsIconic(hwnd) and r - l > 120 and b - t > 80 and not style & win32con.WS_EX_TOOLWINDOW:
            return hwnd
    return None


def root_at(x, y) -> int | None:
    """Noktadaki pencere; masaüstü ve görev çubuğu sayılmaz."""
    hwnd = win32gui.WindowFromPoint((int(x), int(y)))
    hwnd = hwnd and win32gui.GetAncestor(hwnd, win32con.GA_ROOT)
    return hwnd if hwnd and win32gui.GetClassName(hwnd) not in _DESKTOP else None


def screen_of(hwnd) -> Screen:
    if win32gui.IsIconic(hwnd):
        l, t, r, b = win32gui.GetWindowPlacement(hwnd)[4]
    else:
        l, t, r, b = win32gui.GetWindowRect(hwnd)
    return screen_at((l + r) // 2, (t + b) // 2)


def place(hwnd, action: str, upper: int = 0, keep=False) -> Screen:
    """Pencereyi yerleştirir ve vardığı ekranı döndürür. keep: boyutunu koru (Jarvis panelleri)."""
    if action not in ACTIONS:
        raise ToolError(f"Böyle bir yerleşim yok. Olanlar: {', '.join(ACTIONS)}.")
    everything, now = screens(), screen_of(hwnd)
    if action in ("sol", "sag"):
        _restore(hwnd)
        rect = _visible(hwnd)
        if keep:
            w = rect[2] - rect[0]
            x = now.work[0] if action == "sol" else now.work[2] - w
            _put(hwnd, (x, rect[1], x + w, rect[3]))
            return now
        want, onward = half(now, action), neighbor(everything, now, action)
        if onward and all(abs(a - b) < 14 for a, b in zip(rect, want)):  # zaten yaslı: yandaki ekrana geç
            now, want = onward, half(onward, "sag" if action == "sol" else "sol")
        _put(hwnd, want)
        return now
    if action in ("yukari", "asagi", "diger", "birinci", "ikinci"):
        target = neighbor(everything, now, action, upper)
        if target:
            big = _zoomed(hwnd)
            _restore(hwnd)
            want = carry(_visible(hwnd), now, target, keep)
            _put(hwnd, want)
            for _ in range(0 if keep else 4):  # ekranların ölçeği farklıysa uygulama yerini ve boyunu kendi değiştirir; oturana dek düzelt
                time.sleep(0.08)
                if all(abs(a - b) < 14 for a, b in zip(_visible(hwnd), want)):
                    break
                w, h = want[2] - want[0], want[3] - want[1]  # önce ekranın ortasına: ölçeği bilmeyen eski uygulamalar da otursun
                x, y = (target.work[0] + target.work[2] - w) // 2, (target.work[1] + target.work[3] - h) // 2
                _put(hwnd, (x, y, x + w, y + h))
                time.sleep(0.08)
                _put(hwnd, want)
            if big:
                win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
            return target
        if len(everything) == 1:
            raise ToolError("Tek ekran görüyorum. İkinci ekranı bağlayınca taşıyabilirim.")
        if win32gui.IsIconic(hwnd):
            _restore(hwnd)
        return now  # zaten orada
    if action == "geri":
        _restore(hwnd)
    elif action == "orta":
        _restore(hwnd)
        l, t, r, b = _visible(hwnd)
        w, h = r - l, b - t
        x, y = (now.work[0] + now.work[2] - w) // 2, (now.work[1] + now.work[3] - h) // 2
        _put(hwnd, (x, y, x + w, y + h))
    elif not keep:
        win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE if action == "buyut" else win32con.SW_MINIMIZE)
    return now


# ------------------------------------------------------------- elle tutma
FLING = 1.4  # saniyede bu kadar ekran boyu hızla bırakılan pencere fırlatılmış sayılır


def fling(vx: float, vy: float) -> str | None:
    if max(abs(vx), abs(vy)) < FLING:
        return None
    if abs(vx) >= abs(vy):
        return "sag" if vx > 0 else "sol"
    return "asagi" if vy > 0 else "yukari"


class Grabber:
    """Tutulan tek pencere: grab, move, size, drop."""

    def __init__(self):
        self.hwnd, self.keep = None, False

    def grab(self, hwnd, x, y, keep=False):
        rect = win32gui.GetWindowRect(hwnd)
        fx, fy = (x - rect[0]) / max(1, rect[2] - rect[0]), (y - rect[1]) / max(1, rect[3] - rect[1])
        _restore(hwnd)
        l, t, r, b = win32gui.GetWindowRect(hwnd)
        self.size0 = r - l, b - t
        self.offset = fx * self.size0[0], fy * self.size0[1]
        self.hwnd, self.keep, self.point = hwnd, keep, (x, y)
        for layer in (win32con.HWND_TOPMOST, win32con.HWND_NOTOPMOST)[:1 if keep else 2]:  # öne al
            self._set(layer, 0, 0, 0, 0, win32con.SWP_NOMOVE | win32con.SWP_NOSIZE)
        self.move(x, y)

    def _set(self, layer, x, y, w, h, flags):
        try:
            win32gui.SetWindowPos(self.hwnd, layer, int(x), int(y), int(w), int(h),
                                  flags | win32con.SWP_NOACTIVATE | win32con.SWP_ASYNCWINDOWPOS)
        except win32gui.error:
            self.hwnd = None
            raise ToolError("Windows bu pencereyi taşımama izin vermiyor (yönetici olarak açılmış olabilir).") from None

    def move(self, x, y):
        if self.hwnd:
            self.point = x, y
            self._set(0, x - self.offset[0], y - self.offset[1], 0, 0, win32con.SWP_NOSIZE | win32con.SWP_NOZORDER)

    def size(self, ratio):
        """İki elle açıp kapama; tutulan nokta yerinde kalır."""
        if self.hwnd:
            ratio = max(0.4, min(2.6, ratio))
            w, h = (max(260, v * ratio) for v in self.size0)
            x, y = self.point
            fx, fy = self.offset[0] / self.size0[0], self.offset[1] / self.size0[1]
            self._set(0, x - fx * w, y - fy * h, w, h, win32con.SWP_NOZORDER)

    def rect(self):
        return win32gui.GetWindowRect(self.hwnd) if self.hwnd and win32gui.IsWindow(self.hwnd) else None

    def drop(self, vx=0.0, vy=0.0, upper=0) -> Screen | None:
        """Bırakır; hızla bırakıldıysa o yöne yerleştirir. Ekran değiştiyse yeni ekranı döndürür."""
        hwnd, self.hwnd = self.hwnd, None
        way = fling(vx, vy)
        if not hwnd or not way or not win32gui.IsWindow(hwnd):
            return None
        if way in ("yukari", "asagi") and not self.keep and not neighbor(screens(), screen_of(hwnd), way, upper):
            way = "buyut" if way == "yukari" else "kucult"
        elif len(screens()) == 1 and way in ("yukari", "asagi"):
            return None
        return place(hwnd, way, upper, self.keep)
