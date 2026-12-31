"""Komuta masasının yan ekranlarındaki kartlar: ağ, telefon radarı, yapılan işler, atölye, dünya.

Hepsi bu uygulama için çizildi ve gerçek bilgi gösterir; süs için uydurulmuş sayı yoktur.
"""
from __future__ import annotations

import math
import time
from collections import deque

import numpy as np
import psutil
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QConicalGradient, QPen, QPolygonF

from . import world
from .hologram import path, ring, segments, turbine
from .hud import BAD, DISPLAY, font, ink, Panel, text
from .orb import spin, WARM

# kartların düz ekrandaki yeri: ekran (0 sol, 1 sağ), x, y, en, boy. Düz ekran WIDE x TALL (dar halde SLIM_WIDE x TALL)
WIDE, SLIM_WIDE, TALL = 1240, 640, 1160
FULL = {"bas_sol": (0, 28, 14, 1184, 44), "haber": (0, 28, 66, 560, 470), "sohbet": (0, 28, 556, 560, 574), "ag": (0, 612, 66, 600, 210),
        "radar": (0, 612, 296, 600, 440), "yapilan": (0, 612, 756, 600, 374),
        "bas_sag": (1, 28, 14, 1184, 44), "atolye": (1, 28, 66, 780, 480), "saat": (1, 830, 66, 382, 230), "hava": (1, 830, 316, 382, 230),
        "sistem": (1, 28, 566, 560, 270), "takvim": (1, 28, 856, 560, 274), "dunya": (1, 612, 566, 600, 564)}
SLIM = {"bas_sol": (0, 24, 14, 592, 44), "haber": (0, 24, 66, 592, 470), "sohbet": (0, 24, 556, 592, 574),
        "bas_sag": (1, 24, 14, 592, 44), "saat": (1, 24, 66, 592, 240), "hava": (1, 24, 326, 592, 240), "sistem": (1, 24, 586, 592, 270), "takvim": (1, 24, 876, 592, 254)}


# sade ekran: solda saat, hava, sohbet; sağda bilgisayar, takvim, yaptıkları. Ötekiler "Kartlar"dan açılır.
PLAIN = {"saat": (0, 0, 0, 640, 236), "hava": (0, 0, 262, 640, 236), "sohbet": (0, 0, 524, 640, 636),
         "sistem": (1, 0, 0, 640, 262), "takvim": (1, 0, 288, 640, 236), "yapilan": (1, 0, 550, 640, 610)}
# geniş pencerede sade ekran: kartların arasına canlı göstergeler girer (LIVE, aynı ölçüyle)
DENSE = {"sistem": (0, 0, 0, 640, 215), "sohbet": (0, 0, 640, 640, 520),
         "saat": (1, 0, 0, 640, 190), "hava": (1, 0, 214, 640, 180), "takvim": (1, 0, 850, 640, 112), "yapilan": (1, 0, 986, 640, 174)}
LIVE = {"strip": (0, 0, 236, 640, 382), "web": (1, 0, 414, 312, 218), "stream": (1, 0, 646, 312, 186), "pulse": (1, 328, 414, 312, 418)}


class Head(Panel):
    """Ekranın üst satırı: adı ve "Çalış" düğmesi."""
    pressed = pyqtSignal()

    def __init__(self, parent, name, title):
        super().__init__(parent, name, title)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Bu ekranda çalış: dosyalar, karalama, hesap, programlar")
        self.setAccessibleName(title + ", çalış")

    def frame(self, p, w, h, s):
        text(p, QRectF(4, 0, w, h), self.title, s.text, font(14, 600, DISPLAY, .4))
        box = QRectF(w - 64, 1, 62, h - 2)
        p.fillRect(box, ink(s.accent, 70 if self.underMouse() else 34))
        text(p, box, "Çalış", s.text, font(13, 600, DISPLAY), Qt.AlignmentFlag.AlignHCenter)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.pressed.emit()

    mouseDoubleClickEvent = mouseMoveEvent = lambda self, e: None


def amount(speed: float) -> str:
    """Saniyedeki bayt -> okunur hız."""
    return f"{speed / 1e6:.1f} MB/sn".replace(".", ",") if speed >= 1e6 else f"{speed / 1e3:.0f} KB/sn"


