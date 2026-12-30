"""Jarvis'in amblemi: tek, büyük bir J; gövdesi çok küçük harflerle örülü.
Kodla çizilir, bu uygulama için tasarlandı."""
from __future__ import annotations

import ctypes
import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPainterPathStroker, QPen, QPixmap, QRadialGradient, QTransform
from PyQt6.QtWidgets import QWidget

from . import persona
from .hud import blend, ink, Skin

APP = "Jarvis.Asistan"
STEP = .060             # harf aralığı; J'nin boyu 1.6 birim
_made: dict = {}


def body() -> QPainterPath:
    """J'nin gövdesi, merkez 0,0, yarıçap 1."""
    if "j" not in _made:
        line = QPainterPath(QPointF(-20, -66))      # yüz kat büyük çizilir, kavis pürüzsüz olsun
        line.lineTo(36, -66)
        line.lineTo(36, 20)
        line.arcTo(QRectF(-44, -20, 80, 80), 0, -172)
        pen = QPainterPathStroker()
        pen.setWidth(34)
        pen.setCurveThreshold(.05)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        _made["j"] = QTransform.fromScale(.01, .01).map(pen.createStroke(line).simplified())
    return _made["j"]


def letters() -> list[tuple[str, float, float]]:
    """J'nin içini dolduran K ve B'ler: (harf, x, y)."""
    if "kb" not in _made:
        shape, out, row, y = body(), [], 0, -.90
        while y < .90:
            x = -.80 + (STEP / 2 if row % 2 else 0)
            while x < .80:
                if shape.contains(QRectF(x - STEP * .36, y - STEP * .40, STEP * .72, STEP * .80)):
                    out.append(("KB"[(len(out) + row) % 2], x, y))
                x += STEP
            y, row = y + STEP, row + 1
        _made["kb"] = out
    return _made["kb"]


def glyph(letter) -> QPainterPath:
    if letter not in _made:
        f = QFont("Bahnschrift")
        f.setPixelSize(100)
        f.setWeight(QFont.Weight.DemiBold)
        path = QPainterPath()
        path.addText(0, 0, f, letter)
        box = path.boundingRect()
        size = STEP * .76 / max(1.0, box.height())
        _made[letter] = QTransform.fromScale(size, size).map(path.translated(-box.center().x(), -box.center().y()))
    return _made[letter]


def weave(which) -> QPainterPath:
    """Yerlerine oturmuş bütün K'ler ya da B'ler, tek yol olarak."""
    key = which + "+"
    if key not in _made:
        path = QPainterPath()
        for letter, x, y in letters():
            if letter == which:
                path.addPath(glyph(letter).translated(x, y))
        _made[key] = path
    return _made[key]


def draw(p, cx, cy, r, skin=None, alpha=255, small=False, born=1.0):
    """r: amblemin yarıçapı. small: küçük boyda harfsiz J. born: 0'dan 1'e, dağınık harfler toplanıp J'yi kurar."""
    s = skin or Skin.now
    p.save()
    p.translate(cx, cy)
    p.scale(r, r)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    solid = 1.0 if born >= 1 else max(0.0, (born - .62) / .38) ** 1.5       # gövde, harfler yerleşince dolar
    glow = QRadialGradient(0, 0, .98)
    glow.setColorAt(0, ink(s.main, alpha * .42 * born))
    glow.setColorAt(1, ink(s.main, 0))
    p.setBrush(glow)
    p.drawEllipse(QPointF(0, 0), .98, .98)
    face = QLinearGradient(-.1, -.83, .15, .78)
    for at, color in ((0, "#ffffff"), (.42, blend(s.text, s.accent, .35)), (1, s.main)):
        face.setColorAt(at, ink(color, alpha * solid))
    p.setBrush(face)
    p.drawPath(body())
    if small:
        p.restore()
        return
    if born >= 1:
        dark = blend(s.main, s.bg, .35)
        p.setBrush(ink(dark, alpha * .15))            # çok silik: uzaktan düz J, yakından harfler
        p.drawPath(weave("K"))
        p.setBrush(ink(dark, alpha * .09))
        p.drawPath(weave("B"))
        edge = QLinearGradient(0, -.83, 0, .78)
        edge.setColorAt(0, ink("#ffffff", alpha * .9))
        edge.setColorAt(1, ink(s.accent, alpha * .55))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(edge, .014))
        p.drawPath(body())
    else:
        rng = random.Random(7)
        for letter, x, y in letters():
            angle, far, late = rng.uniform(0, math.tau), rng.uniform(1.3, 3.0), rng.uniform(0, .35)
            k = max(0.0, min(1.0, (born - late) / .5))
            left = (1 - k) ** 3
            turn = angle + left * 1.6
            p.save()
            p.translate(x + math.cos(turn) * far * left, y + math.sin(turn) * far * left)
            p.rotate(left * 220 * (1 if letter == "K" else -1))
            p.scale(1 + left * 1.3, 1 + left * 1.3)
            p.setBrush(ink(s.text if letter == "K" else s.accent, alpha * min(1.0, k * 2 + .15) * (1 - .82 * solid)))
            p.drawPath(glyph(letter))
            p.restore()
    p.restore()


def stamp(p, r, s, alpha=255):
    """Her karede yeniden çizilmesin: hazır resmi boyuna uydurup basar."""
    step = max(1, math.ceil(r / 24)) * 24
    key = s.id, s.main, step
    if key not in _made:
        image = QPixmap(step * 2, step * 2)
        image.fill(Qt.GlobalColor.transparent)
        q = QPainter(image)
        draw(q, step, step, step, s)
        q.end()
        _made[key] = image
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.setOpacity(alpha / 255)
    p.drawPixmap(QRectF(-r, -r, 2 * r, 2 * r), _made[key], QRectF(_made[key].rect()))


def pixmap(size: int) -> QPixmap:
    """Uygulama simgesi: derin lacivert, yuvarlak köşeli zemin üstünde büyük J."""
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
    small = size <= 48
    if not small:
        rim = QLinearGradient(0, 0, 0, size)                                    # üst kenarda ince ışık
        rim.setColorAt(0, ink("#9fe8ff", 150))
        rim.setColorAt(.4, ink("#9fe8ff", 20))
        rim.setColorAt(1, ink("#9fe8ff", 45))
        wide = max(1.0, size * .010)
        p.setPen(QPen(rim, wide))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(box.adjusted(wide, wide, -wide, -wide), size * .222, size * .222)
    draw(p, size * .505, size * .512, size * .47, s, small=small)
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
        draw(QPainter(self), self.width() / 2, self.height() / 2, min(self.width(), self.height()) * .56, small=True)
