"""Sade ekranın canlı yanları: solda Jarvis'in kendi kodu yazılır, sağda bilgisayarın nabzı akar.

Uydurma veri yok: yazılan satırlar bu programın gerçek kaynak kodu, ağın yüksekliği işlemci ve internet trafiği,
satırlar o an çalışan iş parçacıkları, kırmızı sayaç Jarvis'in açık kaldığı süre. Çizimlerin hepsi bu uygulama için.
"""
from __future__ import annotations

import math
import random
import threading
import time
from collections import deque
from pathlib import Path

import numpy as np
import psutil
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QLinearGradient, QPainter, QPen, QPolygonF, QRadialGradient
from PyQt6.QtWidgets import QWidget

from .hud import blend, DISPLAY, font, ink, Skin, text

RED = "#ff2f55"
JOBS = {"canli-ses": "Canlı konuşma", "canli-hoparlor": "Hoparlör", "canli-arac": "Araçlar", "acma-sozu": "Uyandırma sözü", "yuz": "Yüz takibi", "bekci": "Bekçi",
        "okuyucu": "Doğal ses", "MainThread": "Ekran", "kameralar": "Kameralar", "sahne": "Sahne"}


def busy(view) -> float:
    """Ne kadar hareketli: 0 boşta, 1 çalışıyor ya da konuşuyor."""
    return 1.0 if view.state in ("dusunuyor", "baglaniyor", "konusuyor") else .45 if view.state == "dinliyor" else 0.0


class Live(QWidget):
    """Görünürken yenilenir; Jarvis çalışınca hızlanır, boşta yavaşlar."""
    SLOW, FAST = 120, 50

    def __init__(self, parent, view):
        super().__init__(parent)
        self.view = view
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

    def showEvent(self, _):
        self.timer.start(self.SLOW)

    def hideEvent(self, _):
        self.timer.stop()

    def _tick(self):
        if self.window().isMinimized():
            return
        want = self.FAST if busy(self.view) else self.SLOW
        if self.timer.interval() != want:
            self.timer.setInterval(want)
        self.step()
        self.update()

    def step(self):
        pass


