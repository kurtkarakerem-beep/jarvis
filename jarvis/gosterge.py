"""Sade ekranın gösterge panelleri: modül küresi, alt şerit ve reaktörün yuvası.

Uydurma veri yok: küredeki noktalar bu programın gerçek modülleri, çizgiler aralarındaki gerçek bağlar;
göstergelerde reaktörün kuşağı, işlemcinin çekirdekleri, internet ve disk trafiği var. Hepsi bu uygulama için kodla çizildi.
"""
from __future__ import annotations

import math
import re
import time
from collections import deque
from pathlib import Path

import numpy as np
import psutil
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QConicalGradient, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient

from . import reaktor
from .cyber import busy, Live
from .hud import blend, DISPLAY, font, ink, Skin, text

RIGHT = Qt.AlignmentFlag.AlignRight


def links() -> tuple[list[str], list[tuple[int, int]]]:
    """Programın modülleri ve birbirini kullananlar."""
    files = {f.stem: f for f in sorted(Path(__file__).parent.glob("*.py")) if f.stem != "__init__"}
    names, pairs = list(files), set()
    for name, file in files.items():
        try:
            code = file.read_text("utf-8")
        except OSError:
            continue
        used = set(re.findall(r"^\s*from \.(\w+) import", code, re.M))
        for row in re.findall(r"^\s*from \. import ([\w, ]+)", code, re.M):
            used |= {w.split(" as ")[0].strip() for w in row.split(",")}
        pairs |= {tuple(sorted((names.index(name), names.index(u)))) for u in used if u in files and u != name}
    return names, sorted(pairs)


def chrome(p, box, s, cut=11):
    """Panelin kırık köşeli çerçevesi."""
    l, t, r, b = box.left(), box.top(), box.right(), box.bottom()
    back = QLinearGradient(l, t, l, b)
    back.setColorAt(0, ink(s.main, 30))
    back.setColorAt(1, ink(s.main, 8))
    p.setBrush(back)
    p.setPen(QPen(ink(s.accent, 95), 1))
    p.drawPolygon(QPolygonF([QPointF(l + cut, t), QPointF(r, t), QPointF(r, b - cut), QPointF(r - cut, b), QPointF(l, b), QPointF(l, t + cut)]))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(ink(s.accent, 235), 2))
    p.drawPolyline(QPolygonF([QPointF(l, t + cut + 12), QPointF(l, t + cut), QPointF(l + cut, t), QPointF(l + cut + 26, t)]))
    p.drawPolyline(QPolygonF([QPointF(r, b - cut - 12), QPointF(r, b - cut), QPointF(r - cut, b), QPointF(r - cut - 26, b)]))
    p.setPen(Qt.PenStyle.NoPen)
    for k in range(4):
        p.fillRect(QRectF(r - 9 - 7 * k, t + 4, 4, 2), ink(s.accent, 200 - 45 * k))


