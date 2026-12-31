"""Jarvis'in kalbi: elde yapılmış yuvarlak ilk reaktörden üçgen yeni nesle, beş kuşak.

Bütün parçalar burada hesapla çizilir; hazır görsel ya da film tasarımı kullanılmadı.
Yarıçap 1 birimdir. Durağan parçalar bir kez resme dökülür, ışıklar her karede çizilir.
"""
from __future__ import annotations

import math
import random

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QConicalGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient, QTransform

from .hud import blend, ink

LAST = 4                # yeni nesil
NEED = 3                # kaç konuşmada bir kuşak gelişir
TURN = 7.0              # bir kuşaktan ötekine dönüşme süresi, saniye
BIG, SMALL = .63, .61  # kadranın içindeki boyu
_made: dict = {}
_paths: dict = {}


def smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def size(gen: float) -> float:
    return BIG + (SMALL - BIG) * smooth(gen / LAST)


def at(r, a) -> QPointF:
    return QPointF(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))


def wedge(r0, r1, a, half, tight=1.0) -> QPolygonF:
    """Ortası a derecede duran, köşeli bir parça."""
    return QPolygonF([at(r0, a - half * tight), at(r1, a - half), at(r1, a + half), at(r0, a + half * tight)])


def ring(p, r0, r1, brush):
    path = QPainterPath()
    path.addEllipse(QPointF(0, 0), r1, r1)
    path.addEllipse(QPointF(0, 0), r0, r0)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(brush)
    p.drawPath(path)


def line(p, color, wide, r):
    p.setPen(QPen(color, wide))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(0, 0), r, r)


def steel(light, dark, turn=20):
    """Fırçalanmış metal: çevrede dönen parıltı."""
    g = QConicalGradient(0, 0, turn)
    for k in range(9):
        g.setColorAt(k / 8, QColor(light if k % 2 else dark))
    return g


def coil(p, a, r0, r1, half, wire, core, turns, rng=None):
    """Demir göbeğe sarılmış tel."""
    p.setPen(QPen(QColor("#05080c"), .012))
    p.setBrush(QColor(core))
    p.drawPolygon(wedge(r0 - .03, r1 + .03, a, half * .72))
    for k in range(turns):
        r = r0 + (r1 - r0) * (k + .5) / turns
        lean = rng.uniform(-1.5, 1.5) if rng else 0
        left, right = at(r, a - half + lean), at(r, a + half + lean)
        thick = (r1 - r0) / turns
        for color, wide in ((QColor(wire).darker(230), thick * 1.05), (QColor(wire), thick * .72), (QColor(wire).lighter(155), thick * .20)):
            p.setPen(QPen(color, wide, cap=Qt.PenCapStyle.RoundCap))
            p.drawLine(QLineF(left, right))


def bolt(p, where, r):
    p.setPen(QPen(QColor("#080b10"), .008))
    g = QRadialGradient(where.x() - r * .4, where.y() - r * .4, r * 1.6)
    g.setColorAt(0, QColor("#aab4bf"))
    g.setColorAt(1, QColor("#2b323b"))
    p.setBrush(g)
    p.drawEllipse(where, r, r)
    p.setPen(QPen(QColor("#0b0f15"), r * .3))
    p.drawLine(where + QPointF(-r * .6, r * .3), where + QPointF(r * .6, -r * .3))


