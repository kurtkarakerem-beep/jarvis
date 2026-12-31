"""Sade ekranın çekirdeği: iç içe dönen parçalı halkalar, sesle açılan dalga ve açılış gösterisi.

Bütün şekiller burada hesapla kurulur; hazır görsel, logo ya da film ekranı kullanılmadı.
"""
from __future__ import annotations

import math
import random
import time

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget

from . import dil


def block(r0, r1, start, span) -> QPainterPath:
    """Halkadan bir dilim; açı derece, yarıçap 0-1."""
    path = QPainterPath()
    out, inn = QRectF(-r1, -r1, 2 * r1, 2 * r1), QRectF(-r0, -r0, 2 * r0, 2 * r0)
    path.arcMoveTo(out, start)
    path.arcTo(out, start, span)
    path.arcTo(inn, start + span, -span)
    path.closeSubpath()
    return path


class Layer:
    """Birlikte dönen dilimler. kind: 0 ana renk, 1 vurgu, 2 soluk gri."""

    def __init__(self, r0, r1, pieces, speed, kind, alpha):
        self.path = QPainterPath()
        for start, span in pieces:
            self.path.addPath(block(r0, r1, start, span))
        self.r, self.low, self.speed, self.kind, self.alpha = r1, r0, speed, kind, alpha


def scatter(rng, count, fill, low=.35, high=1.0):
    """Çevreye düzensiz ama dengeli dağılmış dilimler."""
    step = 360 / count
    return [(k * step + rng.uniform(0, step * .2), step * fill * rng.uniform(low, high)) for k in range(count)]


def layers() -> list[Layer]:
    rng = random.Random(1912)
    even = lambda n, share, turn=0.0: [(k * 360 / n + turn, 360 / n * share) for k in range(n)]
    return [
        Layer(.972, .978, [(20, 128), (170, 62), (252, 100)], 3, 0, 170),
        Layer(.925, .968, [(36, 26), (74, 9), (188, 40), (301, 17)], 3, 2, 105),
        Layer(.880, .886, even(3, .86), -5, 1, 120),
        Layer(.812, .852, scatter(rng, 26, .72), -7, 0, 95),
        Layer(.800, .806, even(1, .999), 0, 0, 150),
        Layer(.742, .786, scatter(rng, 14, .82, .5), 9, 1, 150),
        Layer(.700, .730, even(72, .42), -4, 0, 170),
        Layer(.640, .690, scatter(rng, 9, .9, .4), -13, 0, 115),
        Layer(.622, .628, even(2, .93), 6, 1, 190),
        Layer(.430, .452, scatter(rng, 18, .7), 17, 1, 160),
        Layer(.372, .420, even(6, .78, 8), -21, 0, 130),
        Layer(.352, .358, even(1, .999), 0, 1, 170),
    ]


class Rings:
    def __init__(self):
        self.layers = layers()
        self.wave = np.zeros(96)

    def draw(self, p, cx, cy, r, t, e, s, level=0.0, born=1.0, ink=None, look=(0.0, 0.0), gen=4.0):
        """t saat, e güç (0-1), level o anki ses, born açılışta 0'dan 1'e, look baktığı yön: içerideki halkalar daha çok kayar.
        gen: Jarvis'in reaktörünün kuşağı; reaktör küçüldükçe çevresinde halkalara yer açılır."""
        from . import reaktor
        colors = s.main, s.accent, s.dim
        mark = s.id == "jarvis"                     # reaktör yalnız Jarvis'in; Friday ve Ultron'un göbeği ışık
        heart = reaktor.size(gen) if mark else 0.0
        room = lambda low: max(0.0, min(1.0, (low - heart) / .08))
        p.save()
        p.translate(cx, cy)
        p.setPen(Qt.PenStyle.NoPen)
        for n, layer in enumerate(self.layers):
            k = max(0.0, min(1.0, born * (len(self.layers) + 5) / 5 - (len(self.layers) - n) / 5))       # içeriden dışarı kurulur
            k = min(k, room(layer.low))
            if not k:
                continue
            k = 1 - (1 - k) ** 3
            p.save()
            deep = r * .11 * (1 - n / len(self.layers))
            p.translate(look[0] * deep, look[1] * deep)
            p.rotate(-t * layer.speed + (1 - k) * 90 * (1 if layer.speed >= 0 else -1))
            size = r * (.7 + .3 * k)
            p.scale(size, size)
            p.setBrush(ink(colors[layer.kind], layer.alpha * k * (.72 + .5 * e)))
            p.drawPath(layer.path)
            p.restore()
        # ses dalgası: .47 ile .61 arasında, her çizgi ayrı bir ses anı
        self.wave = np.roll(self.wave, 1)
        self.wave[0] = min(1.0, level * 1.3 + e * .25 + .05 * math.sin(t * 5))
        tall = np.concatenate([self.wave, self.wave[::-1]])
        a = np.arange(len(tall)) * math.tau / len(tall) - math.pi / 2
        mid, thin, tallest = (.585, .006, .024) if mark else (.54, .012, .062)
        half = thin + tallest * np.clip(tall, 0, 1)
        rows = np.stack([(mid - half) * np.cos(a), (mid - half) * np.sin(a), (mid + half) * np.cos(a), (mid + half) * np.sin(a)], 1) * r
        if room(.62):
            p.setPen(QPen(ink(s.accent, 215 * born * room(.62)), max(1.2, r * .006), cap=Qt.PenCapStyle.RoundCap))
            p.drawLines([QLineF(*q) for q in rows.tolist()])
        from .cyber import reticle
        if room(.92):
            reticle(p, r, e, s, born * room(.92), t)
        # göbek
        p.translate(look[0] * r * .13, look[1] * r * .13)
        p.setPen(Qt.PenStyle.NoPen)
        beat = max(0.0, math.sin(t * 2.2)) ** 6 + .5 * max(0.0, math.sin(t * 2.2 - .9)) ** 6       # kalp gibi çift atım
        e = min(1.0, e + .35 * beat)
        if mark:
            reaktor.draw(p, r * heart, gen, t, e, s, min(1.0, level), born)
            p.restore()
            return
        glow = QRadialGradient(0, 0, r * .34)
        for at, color, alpha in ((0, "#ffffff", 235), (.16, s.text, 190), (.42, s.accent, 70 + 60 * e), (1, s.main, 0)):
            glow.setColorAt(at, ink(color, alpha * born))
        p.setBrush(glow)
        p.drawEllipse(QPointF(0, 0), r * .34, r * .34)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(ink(s.text, 210 * born), max(1.2, r * .007)))
        p.save()
        p.rotate(t * 11)
        for k in range(3):
            p.drawArc(QRectF(-r * .235, -r * .235, r * .47, r * .47), int((k * 120 + 12) * 16), 78 * 16)
        p.restore()
        p.restore()


