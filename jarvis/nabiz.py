"""Pencere takılırsa nerede takıldığını hata.log'a yazar; donmanın nedeni tahmin edilmez, görülür."""
from __future__ import annotations

import sys
import threading
import time
import traceback
from pathlib import Path

from PyQt6.QtCore import QTimer

SLOW = 0.8          # saniye; bundan uzun duraklama yazılır


def place(frame) -> str:
    """Ana iş parçacığının durduğu yer: yalnız program dosyaları ve satırları, içerik yok."""
    own = [x for x in traceback.extract_stack(frame) if "jarvis" in Path(x.filename).parts[-2:]]
    return " < ".join(f"{Path(x.filename).name}:{x.lineno} {x.name}" for x in reversed(own[-4:])) or "Qt"


class Beat:
    def __init__(self, parent, write=print, slow=SLOW):
        self.at, self.write, self.slow = time.monotonic(), write, slow
        self._main, self._stop = threading.main_thread().ident, threading.Event()
        self.timer = QTimer(parent)
        self.timer.timeout.connect(self._tick)
        self.timer.start(200)
        threading.Thread(target=self._watch, daemon=True, name="nabiz").start()

    def _tick(self):
        self.at = time.monotonic()

    def stop(self):
        self._stop.set()
        self.timer.stop()

    def _watch(self):
        last = time.monotonic()
        while not self._stop.wait(.25):
            now, last = time.monotonic(), time.monotonic() if time.monotonic() - last < 5 else 0.0
            if not last:                     # bilgisayar uyudu: donma değil
                last, self.at = now, now
                continue
            if now - self.at < self.slow:
                continue
            began, where = self.at, place(sys._current_frames().get(self._main))
            while self.at == began and not self._stop.wait(.1):
                pass
            last = time.monotonic()
            self.write(f"{time.strftime('%H:%M:%S')} Pencere {last - began:.1f} sn takıldı: {where}")