class NetPanel(Panel):
    """Son 40 saniyenin internet trafiği."""

    def __init__(self, *a):
        super().__init__(*a)
        self.down, self.up, self.last = deque([0.0] * 40, 40), deque([0.0] * 40, 40), None

    def refresh(self):
        now, seen = time.monotonic(), psutil.net_io_counters()
        if self.last and now > self.last[0]:
            dt = now - self.last[0]
            self.down.append(max(0, seen.bytes_recv - self.last[1]) / dt)
            self.up.append(max(0, seen.bytes_sent - self.last[2]) / dt)
        self.last = now, seen.bytes_recv, seen.bytes_sent
        self.update()

    def body(self, p, w, h, s):
        f = font(12, 500, DISPLAY)
        cut = 0 if w >= 200 else 3            # dar kartta "/sn" yazılmaz
        text(p, QRectF(10, 22, w, 18), "İnen " + amount(self.down[-1])[:-cut or None], s.text, f)
        text(p, QRectF(0, 22, w - 10, 18), "Çıkan " + amount(self.up[-1])[:-cut or None], WARM, f, Qt.AlignmentFlag.AlignRight)
        top, foot, step = 44, h - 6, (w - 20) / 40
        peak = max(5e4, max(self.down), max(self.up))
        for k, (a, b) in enumerate(zip(self.down, self.up)):
            x, tall = 10 + k * step, foot - top
            p.fillRect(QRectF(x, foot - 1, step - 1.4, 1), ink(s.text, 90))
            p.fillRect(QRectF(x, foot - tall * a / peak, step - 1.4, tall * a / peak), ink(s.text, 215))
            p.fillRect(QRectF(x, foot - tall * b / peak, step - 1.4, min(2.5, tall * b / peak)), ink(WARM, 255))