def first(p, s):
    """1. kuşak: hurda parçalar, elle sarılmış bakır, eğri lehimli teller."""
    rng = random.Random(41)
    ring(p, .0, 1.0, QColor("#0d1015"))
    ring(p, .88, 1.0, steel("#6d747c", "#262b31"))
    ring(p, .40, .50, steel("#7d776d", "#2c2a28", 70))
    for k in range(60):                                    # çekiç ve ısı izleri
        a, r = rng.uniform(0, 360), rng.uniform(.89, .985)
        p.setPen(QPen(QColor(rng.choice(("#8d6a4a", "#14171b", "#9aa2aa"))), .006))
        p.drawLine(QLineF(at(r, a), at(r + rng.uniform(-.02, .02), a + rng.uniform(1, 5))))
    for k in range(8):
        coil(p, k * 45, .56, .82, 14.5 + rng.uniform(-1, 1), "#b8703a", "#3a332c", 7, rng)
    for k in range(8):
        bolt(p, at(.94, k * 45 + 22.5), .032)
        path = QPainterPath(at(.47, k * 45 + 14))           # bobinleri birbirine bağlayan teller
        path.cubicTo(at(.66 + rng.uniform(-.06, .1), k * 45 + 25), at(.60, k * 45 + 19 + rng.uniform(-4, 4)), at(.86, k * 45 + 24 + rng.uniform(-4, 4)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for color, wide in ((QColor("#0a0c10"), .030), (QColor(("#8e3b2e", "#35506e")[k % 2]), .018)):
            p.setPen(QPen(color, wide, cap=Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
        p.setPen(QPen(QColor("#c9ced3"), .03, cap=Qt.PenCapStyle.RoundCap))
        p.drawPoint(at(.47, k * 45 + 14))


def second(p, s):
    """2. kuşak: ölçülü işçilik, düzgün bobinler, temiz metal."""
    ring(p, .0, 1.0, QColor(blend("#0b1016", s.main, .08)))
    ring(p, .90, 1.0, steel("#b9c4cf", "#3b4550"))
    ring(p, .40, .49, steel("#c6d0da", "#46515d", 60))
    line(p, ink(s.accent, 200), .012, .885)
    for k in range(12):
        coil(p, k * 30, .57, .80, 9.4, "#c98a52", "#59636e", 8)
        bolt(p, at(.95, k * 30 + 15), .018)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink(s.accent, 150))
        p.drawPolygon(wedge(.56, .84, k * 30 + 15, 2.2))


def third(p, s):
    """3. kuşak: bakır gider, ışık camın içinden akar."""
    ring(p, .0, 1.0, QColor(blend(s.bg, s.main, .10)))
    ring(p, .93, 1.0, steel("#dbe6f0", "#5d6b79"))
    ring(p, .42, .47, steel("#eaf2f9", "#667585", 45))
    for k in range(24):
        half = 5.3 if k % 2 else 4.2
        g = QRadialGradient(0, 0, .90)
        g.setColorAt(.52, ink("#ffffff", 235))
        g.setColorAt(.66, ink(s.accent, 200))
        g.setColorAt(1, ink(s.main, 70))
        p.setPen(QPen(ink(s.text, 170), .006))
        p.setBrush(g)
        p.drawPolygon(wedge(.53, .88 if k % 2 else .78, k * 15, half, .9))
    line(p, ink(s.accent, 230), .010, .905)
    line(p, ink(s.accent, 170), .008, .505)


def tri(r, soft=.20) -> QPainterPath:
    """Köşeleri yumuşak, ucu aşağı bakan üçgen; r köşelerin uzaklığı."""
    key = "tri", r, soft
    if key not in _paths:
        v, path = [at(r, a) for a in (90, 210, 330)], QPainterPath()
        for k in range(3):
            here, before, after = v[k], v[k - 1], v[(k + 1) % 3]
            start = here + (before - here) * soft
            path.lineTo(start) if k else path.moveTo(start)
            path.quadTo(here, here + (after - here) * soft)
        path.closeSubpath()
        _paths[key] = path
    return _paths[key]


def frame(p, r0, r1, brush, edge=None):
    """İki üçgen arasında kalan çerçeve."""
    p.setPen(QPen(edge, .008) if edge else Qt.PenStyle.NoPen)
    p.setBrush(brush)
    p.drawPath(tri(r1).subtracted(tri(r0)))


def fins(p, r0, r1, count, s):
    """Üçgenin kenarları boyunca dizili ışık dilimleri."""
    g = QRadialGradient(0, 0, r1)
    g.setColorAt(.2, ink("#ffffff", 245))
    g.setColorAt(.6, ink(s.accent, 215))
    g.setColorAt(1, ink(s.main, 150))
    p.setPen(QPen(ink(s.text, 170), .006))
    p.setBrush(g)
    for side in range(3):
        a, b = 90 + side * 120, 210 + side * 120
        out, inn = (at(r1, a), at(r1, b)), (at(r0, a), at(r0, b))
        mix = lambda pair, k: pair[0] + (pair[1] - pair[0]) * k
        for k in range(count):
            k0, k1 = .13 + .74 * (k + .12) / count, .13 + .74 * (k + .88) / count
            p.drawPolygon(QPolygonF([mix(out, k0), mix(out, k1), mix(inn, k1), mix(inn, k0)]))


def fourth(p, s):
    """4. kuşak: yuvarlak gövdenin içinde üçgen kristal belirir."""
    ring(p, .0, 1.0, QColor(blend(s.bg, s.main, .12)))
    ring(p, .94, 1.0, steel("#eef6fc", "#6f8193"))
    line(p, ink(s.accent, 220), .010, .915)
    p.setPen(QPen(ink(s.accent, 120), .010))
    p.drawLines([QLineF(at(.84, k * 5), at(.89, k * 5)) for k in range(72)])
    p.setPen(QPen(ink(s.accent, 200), .010))
    p.setBrush(ink(s.main, 45))
    p.drawPath(tri(.86))
    fins(p, .56, .78, 5, s)
    frame(p, .48, .54, steel("#eaf2f9", "#667585", 45))


def fifth(p, s):
    """Yeni nesil: gövdenin kendisi üçgen; kenarlarda ışık dilimleri, çevrede üç koruyucu yay ve ışık yelpazesi."""
    ring(p, .0, .99, ink(blend(s.bg, s.main, .08), 235))
    for middle in (30, 150, 270):                          # yaylar üçgenin kenarlarına bakar
        p.setBrush(Qt.BrushStyle.NoBrush)
        for r, half, wide, color in ((.965, 43, .030, ink("#dfeaf4", 235)), (.925, 40, .010, ink(s.accent, 230))):
            p.setPen(QPen(color, wide, cap=Qt.PenCapStyle.FlatCap))
            p.drawArc(QRectF(-r, -r, 2 * r, 2 * r), int(-(middle + half) * 16), int(half * 32))
        g = QRadialGradient(0, 0, .90)
        for spot, color, alpha in ((.55, s.accent, 170), (.74, "#ffffff", 250), (1, s.accent, 190)):
            g.setColorAt(spot, ink(color, alpha))
        p.setPen(QPen(ink(s.text, 150), .006))
        p.setBrush(g)
        for k in range(-2, 3):                             # yelpaze: üçgenin arkasından çıkan ışık
            p.drawPolygon(wedge(.56 / math.cos(math.radians(k * 13.5)), .885, middle + k * 13.5, 5.3, .92))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(blend(s.bg, s.main, .14)))
    p.drawPath(tri(1.0))
    frame(p, .88, 1.0, steel("#f6fbff", "#6d8093", 30), QColor("#0a1018"))
    frame(p, .845, .87, ink(s.accent, 235))
    fins(p, .60, .81, 7, s)
    frame(p, .51, .57, steel("#f6fbff", "#7f93a6", 90), QColor("#0a1018"))
    for a in (90, 210, 330):                               # köşelerdeki güç düğümleri
        spot = at(.735, a)
        g = QRadialGradient(spot, .085)
        for k, color, alpha in ((0, "#ffffff", 255), (.45, s.accent, 230), (1, s.main, 0)):
            g.setColorAt(k, ink(color, alpha))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(spot, .085, .085)


PLATES = (first, second, third, fourth, fifth)


def plate(n, r, s, ratio=1.0) -> QPixmap:
    side = max(1, math.ceil(r * 2 * ratio / 64)) * 64
    key = n, s.id, s.main
    if key not in _made or _made[key].width() < side:
        image = QPixmap(side, side)
        image.fill(Qt.GlobalColor.transparent)
        p = QPainter(image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(side / 2, side / 2)
        p.scale(side / 2.02, side / 2.02)
        PLATES[n](p, s)
        p.end()
        _made[key] = image
    return _made[key]


def clear():
    """Gelişme bitince eski kuşakların resimleri bellekte kalmasın."""
    for key in [k for k in _made if k[0] < LAST]:
        del _made[key]


def _one(p, n, r, t, e, level, s, ratio):
    """Tek bir kuşak, ışığıyla."""
    shake = 1.0
    if n == 0:      # ilk reaktör kararsız yanar
        shake = .62 + .20 * math.sin(t * 7.3) * math.sin(t * 3.1) + (.16 if math.sin(t * 1.7) > -.4 else -.12)
    box = QRectF(-r * 1.01, -r * 1.01, 2.02 * r, 2.02 * r)
    image = plate(n, r, s, ratio)
    p.save()
    p.rotate(t * 4 if n == 2 else 0)                     # yalnız cam dilimler döner
    p.drawPixmap(box, image, QRectF(image.rect()))
    p.restore()
    power = min(1.0, (.34, .56, .70, .76, .80)[n] * shake + .3 * e + .4 * level)
    heart = r * (.40, .40, .42, .48, .51)[n]
    p.setPen(Qt.PenStyle.NoPen)
    reach = r * (.62 + .30 * power)
    g = QRadialGradient(0, 0, reach)                     # parçaların üstüne düşen ışık
    g.setColorAt(0, ink(s.accent, 190 * power))
    g.setColorAt(.5, ink(s.main, 80 * power))
    g.setColorAt(1, ink(s.main, 0))
    p.setBrush(g)
    if n < LAST:
        p.drawEllipse(QPointF(0, 0), reach, reach)
    g = QRadialGradient(0, 0, heart / r if n >= 3 else heart)      # üçgen mercek birim ölçekte çizilir
    light = ((0, "#ffffff", 255 * power), (.40, s.text, 235 * power), (.78, s.accent, 200 * power), (1, s.main, 120 * power))
    if n == LAST:                                        # yeni nesil derin mavi yanar, yalnız ortası ak
        light = ((0, "#ffffff", 255), (.09, s.text, 240), (.24, s.accent, 215), (.52, s.main, 230), (1, blend(s.bg, s.main, .55), 240))
    for spot, color, alpha in light:
        g.setColorAt(spot, ink(color, min(255, alpha)))
    p.setBrush(g)
    if n >= 3:                                           # üçgen mercek
        p.save()
        p.scale(r, r)
        p.drawPath(tri(heart / r))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(3):                               # içeri doğru akan enerji
            q = 1 - (t * .22 + k / 3) % 1
            p.setPen(QPen(ink(s.text if n == LAST else s.main, 190 * math.sin(math.pi * q)), .012))
            p.drawPath(QTransform.fromScale(q * heart / r, q * heart / r).map(tri(1.0)))
        if n == LAST:                                    # kenarlarda koşan üç ışık
            way = tri(.86)
            for k in range(3):
                for tail in range(9):
                    spot = way.pointAtPercent((t * .09 + k / 3 - tail * .008) % 1)
                    p.setPen(QPen(ink("#ffffff", 250 * (1 - tail / 9)), .034 - .002 * tail, cap=Qt.PenCapStyle.RoundCap))
                    p.drawPoint(spot)
        p.restore()
        return
    p.drawEllipse(QPointF(0, 0), heart, heart)
    if n < 2:                                            # koruyucu ızgara
        p.setPen(QPen(QColor("#1b2027" if n == 0 else "#5a6673"), r * (.018 if n == 0 else .010)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(0, 0), heart * .55, heart * .55)
        p.drawLines([QLineF(at(heart * .55, k * 120 + 8), at(heart, k * 120 + 8)) for k in range(3)])


def draw(p, r, gen, t, e, s, level=0.0, born=1.0):
    """r: reaktörün o anki yarıçapı. Dönüşürken ortadan yayılan ışık, geçtiği yerde eskiyi yenisiyle değiştirir."""
    ratio = p.device().devicePixelRatioF()
    p.save()
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    if born < 1:
        p.setOpacity(p.opacity() * born)
        p.scale(.75 + .25 * born, .75 + .25 * born)
    n = min(LAST, int(gen))
    turn = 0.0 if n == LAST else smooth(gen - n)
    if not turn:
        _one(p, n, r, t, e, level, s, ratio)
        p.restore()
        return
    edge = r * 1.04 * turn
    disc, rest = QPainterPath(), QPainterPath()
    disc.addEllipse(QPointF(0, 0), edge, edge)
    rest.addRect(QRectF(-r * 1.5, -r * 1.5, 3 * r, 3 * r))
    rest.addEllipse(QPointF(0, 0), edge, edge)
    for path, k in ((rest, n), (disc, n + 1)):
        p.save()
        p.setClipPath(path, Qt.ClipOperation.IntersectClip)
        _one(p, k, r, t, min(1.0, e + .4 * math.sin(math.pi * turn)), level, s, ratio)
        p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    fade = math.sin(math.pi * turn) ** .5
    for wide, color, alpha in ((.075, s.main, 60), (.034, s.accent, 150), (.011, "#ffffff", 255)):
        p.setPen(QPen(ink(color, alpha * fade), r * wide))
        p.drawEllipse(QPointF(0, 0), edge, edge)
    rng, sparks = random.Random(n), []                   # sınırdan saçılan kıvılcımlar
    for _ in range(46):
        a, late, far = rng.uniform(0, 360), rng.uniform(0, .8), rng.uniform(.06, .22)
        k = (turn - late) / .2
        if 0 < k < 1:
            q = edge + r * far * k
            sparks.append(QLineF(at(q, a), at(q + r * .05 * (1 - k), a + 1.5)))
    if sparks:
        p.setPen(QPen(ink("#ffffff", 220 * fade), max(1.0, r * .008), cap=Qt.PenCapStyle.RoundCap))
        p.drawLines(sparks)
    p.restore()