class Boot(QWidget):
    """Açılış gösterisi: çizgi, halkalar, ad. Tıklayınca ya da bir tuşa basınca geçilir."""
    done = pyqtSignal()
    LONG = 3.6

    def __init__(self, parent, skin, ink, name, steps=lambda: []):
        """steps(): [(iş, bitti mi)] gerçek açılış durumu."""
        super().__init__(parent)
        self.skin, self.ink, self.name, self.steps = skin, ink, name, steps
        self.rings, self.began, self._over = Rings(), None, False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Açılış, geçmek için tıkla")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(33)

    def _tick(self):
        if not self.isVisible():
            return
        if self.began is None:
            self.began = time.monotonic()
        if time.monotonic() - self.began > self.LONG:
            self.finish()
        self.update()

    def finish(self):
        if not self._over:
            self._over = True
            self.timer.stop()
            self.hide()
            self.done.emit()

    def mousePressEvent(self, _):
        self.finish()

    def paintEvent(self, _):
        p, s, ink = QPainter(self), self.skin, self.ink
        t = 0.0 if self.began is None else time.monotonic() - self.began
        w, h = self.width(), self.height()
        fade = 1 - max(0.0, min(1.0, (t - self.LONG + .5) / .5))
        p.setOpacity(fade)
        p.fillRect(self.rect(), ink(s.bg))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy, r = w / 2, h * .44, min(w, h) * .30
        line = 1 - (1 - min(1.0, t / .5)) ** 3                # ortadan açılan ışık çizgisi
        beam = QLinearGradient(cx - w * .5 * line, 0, cx + w * .5 * line, 0)
        for at, alpha in ((0, 0), (.5, 220 * max(0.0, 1 - max(0.0, t - .5) / .6)), (1, 0)):
            beam.setColorAt(at, ink(s.accent, alpha))
        p.fillRect(QRectF(0, cy - 1, w, 2), beam)
        grow = max(0.0, min(1.0, (t - .35) / 1.9))
        if grow:
            self.rings.draw(p, cx, cy, r, 9 + t * 2.2 * (2 - grow), .2 + .5 * math.sin(math.pi * grow), s, .7 * math.sin(math.pi * grow), grow, ink, gen=0.0)      # ilk reaktör yanar; ana ekranda gelişir
        for k in range(2):                                    # dışarı yayılan halka
            wave = (t - 1.5 - .25 * k) / .9
            if 0 < wave < 1:
                p.setPen(QPen(ink(s.accent, 150 * (1 - wave)), 2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(cx, cy), r * (1 + .9 * wave), r * (1 + .9 * wave))
        show = max(0.0, min(1.0, (t - 1.3) / .7))
        if show:
            f = QFont("Bahnschrift")
            f.setPixelSize(max(24, int(h * .052)))
            f.setWeight(QFont.Weight.Light)
            f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, h * .012 + h * .03 * (1 - show))
            p.setFont(f)
            p.setPen(ink(s.text, 255 * show))
            p.drawText(QRectF(0, cy + r * 1.12, w, h * .09), Qt.AlignmentFlag.AlignCenter, self.name)
            f.setPixelSize(max(12, int(h * .017)))
            f.setWeight(QFont.Weight.Normal)
            f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0)
            p.setFont(f)
            rows = self.steps()
            words = "      ".join(f"{dil.tr(name)} {'✓' if ok else '–'}" if dil.foreign() else f"{name} {'hazır' if ok else 'kapalı'}" for name, ok in rows[:max(1, int(show * len(rows)))]) if rows else ""
            p.setPen(ink(s.dim, 235 * show))
            p.drawText(QRectF(0, cy + r * 1.12 + h * .09, w, h * .04), Qt.AlignmentFlag.AlignCenter, words)
