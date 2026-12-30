"""Jarvis'in amblemi: dört kanatlı halkanın içinde köşeli bir J ve kancasının üstünde bir kıvılcım. Kodla çizilir, bu uygulama için tasarlandı."""
from __future__ import annotations

import ctypes
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QConicalGradient, QIcon, QLinearGradient, QPainter, QPen, QPixmap, QPolygonF, QRadialGradient
from PyQt6.QtWidgets import QWidget

from . import persona
from .hud import blend, ink, Skin

APP = "Jarvis.Asistan"


J = ((-.18, -.56), (.38, -.56), (.38, .24), (.14, .52), (-.18, .52), (-.40, .30), (-.40, .06), (-.17, .06), (-.17, .20), (-.08, .29), (.04, .29), (.14, .17), (.14, -.33), (-.06, -.33), (-.18, -.45))
EDGE = ((.38, -.56), (.38, .24), (.14, .52), (.05, .40), (.26, .19), (.26, -.56))          # J'nin gölgede kalan yüzü


def shape(points) -> QPolygonF:
    return QPolygonF([QPointF(*q) for q in points])


def draw(p, cx, cy, r, skin=None, alpha=255, small=False, ring=True):
    """r: dış halkanın yarıçapı. small: küçük boyda yalnız J, ayrıntısız."""
    s = skin or Skin.now
    p.save()
    p.translate(cx, cy)
    p.scale(r, r)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(Qt.BrushStyle.NoBrush)
    flat = Qt.PenCapStyle.FlatCap
    if ring:
        tone = QConicalGradient(0, 0, 100)
        for at, color in ((0, s.accent), (.3, s.main), (.55, s.accent), (.8, s.main), (1, s.accent)):
            tone.setColorAt(at, ink(color, alpha))
        box = lambda q: QRectF(-q, -q, 2 * q, 2 * q)
        p.setPen(QPen(tone, .115, cap=flat))
        for start, span in ((52, 118), (186, 74), (276, 54), (-14, 50)):       # dört kalın kanat
            p.drawArc(box(.90), start * 16, span * 16)
        p.setPen(QPen(ink(s.accent, alpha * .5), .022, cap=flat))
        p.drawArc(box(.765), 0, 360 * 16)
        p.setPen(QPen(ink(s.text, alpha * .9), .03, cap=flat))
        p.drawArc(box(.765), 58 * 16, 44 * 16)
        p.drawArc(box(.765), 238 * 16, 44 * 16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink(s.text, alpha))
        for turn in (44, 178, 268, 338):                                    # kanat aralarındaki ışıklar
            a = math.radians(-turn)
            p.drawEllipse(QPointF(.90 * math.cos(a), .90 * math.sin(a)), .032, .032)
        p.scale(.93, .93)
    glow = QRadialGradient(0, 0, .72)
    glow.setColorAt(0, ink(s.main, alpha * .55))
    glow.setColorAt(1, ink(s.main, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(glow)
    p.drawEllipse(QPointF(0, 0), .72, .72)
    face = QLinearGradient(-.2, -.56, .1, .52)
    for at, color in ((0, "#ffffff"), (.5, blend(s.text, s.accent, .25)), (1, s.accent)):
        face.setColorAt(at, ink(color, alpha))
    p.setBrush(face)
    p.drawPolygon(shape(J))
    if not small:
        side = QLinearGradient(0, -.56, 0, .52)
        side.setColorAt(0, ink(s.main, alpha * .25))
        side.setColorAt(1, ink(s.main, alpha * .85))
        p.setBrush(side)
        p.drawPolygon(shape(EDGE))
        p.setBrush(ink(blend(s.bg, s.main, .12), alpha))                       # gövdeyi ikiye bölen kesik
        p.drawPolygon(shape(((.13, -.085), (.39, -.185), (.39, -.125), (.13, -.025))))
    c, k = QPointF(-.285, -.135), .125 if small else .095                      # kancanın üstündeki kıvılcım
    if not small:
        spark = QRadialGradient(c, .26)
        spark.setColorAt(0, ink(s.accent, alpha * .75))
        spark.setColorAt(1, ink(s.accent, 0))
        p.setBrush(spark)
        p.drawEllipse(c, .26, .26)
    p.setBrush(ink("#ffffff" if not small else s.accent, alpha))
    p.drawPolygon(QPolygonF([QPointF(c.x(), c.y() - k), QPointF(c.x() + k, c.y()), QPointF(c.x(), c.y() + k), QPointF(c.x() - k, c.y())]))
    p.restore()


def pixmap(size: int) -> QPixmap:
    """Uygulama simgesi: derin lacivert, yuvarlak köşeli zemin üstünde amblem."""
    image = QPixmap(size, size)
    image.fill(Qt.GlobalColor.transparent)
    p, s = QPainter(image), persona.ALL["jarvis"]
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    back = QRadialGradient(size * .5, size * .38, size * .75)
    for at, color in ((0, "#12406b"), (.45, "#0a1f38"), (1, "#03070f")):
        back.setColorAt(at, QColor(color))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(back)
    box = QRectF(0, 0, size, size)
    p.drawRoundedRect(box, size * .23, size * .23)
    small = size <= 32
    if not small:
        rim = QLinearGradient(0, 0, 0, size)                                    # üst kenarda ince ışık
        rim.setColorAt(0, ink("#9fe8ff", 150))
        rim.setColorAt(.4, ink("#9fe8ff", 20))
        rim.setColorAt(1, ink("#9fe8ff", 45))
        wide = max(1.0, size * .010)
        p.setPen(QPen(rim, wide))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(box.adjusted(wide, wide, -wide, -wide), size * .222, size * .222)
    draw(p, size / 2, size / 2, size * (.74 if small else .415), s, small=small, ring=not small)
    p.end()
    return image


def dress(app):
    """Pencerelere ve görev çubuğuna simgeyi koyar; yoksa Windows Python'un simgesini gösterir."""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP)
    except (AttributeError, OSError):
        pass
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(pixmap(size))
    app.setWindowIcon(icon)


class Badge(QWidget):
    """Üst köşedeki amblem; karakterin rengine uyar."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAccessibleName("Jarvis amblemi")

    def paintEvent(self, _):
        draw(QPainter(self), self.width() / 2, self.height() / 2, min(self.width(), self.height()) * .5)