class Web(Live):
    """Modül küresi: Jarvis'in parçaları ve aralarındaki bağlar döner, bağlardan ışık akar."""
    SLOW, FAST = 90, 45

    def __init__(self, parent, view):
        super().__init__(parent, view)
        self.setAccessibleName("Modül küresi")
        self.names, self.pairs = links()
        n = len(self.names)
        k = np.arange(n) + .5
        up, a = 1 - 2 * k / n, math.pi * (1 + math.sqrt(5)) * k
        flat = np.sqrt(1 - up ** 2)
        self.at = np.stack([flat * np.cos(a), up, flat * np.sin(a)], 1)
        self.count = np.bincount(np.array(self.pairs, int).ravel(), minlength=n) if self.pairs else np.zeros(n, int)
        self.turn, self.pick, self.since = 0.0, int(self.count.argmax()), time.monotonic()

    def step(self):
        self.turn += .014 + .03 * busy(self.view)
        if time.monotonic() - self.since > 3.5:            # sırayla bir modülü ve bağlarını öne çıkarır
            self.pick, self.since = (self.pick + 1) % len(self.names), time.monotonic()

    def paintEvent(self, _):
        p, s, w, h = QPainter(self), Skin.now, self.width(), self.height()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        chrome(p, QRectF(1, 1, w - 2, h - 2), s)
        small = font(11, 500, DISPLAY)
        text(p, QRectF(14, 5, w - 56, 16), "Modüller", s.dim, small)
        r, cx, cy = min(w * .42, (h - 48) * .47), w / 2, 22 + (h - 44) / 2
        c, d, tilt = math.cos(self.turn), math.sin(self.turn), .35
        x, y, z = self.at[:, 0] * c + self.at[:, 2] * d, self.at[:, 1], self.at[:, 2] * c - self.at[:, 0] * d
        y, z = y * math.cos(tilt) - z * math.sin(tilt), y * math.sin(tilt) + z * math.cos(tilt)
        px, py, near = cx + x * r, cy + y * r, (z + 1) / 2
        glow = QRadialGradient(cx, cy, r * 1.15)
        for at, alpha in ((0, 70), (.7, 26), (1, 0)):
            glow.setColorAt(at, ink(s.main, alpha))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(cx, cy), r * 1.15, r * 1.15)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(ink(s.accent, 55), 1))
        p.drawEllipse(QPointF(cx, cy), r * 1.06, r * 1.06)
        p.setPen(QPen(ink(s.accent, 190), 1.6))
        for k in range(3):
            p.drawArc(QRectF(cx - r * 1.12, cy - r * 1.12, r * 2.24, r * 2.24), int((k * 120 - self.turn * 40) * 16), 34 * 16)
        groups, lit = ([], [], []), []                     # uzaktakiler soluk
        for a, b in self.pairs:
            row = QLineF(px[a], py[a], px[b], py[b])
            (lit if self.pick in (a, b) else groups[min(2, int((near[a] + near[b]) * 1.5))]).append(row)
        for rows, alpha in zip(groups, (16, 34, 62)):
            if rows:
                p.setPen(QPen(ink(s.main, alpha), 1))
                p.drawLines(rows)
        if lit:
            p.setPen(QPen(ink(s.accent, 200), 1.2))
            p.drawLines(lit)
            flow = (time.monotonic() * .7) % 1
            p.setPen(QPen(ink("#ffffff", 240), 3.2, cap=Qt.PenCapStyle.RoundCap))
            p.drawPoints(QPolygonF([q.pointAt((flow + k * .37) % 1) for k, q in enumerate(lit)]))
        most = max(1, self.count.max())
        for k in np.argsort(z):
            size = 1.6 + 3.6 * math.sqrt(self.count[k] / most)
            p.setPen(QPen(ink(blend(s.main, s.text, float(near[k])), 80 + 170 * near[k]), size, cap=Qt.PenCapStyle.RoundCap))
            p.drawPoint(QPointF(px[k], py[k]))
        spot = QPointF(px[self.pick], py[self.pick])
        p.setPen(QPen(ink("#ffffff", 230), 1.2))
        p.drawEllipse(spot, 6, 6)
        p.setPen(ink(s.text, 235))
        p.setFont(font(11, 500, "Consolas"))
        p.drawText(QRectF(12, h - 22, w - 24, 16), Qt.AlignmentFlag.AlignVCenter, self.names[self.pick] + ".py")
        p.setPen(ink(s.accent, 235))
        p.drawText(QRectF(12, h - 22, w - 24, 16), RIGHT | Qt.AlignmentFlag.AlignVCenter, str(int(self.count[self.pick])))


def speed(n) -> str:
    return f"{n / 1e6:.1f} MB/sn" if n >= 1e6 else f"{n / 1e3:.0f} KB/sn"