class LogPanel(Panel):
    """Jarvis'in gerçekten yaptığı işler; altta bilgisayarla ilgili uyarı. Bellekte durur, kaydedilmez."""

    def __init__(self, *a):
        super().__init__(*a)
        self.rows, self.alarm = deque(maxlen=40), ""

    def add(self, name, detail, good):
        self.rows.append((time.strftime("%H:%M"), name, detail, good))
        self.update()

    def watch(self, values):
        """values: SystemPanel ölçümleri."""
        said = next((words for bad, words in ((values["Pil"] < 15, f"Pil yüzde {values['Pil']:.0f}, şarja tak"), (values["Bellek"] > 92, f"Bellek yüzde {values['Bellek']:.0f} dolu"),
                                             (values["Disk"] > 95, f"Disk yüzde {values['Disk']:.0f} dolu")) if bad), "")
        if said != self.alarm:
            self.alarm = said
            self.update()

    def body(self, p, w, h, s):
        f, foot = font(12, 500, DISPLAY), h - (24 if self.alarm else 4)
        room = max(0, int((foot - 26) // 18))
        if not self.rows:
            text(p, QRectF(10, 26, w - 20, 18), "Bir şey isteyince burada görünür", s.dim, f)
        for n, (when, name, detail, good) in enumerate(list(self.rows)[-room:] if room else []):
            y = 26 + n * 18
            text(p, QRectF(10, y, 40, 18), when, s.dim, f)
            p.setFont(f)
            words = p.fontMetrics().elidedText(f"{name}  {detail}" if detail else name, Qt.TextElideMode.ElideRight, int(w - 104))
            text(p, QRectF(48, y, w - 104, 18), words, s.text if n % 2 else s.accent, f)
            text(p, QRectF(0, y, w - 10, 18), "tamam" if good else "olmadı", s.dim if good else BAD, f, Qt.AlignmentFlag.AlignRight)
        if self.alarm:
            p.fillRect(QRectF(0, h - 21, w, 21), ink("#d8344a", 225))
            text(p, QRectF(10, h - 21, w - 20, 21), self.alarm, "#ffffff", font(12, 600, DISPLAY))


class RadarPanel(Panel):
    """Dönen telefon radarı. Merkeze yakınlık sinyal gücüdür; yön ölçülmez."""
    RINGS = (1, 3, 10)
    source = None             # radar.Radar
    linked = staticmethod(lambda: False)      # telefon Jarvis'e bağlı mı

    @staticmethod
    def reach(meters) -> float:
        """Uzaklık -> yarıçap payı: 1 metre .33, 3 metre .6, 10 metre .9 dolayında."""
        return min(1.0, .33 + .57 * math.log10(max(.35, meters)))

    def body(self, p, w, h, s):
        now, mid = time.monotonic(), Qt.AlignmentFlag.AlignHCenter
        r = min((h - 62) / 2, w * .29)
        if r < 24:
            return
        cx, cy = 10 + r, 44 + r
        turn = now * 80 % 360
        sweep = QConicalGradient(cx, cy, -turn)
        for at, alpha in ((0, 130), (.14, 30), (.28, 0), (1, 0)):
            sweep.setColorAt(at, ink(s.accent, alpha))
        p.setPen(QPen(ink(s.accent, 210), 1.4))
        p.setBrush(ink(s.main, 22))
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(sweep)
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(ink(s.accent, 60), 1))
        p.drawLines([QLineF(cx - r, cy, cx + r, cy), QLineF(cx, cy - r, cx, cy + r)])
        small = font(9, 500, DISPLAY)
        for m in self.RINGS:
            k = r * self.reach(m)
            p.setPen(QPen(ink(s.accent, 80), 1))
            p.drawEllipse(QPointF(cx, cy), k, k)
            text(p, QRectF(cx + 2, cy - k - 1, 30, 11), f"{m} m", ink(s.text, 150), small)
        blips = self.source.near() if self.source else []
        phones = [b for b in blips if b.phone]
        for b in blips:
            a, d = math.radians(b.angle), r * self.reach(b.meters)
            at = QPointF(cx + d * math.cos(a), cy + d * math.sin(a))
            fresh = 1 - ((turn - b.angle) % 360) / 360       # ışın geçince parlar, sonra söner
            color = WARM if b.phone else s.text
            p.setPen(QPen(ink(color, 90 + 165 * fresh), 7 if b.phone else 3, cap=Qt.PenCapStyle.RoundCap))
            p.drawPoint(at)
            if b.phone:
                p.setPen(QPen(ink(color, 150 * fresh), 1.2))
                p.drawEllipse(at, 5 + 9 * (1 - fresh), 5 + 9 * (1 - fresh))
        p.setPen(QPen(ink(s.text), 5, cap=Qt.PenCapStyle.RoundCap))
        p.drawPoint(QPointF(cx, cy))
        x, f = cx + r + 10, font(12, 500, DISPLAY)
        wide = w - x - 3
        said = self.source.trouble if self.source and self.source.trouble else f"{len(phones)} telefon sinyali" if blips or self.source and self.source.wanted else "Radar kapalı"
        text(p, QRectF(10, 23, w - 14, 18), said, s.text, font(13, 600, DISPLAY))
        y = 46
        if self.linked():
            text(p, QRectF(x, y, wide, 17), "Seninki bağlı", s.accent, f)
            y += 18
        for b in phones[:max(0, int((h - y - 18) // 30))]:
            p.setFont(f)
            text(p, QRectF(x, y, wide, 16), p.fontMetrics().elidedText(b.label.replace(" telefon", "").split("/")[0], Qt.TextElideMode.ElideRight, int(wide)), WARM, f)
            text(p, QRectF(x, y + 14, wide, 14), f"~{b.meters:.0f} m" if b.meters >= 1 else "yakın", s.dim, font(11))
            y += 30
        text(p, QRectF(10, h - 16, w - 14, 13), "Uzaklık yaklaşık, yön yok", s.dim, font(10))


class ShopPanel(Panel):
    """Atölye: parçalarına ayrılmış türbin döner. Tıklayınca hologram masasında açılır."""
    chosen = pyqtSignal()

    def __init__(self, *a):
        super().__init__(*a)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Hologram masasında aç")
        self.parts = turbine()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and (self.flat_pos(e).y() < 24 or self._corner(e)):
            super().mousePressEvent(e)
        elif e.button() == Qt.MouseButton.LeftButton:
            self.chosen.emit()

    def body(self, p, w, h, s):
        t, size = time.monotonic(), min(w / 2.1, h / 1.0)
        cx, cy = w / 2, 22 + (h - 56) / 2
        names = []
        for part in self.parts:
            lines = part.lines.reshape(-1, 3)
            if part.move:
                lines = part.move(lines, t * .4)
            flat = spin((lines + np.array(part.pull) * .55) * .62, -.5 + .16 * math.sin(t * .3), .2)
            near = 3.4 / (3.4 - flat[:, 2]) * size
            rows = np.stack([cx + flat[:, 0] * near, cy - flat[:, 1] * near], 1).reshape(-1, 4)
            depth = flat[:, 2].reshape(-1, 2).mean(1)
            color = part.tint if part.tint[0] == "#" else getattr(s, part.tint)
            for back, alpha in ((True, 70), (False, 190)):
                some = rows[(depth < 0) == back]
                if len(some):
                    pen = QPen(ink(color, alpha), 1)
                    pen.setCosmetic(True)
                    p.setPen(pen)
                    p.drawLines(segments(some))
            if part.name:
                names.append((float(rows[:, 0::2].mean()), part.name, color))
        f = font(11, 500, DISPLAY)
        last = [0.0, 0.0]
        for n, (x, name, color) in enumerate(sorted(names)):       # iki sıra, üst üste binmesin
            p.setFont(f)
            wide = p.fontMetrics().horizontalAdvance(name)
            x = max(last[n % 2] + 8, min(w - wide - 6, x - wide / 2))
            text(p, QRectF(x, h - 18 - 14 * (n % 2), wide + 4, 15), name, color, f)
            last[n % 2] = x + wide


class GlobePanel(Panel):
    """Dünya, son depremler ve kullanıcının şehri."""

    def __init__(self, *a):
        super().__init__(*a)
        self.land, self.marks, self.city, self.spot = None, [], "", None
        self.net = np.concatenate([path(np.stack([math.cos(b) * np.cos(a), np.full(61, math.sin(b)), math.cos(b) * np.sin(a)], 1))
                                   for a in (np.linspace(0, math.tau, 61),) for b in np.radians((-60, -30, 0, 30, 60))])

    def body(self, p, w, h, s):
        if self.land is None:
            self.land = world.land()
        now, r = time.monotonic(), min(w * .44, (h - 34) / 2)
        if r < 20:
            return
        cx, cy = w / 2, 24 + (h - 28) / 2
        lat, lon = self.spot or (39.0, 35.0)
        yaw, pitch = math.radians(lon + 34 * math.sin(now * .12)), math.radians(lat * .6)       # şehrin çevresinde salınır, hep görünür kalır
        turn = np.array([[1, 0, 0], [0, math.cos(pitch), -math.sin(pitch)], [0, math.sin(pitch), math.cos(pitch)]]) @ np.array(
            [[math.cos(yaw), 0, -math.sin(yaw)], [0, 1, 0], [math.sin(yaw), 0, math.cos(yaw)]])
        lines = self.net.reshape(-1, 3) @ turn.T
        front = lines[:, 2].reshape(-1, 2).min(1) > 0
        p.setPen(QPen(ink(s.accent, 70), 1))
        p.drawLines(segments(np.stack([cx + lines[:, 0] * r, cy - lines[:, 1] * r], 1).reshape(-1, 4)[front]))
        dots = self.land @ turn.T
        for low, high, alpha, wide in ((.03, .45, 90, 1.2), (.45, 1.1, 225, 1.6)):
            some = dots[(dots[:, 2] > low) & (dots[:, 2] <= high)]
            x, y = cx + some[:, 0] * r, cy - some[:, 1] * r
            p.setPen(QPen(ink(s.text, alpha), wide, cap=Qt.PenCapStyle.RoundCap))
            p.drawLines(segments(np.stack([x, y, x + .01, y], 1)))
        p.setPen(QPen(ink(s.accent, 120), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), r, r)
        for n, (mag, la, lo) in enumerate(self.marks):
            x, y, z = turn @ world.sphere(la, lo)
            if z > .05:
                beat = (now * .6 + n * .37) % 1
                p.setPen(QPen(ink(BAD, 255 * (1 - beat)), 1.4))
                p.drawEllipse(QPointF(cx + x * r, cy - y * r), 2 + 7 * beat, 2 + 7 * beat)
        if self.spot:
            x, y, z = turn @ world.sphere(lat, lon)
            at = QPointF(cx + x * r, cy - y * r)
            p.setPen(QPen(ink(WARM), 1.6))
            p.drawEllipse(at, 6, 6)
            p.drawEllipse(at, 1.5, 1.5)
            end = QPointF(at.x() + 18, at.y() - 22)
            p.drawPolyline(QPolygonF([QPointF(at.x() + 4, at.y() - 5), end, QPointF(end.x() + 54, end.y())]))
            text(p, QRectF(end.x() + 2, end.y() - 16, 90, 15), self.city, WARM, font(12, 600, DISPLAY))
        if self.marks:
            text(p, QRectF(10, h - 18, w - 20, 15), f"Son 24 saatte {len(self.marks)} deprem", s.dim, font(11))
