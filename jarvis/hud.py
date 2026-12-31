"""Ekran parçaları: arka plan, karakterlerin çekirdekleri, kartlar, düğmeler.

Çizimler bu uygulama için yapıldı; genel düzen (iki yanda açılı cam ekranlar, beyaz başlıklı küçük pencereler, ortada çekirdek)
film atölyelerinin ekran dilinden esinlenir. Hiçbir logo, film karakteri ya da hazır görsel kullanılmadı. Kart taşıma fikri ve bazı kartların içeriği, önceki sürümde Alp Ünlü'nün JARVIS V3
projesinden uyarlanmıştı; o bölümler için lisans: PolyForm Noncommercial 1.0.0 (LISANS-JARVIS-V3.md).
Required Notice: Copyright Alp Ünlü (https://github.com/alpunlu12-commits/jarvis)
Required Notice: İlk mimari FatihMakes'in projesine dayanır, izniyle (https://github.com/FatihMakes).
"""
from __future__ import annotations

import math
import random
import sys
import time
from pathlib import Path
from dataclasses import replace
from datetime import datetime

import numpy as np
import psutil
from PyQt6.QtCore import QEvent, QLineF, QObject, QPoint, QPointF, QRect, QRectF, QSize, QSizeF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QConicalGradient, QCursor, QFont, QFontMetricsF, QLinearGradient, QMouseEvent, QPainter, QPen, QPixmap, QPolygonF, QRadialGradient, QTransform
from PyQt6.QtWidgets import QApplication, QFrame, QGraphicsEffect, QPushButton, QWidget

from . import dil, persona, world
from .orb import Orb, WARM
from .rings import Rings

GOOD, BAD = "#58d68d", "#ff6b5e"
STRIP = 8                        # en üstteki boşluk
TOP, EDGE, GAP = STRIP + 52, 24, 14      # üst çubuk, kenar boşluğu, ara
DISPLAY = "Bahnschrift"
MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


class Skin:
    """O anki renkler. Karakter değişince arayüz burayı değiştirir."""
    now = persona.ALL["jarvis"]

    @classmethod
    def use(cls, who, main=None):
        cls.now = replace(persona.ALL[who], main=main) if main else persona.ALL[who]


def font(size, weight=400, family="Segoe UI Variable Text", spacing=0.0) -> QFont:
    f = QFont(family)
    f.setPixelSize(int(size))
    f.setWeight(QFont.Weight(weight))
    if spacing:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return f


def tag(size=12, weight=400) -> QFont:
    """Etiketlerin yazısı."""
    return font(size + 1, weight + 100)


def cased(words) -> str:
    """Türkçe ilk harf büyük."""
    return ("İ" if words[0] == "i" else words[0].upper()) + words[1:] if words else words


def ink(color, alpha=255) -> QColor:
    c = QColor(color)
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


def blend(a, b, t) -> QColor:
    a, b = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * t) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])))


def text(p, box, words, color, f, align=Qt.AlignmentFlag.AlignLeft):
    p.setPen(QColor(color) if isinstance(color, str) else color)
    p.setFont(f)
    told = dil.tr(words)
    if told != words:                       # çeviri uzunsa yerine sığsın
        room, wide = max(QRectF(box).width(), p.fontMetrics().horizontalAdvance(words)), p.fontMetrics().horizontalAdvance(told)
        if wide > room > 0 and f.pixelSize() > 0:
            f = QFont(f)
            f.setPixelSize(max(9, int(f.pixelSize() * max(.72, room / wide))))
            p.setFont(f)
            told = p.fontMetrics().elidedText(told, Qt.TextElideMode.ElideRight, int(room) + 2)
        words = told
    p.drawText(box, align | Qt.AlignmentFlag.AlignVCenter, words)


def bloom(p, sheet, power=.6):
    """Işık taşması: parlak yerler çevresine yayılır. sheet, painter'ın çizdiği alanla aynı boyda saydam resimdir."""
    w, h, soft = sheet.width(), sheet.height(), Qt.TransformationMode.SmoothTransformation
    ratio = sheet.devicePixelRatio()
    box = QRectF(0, 0, w / ratio, h / ratio)
    near = sheet.scaled(max(1, w // 5), max(1, h // 5), Qt.AspectRatioMode.IgnoreAspectRatio, soft)
    far = near.scaled(max(1, w // 22), max(1, h // 22), Qt.AspectRatioMode.IgnoreAspectRatio, soft)
    p.save()
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
    for small, share in ((near, power), (far, power * .9)):
        small.setDevicePixelRatio(1)
        p.setOpacity(min(1.0, share))
        p.drawPixmap(box, small, QRectF(small.rect()))
    p.restore()


def sheet_for(widget) -> QPixmap:
    ratio = widget.devicePixelRatioF()
    sheet = QPixmap(widget.size() * ratio)
    sheet.setDevicePixelRatio(ratio)
    sheet.fill(Qt.GlobalColor.transparent)
    return sheet


def slab(x, y, w, h, c=12.0) -> QPolygonF:
    """Sağ üst ve sol alt köşesi kesik levha."""
    return QPolygonF([QPointF(*q) for q in ((x, y), (x + w - c, y), (x + w, y + c), (x + w, y + h), (x + c, y + h), (x, y + h - c))])


def arc(p, cx, cy, r, start, span, color, wide):
    """start ve span derece; 0 sağ, artı yön saatin tersi."""
    p.setPen(QPen(color, wide, cap=Qt.PenCapStyle.FlatCap))
    p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), int(start * 16), int(span * 16))


def ticks(p, cx, cy, r0, r1, count, color, wide=1.0, turn=0.0, start=0.0, span=math.tau):
    a = start + turn + np.arange(count) * span / count
    c, s = np.cos(a), np.sin(a)
    p.setPen(QPen(color, wide))
    p.drawLines([QLineF(*q) for q in np.stack([cx + r0 * c, cy - r0 * s, cx + r1 * c, cy - r1 * s], 1).tolist()])


def gauge(p, cx, cy, r, share, color, base):
    """Halka gösterge: ince dış çizgi, kalın dolum, iç çentikler."""
    share = max(0.0, min(1.0, share))
    p.setBrush(Qt.BrushStyle.NoBrush)
    arc(p, cx, cy, r, 0, 360, ink(base, 90), 1)
    arc(p, cx, cy, r * .84, 90, -360, ink(base, 48), r * .17)
    arc(p, cx, cy, r * .84, 90, -360 * share, color, r * .17)
    ticks(p, cx, cy, r * .62, r * .69, 24, ink(base, 110))


# ------------------------------------------------------------------ düğmeler
class TopItem(QPushButton):
    """Üst çubuktaki yazı düğmesi. Açılıp kapananların başında ışık vardır."""

    def __init__(self, parent, words, slot, lamp=False):
        super().__init__(words, parent)
        self.lamp, self.tint, self.on, self.letter = lamp, None, False, 12
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(slot)

    def set(self, words, on=False, tint=None):
        if (words, on, tint) != (self.text(), self.on, self.tint):
            self.on, self.tint = on, tint
            self.setText(words)
            self.update()

    def need(self, size) -> int:
        return int(QFontMetricsF(tag(size)).horizontalAdvance(cased(self.text()))) + (34 if self.lamp else 22)

    def paintEvent(self, _):
        p, s = QPainter(self), Skin.now
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, x = self.width(), self.height(), 11
        hot, tall = self.underMouse() or self.hasFocus(), min(30, h - 2)
        lit = QColor(self.tint or s.accent)
        if self.on or hot:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ink(lit if self.on else s.main, 40 if self.on else 26))
            p.drawPolygon(slab(1, (h - tall) / 2, w - 2, tall, 7))
            p.fillRect(QRectF(1, (h + tall) / 2 - 2, w - 9, 2), lit if self.on else ink(s.main, 150))
        if self.lamp:
            p.setPen(QPen(lit if self.on else ink(s.dim, 150), 1.6))
            p.setBrush(lit if self.on else Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(14, h / 2), 3.4, 3.4)
            x = 24
        text(p, QRectF(x, 0, w - x, h), cased(self.text()), s.text if hot or self.on else s.dim, tag(self.letter))


class Tab(QPushButton):
    """Karakter seçme düğmesi: kendi renginde bir damla."""

    def __init__(self, parent, who, slot):
        super().__init__(who.name, parent)
        self.who, self.active = who, False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(slot)

    def paintEvent(self, _):
        p, w, h = QPainter(self), self.width(), self.height()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c, hot = self.who.main, self.underMouse() or self.hasFocus()
        p.setPen(QPen(ink(c, 200 if self.active else 0), 1.2))
        p.setBrush(ink(c, 60 if self.active else 34 if hot else 16))
        p.drawPolygon(slab(1, 1, w - 2, h - 2, 9))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c))
        f = tag(13)
        wide = QFontMetricsF(f).horizontalAdvance(self.text())
        x = (w - wide - 16) / 2
        p.drawEllipse(QPointF(x + 4, h / 2), 4 if self.active else 3, 4 if self.active else 3)
        text(p, QRectF(x + 16, 0, w, h), self.text(), Skin.now.text if self.active or hot else Skin.now.dim, f)