class Stream(Live):
    """Kendi kaynak kodunu harf harf yazar."""
    ROW = 13

    def __init__(self, parent, view):
        super().__init__(parent, view)
        self.setAccessibleName("Akan kod")
        self.files, self.queue, self.rows, self.typed = [], deque(), deque(maxlen=90), 0
        self.letter = font(10, 400, "Consolas")
        for _ in range(60):                       # boş açılmasın
            self._next()
        self.typed = len(self.rows[-1][0])

    def _next(self):
        """Sıradaki satırı ekler: (yazı, tür). tür: 0 kod, 1 dosya adı, 2 tanım."""
        if not self.queue:
            if not self.files:
                self.files = sorted(Path(__file__).parent.glob("*.py"))
                random.shuffle(self.files)
            path = self.files.pop()
            try:
                lines = path.read_text("utf-8").splitlines()
            except OSError:
                lines = []
            at = random.randrange(max(1, len(lines) - 60))
            self.queue.append((f"> {path.stem}", 1))
            for line in lines[at:at + 60]:
                words = line.strip()
                if words:
                    lead = (len(line) - len(line.lstrip())) // 4
                    self.queue.append((" " * min(lead, 5) + words, 2 if words.startswith(("def ", "class ", "async ")) else 0))
        self.rows.append(self.queue.popleft() if self.queue else ("", 0))
        self.typed = 0

    def step(self):
        self.typed += 3 + int(5 * busy(self.view))
        if self.typed >= min(len(self.rows[-1][0]), self.width() // 5):
            self._next()

    def paintEvent(self, _):
        p, s, w, h = QPainter(self), Skin.now, self.width(), self.height()
        p.setFont(self.letter)
        fit, count = max(8, int((w - 10) / 5.6)), (h - 8) // self.ROW
        shown = list(self.rows)[-count:]
        tones = s.accent, s.text, blend(s.accent, s.text, .5)
        for k, (words, kind) in enumerate(shown):
            last = k == len(shown) - 1
            y, near = 4 + k * self.ROW, (k + 1) / len(shown)
            words = words[:min(fit, self.typed) if last else fit]
            p.setPen(ink(tones[kind], 235 if last else (36 + 150 * near ** 1.6) * (1.25 if kind else 1)))
            p.drawText(QPointF(8, y + 10), words)
            if last and (time.monotonic() * 2.4) % 1 < .6:
                p.fillRect(QRectF(9 + len(words) * 5.5, y + 1, 6, 10), ink(s.text, 230))
        glow = QLinearGradient(0, 0, 0, h)
        for at, alpha in ((0, 0), (.5, 90), (1, 220)):
            glow.setColorAt(at, ink(s.accent, alpha))
        p.fillRect(QRectF(0, 0, 1.4, h), glow)


class Pulse(Live):
    """Işık ağı, ses dalgası, çalışan işler ve açık kalınan süre."""
    WIDE, DEEP = 15, 11

    def __init__(self, parent, view):
        super().__init__(parent, view)
        self.setAccessibleName("Bilgisayarın nabzı")
        self.land = deque([np.zeros(self.WIDE)] * self.DEEP, self.DEEP)
        self.wave = deque([0.0] * 46, 46)
        self.began, self.looked, self.load, self.flow, self.net, self.jobs = time.monotonic(), 0.0, 0.0, 0.0, None, []
        self.slide, self.shape = 0.0, np.array([.5 + .5 * math.sin(k * 1.9) * math.cos(k * .7) for k in range(self.WIDE)])

    def _measure(self, now):
        self.load = psutil.cpu_percent() / 100
        seen = psutil.net_io_counters()
        total = seen.bytes_recv + seen.bytes_sent
        if self.net:
            speed = max(0, total - self.net[1]) / max(.1, now - self.net[0])
            self.flow = min(1.0, math.log10(1 + speed) / 7)
        self.net, self.looked = (now, total), now
        self.jobs = sorted({JOBS[t.name.split("_")[0]] for t in threading.enumerate() if t.name.split("_")[0] in JOBS})

    def step(self):
        now = time.monotonic()
        if now - self.looked > 1:
            self._measure(now)
        self.slide += .10 + .12 * busy(self.view)
        if self.slide >= 1:                       # yeni sıra arkadan gelir
            self.slide -= 1
            self.shape = np.roll(self.shape, 1)
            half = self.WIDE // 2
            tall = np.where(np.arange(self.WIDE) < half, self.load, self.flow) * (.35 + .65 * self.shape) + .05 * self.shape
            self.land.appendleft(tall)
        self.wave.append(min(1.0, max(self.view.voice * 9, self.view.level if self.view.state == "konusuyor" else 0.0)))

    def _mesh(self, p, box, s):
        rows = []
        for k, tall in enumerate(self.land):      # 0 en uzakta
            z = min(1.0, (k + self.slide) / (self.DEEP - 1))
            y = box.top() + box.height() * (.34 + .62 * z ** 1.7)
            wide = box.width() * (.42 + .58 * z ** 1.3)
            x = np.linspace(box.center().x() - wide / 2, box.center().x() + wide / 2, self.WIDE)
            rows.append((z, np.stack([x, y - tall * box.height() * (.18 + .34 * z)], 1)))
        for k, (z, line) in enumerate(rows):
            p.setPen(QPen(ink(s.accent, 40 + 170 * z), 1))
            p.drawPolyline(QPolygonF([QPointF(*q) for q in line.tolist()]))
            if k:
                p.setPen(QPen(ink(s.main, 30 + 120 * z), 1))
                p.drawLines([QLineF(*a, *b) for a, b in zip(rows[k - 1][1].tolist(), line.tolist())])

    def paintEvent(self, _):
        p, s, w, h = QPainter(self), Skin.now, self.width(), self.height()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        small, right = font(11, 500, DISPLAY), Qt.AlignmentFlag.AlignRight
        text(p, QRectF(6, 0, w - 12, 16), "İşlemci, internet", s.dim, small)
        self._mesh(p, QRectF(4, 12, w - 8, h * .36), s)
        y = h * .43
        text(p, QRectF(6, y, w - 12, 16), "Ses", s.dim, small)
        mid, step = y + 38, (w - 12) / len(self.wave)
        p.setPen(QPen(ink(s.accent, 210), max(1.0, step * .5)))
        beat = time.monotonic() * 4
        p.drawLines([QLineF(6 + k * step, mid - t, 6 + k * step, mid + t) for k, v in enumerate(self.wave) for t in (1 + 20 * v + .8 * math.sin(beat + k * .5) ** 2,)])
        y = h * .43 + 66
        for k, name in enumerate(self.jobs[:max(0, int((h - 58 - y) // 18))]):
            on = .55 + .45 * math.sin(beat * .8 + k * 1.3)
            p.fillRect(QRectF(7, y + 6 + k * 18, 5, 5), ink(s.accent, 90 + 160 * on))
            text(p, QRectF(19, y + k * 18, w - 25, 17), name, s.text, small)
        # açık kalınan süre
        left = int(time.monotonic() - self.began)
        plate = QRectF(2, h - 46, w - 4, 40)
        pulse = .5 + .5 * math.sin(beat * .75)
        p.setPen(QPen(ink(RED, 150 + 90 * pulse), 1.3))
        p.setBrush(ink(RED, 26 + 26 * pulse))
        c = 9
        p.drawPolygon(QPolygonF([QPointF(plate.left() + c, plate.top()), QPointF(plate.right(), plate.top()), QPointF(plate.right(), plate.bottom() - c),
                                 QPointF(plate.right() - c, plate.bottom()), QPointF(plate.left(), plate.bottom()), QPointF(plate.left(), plate.top() + c)]))
        big = min(24, w * .155)
        text(p, plate.adjusted(10, 0, -8, 0), "Açık", "#ff9db0", small)
        text(p, plate.adjusted(8, 0, -10, 0), f"{left // 3600:02}:{left // 60 % 60:02}:{left % 60:02}", "#ffd5dd", font(big, 500, DISPLAY), right | Qt.AlignmentFlag.AlignVCenter)


def wires(p, s, stage, foot):
    """Reaktörden iki yandaki panellere uzanan kırık ışık hatları."""
    y0, y1, cx = stage.top() + 44, foot - 114, stage.center().x()
    cy, r, half = (y0 + y1) / 2, min(stage.width(), y1 - y0) * .47, stage.width() / 2
    p.setBrush(Qt.BrushStyle.NoBrush)
    for a, lift, wide, alpha in ((-58, -34, 1.2, 130), (-36, -26, 2.2, 210), (-14, -14, 1.2, 130), (14, 14, 1.2, 130), (36, 26, 2.2, 210), (58, 34, 1.2, 130)):
        for way in (-1, 1):
            x, y = cx + way * r * 1.02 * math.cos(math.radians(a)), cy + r * 1.02 * math.sin(math.radians(a))
            end, turn = cx + way * (half + 8), min(abs(lift), max(0.0, (half + 8 - abs(x - cx)) * .5))
            bend = QPointF(x + way * turn, y + math.copysign(turn, lift))
            p.setPen(QPen(ink(s.main, alpha * .35), wide * 4))
            p.drawPolyline(QPolygonF([QPointF(x, y), bend, QPointF(end, bend.y())]))
            p.setPen(QPen(ink(s.accent, alpha), wide))
            p.drawPolyline(QPolygonF([QPointF(x, y), bend, QPointF(end, bend.y())]))
            p.fillRect(QRectF(end - 3, bend.y() - 3, 6, 6), ink(s.accent, 235))


def scene(p, s, stage, foot, cards, wide, dense=False):
    """Sahnenin durağan çizimi: sis, ızgara, reaktörden panellere giden hatlar ve kart köşeleri. foot: yazı kutusunun üstü."""
    x0, x1, y0, y1 = stage.left() + 4, stage.right() - 4, stage.top() + 46, foot - 14
    if dense:
        wires(p, s, stage, foot)
    mid = (x0 + x1) / 2
    for x, y, size, color, power in ((mid + (x1 - x0) * .16, y0 + (y1 - y0) * .16, .46, s.main, 54), (mid + (x1 - x0) * .24, y0 + (y1 - y0) * .60, .34, s.main if dense else RED, 30), (mid - (x1 - x0) * .30, y1, .34, s.accent, 24)):
        haze = QRadialGradient(x, y, wide * size)
        haze.setColorAt(0, ink(color, power))
        haze.setColorAt(.5, ink(color, power * .3))
        haze.setColorAt(1, ink(color, 0))
        p.fillRect(QRectF(0, 0, wide, foot + 140), haze)
    p.setPen(QPen(ink(s.accent, 34), 1))
    p.drawPoints(QPolygonF([QPointF(x, y) for x in np.arange(x0 + 14, x1, 22) for y in np.arange(y0 + 12, y1, 22)]))
    p.setPen(QPen(ink(s.accent, 16), 1))
    p.drawLines([QLineF(x, y0, x, y1) for x in np.arange(x0 + 14, x1, 88)] + [QLineF(x0, y, x1, y) for y in np.arange(y0 + 12, y1, 88)])
    p.setBrush(Qt.BrushStyle.NoBrush)
    reach, cut = (x1 - x0) * .30, 16
    for way in () if dense else (-1, 1):                  # dört köşede kırık çizgiler, ortaya doğru incelir
        side = x0 if way < 0 else x1
        at = lambda d: side - way * d
        for y, turn in ((y0, 1), (y1, -1)):
            p.setPen(QPen(ink(s.accent, 200), 2))
            p.drawPolyline(QPolygonF([QPointF(at(0), y + turn * 54), QPointF(at(0), y + turn * cut), QPointF(at(cut), y), QPointF(at(reach * .55), y), QPointF(at(reach * .55 + 9), y + turn * 9), QPointF(at(reach), y + turn * 9)]))
            p.setPen(QPen(ink(s.main, 130), 1))
            p.drawPolyline(QPolygonF([QPointF(at(7), y + turn * 74), QPointF(at(7), y + turn * (cut + 5)), QPointF(at(cut + 5), y + turn * 7), QPointF(at(reach * .5), y + turn * 7)]))
            p.setPen(QPen(ink(s.accent, 235), 4))
            p.drawLine(QPointF(at(cut + 10), y), QPointF(at(cut + 46), y))
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(5):
                p.fillRect(QRectF(at(reach + 14 + k * 8) - 2, y + turn * 9 - 2, 4, 4), ink(s.accent, 190 - 34 * k))
        p.setPen(QPen(ink(s.main, 110), 1))              # yan cetvel
        p.drawLines([QLineF(at(0), y, at(9 if k % 5 == 0 else 4), y) for k, y in enumerate(np.arange(y0 + 92, y1 - 86, 9))])
    for box in cards:                                     # kartların köşebentleri
        b = box.adjusted(-5, -5, 5, 5)
        p.setPen(QPen(ink(s.accent, 170), 1.6))
        for cx, cy, a, c in ((b.left(), b.top(), 1, 1), (b.right(), b.top(), -1, 1), (b.left(), b.bottom(), 1, -1), (b.right(), b.bottom(), -1, -1)):
            p.drawPolyline(QPolygonF([QPointF(cx + a * 20, cy), QPointF(cx + a * 5, cy), QPointF(cx, cy + c * 5), QPointF(cx, cy + c * 14)]))


def reticle(p, r, e, s, born, t):
    """Çekirdeğin nişangâhı: ince artı çizgi ve dört kıskaç; güç artınca kıskaçlar açılır."""
    p.save()
    p.setPen(QPen(ink(s.accent, 90 * born), 1))
    p.drawLines([QLineF(-r * 1.07, 0, -r * .30, 0), QLineF(r * .30, 0, r * 1.07, 0), QLineF(0, -r * 1.07, 0, -r * .30), QLineF(0, r * .30, 0, r * 1.07)])
    out = r * (.985 + .03 * min(1.0, e) + .008 * math.sin(t * 2))
    a, b, c = r * .20, r * .13, r * .055
    for k in range(4):
        p.setPen(QPen(ink(s.accent, 235 * born), max(1.2, r * .007)))
        p.setBrush(ink(blend(s.bg, s.main, .45), 225 * born))
        p.drawPolygon(QPolygonF([QPointF(-a, -out + c), QPointF(-b, -out), QPointF(-b * .45, -out), QPointF(-b * .3, -out - c * .5), QPointF(b * .3, -out - c * .5), QPointF(b * .45, -out), QPointF(b, -out), QPointF(a, -out + c),
                                 QPointF(a * .72, -out + c * 1.05), QPointF(b * .72, -out + c * .55), QPointF(-b * .72, -out + c * .55), QPointF(-a * .72, -out + c * 1.05)]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink(s.text, 220 * born))
        p.drawRect(QRectF(-r * .03, -out + c * .02, r * .06, c * .2))
        p.rotate(90)
    p.restore()
