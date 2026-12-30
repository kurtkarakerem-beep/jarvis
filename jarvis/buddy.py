"""Jarvis'in bedeni: ışıktan yansıyan genç bir insan. El sallar, güler, dil çıkarır, konuşurken ağzı oynar. Baştan çizildi; gerçek bir kişi ya da film karakteri değildir."""
from __future__ import annotations

import math
import random
import re
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget

from .hud import Skin, blend, ink

LAST = {"salla": 3.2, "gul": 3.2, "gulumse": 3.0, "dil": 2.8, "uzgun": 4.0, "sevin": 2.6}
SAD = re.compile(r"\b(uzuldum|gecmis olsun|uzgun|canin sagol|maalesef|ozur dilerim)")
GLAD = re.compile(r"\b(ha ha|harika|tebrik|helal|bravo|supersin|aferin|yasasin)")

HAIR, HAIR_LIGHT, SKIN, SHADE, LINE = "#1d1a20", "#4a4350", "#eebf99", "#b97a57", "#5b3527"
ROUND = Qt.PenCapStyle.RoundCap


def shape(start, *curves) -> QPainterPath:
    """Noktalardan kapalı şekil: 2 sayı düz çizgi, 4 sayı yumuşak, 6 sayı çift kıvrım."""
    p = QPainterPath(QPointF(*start))
    for c in curves:
        {2: p.lineTo, 4: p.quadTo, 6: p.cubicTo}[len(c)](*c)
    p.closeSubpath()
    return p


FACE = shape((52, 50), (51, 66, 54, 78, 62, 87), (67, 92.5, 71, 95, 75, 95), (79, 95, 83, 92.5, 88, 87), (96, 78, 99, 66, 98, 50), (97, 32, 88, 26, 75, 26), (62, 26, 53, 32, 52, 50))
MOP = shape((50, 60), (45, 42, 47, 23, 64, 17), (82, 10, 104, 18, 103, 40), (103, 48, 101, 54, 100, 60), (98, 53, 97, 48, 94, 43), (88, 42, 82, 41, 76, 36), (71, 40, 63, 42, 57, 42), (54, 48, 52, 53, 50, 60))
NECK = shape((63.5, 80), (63.5, 104), (66, 114, 84, 114, 86.5, 104), (86.5, 80))
COAT = shape((60, 105), (50, 113, 35, 114, 28, 122), (20, 131, 19, 160, 19, 192), (131, 192), (131, 160, 130, 131, 122, 122), (115, 114, 100, 113, 90, 105), (86, 114, 64, 114, 60, 105))
SHIRT = shape((62, 105), (75, 134), (88, 105), (84, 114, 66, 114, 62, 105))