class DockItem(QPushButton):
    """Alttaki yuvarlak düğme; simgesini kendisi çizer."""
    W, H = 74, 74

    def __init__(self, parent, icon, words, slot):
        super().__init__(words, parent)
        self.icon = icon
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(words)
        self.clicked.connect(slot)

    def paintEvent(self, _):
        p, s, hot = QPainter(self), Skin.now, self.underMouse() or self.hasFocus()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy, r, c = self.width() / 2, 28.0, 26.0, QColor(Skin.now.accent if hot else Skin.now.main)
        glow = QRadialGradient(cx, cy, r)
        glow.setColorAt(0, ink(c, 110 if hot else 50))
        glow.setColorAt(1, ink(c, 8))
        p.setPen(QPen(c, 2.4))
        p.setBrush(glow)
        p.drawEllipse(QPointF(cx, cy), r - 2, r - 2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(3):
            arc(p, cx, cy, r - 7, 20 + 120 * k + (30 if hot else 0), 70, ink(c, 130), 1.4)
        p.translate(cx, cy)
        p.setPen(QPen(QColor(s.text), 1.8, cap=Qt.PenCapStyle.RoundCap, join=Qt.PenJoinStyle.RoundJoin))
        getattr(self, "_" + self.icon)(p)
        p.resetTransform()
        p.scale(1, 1)
        text(p, QRectF(0, 56, self.width(), 18), self.text(), s.text if hot else blend(s.dim, s.text, .45), tag(10), Qt.AlignmentFlag.AlignHCenter)

    @staticmethod
    def _lines(p, *rows, closed=False):
        for row in rows:
            shape = QPolygonF([QPointF(*q) for q in row])
            p.drawPolygon(shape) if closed else p.drawPolyline(shape)

    def _kameralar(self, p):                 # dünya
        p.drawEllipse(QPointF(0, 0), 10, 10)
        p.drawEllipse(QPointF(0, 0), 4.5, 10)
        self._lines(p, ((-10, 0), (10, 0)))

    def _tara(self, p):
        for x in (-1, 1):
            for y in (-1, 1):
                self._lines(p, ((x * 9, y * 4), (x * 9, y * 9), (x * 4, y * 9)))
        p.drawEllipse(QPointF(0, 0), 3, 3)

    def _masa(self, p):
        self._lines(p, ((0, -10), (9, -5), (9, 5), (0, 10), (-9, 5), (-9, -5)), closed=True)
        self._lines(p, ((-9, -5), (0, 0), (9, -5)), ((0, 0), (0, 10)))

    def _nobet(self, p):
        self._lines(p, ((0, -10), (8, -7), (8, 1), (0, 10), (-8, 1), (-8, -7)), closed=True)
        self._lines(p, ((-3, -1), (-1, 2), (4, -4)))

    def _gorsel(self, p):
        p.drawRect(QRectF(-10, -8, 20, 16))
        self._lines(p, ((-10, 5), (-4, -1), (0, 3), (4, -2), (10, 4)))

    def _cek(self, p):
        self._lines(p, ((-10, -5), (-5, -5), (-3, -8), (3, -8), (5, -5), (10, -5), (10, 8), (-10, 8)), closed=True)
        p.drawEllipse(QPointF(0, 1), 4, 4)

    def _deney(self, p):
        self._lines(p, ((-10, 8), (-7, 0), (-3, -6), (1, -8), (5, -5), (8, 1), (10, 8)))
        p.drawEllipse(QPointF(1, -8), 2, 2)

    def _ders(self, p):
        self._lines(p, ((0, -5), (-10, -8), (-10, 6), (0, 9), (10, 6), (10, -8), (0, -5), (0, 9)))

    def _saglik(self, p):
        self._lines(p, ((-11, 0), (-5, 0), (-2, -8), (2, 8), (5, 0), (11, 0)))


# ------------------------------------------------------------------ kartlar
class Tilt(QGraphicsEffect):
    """Kartı içindekilerle birlikte açılı cam ekrandaymış gibi eğer; fare de eğik görüntüye göre çalışır."""

    def __init__(self, card):
        super().__init__(card)
        self.map, self.back = QTransform(), QTransform()

    def shape(self, box, quad):
        self.map, self.back = QTransform(), QTransform()
        QTransform.quadToQuad(QPolygonF([box.topLeft(), box.topRight(), box.bottomRight(), box.bottomLeft()]), quad, self.map)
        self.back = self.map.inverted()[0]
        self.update()

    def flat(self, spot) -> QPointF:
        return self.back.map(QPointF(spot))

    def draw(self, p):
        sheet, at = self.sourcePixmap(Qt.CoordinateSystem.LogicalCoordinates, QGraphicsEffect.PixmapPadMode.NoPad)
        if sheet.isNull():
            return
        p.save()
        p.setTransform(self.map, True)
        p.setRenderHints(QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.Antialiasing)
        p.drawPixmap(at, sheet)
        p.restore()


class Straight(QObject):
    """Eğik karttaki listeye gelen fareyi, görünen yerin altındaki satıra çevirir."""
    KINDS = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseMove, QEvent.Type.MouseButtonDblClick)

    def __init__(self, card, area):
        super().__init__(card)
        self.card, self.area, self.busy, self.ours = card, area, False, True
        card.straight = self
        area.installEventFilter(self)

    def inside(self, flat) -> bool:
        return self.area.rect().contains(self.area.mapFrom(self.card, flat.toPoint()))

    def send(self, e, raw):
        """Karttaki raw noktasında görünen satıra olayı iletir."""
        spot = QPointF(self.area.mapFrom(self.card, self.card.tilt.flat(raw).toPoint()))
        self.busy = True
        try:
            QApplication.sendEvent(self.area, QMouseEvent(e.type(), spot, e.globalPosition(), e.button(), e.buttons(), e.modifiers()))
        finally:
            self.busy = False

    def eventFilter(self, target, e):
        if self.busy or e.type() not in self.KINDS or not self.card.tilt.isEnabled():
            return False
        raw = QPointF(target.mapTo(self.card, e.position().toPoint()))
        if e.type() == QEvent.Type.MouseButtonPress:
            self.ours = self.inside(self.card.tilt.flat(raw))
        if self.ours:
            self.send(e, raw)
        else:                    # listenin üstü gibi dursa da görünen yer kartın başlığı
            QApplication.sendEvent(self.card, QMouseEvent(e.type(), raw, e.globalPosition(), e.button(), e.buttons(), e.modifiers()))
        return True


