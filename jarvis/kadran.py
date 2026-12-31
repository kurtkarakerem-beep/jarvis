"""Reaktörün kadranı: basılabilen yazılı halka, dişli ışık halkası, dört köşe göstergesi ve konuştukça saçılan kıvılcımlar.

Hepsi bu uygulama için kodla çizildi. Merkez 0,0; yarıçap 1 birim kadranın dışı.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QConicalGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient

from . import dil, reaktor
from .hud import blend, DISPLAY, font, ink, text, WARM
from .rings import block, scatter

LOW, HIGH = .775, .905        # yazılı halka
CORNER, KNOB = .865, .125     # köşe göstergelerinin yeri ve yarıçapı
SMALLEST = 150                # bundan küçük çekirdekte yazılar okunmaz


def bundle(r0, r1, pieces) -> QPainterPath:
    path = QPainterPath()
    for start, span in pieces:
        path.addPath(block(r0, r1, start, span))
    return path


class Sparks:
    """Reaktörden saçılan kıvılcımlar. Sütunlar: x, y, hız x, hız y, yaş, ömür, sıcak mı."""
    MOST = 420

    def __init__(self):
        self.rows, self.flash = np.zeros((0, 7)), 0.0

    def burst(self, count, force=1.0, flash=0.0):
        rng = np.random.default_rng()
        a, out = rng.uniform(0, math.tau, count), rng.uniform(.35, 1.5, count) * force
        side = rng.normal(0, .35, count) * force
        c, d = np.cos(a), np.sin(a)
        new = np.stack([c * .58, d * .58, c * out - d * side, d * out + c * side, np.zeros(count), rng.uniform(.35, 1.25, count), rng.random(count) < .3], 1)
        self.rows = np.concatenate([self.rows, new])[-self.MOST:]
        self.flash = max(self.flash, flash)

    def step(self, dt):
        self.flash = max(0.0, self.flash - dt * 1.3)
        if len(self.rows):
            q = self.rows
            q[:, 2:4] *= max(0.0, 1 - 1.3 * dt)
            q[:, 3] += .55 * dt                            # hafifçe düşerler
            q[:, :2] += q[:, 2:4] * dt
            q[:, 4] += dt
            self.rows = q[(q[:, 4] < q[:, 5]) & (np.abs(q[:, :2]).max(1) < 1.04)]       # kenara varan söner

    @property
    def alive(self) -> bool:
        return bool(len(self.rows)) or self.flash > 0

    def draw(self, p, r, s):
        if self.flash > 0:                                 # reaktörden halkaya atlayan şimşekler
            p.setBrush(Qt.BrushStyle.NoBrush)
            for _ in range(2 + int(6 * self.flash)):
                a, turn = random.uniform(0, 360), random.uniform(-14, 14)
                bolt = QPolygonF([reaktor.at(r * (.57 + .19 * k / 6), a + turn * k / 6 + random.uniform(-3, 3)) for k in range(7)])
                for wide, color, alpha in ((.020, s.main, 90), (.006, "#ffffff", 235)):
                    p.setPen(QPen(ink(color, alpha * min(1.0, .3 + self.flash)), r * wide))
                    p.drawPolyline(bolt)
        if not len(self.rows):
            return
        left = np.minimum(1 - self.rows[:, 4] / self.rows[:, 5], (1.05 - np.abs(self.rows[:, :2]).max(1)) * 5)
        for warm, color in ((0, blend(s.accent, "#ffffff", .55)), (1, blend(WARM, "#ffffff", .35))):
            for low, high in ((0, .35), (.35, .7), (.7, 1.01)):
                part = self.rows[(self.rows[:, 6] == warm) & (left >= low) & (left < high)]
                if len(part):
                    head, tail = part[:, :2] * r, (part[:, :2] - part[:, 2:4] * .055) * r
                    p.setPen(QPen(ink(color, 90 + 165 * high / 1.01), max(1.0, r * (.004 + .006 * high)), cap=Qt.PenCapStyle.RoundCap))
                    p.drawLines([QLineF(*a, *b) for a, b in zip(tail.tolist(), head.tolist())])


class Dial:
    def __init__(self):
        rng, even = random.Random(77), lambda n, share: [(k * 360 / n, 360 / n * share) for k in range(n)]
        self.teeth = bundle(.655, .700, even(56, .55))
        self.thin = bundle(.708, .716, even(120, .5))
        self.outer = bundle(.925, .950, scatter(rng, 11, .7, .3))
        self.wave, self._plate = np.zeros(90), {}

    @staticmethod
    def hit(x, y, r, count):
        """Basılan dilim; halkanın dışındaysa None."""
        if not count or not LOW <= math.hypot(x, y) / r <= HIGH:
            return None
        return int((math.degrees(math.atan2(y, x)) + 90 + 180 / count) % 360 // (360 / count))

    def _still(self, r, s, words, hot, ratio) -> QPixmap:
        """Durağan parçalar: yazılı halka, cetvel ve köşe yuvaları."""
        key = round(r), s.id, s.main, tuple(words), hot, ratio
        if key not in self._plate:
            if len(self._plate) > 2:
                self._plate.clear()
            side = math.ceil(r * 2.14 * ratio)
            image = QPixmap(side, side)
            image.fill(Qt.GlobalColor.transparent)
            image.setDevicePixelRatio(ratio)
            p = QPainter(image)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.translate(side / ratio / 2, side / ratio / 2)
            self._labels(p, r, s, words, hot)
            p.setBrush(Qt.BrushStyle.NoBrush)
            for size, alpha, wide in ((LOW - .012, 200, 1.2), (HIGH + .010, 150, 1), (.960, 90, 1), (.725, 130, 1)):
                p.setPen(QPen(ink(s.accent, alpha), wide))
                p.drawEllipse(QPointF(0, 0), r * size, r * size)
            for count, low, alpha, wide in ((180, .975, 110, 1), (36, .965, 220, 1.6)):
                p.setPen(QPen(ink(s.accent, alpha), wide))
                p.drawLines([QLineF(reaktor.at(r * low, k * 360 / count), reaktor.at(r * .99, k * 360 / count)) for k in range(count)])
            for x, y in ((-1, -1), (1, -1), (-1, 1), (1, 1)):          # köşe göstergelerinin yuvaları
                spot = QPointF(x, y) * (r * CORNER)
                p.setPen(QPen(ink(s.main, 170), 1))
                p.setBrush(ink(blend(s.bg, s.main, .16), 210))
                p.drawEllipse(spot, r * KNOB, r * KNOB)
                p.setPen(QPen(ink(s.accent, 120), 1))
                p.drawLines([QLineF(spot + reaktor.at(r * KNOB * .84, k * 15), spot + reaktor.at(r * KNOB * .94, k * 15)) for k in range(24)])
                p.drawLine(QPointF(x, y) * (r * .705), QPointF(x, y) * (r * (CORNER - KNOB * .72)))
            p.end()
            self._plate[key] = image
        return self._plate[key]

    @staticmethod
    def _labels(p, r, s, words, hot):
        step = 360 / max(1, len(words))
        for k, word in enumerate(words):
            middle, on = k * step - 90, k == hot
            p.setPen(QPen(ink(s.accent, 235 if on else 110), 1.2))
            p.setBrush(ink(s.main, 150 if on else 34))
            p.save()
            p.scale(r, r)
            pen = p.pen()
            pen.setCosmetic(True)
            p.setPen(pen)
            p.drawPath(block(LOW, HIGH, -(middle + step / 2) + .7, step - 1.4))
            p.restore()
            p.save()
            under = 0 < middle < 180                       # alt yarıda yazı ters durmasın
            p.rotate(middle + (-90 if under else 90))
            mid, tall = r * (LOW + HIGH) / 2 * (1 if under else -1), r * (HIGH - LOW)
            wide = 2 * math.pi * r * LOW / len(words) - 10
            f = font(max(10, min(14, r * .052)), 600 if on else 500, DISPLAY)
            p.setFont(f)
            told = dil.tr(word)
            need = p.fontMetrics().horizontalAdvance(told)
            if need > wide:
                f.setPixelSize(max(9, int(f.pixelSize() * wide / need)))
                p.setFont(f)
                told = p.fontMetrics().elidedText(told, Qt.TextElideMode.ElideRight, int(wide) + 2)
            p.setPen(ink("#ffffff" if on else s.text, 255 if on else 220))
            p.drawText(QRectF(-wide / 2 - 4, mid - tall / 2, wide + 8, tall), Qt.AlignmentFlag.AlignCenter, told)
            p.restore()

    def draw(self, p, r, t, e, s, loud, born, gen, words, hot, facts, charge, look=(0.0, 0.0)):
        """charge: (bu kuşakta kaç konuşma oldu, kaç gerekiyor); yeni nesilde None. facts: dört (ad, yazı, doluluk)."""
        p.save()
        p.setOpacity(p.opacity() * born)
        p.setPen(Qt.PenStyle.NoPen)
        g = QRadialGradient(0, 0, r)                       # reaktörün halkaya vuran ışığı
        for at, color, alpha in ((0, s.main, 0), (.50, s.main, 90 + 70 * e), (.66, s.accent, 120 + 80 * e), (.76, s.main, 60), (1, s.main, 0)):
            g.setColorAt(at, ink(color, min(255, alpha)))
        p.setBrush(g)
        p.drawEllipse(QPointF(0, 0), r, r)
        sweep = QConicalGradient(0, 0, -t * 22 % 360)
        for at, alpha in ((0, 90 + 60 * e), (.12, 0), (1, 0)):
            sweep.setColorAt(at, ink(s.accent, min(255, alpha)))
        p.setBrush(sweep)
        p.drawEllipse(QPointF(0, 0), r * .99, r * .99)
        for path, turn, color, alpha in ((self.teeth, t * 5, blend(s.accent, "#ffffff", .6), 225), (self.thin, -t * 9, s.accent, 170), (self.outer, -t * 7, s.main, 200)):
            p.save()
            p.rotate(turn + (1 - born) * 120)
            p.scale(r, r)
            p.setBrush(ink(color, alpha))
            p.drawPath(path)
            p.restore()
        image = self._still(r, s, words, hot, p.device().devicePixelRatioF())
        side = image.width() / image.devicePixelRatio()
        p.drawPixmap(QPointF(-side / 2, -side / 2), image)
        self._voice(p, r, t, e, s, loud)
        self._charge(p, r, t, s, charge)
        for k in range(4):                                 # dış çemberde dolaşan ışıklar
            way = 1 if k % 2 else -1
            a = k * 90 + way * t * (6 + 2 * k)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(ink(s.accent, 220), max(1.5, r * .010)))
            p.drawArc(QRectF(-r, -r, 2 * r, 2 * r), int(-a * 16), int(way * 20 * 16))
            p.setPen(QPen(ink("#ffffff", 245), max(4.0, r * .022), cap=Qt.PenCapStyle.RoundCap))
            p.drawPoint(reaktor.at(r, a))
        self._knobs(p, r, s, facts)
        p.translate(look[0] * r * .02, look[1] * r * .02)
        reaktor.draw(p, r * reaktor.size(gen), gen, t, e, s, min(1.0, loud), born)
        p.restore()

    def _voice(self, p, r, t, e, s, loud):
        self.wave = np.roll(self.wave, 1)
        self.wave[0] = min(1.0, loud * 1.3 + e * .2 + .05 * math.sin(t * 5))
        tall = np.concatenate([self.wave, self.wave[::-1]])
        a, half = np.arange(len(tall)) * math.tau / len(tall) - math.pi / 2, .004 + .016 * tall
        c, d = np.cos(a), np.sin(a)
        rows = np.stack([(.744 - half) * c, (.744 - half) * d, (.744 + half) * c, (.744 + half) * d], 1) * r
        p.setPen(QPen(ink(s.text, 200), max(1.2, r * .006)))
        p.drawLines([QLineF(*q) for q in rows.tolist()])

    @staticmethod
    def _charge(p, r, t, s, charge):
        """Konuştukça dolan yaylar: hepsi dolunca reaktör gelişir."""
        done, need = charge or (1, 1)
        box, step = QRectF(-r * .915, -r * .915, r * 1.83, r * 1.83), 360 / need
        for k in range(need):
            on = k < done
            p.setPen(QPen(ink(blend(s.accent, "#ffffff", .5) if on else s.main, 200 + 50 * math.sin(t * 3) if on else 60), r * .012, cap=Qt.PenCapStyle.FlatCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(box, int((90 - k * step - 2) * 16), int(-(step - 4) * 16))

    @staticmethod
    def _knobs(p, r, s, facts):
        for (name, value, share), (x, y) in zip(facts, ((-1, -1), (1, -1), (-1, 1), (1, 1))):
            spot, size = QPointF(x, y) * (r * CORNER), r * KNOB
            box = QRectF(spot.x() - size, spot.y() - size, 2 * size, 2 * size)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(ink(s.accent, 245), max(2.0, r * .012), cap=Qt.PenCapStyle.FlatCap))
            p.drawArc(box, 90 * 16, int(-360 * 16 * max(0.0, min(1.0, share))))
            centre = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
            p.setPen(ink(s.text, 245))
            p.setFont(font(max(11, r * .062), 600, DISPLAY))
            p.drawText(box.adjusted(0, -size * .24, 0, -size * .24), centre, value)
            inside = box.adjusted(size * .26, size * .78, -size * .26, -size * .30)
            text(p, inside, name, s.dim, font(max(9, r * .040), 500, DISPLAY), centre)