class Strip(Live):
    """Sahnenin altındaki dört gösterge."""
    SLOW, FAST = 90, 50
    KEEP = 60

    def __init__(self, parent, view):
        super().__init__(parent, view)
        self.setAccessibleName("Göstergeler")
        self.looked, self.seen = 0.0, None
        self.cores = self.bars = self.peaks = np.zeros(max(1, psutil.cpu_count() or 1))
        self.net, self.disk = (deque([(0.0, 0.0)] * self.KEEP, self.KEEP) for _ in range(2))

    def _measure(self, now):
        self.cores = np.array(psutil.cpu_percent(percpu=True) or [0.0]) / 100
        if len(self.cores) != len(self.bars):
            self.bars = self.peaks = np.zeros(len(self.cores))
        net = psutil.net_io_counters()
        try:
            disk = psutil.disk_io_counters()
        except (OSError, RuntimeError):
            disk = None
        total = (net.bytes_recv, net.bytes_sent, disk.read_bytes if disk else 0, disk.write_bytes if disk else 0)
        if self.seen:
            gone = max(.1, now - self.looked)
            rate = [max(0, a - b) / gone for a, b in zip(total, self.seen)]
            self.net.append(tuple(rate[:2]))
            self.disk.append(tuple(rate[2:]))
        self.seen, self.looked = total, now

    def step(self):
        now = time.monotonic()
        if now - self.looked > 1:
            self._measure(now)
        self.bars = self.bars + (self.cores - self.bars) * .22
        self.peaks = np.maximum(self.peaks - .008, self.bars)

    def paintEvent(self, _):
        p, s, w, h = QPainter(self), Skin.now, self.width(), self.height()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        parts, gap = ((self._reactor, .27), (self._cores, .22), (self._net, .28), (self._disk, .23)), 9
        rows = [parts] if w > h * 3 else [((self._reactor, .56), (self._cores, .44)), ((self._net, .56), (self._disk, .44))]      # yan sütunda iki sıra
        tall = (h - 2 - gap * (len(rows) - 1)) / len(rows)
        for n, row in enumerate(rows):
            x = 1.0
            for draw, share in row:
                box = QRectF(x, 1 + n * (tall + gap), (w - 2 - (len(row) - 1) * gap) * share, tall)
                chrome(p, box, s)
                draw(p, box.adjusted(12, 5, -12, -8), s)
                x = box.right() + gap

    def _head(self, p, box, s, name, value=""):
        f = font(11, 500, DISPLAY)
        text(p, QRectF(box.left(), box.top(), box.width() * .55, 16), name, s.dim, f)
        if value:
            p.setPen(ink(s.text, 230))
            p.drawText(QRectF(box.left(), box.top(), box.width() - 26, 16), RIGHT | Qt.AlignmentFlag.AlignVCenter, value)

    def _reactor(self, p, box, s):
        """Reaktörün beş kuşağı; dolan çubuk sıradaki kuşak için yapılan konuşmalar."""
        gen, charge = self.view.gen(), self.view.charge()
        now, beat = int(gen), .5 + .5 * math.sin(time.monotonic() * 3)
        self._head(p, box, s, "Reaktör", f"{now + 1}/{reaktor.LAST + 1}")
        step, y = box.width() / 5, box.top() + 20 + (box.height() - 50) / 2
        r = min(step * .36, (box.height() - 50) * .5)
        for k in range(5):
            c, on = QPointF(box.left() + step * (k + .5), y), k <= gen
            if k:
                p.setPen(QPen(ink(s.accent, 200 if on else 50), 1.2))
                p.drawLine(QPointF(c.x() - step + r + 3, y), QPointF(c.x() - r - 3, y))
            p.setPen(QPen(ink(s.accent, 235 if on else 70), 1.4))
            p.setBrush(ink(s.main, (70 + 90 * beat if k == now else 60) if on else 12))
            if k == reaktor.LAST:                          # yeni nesil üçgen
                p.drawPolygon(QPolygonF([c + reaktor.at(r * 1.1, a) for a in (90, 210, 330)]))
            else:
                p.drawEllipse(c, r, r)
                inner = (8, 12, 18, 3)[k]
                p.setPen(QPen(ink(s.text, 210 if on else 60), 1))
                p.drawLines([QLineF(c + reaktor.at(r * .55, a * 360 / inner + 30), c + reaktor.at(r * .85, a * 360 / inner + 30)) for a in range(inner)])
        bar = QRectF(box.left(), box.bottom() - 6, box.width(), 4)
        p.fillRect(bar, ink(s.main, 60))
        full = charge[0] / charge[1] if charge else 1.0
        p.fillRect(QRectF(bar.left(), bar.top(), bar.width() * full, 4), ink(s.accent, 230))
        f = font(11, 500, DISPLAY)
        text(p, QRectF(box.left(), box.bottom() - 25, box.width() * .72, 16), "Sonraki kuşak" if charge else "Yeni nesil", s.dim, f)
        if charge:
            p.setPen(ink(s.text, 235))
            p.setFont(f)
            p.drawText(QRectF(box.left(), box.bottom() - 25, box.width(), 16), RIGHT | Qt.AlignmentFlag.AlignVCenter, f"{charge[0]}/{charge[1]}")

    def _cores(self, p, box, s):
        """Her çubuk bir çekirdek."""
        self._head(p, box, s, "İşlemci", f"%{self.bars.mean() * 100:.0f}")
        area = box.adjusted(0, 24, 0, 0)
        n = len(self.bars)
        step, rows = area.width() / n, max(4, int(area.height() // 5))
        for k in range(n):
            x, on = area.left() + k * step, int(round(self.bars[k] * rows))
            for q in range(rows):
                y = area.bottom() - (q + 1) * area.height() / rows
                color = blend(s.main, s.text, q / rows)
                p.fillRect(QRectF(x + step * .14, y, step * .72, area.height() / rows - 1.4), ink(color, 235 if q < max(1, on) else 24))
            p.fillRect(QRectF(x + step * .14, area.bottom() - self.peaks[k] * area.height() - 2, step * .72, 1.6), ink("#ffffff", 220))

    def _curve(self, p, area, values, top, color, fill):
        shift = min(1.0, time.monotonic() - self.looked)   # iki ölçüm arasında kayar
        step = area.width() / (self.KEEP - 2)
        spots = [QPointF(area.left() + (k - shift) * step, area.bottom() - min(1.0, v / top) * area.height()) for k, v in enumerate(values)]
        path = QPainterPath(spots[0])
        for a, b in zip(spots, spots[1:]):
            mid = (a.x() + b.x()) / 2
            path.cubicTo(QPointF(mid, a.y()), QPointF(mid, b.y()), b)
        p.save()
        p.setClipRect(area.adjusted(0, -4, 0, 2))
        if fill:
            under = QPainterPath(path)
            under.lineTo(spots[-1].x(), area.bottom() + 2)
            under.lineTo(spots[0].x(), area.bottom() + 2)
            shade = QLinearGradient(0, area.top(), 0, area.bottom())
            shade.setColorAt(0, ink(color, 130))
            shade.setColorAt(1, ink(color, 8))
            p.fillPath(under, shade)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(ink(color, 240), 1.5))
        p.drawPath(path)
        p.restore()

    def _net(self, p, box, s):
        self._head(p, box, s, "İnternet", speed(self.net[-1][0]))
        area = box.adjusted(0, 24, 0, 0)
        p.setPen(QPen(ink(s.main, 45), 1))
        p.drawLines([QLineF(area.left(), area.top() + area.height() * k / 4, area.right(), area.top() + area.height() * k / 4) for k in range(5)])
        p.drawLines([QLineF(area.left() + area.width() * k / 8, area.top(), area.left() + area.width() * k / 8, area.bottom()) for k in range(9)])
        top = max(2e4, max(max(q) for q in self.net)) * 1.15
        self._curve(p, area, [q[0] for q in self.net], top, s.accent, True)
        self._curve(p, area, [q[1] for q in self.net], top, "#ffffff", False)

    def _disk(self, p, box, s):
        """Yukarı okunan, aşağı yazılan."""
        self._head(p, box, s, "Disk", speed(sum(self.disk[-1])))
        area = box.adjusted(0, 24, 0, 0)
        rows = list(self.disk)[-30:]
        top, mid, step = max(1e6, max(max(q) for q in rows)), area.center().y(), area.width() / len(rows)
        p.setPen(QPen(ink(s.accent, 90), 1))
        p.drawLine(QPointF(area.left(), mid), QPointF(area.right(), mid))
        for k, (a, b) in enumerate(rows):
            x, old = area.left() + k * step + step * .2, .35 + .65 * k / len(rows)
            up, down = (math.sqrt(v / top) * (area.height() / 2 - 3) + 1 for v in (a, b))
            p.fillRect(QRectF(x, mid - 1 - up, step * .6, up), ink(s.accent, 240 * old))
            p.fillRect(QRectF(x, mid + 1, step * .6, down), ink(s.text, 170 * old))


_nest: dict = {}


def nest(p, r, t, e, s):
    """Reaktörün yuvası: ince örgülü kare zemin, köşe tutucular, dolaşan uydular ve tarama ışığı. Merkez 0,0."""
    half = r * 1.17
    side = max(8, int(half * 2))
    key = side, s.id, s.main
    if key not in _nest:
        _nest.clear()
        image = QPixmap(side, side)
        image.fill(Qt.GlobalColor.transparent)
        q = QPainter(image)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        spots = np.stack(np.meshgrid(np.arange(4, side - 2, 6), np.arange(4, side - 2, 6)), -1).reshape(-1, 2).astype(float)
        spots[:, 0] += (spots[:, 1] // 6 % 2) * 3
        far = np.hypot(spots[:, 0] - side / 2, spots[:, 1] - side / 2) / (side / 2)
        for low, high, alpha in ((.86, 1.0, 26), (1.0, 1.15, 50), (1.15, 1.5, 80)):
            q.setPen(QPen(ink(s.main, alpha), 2, cap=Qt.PenCapStyle.RoundCap))
            q.drawPoints(QPolygonF([QPointF(*o) for o in spots[(far >= low) & (far < high)].tolist()]))
        a, long = side - 1.5, side * .16
        for x, y, dx, dy in ((1.5, 1.5, 1, 1), (a, 1.5, -1, 1), (1.5, a, 1, -1), (a, a, -1, -1)):
            q.setPen(QPen(ink(s.accent, 220), 2))
            q.drawPolyline(QPolygonF([QPointF(x + dx * long, y), QPointF(x + dx * 8, y), QPointF(x, y + dy * 8), QPointF(x, y + dy * long)]))
            q.setPen(QPen(ink(s.main, 150), 1))
            q.drawPolyline(QPolygonF([QPointF(x + dx * long * .6, y + dy * 6), QPointF(x + dx * 11, y + dy * 6), QPointF(x + dx * 6, y + dy * 11), QPointF(x + dx * 6, y + dy * long * .6)]))
        q.setPen(QPen(ink(s.accent, 60), 1))
        for k in range(4):
            q.drawLine(QPointF(side * .2, 1.5), QPointF(side * .8, 1.5))
            q.translate(side / 2, side / 2)
            q.rotate(90)
            q.translate(-side / 2, -side / 2)
        q.end()
        _nest[key] = image
    p.save()
    p.drawPixmap(QPointF(-side / 2, -side / 2), _nest[key])
    sweep = QConicalGradient(0, 0, -t * 26 % 360)          # radar gibi dönen ışık
    sweep.setColorAt(0, ink(s.accent, 60 + 60 * min(1.0, e)))
    sweep.setColorAt(.10, ink(s.main, 0))
    sweep.setColorAt(1, ink(s.main, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(sweep)
    p.drawEllipse(QPointF(0, 0), r * 1.10, r * 1.10)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(ink(s.main, 110), 1))
    p.drawEllipse(QPointF(0, 0), r * 1.10, r * 1.10)
    for k in range(6):                                     # uydular: ince bir ışık kuyruğuyla döner
        way = 1 if k % 2 else -1
        a = k * 60 + 18 + way * t * (3 + k % 3)
        p.setPen(QPen(ink(s.accent, 170), 1.4))
        p.drawArc(QRectF(-r * 1.10, -r * 1.10, r * 2.2, r * 2.2), int(-a * 16), int(way * 16 * 16))
        spot = reaktor.at(r * 1.10, a)
        p.setPen(QPen(ink(s.main, 150), 9, cap=Qt.PenCapStyle.RoundCap))
        p.drawPoint(spot)
        p.setPen(QPen(ink("#ffffff", 240), 4, cap=Qt.PenCapStyle.RoundCap))
        p.drawPoint(spot)
    p.restore()