class Panel(QFrame):
    """Başlığından fareyle, her yerinden yumrukla tutulup taşınan kart. Pencereden çıkarılırsa ayrı pencere olur."""
    drag = pyqtSignal(object, str)   # panel, "tut" / "tasi" / "birak" / "eve"

    HEAD = 21                        # beyaz başlık şeridi
    PAD = (4, 22, 4, 4)              # içindeki listenin kenar payı

    def __init__(self, parent, name, title):
        super().__init__(parent)
        self.home, self.name, self.title = parent, name, title
        self.setWindowTitle(title)
        self.tilt = Tilt(self)
        self.setGraphicsEffect(self.tilt)
        self.tilt.setEnabled(False)
        self._moved, self.flat = False, QSize()
        self.focus_until = 0.0
        self._pressed, self.straight, self._through = False, None, False
        self.folded, self.tall, self.zoom, self.big, self._sizing = False, 0, 1.0, None, None     # big: büyümeden önceki yeri
        self.letter, self._plain = 13, None
        self.setMouseTracking(True)

    @property
    def moved(self) -> bool:
        """Kullanıcı yerini değiştirdi mi. Yerinden çıkan kart düz durur."""
        return self._moved

    @moved.setter
    def moved(self, on):
        self._moved = on
        if on:
            self.tilt.setEnabled(False)
        self._fit()

    def lay(self, shape):
        """Kartı açılı ekrandaki dörtgene oturtur (sol üst, sağ üst, sağ alt, sol alt; pencere koordinatı)."""
        box = shape.boundingRect().toAlignedRect()
        self.setGeometry(box)
        side = lambda a, b: math.hypot(a.x() - b.x(), a.y() - b.y())
        a, b, c, d = shape
        self.flat = QSize(min(box.width(), round((side(a, b) + side(d, c)) / 2)), min(box.height(), round((side(a, d) + side(b, c)) / 2)))
        self.tilt.setEnabled(True)
        self._fit()
        self.tilt.shape(QRectF(QPointF(0, 0), QSizeF(self.flat)), shape.translated(-box.x(), -box.y()))

    def face(self) -> QSize:
        """Kartın eğilmeden önceki boyu: içindekiler buna göre dizilir ki yazılar ezilmesin."""
        return self.flat if self.tilt.isEnabled() else self.size() / self.zoom

    def resizeEvent(self, e):
        """Büyüyen kartın yazısı ve çizimi de büyür."""
        super().resizeEvent(e)
        if self.folded:
            return
        base, free = self.flat, self.moved and not self.flat.isEmpty()
        if not self.layout():
            self.zoom = max(1.0, min(self.width() / base.width(), self.height() / base.height())) if free else 1.0
        elif self.straight:
            size = round(13 * max(1.0, min(1.7, self.width() / base.width()))) if free else 13
            if size != self.letter:
                self.letter = size
                self.straight.area.parentWidget().setStyleSheet(f"font-size: {size}px;" if size > 13 else "")

    def _fit(self):
        if self.layout():
            l, t, r, b = self.PAD
            extra = self.size() - self.face()
            self.layout().setContentsMargins(l, t, r + max(0, extra.width()), b + max(0, extra.height()) + (13 if self.moved else 0))      # yerinden çıkan kartta köşe tutamağına yer

    def flat_pos(self, e) -> QPointF:
        return self.tilt.flat(e.position()) if self.tilt.isEnabled() else e.position() / self.zoom

    def fold(self):
        """Başlıktaki çizgi: kartı başlığına kadar toplar, yeniden basınca açar."""
        self.folded = not self.folded
        for w in self.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly):
            w.setVisible(not self.folded)
        if self.moved and self.folded:
            self.tall = self.height()
            self.resize(self.width(), round((self.HEAD - 2) * self.zoom))
        elif self.moved and self.tall:
            self.resize(self.width(), self.tall)
        self.tall = self.tall if self.folded else 0
        self.update()

    def enlarge(self, on=None):
        """Kartı ekranın ortasında büyütür; yeniden çağrılınca eski yerine ve boyuna döndürür."""
        on = self.big is None if on is None else on
        if on == (self.big is not None):
            return
        if not on:
            spot, self.big = self.big, None
            if spot.isEmpty():
                self.drag.emit(self, "eve")
            else:
                self.setGeometry(spot)
            return
        if self.folded:
            self.fold()
        self.big = QRect(self.geometry()) if self.moved else QRect()
        if self.floating:
            room = self.screen().availableGeometry()
            room = room.adjusted(room.width() // 16, room.height() // 16, -room.width() // 16, -room.height() // 16)
        else:
            foot = getattr(self.home, "line", self.home.height())
            room = QRect(self.home.width() // 10, TOP + 6, self.home.width() * 8 // 10, max(160, foot - TOP - 20))
        base = self.size() if self.flat.isEmpty() else self.flat
        share = min(room.width() / base.width(), room.height() / base.height(), 4.5)
        wide, tall = (room.width() * 6 // 10, room.height()) if self.straight else (round(base.width() * share), round(base.height() * share))
        self.moved = True
        self.setGeometry(room.center().x() - wide // 2, room.center().y() - tall // 2, wide, tall)
        self.raise_()

    def _corner(self, e) -> bool:
        """Yerinden çıkmış kartın sağ alt köşesi."""
        return self.moved and not self.folded and e.position().x() > self.width() - 20 and e.position().y() > self.height() - 20

    @property
    def floating(self):
        return self.isWindow()

    def float_out(self):
        if not self.floating:
            spot, size = self.mapToGlobal(self.rect().topLeft()), self.size()
            self.setParent(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
            self.setGeometry(spot.x(), spot.y(), size.width(), size.height())
            self.show()
        self.moved = True

    def dock(self, spot=None):
        """Ana pencereye döner. spot verilirse orada kalır, verilmezse kendi yerine oturur."""
        if self.floating:
            self.setParent(self.home, Qt.WindowType.Widget)
        if spot is None:
            if self.folded:
                self.fold()
            self.big = None
        self.moved = spot is not None
        if spot is not None:
            self.move(max(0, min(self.home.width() - self.width(), spot.x())), max(0, min(self.home.height() - 60, spot.y())))
        self.show()
        self.raise_()

    def highlight(self, seconds=5.0):
        self.focus_until = time.monotonic() + seconds
        self.raise_()
        self.update()
        QTimer.singleShot(int(seconds * 1000) + 100, self.update)

    def mousePressEvent(self, e):
        flat = self.flat_pos(e)
        self._through = bool(self.straight and self.tilt.isEnabled() and self.straight.inside(flat))
        if self._through:            # görünen yer liste, altındaki ham nokta kart
            self.straight.send(e, e.position())
        elif e.button() == Qt.MouseButton.LeftButton and self._corner(e):
            self._sizing = e.globalPosition().toPoint(), self.size()
        elif e.button() == Qt.MouseButton.LeftButton and self._button(flat):
            self._button(flat)()
        elif e.button() == Qt.MouseButton.LeftButton and flat.y() < self.HEAD + 4:
            self._pressed = True
            self.drag.emit(self, "tut")

    def _button(self, flat):
        """Başlıktaki düğme: çizgi toplar, kare büyütür."""
        far = self.face().width() - flat.x()
        if self.title and flat.y() < self.HEAD + 4 and 0 <= far < 52:
            return self.fold if far < 28 else self.enlarge
        return None

    def mouseDoubleClickEvent(self, e):
        """Başlığa çift tık: yerinden çıkmış kart yerine oturur, yerindeki kart büyür."""
        flat = self.flat_pos(e)
        if e.button() == Qt.MouseButton.LeftButton and self.title and flat.y() < self.HEAD + 4 and not self._button(flat):
            self._pressed = False
            if self.moved:
                self.drag.emit(self, "eve")
            else:
                self.enlarge(True)
        else:
            self.mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._sizing:
            start, size = self._sizing
            far = e.globalPosition().toPoint() - start
            self.resize(max(200, size.width() + far.x()), max(120, size.height() + far.y()))
            return
        if not e.buttons():
            if self._corner(e) != (self._plain is not None):
                if self._plain is None:
                    self._plain = self.cursor()
                    self.setCursor(Qt.CursorShape.SizeFDiagCursor)
                else:
                    self.setCursor(self._plain)
                    self._plain = None
            return
        if self._through:
            self.straight.send(e, e.position())
        elif self._pressed:
            self.drag.emit(self, "tasi")

    def mouseReleaseEvent(self, e):
        if self._sizing:
            self._sizing = None
        elif self._through:
            self._through = False
            self.straight.send(e, e.position())
        elif self._pressed:
            self._pressed = False
            self.drag.emit(self, "birak")

    def paintEvent(self, _):
        p, s = QPainter(self), Skin.now
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        w, h = self.face().width(), self.face().height()
        if self.floating or self.moved:
            p.fillRect(self.rect(), ink(s.bg, 255 if self.floating else 238))
        p.scale(self.zoom, self.zoom)
        p.setClipRect(0, 0, w, h)
        self.frame(p, w, h, s)
        if self.focus_until > time.monotonic():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(WARM), 3))
            p.drawRect(QRectF(1.5, 1.5, w - 3, h - 3))
        if self.moved and not self.folded:         # köşe tutamağı
            p.resetTransform()
            p.setClipping(False)
            p.setPen(QPen(ink(s.accent, 220), 1.6))
            x, y = self.width() - 3, self.height() - 3
            p.drawLines([QLineF(x - k, y, x, y - k) for k in (5, 10, 15)])

    def frame(self, p, w, h, s):
        """Koyu cam pencere ve beyaz başlık şeridi; sade ekranda yalnız ince çizgi ve küçük başlık."""
        if self.folded:
            h = self.HEAD - 2
        if getattr(self.home, "plain", False):
            self._bare(p, w, h, s)
            if not self.folded:
                self.body(p, w, h, s)
            return
        glass = QLinearGradient(0, 0, 0, h)
        glass.setColorAt(0, ink(blend(s.card, s.accent, .22), 120))
        glass.setColorAt(1, ink(blend(s.card, s.main, .10), 90))
        p.fillRect(QRectF(0, 0, w, h), glass)
        p.setPen(QPen(ink(s.accent, 80), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(.5, .5, w - 1, h - 1))
        if self.title:
            p.fillRect(QRectF(0, 0, w, self.HEAD - 3), ink(blend(s.text, s.accent, .12), 215))
            text(p, QRectF(8, 0, w - 62, self.HEAD - 3), cased(self.title), s.bg, font(13, 600, DISPLAY, .3))
            p.fillRect(QRectF(w - 24, 6, 16, 5), ink(s.bg, 170))
            if self.folded:
                p.fillRect(QRectF(w - 18.5, .5, 5, 16), ink(s.bg, 170))
            p.setPen(QPen(ink(s.bg, 190), 2))
            if self.big is None:
                p.drawRect(QRectF(w - 45, 4, 12, 10))
            else:                # büyükse: iç içe iki kare, eski boya döndürür
                p.drawRect(QRectF(w - 42, 3, 9, 7))
                p.drawRect(QRectF(w - 46, 7, 9, 7))
        if not self.folded:
            self.body(p, w, h, s)

    def _bare(self, p, w, h, s):
        veil = QLinearGradient(0, 0, w, 0)
        a, b = (150, 60) if self.x() < self.home.width() / 2 else (60, 150)
        veil.setColorAt(0, ink(blend(s.card, s.bg, .4), a))
        veil.setColorAt(1, ink(blend(s.card, s.bg, .4), b))
        p.fillRect(QRectF(0, 0, w, h), veil)
        if not self.title:
            return
        text(p, QRectF(9, 0, w - 66, self.HEAD - 2), cased(self.title), s.accent, font(13, 600, DISPLAY, .4))
        p.fillRect(QRectF(0, self.HEAD - 2, w, 1), ink(s.main, 90))
        p.fillRect(QRectF(0, self.HEAD - 3, 34, 3), ink(s.accent, 220))
        calm = ink(s.dim, 235 if self.underMouse() else 90)
        p.fillRect(QRectF(w - 23, 8, 14, 2), calm)
        if self.folded:
            p.fillRect(QRectF(w - 17, 2, 2, 14), calm)
        p.setPen(QPen(calm, 1.6))
        p.drawRect(QRectF(w - 44, 4, 11, 9))

    def body(self, p, w, h, s):
        pass


def pill(p, x, y, w, share, color, base, tall=6.0):
    """Dilimli dolum çubuğu."""
    count = max(6, int(w // 7))
    step, full = w / count, round(count * max(0.0, min(1.0, share)))
    for k in range(count):
        p.fillRect(QRectF(x + k * step, y, step - 2, tall), color if k < full else base)


class TimePanel(Panel):
    """Büyük saat, tarih ve günün geçen kısmı."""

    def body(self, p, w, h, s):
        now = datetime.now()
        big = min(h * .52, w * .40)
        text(p, QRectF(10, self.HEAD - 2, w - 12, big * 1.1), now.strftime("%H:%M"), s.text, font(big, 400, DISPLAY))
        text(p, QRectF(11, h - 42, w - 14, 20), f"{now.day} {MONTHS[now.month - 1]} {DAYS[now.weekday()]}", WARM, font(min(16, w * .1), 500, DISPLAY))
        full = now.hour + now.minute / 60
        step = (w - 22) / 24
        for k in range(24):
            p.fillRect(QRectF(11 + k * step, h - 18, step - 2, 11), ink(s.accent, 230 if k + 1 <= full else 70 + 160 * max(0, full - k) if k < full else 60))


class WeatherPanel(Panel):
    primary, city, details, span = "", "", ("Şehrini Ayarlar'a yaz",), None    # span: (şu an, en düşük, en yüksek)

    def body(self, p, w, h, s):
        self.title = cased(self.city) or "Hava"
        f = font(12)
        if not self.primary:
            text(p, QRectF(10, self.HEAD + 4, w - 16, h - self.HEAD - 8), self.details[0], s.dim, f, Qt.TextFlag.TextWordWrap)
            return
        big = min(h * .46, w * .30)
        text(p, QRectF(10, self.HEAD - 2, w * .5, big * 1.15), self.primary, s.text, font(big, 400, DISPLAY))
        text(p, QRectF(w * .48, self.HEAD, w * .52 - 6, big * 1.15), "\n".join(self.details), s.text, f, Qt.TextFlag.TextWordWrap)
        if self.span:            # günün en düşüğü ile en yükseği arasında şu an
            now, low, high = self.span
            y, x0, x1 = h - 16, 34, w - 34
            line = QLinearGradient(x0, 0, x1, 0)
            line.setColorAt(0, QColor(s.main))
            line.setColorAt(1, QColor(WARM))
            p.fillRect(QRectF(x0, y - 1.5, x1 - x0, 3), line)
            text(p, QRectF(6, y - 9, 27, 18), f"{low}°", s.dim, f)
            text(p, QRectF(x1 + 5, y - 9, 28, 18), f"{high}°", s.dim, f)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(s.text))
            p.drawEllipse(QPointF(x0 + (x1 - x0) * max(0, min(1, (now - low) / max(1, high - low))), y), 4.5, 4.5)


class SystemPanel(Panel):
    def __init__(self, *a):
        super().__init__(*a)
        self.values = {"İşlemci": 0, "Bellek": 0, "Disk": 0, "Pil": 100}

    def refresh(self):
        battery = psutil.sensors_battery()
        self.values = {"İşlemci": psutil.cpu_percent(), "Bellek": psutil.virtual_memory().percent,
                       "Disk": psutil.disk_usage(Path.home().anchor).percent, "Pil": battery.percent if battery else 100}

    def body(self, p, w, h, s):
        """Dört halka: işlemci, bellek, disk, pil."""
        mid, cell = Qt.AlignmentFlag.AlignHCenter, (w - 8) / 4
        r = min(cell / 2 - 5, (h - self.HEAD - 26) / 2)
        if r < 10:
            return
        for n, (name, value) in enumerate(self.values.items()):
            bad = value < 20 if name == "Pil" else value > 90
            cx, cy = 4 + cell * (n + .5), self.HEAD + (h - self.HEAD - 18) / 2
            gauge(p, cx, cy, r, value / 100, QColor(BAD if bad else GOOD if name == "Pil" else s.accent), s.accent)
            text(p, QRectF(cx - r, cy - r, 2 * r, 2 * r), f"{value:.0f}", s.text, font(max(10, r * .56), 600, DISPLAY), mid)
            text(p, QRectF(cx - cell / 2, h - 19, cell, 16), name, s.dim, font(11), mid)


class PlanPanel(Panel):
    """Takvim ve geri sayım."""
    events: list = []       # (ne zaman, ad)
    timer = None            # (kalan, toplam, mesaj)

    def body(self, p, w, h, s):
        y, f = self.HEAD + 3, font(12, 500, DISPLAY)

        def row(when, name, first):
            text(p, QRectF(10, y, 104, 19), cased(when), WARM if first else s.accent, f)
            p.setFont(f)
            text(p, QRectF(116, y, w - 124, 19), p.fontMetrics().elidedText(name, Qt.TextElideMode.ElideRight, int(w - 124)), s.text, f)
        if self.timer:
            left, total, words = self.timer
            row(f"{int(left) // 3600}:{int(left) // 60 % 60:02}:{int(left) % 60:02}" if left >= 3600 else f"{int(left) // 60:02}:{int(left) % 60:02}", words, True)
            pill(p, 10, y + 20, w - 20, left / max(1, total), QColor(WARM), ink(WARM, 40), 4)
            y += 30
        for n, (when, name) in enumerate(self.events[:max(0, int((h - y - 4) // 20))]):
            row(when, name, n == 0 and not self.timer)
            y += 20
        if not self.events and not self.timer:
            text(p, QRectF(10, y, w - 16, 20), "Boş", s.dim, f)


# ------------------------------------------------------------------ çekirdek
class CoreView(QWidget):
    """Karakterin yüzü. Yalnızca kendi karesini yeniler; boşta yavaşlar ki bilgisayarı yormasın."""
    clicked = pyqtSignal()
    picked = pyqtSignal(int)          # kadranın basılan dilimi
    turned = pyqtSignal(str)          # geçişin ortasında: renkler artık yeni karaktere dönebilir
    TURN = 2.2

    def __init__(self, parent):
        super().__init__(parent)
        self.who, self.old, self.turn_at, self._told = "jarvis", None, 0.0, True
        self.state, self.level, self.voice = "hazir", 0.0, 0.0
        self.energy, self.clock, self.last = .1, 0.0, time.monotonic()
        self.land, self.marks, self.spin, self.aim, self.aim_until = None, [], 20.0, None, 0.0
        self.face, self.face_until = (0.0, 0.0), 0.0
        self.lean, self.born = [0.0, 0.0], None     # bakış açısı (derece); açılış gösterisinin başı
        self.settled = False
        self.talks, self.grown = 0, 0.0             # reaktör konuştukça gelişir: konuşma sayısı ve o anki kuşak
        self.items, self.hot, self.facts = [], None, []      # kadranın yazıları, üstünde durulan dilim, köşe göstergeleri
        from . import kadran                        # hud'dan sonra yüklenir
        self.dial, self.sparks = kadran.Dial(), kadran.Sparks()
        self.setMouseTracking(True)
        self.orb, self.rings, self.plain = Orb(), Rings(), False      # plain: sade ekran, halkalı çekirdek
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Asistan")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(80)

    def become(self, who, instant=False):
        if who == self.who and self.old is None:
            return
        if instant or not self.isVisible() or self.width() < 60:
            self.who, self.old, self._told = who, None, True
            self.turned.emit(who)
        else:
            if self.old is not None and not self._told:  # yarım geçişi atla
                self.turned.emit(self.who)
            self.old, self.who, self.turn_at, self._told = self.who, who, time.monotonic(), False
        self._pace()

    def face_at(self, x, y):
        """Kameradaki yüzün yeri, -1..1."""
        self.face, self.face_until = (x, y), time.monotonic() + 1.6

    def look_at(self, lat, lon):
        self.aim, self.aim_until = (lat, lon), time.monotonic() + 14

    def fed(self):
        """Biri Jarvis'le konuştu: kıvılcımlar saçılır, yeterince konuşulunca reaktör bir kuşak gelişir."""
        self.talks += 1
        self.sparks.burst(130, 1.0, 1.0)
        self._pace()

    def goal(self) -> int:
        from . import reaktor
        return min(reaktor.LAST, self.talks // reaktor.NEED)

    def gen(self) -> float:
        return self.grown

    def charge(self) -> tuple[int, int] | None:
        """Bu kuşakta kaç konuşma oldu, kaç gerekiyor; yeni nesle varınca None."""
        from . import reaktor
        return None if self.goal() >= reaktor.LAST else (self.talks % reaktor.NEED, reaktor.NEED)

    def reach(self) -> float:
        """Çekirdeğin yarıçapı; kadran sığıyorsa kenara kadar açılır."""
        from . import kadran
        side = min(self.width(), self.height())
        if not self.plain:
            return side * .46
        return side * .47 if side * .47 >= kadran.SMALLEST else side * .418

    def dialed(self) -> bool:
        from . import kadran
        return self.plain and self.who == "jarvis" and self.old is None and self.reach() >= kadran.SMALLEST

    def _slice(self, e):
        c = QPointF(self.width() / 2, self.height() / 2)
        return self.dial.hit(e.position().x() - c.x(), e.position().y() - c.y(), self.reach(), len(self.items)) if self.dialed() else None

    def mouseMoveEvent(self, e):
        self.hot = self._slice(e)

    def leaveEvent(self, _):
        self.hot = None

    def _pace(self):
        busy = self.old is not None or self.born is None or time.monotonic() - self.born < 2.6 or self.state != "hazir" or self.energy > .16
        growing = self.who == "jarvis" and (self.grown < self.goal() or self.sparks.alive)       # dönüşürken akıcı, beklerken sakin
        want = 33 if growing or busy and self.state != "dinliyor" or self.voice > .01 else 80
        if self.timer.interval() != want:
            self.timer.setInterval(want)

    def animate(self):
        now = time.monotonic()
        dt, self.last = min(.2, now - self.last), now
        if not self.isVisible() or self.window().isMinimized():
            return
        goal = {"konusuyor": .25 + .75 * self.level, "dinliyor": .14 + min(.6, self.voice * 9), "hazir": .08}.get(
            self.state, .32 + .12 * math.sin(now * 3))
        self.energy += (goal - self.energy) * min(1, dt * 9)
        self.voice *= max(0.0, 1 - dt * 3)
        self.clock += dt * (.5 + 1.8 * self.energy)
        if self.born is None:
            self.born = now
        if self.grown < self.goal():
            from . import reaktor
            if self.grown % 1 < .9 and random.random() < dt * 14:       # dönüşürken de kıvılcım saçar
                self.sparks.burst(12, .8, .35)
            self.grown = min(float(self.goal()), self.grown + dt / reaktor.TURN)
        loud = max(self.level if self.state == "konusuyor" else 0.0, min(1.0, self.voice * 9))
        if loud > .15 and self.who == "jarvis":             # ses yükseldikçe daha çok
            self.sparks.burst(1 + int(5 * loud), .45 + .5 * loud)
        self.sparks.step(dt)
        here = QCursor.pos() - self.mapToGlobal(self.rect().center())       # fareye doğru hafifçe döner: derinlik böyle anlaşılır
        want = (max(-1.0, min(1.0, here.x() / 900)) * 15 + 6 * math.sin(self.clock * .5), max(-1.0, min(1.0, here.y() / 600)) * -12 + 5 * math.cos(self.clock * .37))
        if now < self.face_until:                                             # yüz görünüyorsa fareye değil ona bakar
            want = (self.face[0] * 18, self.face[1] * 14)
        self.lean = [a + (b - a) * min(1, dt * 3) for a, b in zip(self.lean, want)]
        if self.old is not None:
            t = (now - self.turn_at) / self.TURN
            if t >= .5 and not self._told:
                self._told = True
                self.turned.emit(self.who)
            if t >= 1:
                self.old = None
        self._pace()
        self.update()

    def mousePressEvent(self, e):
        c, here = QPointF(self.rect().center()), self._slice(e)
        if here is not None:
            self.picked.emit(here)
        elif math.hypot(e.position().x() - c.x(), e.position().y() - c.y()) < self.reach() * (.76 if self.dialed() else 1):
            self.clicked.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        self.parent().lay_back(p, self.geometry())
        r = self.reach()
        if r < 24:
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2, self.height() / 2
        if self.old is None:
            sheet = sheet_for(self)
            q = QPainter(sheet)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._draw(q, self.who, cx, cy, r)
            q.end()
            bloom(p, sheet, .5 + .35 * self.energy)
            p.drawPixmap(0, 0, sheet)
            return
        t = min(1.0, (time.monotonic() - self.turn_at) / self.TURN)
        color = persona.ALL[self.who].main
        if t < .5:  # eski çekirdek yırtılır
            sheet = QPixmap(self.size())
            sheet.fill(Qt.GlobalColor.transparent)
            q = QPainter(sheet)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._draw(q, self.old, cx, cy, r)
            q.end()
            y, force = 0, (t * 2) ** 2 * r * .5
            p.setOpacity(1 - (t * 2) ** 4)
            while y < self.height():
                tall = random.randint(6, 46)
                p.drawPixmap(QPoint(int(random.uniform(-force, force)), y), sheet, QRect(0, y, self.width(), tall))
                y += tall
            p.setOpacity(1)
            p.setPen(QPen(ink(color, 230), 2))
            lines = []
            for _ in range(int(90 * t)):
                a, d = random.uniform(0, math.tau), random.uniform(.1, 1.05) * r
                lines.append(QLineF(cx + d * math.cos(a), cy + d * math.sin(a), cx + d * 1.12 * math.cos(a), cy + d * 1.12 * math.sin(a)))
            if lines:
                p.drawLines(lines)
        else:       # yenisi açılır
            k = 1 - (1 - (t - .5) * 2) ** 3
            p.setOpacity(k)
            self._draw(p, self.who, cx, cy, r * (.35 + .65 * k))
            p.setOpacity(1)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(ink(color, 220 * (1 - k)), 3))
            p.drawEllipse(QPointF(cx, cy), r * 1.08 * k, r * 1.08 * k)

    def _draw(self, p, who, cx, cy, r):
        s = Skin.now if Skin.now.id == who else persona.ALL[who]
        halo = QRadialGradient(cx, cy, r * 1.05)
        halo.setColorAt(0, ink(s.main, 40 + 90 * self.energy))
        halo.setColorAt(.55, ink(s.main, 14 + 30 * self.energy))
        halo.setColorAt(1, ink(s.main, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cy), r * 1.05, r * 1.05)
        p.setBrush(Qt.BrushStyle.NoBrush)
        getattr(self, "_" + who)(p, cx, cy, r, s)

    @staticmethod
    def _dots(p, rows, color, alpha, wide):
        if len(rows):
            p.setPen(QPen(ink(color, alpha), wide, cap=Qt.PenCapStyle.RoundCap))
            p.drawPoints(QPolygonF([QPointF(*x) for x in rows.tolist()]))

    def _rim(self, p, cx, cy, r, s):
        """Üç karakterin ortak dış halkası."""
        ticks(p, cx, cy, r * .955, r * .985, 120, ink(s.main, 110), 1, self.clock * .05)
        ticks(p, cx, cy, r * .94, r * .995, 24, ink(s.main, 200), 1.6, self.clock * .05)

    def _jarvis(self, p, cx, cy, r, s):
        """Işık noktalarından küre; sesle kabarır, fareye doğru hafifçe döner."""
        t, e = self.clock, self.energy
        age = 9.0 if self.born is None else time.monotonic() - self.born
        born = 1 - (1 - max(0.0, min(1.0, age / 1.8))) ** 3
        from . import reaktor
        gen, loud = self.gen(), max(self.level if self.state == "konusuyor" else 0.0, min(1.0, self.voice * 9))
        if gen >= reaktor.LAST and not self.settled:
            reaktor.clear()
        self.settled = gen >= reaktor.LAST
        from . import kadran
        if self.plain and r >= kadran.SMALLEST:
            p.save()
            p.translate(cx, cy)
            self.dial.draw(p, r, t * 2, e, s, loud, born, gen, self.items, self.hot, self.facts, self.charge(), [a / 18 for a in self.lean])
            self.sparks.draw(p, r, s)
            p.restore()
            return
        if self.plain:
            from .gosterge import nest
            p.save()
            p.translate(cx, cy)
            p.setOpacity(p.opacity() * born)
            nest(p, r, t * 2, e, s)
            p.restore()
            self.rings.draw(p, cx, cy, r, t * 2, e, s, loud, born, ink, [a / 18 for a in self.lean], gen)
            return
        ratio = p.device().devicePixelRatioF()
        side = max(48, int(r * 2.16 * ratio))
        sheet = self.orb.image(side, t, e, s, (math.radians(self.lean[0]), -math.radians(self.lean[1])), born)
        half = side / ratio / 2
        p.save()
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        p.drawImage(QRectF(cx - half, cy - half, 2 * half, 2 * half), sheet)
        p.setPen(Qt.PenStyle.NoPen)
        for size, alpha in ((.60, 70), (.17 + .07 * e, 255)):          # ortadaki parlak çekirdek
            glow = QRadialGradient(cx, cy, r * size * 1.6)
            for at, color, share in ((0, "#ffffff", 1), (.3, s.text, .8), (.6, s.accent, .28), (1, s.main, 0)):
                glow.setColorAt(at, ink(color, alpha * share * born))
            p.setBrush(glow)
            p.drawEllipse(QPointF(cx, cy), r * size * 1.6, r * size * 1.6)
        flare = QLinearGradient(cx - r * .8, 0, cx + r * .8, 0)
        for at, alpha in ((0, 0), (.5, 70 + 130 * e), (1, 0)):
            flare.setColorAt(at, ink(s.text, alpha * born))
        p.fillRect(QRectF(cx - r * .8, cy - 1, r * 1.6, 2), flare)
        p.restore()
        p.save()
        p.translate(cx, cy)
        reaktor.draw(p, r * reaktor.size(gen) * .68, gen, t * 2, e, s, loud)
        self.sparks.draw(p, r * .72, s)
        p.restore()

    def _friday(self, p, cx, cy, r, s):
        """Konuştukça açılan, üst üste saydam yapraklı çiçek."""
        t, e, a = self.clock, self.energy, np.linspace(0, math.tau, 181)
        self._rim(p, cx, cy, r, s)
        for k in range(4):
            open_ = .52 + .30 * e + .05 * math.sin(t * 1.3 + k)
            size = r * (.86 - .16 * k) * (1 - open_ * .5 + open_ * .5 * np.abs(np.cos((3 + k % 2) * a + t * (.22 - .11 * k) + k)))
            color = blend(s.main, s.accent, k / 3)
            p.setPen(QPen(ink(color, 170), 1.5))
            p.setBrush(ink(color, 26 + 10 * k))
            p.drawPolygon(QPolygonF([QPointF(*q) for q in np.stack([cx + size * np.cos(a), cy + size * np.sin(a)], 1).tolist()]))
        ring = np.arange(21) * math.tau / 21 + t * .5
        self._dots(p, np.stack([cx + r * (.12 + .06 * e) * np.cos(ring), cy + r * (.12 + .06 * e) * np.sin(ring)], 1), s.text, 230, max(2.5, r * .014))
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _ultron(self, p, cx, cy, r, s):
        """Dönen dünya; son depremler nabız gibi atar."""
        if self.land is None:
            self.land = world.land()
        now, e, size = time.monotonic(), self.energy, r * .76
        tilt = 18.0
        self._rim(p, cx, cy, r, s)
        if self.aim and now < self.aim_until:
            self.spin += ((self.aim[1] - self.spin + 180) % 360 - 180) * .08
            tilt = max(-55.0, min(55.0, self.aim[0]))
        else:
            self.spin -= .22 + .5 * e
        self.tilt = getattr(self, "tilt", tilt) + (tilt - getattr(self, "tilt", tilt)) * .08
        lon, lat = math.radians(self.spin), math.radians(self.tilt)
        turn = np.array([[1, 0, 0], [0, math.cos(lat), -math.sin(lat)], [0, math.sin(lat), math.cos(lat)]]) @ np.array(
            [[math.cos(lon), 0, -math.sin(lon)], [0, 1, 0], [math.sin(lon), 0, math.cos(lon)]])
        dots = self.land @ turn.T
        for low, high, alpha, wide in ((.02, .35, 80, .008), (.35, .7, 160, .011), (.7, 1.1, 250, .014)):
            part = dots[(dots[:, 2] > low) & (dots[:, 2] <= high)]
            p.setPen(QPen(ink(s.main, alpha), max(1.6, r * wide), cap=Qt.PenCapStyle.RoundCap))
            p.drawPoints(QPolygonF([QPointF(cx + x * size, cy - y * size) for x, y in part[:, :2].tolist()]))
        p.setPen(QPen(ink(s.main, 150), 1.4))
        p.drawEllipse(QPointF(cx, cy), size, size)
        for k in range(3):      # dünyanın çevresinde eğik yörüngeler ve uyduları
            p.save()
            p.translate(cx, cy)
            p.rotate(-28 + 56 * k / 2)
            p.setPen(QPen(ink(s.accent, 60), 1))
            p.drawEllipse(QPointF(0, 0), r * .9, r * (.20 + .06 * k))
            b = self.clock * (.8 + .25 * k) + k * 2
            p.setPen(QPen(QColor(s.accent), max(4.0, r * (.02 + .03 * e)), cap=Qt.PenCapStyle.RoundCap))
            p.drawPoint(QPointF(r * .9 * math.cos(b), r * (.20 + .06 * k) * math.sin(b)))
            p.restore()
        for n, (mag, la, lo) in enumerate(self.marks):
            x, y, z = turn @ world.sphere(la, lo)
            if z > 0:
                beat = (now * .7 + n * .37) % 1
                at, big = QPointF(cx + x * size, cy - y * size), r * .02 * (mag - 3)
                p.setPen(QPen(ink(s.accent, 255 * (1 - beat)), 2))
                p.drawEllipse(at, big * (1 + 2 * beat), big * (1 + 2 * beat))
                p.setPen(QPen(QColor(s.accent), max(3, r * .02), cap=Qt.PenCapStyle.RoundCap))
                p.drawPoint(at)


# ---------------------------------------------------------------- ana ekran
class Hud(QWidget):
    """Arka plan ve yerleşim ölçüleri: üstte çubuk, solda sohbet ve bilgiler, ortada sahne, sağda göstergeler."""
    resized = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._back, self._shape = None, None
        self.plain = False                       # sade ekran: eğik cam yok, kartlar düz
        self.cyber = True                        # yan sütunlarda canlı göstergeler
        self.camera = self.slim = False          # slim: hologram, tarama ya da kamera açıkken yan ekranlar daralır
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)

    @property
    def docked(self) -> bool:
        """Alttaki düğmeler sığıyor mu."""
        return not self.plain and self.height() >= 760 and self.width() >= 780      # sade ekranda düğmeler "Diğer" menüsünde

    @property
    def bar(self) -> int:
        return min(760, int(self.width() * .62))

    @property
    def line(self) -> int:
        """Yazı kutusunun üst kenarı."""
        return self.height() - EDGE - 46 - (70 if self.docked else 0)

    @property
    def side(self) -> int:
        """Yan ekranın eni."""
        return int(self.width() * .235) if self.plain else int(self.width() * (.215 if self.slim else .324))

    @property
    def dense(self) -> bool:
        """Yan sütunlara kartlarla birlikte canlı göstergeler de sığıyor mu."""
        return self.plain and self.cyber and self.side >= 290 and self.height() >= 700

    @property
    def stage(self) -> QRect:
        x = EDGE + self.side + GAP
        return QRect(x, TOP, max(100, self.width() - 2 * x), self.height() - TOP)

    def screen(self, n) -> QPolygonF:
        """Açılı cam ekranın köşeleri; n 0 sol, 1 sağ. Dış kenar yakın, iç kenar uzak."""
        w, line, x0, x1 = self.width(), self.line, EDGE, EDGE + self.side
        if self.plain:
            left = w - x1 if n else x0
            box = QRectF(left, TOP + 14, self.side, max(60, self.height() - TOP - 14 - EDGE))
            return QPolygonF([box.topLeft(), box.topRight(), box.bottomRight(), box.bottomLeft()])
        top, inner = TOP + 4, line - 50
        t = ((w - self.bar) / 2 - x0) / self.side           # yazı kutusunun başladığı yer ekranın neresinde
        outer = min(line + 72, self.height() - 12)
        if 0 < t < 1:                                        # alt kenar yazı kutusunun üstünde kalsın
            outer = min(outer, (line - 12 - inner * t) / (1 - t))
        rows = [(x0, top), (x1, top + (self.height() - 100) * .075), (x1, inner), (x0, outer)]
        if n:
            rows = [(w - x, y) for x, y in (rows[1], rows[0], rows[3], rows[2])]
        return QPolygonF([QPointF(*q) for q in rows])

    def spot(self, n, x, y, w, h, wide, tall) -> QPolygonF:
        """Düz ekrandaki dikdörtgenin açılı ekranda düştüğü dörtgen."""
        lay = QTransform()
        QTransform.quadToQuad(QPolygonF([QPointF(0, 0), QPointF(wide, 0), QPointF(wide, tall), QPointF(0, tall)]), self.screen(n), lay)
        return lay.map(QPolygonF([QPointF(x, y), QPointF(x + w, y), QPointF(x + w, y + h), QPointF(x, y + h)]))

    def backdrop(self) -> QPixmap:
        k = self.devicePixelRatioF()
        shape = (self.size(), self.slim, k, self.plain, self.dense)
        if self._back is None or self._shape != shape:
            self._shape = shape
            self._back = QPixmap(self.size() * k)
            self._back.setDevicePixelRatio(k)
            s, w, h = Skin.now, self.width(), self.height()
            if self.plain:
                self._calm(s, w, h)
                return self._back
            dark = blend("#010307", s.bg, .45)
            self._back.fill(dark)
            p, cx = QPainter(self._back), w / 2
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            for size, power in ((.42, 60), (.24, 46)):       # ortadaki derinlik
                deep = QRadialGradient(cx, h * .42, w * size)
                deep.setColorAt(0, ink(s.accent, power))
                deep.setColorAt(.5, ink(s.main, power * .3))
                deep.setColorAt(1, ink(s.main, 0))
                p.fillRect(self.rect(), deep)
            for k in range(7):                               # arka duvardaki sıcak ışıklar
                x, y = cx + (k - 3) * w * .045, TOP - 6
                lamp = QLinearGradient(0, y, 0, y + h * .17)
                lamp.setColorAt(0, ink(WARM, 62))
                lamp.setColorAt(1, ink(WARM, 0))
                p.setBrush(lamp)
                p.drawPolygon(QPolygonF([QPointF(x - 5, y), QPointF(x + 5, y), QPointF(x + 26, y + h * .17), QPointF(x - 26, y + h * .17)]))
            far = self.line - 140
            for way in (-1, 1):                              # yerde uzaklaşan ışık noktaları
                for lane in (.052, .076):
                    for k in range(17):
                        z = 1 / (1 - .8 * k / 16)
                        size = .7 + .5 * z
                        p.setBrush(ink("#fff0d0", 60 + 30 * z))
                        p.drawEllipse(QPointF(cx + way * lane * w * z * .8, far + 24 * z), size, size * .7)
            rng = random.Random(6)
            for _ in range(44):                              # odak dışında kalan ışık benekleri
                x, y, size = rng.gauss(cx, w * .12), rng.uniform(TOP + 40, self.line), rng.uniform(2, 8)
                glow, color = QRadialGradient(x, y, size), WARM if rng.random() < .45 else s.accent
                glow.setColorAt(0, ink(color, 120))
                glow.setColorAt(.4, ink(color, 40))
                glow.setColorAt(1, ink(color, 0))
                p.setBrush(glow)
                p.drawEllipse(QPointF(x, y), size, size)
            for n in (0, 1):
                self._glass(p, s, n)
            p.end()
        return self._back

    def _calm(self, s, w, h):
        """Sade arka plan: derin lacivert, ortada hafif ışık, kenarlarda ince çerçeve çizgileri."""
        self._back.fill(blend("#02040a", s.bg, .5))
        p, cx, cy = QPainter(self._back), w / 2, h * .43
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        deep = QRadialGradient(cx, cy, w * .46)
        for at, alpha in ((0, 46), (.5, 14), (1, 0)):
            deep.setColorAt(at, ink(s.main, alpha))
        p.fillRect(self.rect(), deep)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if not self.slim:
            from . import cyber, deck
            cards = [self.spot(n, *box, deck.SLIM_WIDE, deck.TALL).boundingRect() for n, *box in (deck.DENSE if self.dense else deck.PLAIN).values()]
            cyber.scene(p, s, self.stage, self.line, cards, w, self.dense)
            p.end()
            return
        far = min(w * .5 - self.side - EDGE, h * .42) * 1.12           # çekirdeği saran iki büyük yay
        for way in (0, 180):
            arc(p, cx, cy, far, way - 38, 76, ink(s.main, 70), 1.2)
            arc(p, cx, cy, far + 9, way - 12, 24, ink(s.accent, 130), 2.4)
        ticks(p, cx, cy, far - 10, far - 4, 180, ink(s.main, 46))
        y = TOP - 3
        fade = QLinearGradient(0, 0, w, 0)
        for at, alpha in ((0, 0), (.2, 120), (.8, 120), (1, 0)):
            fade.setColorAt(at, ink(s.main, alpha))
        p.fillRect(QRectF(0, y, w, 1), fade)
        p.end()

    def lay_back(self, p, area, target=None):
        """Arka planın area (pencere koordinatı) parçasını çizer."""
        k = self.devicePixelRatioF()
        p.drawPixmap(QRectF(target or area.translated(-area.topLeft())), self.backdrop(), QRectF(area.x() * k, area.y() * k, area.width() * k, area.height() * k))

    def _glass(self, p, s, n):
        """Siyah cam ekran, ince ızgarası, parlak kenarı ve masaya vuran ışığı."""
        shape = self.screen(n)
        box = shape.boundingRect()
        spill = QRadialGradient(box.center().x(), box.bottom() + 20, box.width() * .7)
        spill.setColorAt(0, ink(s.accent, 34))
        spill.setColorAt(1, ink(s.accent, 0))
        p.fillRect(self.rect(), spill)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink(blend("#010509", s.bg, .3), 244))
        p.drawPolygon(shape)
        a, b, c, d = shape
        p.setPen(QPen(ink(s.accent, 20), 1))
        for k in range(1, 20):
            t = k / 20
            p.drawLine(a + (b - a) * t, d + (c - d) * t)
        p.setPen(QPen(ink(s.accent, 120), 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolygon(shape)
        p.setPen(QPen(ink(blend(s.accent, s.text, .6), 210), 3))
        p.drawLine(a, b)

    def repaint_all(self):
        self._back = None
        self.update()
        for child in self.findChildren(QWidget):
            child.update()

    def resizeEvent(self, _):
        self.resized.emit()

    def paintEvent(self, e):
        self.lay_back(QPainter(self), e.rect(), e.rect())


class GrabFrame(QWidget):
    """Elle tutulan pencerenin çevresindeki ışıklı çerçeve; tıklamaları geçirir."""

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

    def follow(self, rect):
        """rect: fiziksel piksel."""
        if rect is None:
            self.hide()
            return
        if not self.isVisible():
            self.show()
        l, t, r, b = rect
        if sys.platform == "darwin":
            return self.setGeometry(l - 6, t - 6, r - l + 12, b - t + 12)
        import win32con
        import win32gui
        win32gui.SetWindowPos(int(self.winId()), win32con.HWND_TOPMOST, l - 6, t - 6, r - l + 12, b - t + 12, win32con.SWP_NOACTIVATE)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(3, 3, self.width() - 6, self.height() - 6)
        for width, alpha in ((6, 70), (2.5, 255)):
            p.setPen(QPen(ink(Skin.now.main, alpha), width))
            p.drawPolygon(slab(box.x(), box.y(), box.width(), box.height(), 16))