class Buddy(QWidget):
    poked = pyqtSignal()
    W, H = 184, 190

    def __init__(self, parent):
        super().__init__(parent)
        self.mood, self.until, self.began = "", 0.0, 0.0
        self.state, self.level, self.mouth = "hazir", 0.0, 0.0
        self.blink, self.eyes = time.monotonic() + 2, [0.0, 0.0]
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Jarvis'in bedeni")
        self.setToolTip("Bana dokun")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._beat)
        self.timer.start(90)

    def feel(self, mood):
        self.mood, self.began = mood, time.monotonic()
        self.until = self.began + LAST[mood]
        self.timer.setInterval(33)

    def hear(self, words):
        """Söylediği söze göre yüzü değişir."""
        if time.monotonic() < self.until:
            return
        from .tools import fold
        words = fold(words)
        if SAD.search(words):
            self.feel("uzgun")
        elif GLAD.search(words):
            self.feel("sevin")

    def mousePressEvent(self, e):
        self.poked.emit()

    def _beat(self):
        if not self.isVisible() or self.window().isMinimized():
            return
        now = time.monotonic()
        if self.mood and now > self.until:
            self.mood = ""
        want = 33 if self.mood or self.state == "konusuyor" else 90
        if self.timer.interval() != want:
            self.timer.setInterval(want)
        self.mouth += ((self.level if self.state == "konusuyor" else 0) - self.mouth) * .5
        here = QCursor.pos() - self.mapToGlobal(self.rect().center())
        for k, (v, far) in enumerate(((here.x(), 700), (here.y(), 500))):
            self.eyes[k] += (max(-1, min(1, v / far)) - self.eyes[k]) * .25
        if now > self.blink + .13:
            self.blink = now + random.uniform(2, 5)
        self.update()

    def paintEvent(self, _):
        size = self.size() * self.devicePixelRatioF()
        if size.isEmpty():
            return
        image = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        p, s = QPainter(image), Skin.now
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(size.width() / self.W, size.height() / self.H)
        self._person(p, s, time.monotonic(), self.mood)
        p.resetTransform()
        # yansıtma: ince ışık çizgileri ve bele doğru sönme
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
        for y in range(0, size.height(), 4):
            p.fillRect(0, y, size.width(), 1, ink(s.accent, 26))
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        fade = QLinearGradient(0, size.height() * .78, 0, size.height())
        fade.setColorAt(0, QColor(0, 0, 0, 255))
        fade.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillRect(image.rect(), fade)
        p.end()
        QPainter(self).drawImage(self.rect(), image)

    def _person(self, p, s, now, mood):
        t = now - self.began
        joy = mood in ("gul", "sevin")
        p.translate(17, 1.2 * math.sin(now * 1.6) - (abs(math.sin(t * 10)) * 3 if joy else 0) + 3)
        halo = QRadialGradient(75, 80, 84)
        halo.setColorAt(0, ink(s.main, 95))
        halo.setColorAt(1, ink(s.main, 0))
        p.fillRect(QRectF(-17, -6, 184, 200), halo)
        cloth = QLinearGradient(24, 110, 128, 185)
        for at, color, share in ((0, s.main, .42), (.35, s.main, .22), (1, s.main, .08)):
            cloth.setColorAt(at, blend("#101a2a", color, share))
        rim = QPen(ink(s.accent, 200), 1.1)
        p.setPen(Qt.PenStyle.NoPen)
        dark = QLinearGradient(0, 84, 0, 112)
        dark.setColorAt(0, QColor("#99603f"))
        dark.setColorAt(1, QColor("#d49c75"))
        p.setBrush(dark)
        p.drawPath(NECK)
        # ceket
        p.setPen(rim)
        p.setBrush(cloth)
        p.drawPath(COAT)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(blend("#dfe8f2", s.main, .18))
        p.drawPath(SHIRT)
        p.setBrush(dark)
        p.drawPath(shape((65, 104), (75, 119), (85, 104), (82, 112, 68, 112, 65, 104)))
        for k in (-1, 1):
            at = lambda x: 75 + k * x
            p.setPen(QPen(ink("#05080f", 190), 1))
            p.setBrush(blend("#1a2940", s.main, .26 if k < 0 else .16))
            p.drawPath(shape((at(14), 103), (at(25), 111), (at(20), 121), (at(23), 125), (at(1), 152), (at(1), 134)))
            p.setPen(QPen(ink(s.accent, 210), 1.3, cap=ROUND))
            p.drawPolyline([QPointF(at(25), 111), QPointF(at(20), 121), QPointF(at(23), 125), QPointF(at(1), 152)])
            p.setPen(QPen(ink("#05080f", 150), 1.4, cap=ROUND))
            p.drawLine(QPointF(at(37), 150), QPointF(at(38), 192))
        p.setPen(QPen(ink(s.accent, 150), 1.2))
        p.drawLine(QPointF(75, 152), QPointF(75, 192))
        if mood == "salla":
            self._arm(p, s, cloth, 1, (134, 158), math.radians(-94 + 17 * math.sin(t * 10)))
        elif joy:
            for k in (-1, 1):
                self._arm(p, s, cloth, k, (75 + k * 61, 156), math.radians(-90 + k * 6 + 9 * math.sin(t * 10 + k)))
        # baş, boyundan döner
        p.save()
        p.translate(75, 92)
        p.rotate(4 * math.sin(t * 5) if mood in ("gul", "dil") else 3.5 * self.eyes[0] + 1.2 * math.sin(now * .7))
        p.translate(-75, -92 + (3 if mood == "uzgun" else 0) + 1.2 * self.eyes[1])
        self._head(p, s, mood, now, t)
        p.restore()

    @staticmethod
    def _arm(p, s, cloth, side, elbow, turn):
        """Kalkmış kol ve açık el. turn: ön kolun yönü."""
        u = QPointF(math.cos(turn), math.sin(turn))
        v = QPointF(-u.y(), u.x()) * side            # başparmak tarafı -v
        elbow = QPointF(*elbow)
        wrist = elbow + u * 40
        sleeve = QPainterPath(QPointF(75 + side * 42, 133))
        sleeve.lineTo(elbow)
        sleeve.lineTo(wrist)
        for color, wide in ((ink(s.accent, 200), 19), (cloth, 17)):
            pen = QPen(color, wide) if isinstance(color, QColor) else QPen(color, wide)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(pen)
            p.drawPath(sleeve)
        hand = wrist + u * 5
        parts = [(hand, hand + u * 9, 11.5), (hand - v * 3 + u * 1, hand - v * 11 + u * 9, 4.6)]
        for off, long, lean in ((-4.6, 11.5, -.20), (-1.5, 14, -.06), (1.6, 13, .08), (4.7, 9.5, .24)):
            base = hand + u * 10 + v * off
            parts.append((base, base + u * long + v * (long * lean), 3.6))
        for color, more in ((SHADE, 1.3), (SKIN, 0)):
            for a, b, wide in parts:
                p.setPen(QPen(QColor(color), wide + more, cap=ROUND))
                p.drawLine(a, b)
        p.setPen(QPen(QColor(SKIN), 7, cap=Qt.PenCapStyle.FlatCap))
        p.drawLine(wrist, hand)
        p.setPen(QPen(ink(s.accent), 2.2))
        p.drawLine(wrist - v * 9, wrist + v * 9)

    def _head(self, p, s, mood, now, t):
        dx, dy = 2.2 * self.eyes[0], 1.4 * self.eyes[1]
        p.setPen(Qt.PenStyle.NoPen)
        for k in (-1, 1):
            p.setBrush(QColor(SKIN if k < 0 else "#c98d68"))
            p.drawEllipse(QPointF(75 + k * 24, 63), 3.8, 7)
            p.setBrush(ink(SHADE, 150))
            p.drawEllipse(QPointF(75 + k * 24.4, 63), 1.7, 4)
        skin = QLinearGradient(52, 34, 98, 88)
        for at, color in ((0, "#f8d3b2"), (.5, SKIN), (1, "#bf835e")):
            skin.setColorAt(at, QColor(color))
        p.setBrush(skin)
        p.drawPath(FACE)
        p.save()
        p.setClipPath(FACE)
        p.setBrush(ink("#7d4630", 46))                  # saçın gölgesi, elmacık ve çene altı
        p.drawPath(MOP.translated(0, 3.5))
        p.drawPath(shape((99, 58), (92, 74), (84, 95), (99, 95)))
        warm = mood in ("salla", "gul", "gulumse", "sevin", "dil")
        for k in (-1, 1):
            blush = QRadialGradient(75 + k * 14 + dx, 73, 8)
            blush.setColorAt(0, ink("#e2705c", 85 if warm else 38))
            blush.setColorAt(1, ink("#e2705c", 0))
            p.setBrush(blush)
            p.drawEllipse(QPointF(75 + k * 14 + dx, 73), 8, 6)
        p.restore()
        # saç
        hair = QLinearGradient(54, 14, 98, 56)
        hair.setColorAt(0, blend(HAIR_LIGHT, s.main, .28))
        hair.setColorAt(.45, QColor(HAIR))
        hair.setColorAt(1, QColor("#0e0c11"))
        p.setBrush(hair)
        p.drawPath(MOP)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for x, y, a, b, c, d in ((55, 38, 56, 24, 70, 19), (62, 39, 63, 27, 78, 18), (70, 37, 74, 26, 88, 20), (78, 36, 84, 28, 96, 27), (86, 40, 93, 34, 100, 38)):
            strand = QPainterPath(QPointF(x, y))
            strand.quadTo(a, b, c, d)
            p.setPen(QPen(ink(blend(HAIR_LIGHT, s.accent, .3), 120), .9, cap=ROUND))
            p.drawPath(strand)
        p.setPen(QPen(ink(s.accent, 120), .9))           # sağdan vuran ışık
        edge = QPainterPath(QPointF(98, 60))
        edge.cubicTo(96, 78, 90, 87, 82, 93)
        p.drawPath(edge)
        for k in (-1, 1):
            self._eye(p, s, 75 + k * 11.5 + dx, 60 + dy, k, mood, now)
        # burun
        nose = QPainterPath(QPointF(76.5 + dx * 1.3, 62 + dy))
        nose.quadTo(79.5 + dx * 1.4, 70 + dy, 78 + dx * 1.4, 72.5 + dy)
        nose.quadTo(75 + dx * 1.4, 74.8 + dy, 72.4 + dx * 1.4, 72.8 + dy)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(ink("#8a4f35", 170), 1.1, cap=ROUND))
        p.drawPath(nose)
        self._mouth(p, 75 + dx, 81.5 + dy, mood, t)

    def _eye(self, p, s, x, y, k, mood, now):
        lash = QPen(QColor("#24161a"), 1.7, cap=ROUND)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if mood in ("gul", "sevin") or mood == "dil" and k == 1:            # gülerken kapanan, kırpılan göz
            p.setPen(lash)
            arc = QPainterPath(QPointF(x - 5.5, y + 1.2))
            arc.quadTo(x, y - 4.4, x + 5.5, y + 1.2)
            p.drawPath(arc)
        elif self.blink < now:
            p.setPen(lash)
            p.drawLine(QPointF(x - 5.4, y + 1), QPointF(x + 5.4, y + 1))
        else:
            tall = 4.2 if mood in ("salla", "gulumse") else 6.0 if self.state == "dinliyor" else 5.2
            eye = shape((x - 6, y + .6), (x, y - tall, x + 6, y), (x, y + tall * .8, x - 6, y + .6))
            p.save()
            p.setClipPath(eye)
            p.fillPath(eye, QColor("#f7f8fb"))
            p.setPen(Qt.PenStyle.NoPen)
            at = QPointF(x + 1.7 * self.eyes[0], y + 1.1 * self.eyes[1])
            for r, color in ((3.1, blend("#16324a", s.main, .35)), (2.4, QColor(s.main)), (1.35, QColor("#06090f"))):
                p.setBrush(color)
                p.drawEllipse(at, r, r)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(at + QPointF(-1, -1.1), .8, .8)
            p.restore()
            p.setPen(lash)
            p.setBrush(Qt.BrushStyle.NoBrush)
            lid = QPainterPath(QPointF(x - 6, y + .6))
            lid.quadTo(x, y - tall, x + 6, y)
            p.drawPath(lid)
        # kaş
        up = {"uzgun": 0, "salla": 2, "gul": 2, "sevin": 2, "gulumse": 1}.get(mood, 1.5 if self.state == "dinliyor" else 0)
        inner, outer = (-2.5, 1.5) if mood == "uzgun" else (0, 0)
        brow = QPainterPath(QPointF(x - k * 6, y - 7.6 - up + inner))
        brow.quadTo(x + k * 1.5, y - 10.8 - up, x + k * 7, y - 7 - up + outer)
        p.setPen(QPen(QColor(HAIR), 2.3, cap=ROUND))
        p.drawPath(brow)

    def _mouth(self, p, x, y, mood, t):
        lip, dark = QPen(QColor("#a2503f"), 1.5, cap=ROUND), QColor("#4a1519")
        talk = min(1.0, self.mouth) if self.state == "konusuyor" and not mood else 0
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(lip)
        if mood in ("gul", "sevin", "dil"):
            deep = 11 + 2.5 * abs(math.sin(t * 10)) if mood != "dil" else 8
            mouth = shape((x - 9.5, y - 2), (x, y + .5, x + 9.5, y - 2), (x + 6, y + deep - 2, x, y + deep - 2), (x - 6, y + deep - 2, x - 9.5, y - 2))
            p.save()
            p.setClipPath(mouth)
            p.fillPath(mouth, dark)
            p.fillRect(QRectF(x - 10, y - 3, 20, 5.2), QColor("#fbfbfd"))       # dişler
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#d9656f"))
            p.drawEllipse(QPointF(x, y + deep - 1), 5.5, 3.4)
            p.restore()
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(lip)
            p.drawPath(mouth)
            if mood == "dil":
                out = min(1.0, t * 5) * (1 if t < LAST["dil"] - .4 else .3)
                p.setPen(QPen(QColor("#b8434f"), .9))
                p.setBrush(QColor("#ea7680"))
                p.drawRoundedRect(QRectF(x - 4.6, y + 1.5, 9.2, 5 + 9 * out), 4.6, 4.6)
                p.drawLine(QPointF(x, y + 3), QPointF(x, y + 3 + 7 * out))
        elif talk > .06:
            wide, tall = 7.6 - 2 * talk, 1.4 + 5.2 * talk
            p.setBrush(dark)
            p.drawEllipse(QPointF(x, y + 1), wide, tall)
            if tall > 3:
                p.fillRect(QRectF(x - wide * .62, y + 1.4 - tall, wide * 1.24, 1.8), QColor("#fbfbfd"))
        else:
            bend, wide = (-3.2, 6.5) if mood == "uzgun" else (6, 9) if mood in ("salla", "gulumse") else (2.4, 7)
            line = QPainterPath(QPointF(x - wide, y - bend * .25 + 1))
            line.quadTo(x, y + bend, x + wide, y - bend * .25 + 1)
            p.setPen(QPen(QColor("#8d4034"), 1.5, cap=ROUND))
            p.drawPath(line)
            p.setPen(QPen(ink("#8a4f35", 90), 1.2, cap=ROUND))
            p.drawLine(QPointF(x - 3, y + 5.6 + max(0, bend * .3)), QPointF(x + 3, y + 5.6 + max(0, bend * .3)))
