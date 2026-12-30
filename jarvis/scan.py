"""Kamerayla tarama (nesneleri işaretler) ve nöbet (hareketi bilgisayarda fark eder)."""
from __future__ import annotations

import time
from collections import deque

import numpy as np
from PyQt6.QtCore import QLineF, QPoint, QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QImage, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QWidget

from .hud import Skin, TopItem, font, ink, tag, text

SCHEMA = {"type": "object", "required": ["ozet", "nesneler"], "properties": {"ozet": {"type": "string"}, "nesneler": {
    "type": "array", "items": {"type": "object", "required": ["ad", "bilgi", "kutu"], "properties": {
        "ad": {"type": "string"}, "bilgi": {"type": "string"}, "kutu": {"type": "array", "items": {"type": "integer"}}}}}}}
PROMPT = """Görüntüdeki belli başlı nesneleri bul; en çok 10 tane, en önemlileri önce.
ad: kısa Türkçe ad. bilgi: gördüğün bir özellik (renk, durum, ne işe yarar), en çok 6 kelime.
kutu: nesneyi saran [ymin, xmin, ymax, xmax], görüntünün 0-1000 ölçeğinde.
İnsan varsa adı yalnızca "Kişi" olsun; kim olduğunu, yaşını, duygusunu ya da kökenini tahmin etme.
ozet: gördüğünü anlatan tek kısa cümle. Emin olmadığın şeyi yazma."""


def clean(spec) -> list[tuple]:
    """Gemini'nin cevabından (ad, bilgi, x0, y0, x1, y1); yerler 0-1. Bozuk kutular atılır."""
    out = []
    for item in (spec.get("nesneler") or [])[:10]:
        try:
            y0, x0, y1, x1 = (max(0.0, min(1.0, float(v) / 1000)) for v in item["kutu"])
        except (KeyError, TypeError, ValueError):
            continue
        if x1 - x0 > .01 and y1 - y0 > .01:
            out.append((str(item.get("ad") or "Nesne")[:28], str(item.get("bilgi") or "")[:60], x0, y0, x1, y1))
    return out


class Motion:
    """Arka arkaya karelerde hareket var mı? Işığın bir anda değişmesi hareket sayılmaz."""

    def __init__(self, wait=10.0, rest=30.0):
        self.wait, self.rest = wait, rest       # başlarken odadan çıkma payı, iki uyarı arası
        self.began = self.back = None
        self.hits: deque = deque(maxlen=5)
        self.quiet_until = 0.0

    def __call__(self, frame, now) -> bool:
        small = frame[::4, ::4].mean(2).astype(np.float32)
        if self.back is None or self.back.shape != small.shape:
            self.back, self.began = small, self.began if self.began is not None else now
            return False
        change = small - self.back
        self.back += .15 * change
        self.hits.append(float((np.abs(change - np.median(change)) > 20).mean()) > .02)
        if now - self.began < self.wait or now < self.quiet_until or sum(self.hits) < 3:
            return False
        self.quiet_until = now + self.rest
        self.hits.clear()
        return True


class ScanView(QWidget):
    """Taranan görüntü: üstünden ışık geçer, nesneler köşe işaretleri ve adlarıyla belirir."""
    closed = pyqtSignal()

    def __init__(self, parent):
        super().__init__(parent)
        self.picture, self.found, self.born = QPixmap(), [], 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.exit = TopItem(self, "Kapat", self.closed.emit, False)
        self.exit.letter = 13
        self.hide()

    def open(self, jpeg: bytes, found):
        self.picture = QPixmap.fromImage(QImage.fromData(jpeg))
        self.found, self.born = found, time.monotonic()
        self.show()
        self.timer.start(33)

    def hideEvent(self, _):
        self.timer.stop()

    def resizeEvent(self, _):
        wide = self.exit.need(13)
        self.exit.setGeometry((self.width() - wide) // 2, self.height() - 34, wide, 32)

    def _tick(self):
        if time.monotonic() - self.born > 2.2:      # çizim tamam, boşuna yenileme
            self.timer.stop()
        self.update()

    def paintEvent(self, _):
        p, s, w, h = QPainter(self), Skin.now, self.width(), self.height()
        self.parent().lay_back(p, self.geometry())
        if self.picture.isNull() or h < 80:
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        k = min(w / self.picture.width(), (h - 44) / self.picture.height())
        area = QRectF(0, 0, self.picture.width() * k, self.picture.height() * k)
        area.moveCenter(QPointF(w / 2, (h - 44) / 2))
        shape = QPainterPath()
        shape.addRoundedRect(area, 18, 18)
        p.save()
        p.setClipPath(shape)
        p.drawPixmap(area, self.picture, QRectF(self.picture.rect()))
        p.fillRect(area, ink(s.bg, 70))
        done = min(1.0, (time.monotonic() - self.born) / 1.8)
        if done < 1:
            y = area.y() + area.height() * done
            p.fillRect(QRectF(area.x(), y - 26, area.width(), 26), ink(s.accent, 40))
            p.setPen(QPen(ink(s.accent, 230), 2))
            p.drawLine(QLineF(area.x(), y, area.right(), y))
        p.restore()
        used: list[QRectF] = []
        for n, (name, about, x0, y0, x1, y1) in enumerate(self.found):
            if (y0 + y1) / 2 > done:
                continue
            color = s.accent if n % 2 == 0 else s.main
            box = QRectF(area.x() + x0 * area.width(), area.y() + y0 * area.height(), (x1 - x0) * area.width(), (y1 - y0) * area.height())
            arm = min(18.0, box.width() / 3, box.height() / 3)
            p.setPen(QPen(ink(color, 240), 2.2, cap=Qt.PenCapStyle.RoundCap))
            for x, way in ((box.left(), 1), (box.right(), -1)):
                for y, down in ((box.top(), 1), (box.bottom(), -1)):
                    p.drawLine(QLineF(x, y, x + way * arm, y))
                    p.drawLine(QLineF(x, y, x, y + down * arm))
            self._label(p, s, box, area, name, about, color, used)

    @staticmethod
    def _label(p, s, box, area, name, about, color, used):
        big, small = font(14, 600), tag(11)
        p.setFont(big)
        wide = p.fontMetrics().horizontalAdvance(name)
        p.setFont(small)
        wide = max(wide, p.fontMetrics().horizontalAdvance(about)) + 20
        spot = QRectF(max(area.x() + 4, min(box.x(), area.right() - wide - 4)), max(area.y() + 4, box.y() - 46), wide, 42)
        for _ in range(12):                     # etiketler birbirine binmesin
            other = next((u for u in used if u.intersects(spot)), None)
            if other is None:
                break
            spot.moveTop(other.bottom() + 3)
        spot.moveTop(min(spot.y(), area.bottom() - 46))
        used.append(QRectF(spot))
        p.setPen(QPen(ink(color, 150), 1))
        p.setBrush(ink(s.card, 225))
        p.drawRoundedRect(spot, 10, 10)
        p.setBrush(Qt.BrushStyle.NoBrush)
        text(p, spot.adjusted(10, 3, 0, -20), name, s.text, big)
        text(p, spot.adjusted(10, 22, 0, -3), about, s.dim, small)
