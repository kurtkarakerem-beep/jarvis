"""Gözler: canlı konuşma sürerken ekranı ve istenirse kamerayı sürekli Gemini'ye gösterir.

Görüntü yalnızca değişince gider. Şifre, banka ve gizli sekme pencereleri açıkken ekran gönderilmez.
"""
from __future__ import annotations

import ctypes
import io
import os
import re
import threading
import time

import numpy as np
import win32gui
import win32process
from PIL import Image, ImageDraw, ImageOps

from . import tools, windows
from .tools import ToolError, fold

SECRET = re.compile(r"sifre|parola|password|passwor|bitwarden|1password|keepass|lastpass|authenticator|\bbanka|bankasi|bankaciligi|\bcvv\b"
                    r"|kart bilgi|odeme|checkout|gizli mod|gizli pencere|incognito|inprivate")
WIDTH = 1280


def jpeg(image: Image.Image, quality=72) -> bytes:
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, "JPEG", quality=quality)
    return buffer.getvalue()


def shrink(image: Image.Image, side=WIDTH) -> Image.Image:
    scale = max(image.size) / side
    return image if scale <= 1 else image.resize((round(image.width / scale), round(image.height / scale)), Image.Resampling.BILINEAR, reducing_gap=2)


def load_photo(source) -> Image.Image:
    """Dosya yolu ya da bayt dizisinden, dönüklüğü düzeltilmiş ve küçültülmüş fotoğraf."""
    try:
        with Image.open(io.BytesIO(source) if isinstance(source, bytes) else source) as image:
            image.draft("RGB", (WIDTH * 2, WIDTH * 2))
            return shrink(ImageOps.exif_transpose(image).convert("RGB"))
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise ToolError("Bu dosyayı fotoğraf olarak açamadım.") from None


def _own_windows() -> list[int]:
    found = []

    def visit(hwnd, _):
        if win32gui.IsWindowVisible(hwnd) and win32process.GetWindowThreadProcessId(hwnd)[1] == os.getpid():
            found.append(hwnd)
    win32gui.EnumWindows(visit, None)
    return found


def cloak(on: bool) -> bool:
    """Asistanın pencerelerini ekran görüntülerinden gizler: altındaki pencere görünür, kullanıcı farkı görmez."""
    try:
        return all([ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, 0x11 if on else 0) for hwnd in _own_windows()])
    except win32gui.error:
        return False


def _shows(hwnd) -> bool:
    """Pencerenin bir yeri gerçekten görünüyor mu? Asistanın penceresi görüntüde yok sayıldığı için altı da görünür sayılır."""
    l, t, r, b = win32gui.GetWindowRect(hwnd)
    for fx, fy in ((.5, .5), (.2, .25), (.8, .25), (.2, .75), (.8, .75)):
        top = win32gui.WindowFromPoint((int(l + (r - l) * fx), int(t + (b - t) * fy)))
        root = top and win32gui.GetAncestor(top, 2)
        if root == hwnd or root and win32process.GetWindowThreadProcessId(root)[1] == os.getpid():
            return True
    return False


def secret_open(screen) -> bool:
    for hwnd, title, process in tools.windows():
        try:
            if SECRET.search(fold(f"{title} {process}")) and not win32gui.IsIconic(hwnd):
                l, t, r, b = win32gui.GetWindowRect(hwnd)
                x0, y0, x1, y1 = screen.rect
                if l < x1 and r > x0 and t < y1 and b > y0 and _shows(hwnd):
                    return True
        except win32gui.error:
            if win32gui.IsWindow(hwnd):      # kapanmadıysa bilemeyiz: gizli say
                return True
    return False


class Eyes:
    REFRESH = 20      # saniye; hiçbir şey değişmese de arada bir tazele
    CHANGED = 14      # küçük resimde bir noktanın bu kadar değişmesi yeni görüntü sayılır

    def __init__(self, camera_frame, on_hidden=lambda hidden: None):
        """camera_frame() -> son kamera karesi (RGB dizi, aynalı) ya da None."""
        self.camera_frame, self.on_hidden = camera_frame, on_hidden
        self.screen_on = lambda: False
        self.camera_on = lambda: False
        self.hidden = False
        self._last: dict = {}        # kaynak -> (küçük resim, gönderildiği an)
        self._lock = threading.Lock()

    def frames(self, fresh=False) -> list[bytes]:
        """Gönderilecek yeni görüntüler. fresh: yeni bağlantı, karşı taraf henüz hiçbir şey görmedi."""
        with self._lock:
            if fresh:
                self._last.clear()
            images = []
            if self.camera_on():
                frame = self.camera_frame()
                if frame is not None:
                    images.append(("kamera", Image.fromarray(np.ascontiguousarray(frame[:, ::-1]))))  # yazılar ters görünmesin
            if self.screen_on():
                images.append(("ekran", self._screen()))
            return [jpeg(image) for name, image in images if self._is_new(name, image)]

    def bare(self) -> Image.Image | None:
        """Birlikte izleme için ekran; özel pencere açıksa None."""
        top = windows.top_window()
        screen = windows.screen_of(top) if top else windows.screens()[0]
        if secret_open(screen) or not cloak(True):
            return None
        return shrink(tools.screenshot_image(screen.rect), 960)

    def _screen(self) -> Image.Image:
        top = windows.top_window()
        screen = windows.screen_of(top) if top else windows.screens()[0]
        hidden = secret_open(screen)
        if hidden != self.hidden:
            self.hidden = hidden
            self.on_hidden(hidden)
        if hidden or not cloak(True):
            image = Image.new("RGB", (640, 360), "black")
            ImageDraw.Draw(image).text((180, 170), "EKRAN GIZLI: ozel bir pencere acik", fill="white")
            return image
        return shrink(tools.screenshot_image(screen.rect))

    def _is_new(self, name, image) -> bool:
        small, now = np.asarray(image.convert("L").resize((96, 54), Image.Resampling.BOX), dtype=np.int16), time.monotonic()
        before, at = self._last.get(name, (None, 0.0))
        if before is not None and now - at < self.REFRESH and np.abs(small - before).max() < self.CHANGED:
            return False
        self._last[name] = small, now
        return True
