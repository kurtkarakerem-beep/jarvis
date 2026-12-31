"""Hata sahnesi: ekran kızarır, alarm öter, hatanın çıktığı kod öne gelir; sonunda "biup" ile Jarvis geri döner.

Uydurma veri yok: kod, tür, yer, bekleme süresi ve satırlar gerçek hatadan gelir. Hatanın ham metni gösterilmez, içinde adres ya da anahtar olabilir.
Sesler burada hesaplanır, hazır kayıt değildir. Işık yavaş nabız atar (saniyede bir), hızlı yanıp sönmez.
"""
from __future__ import annotations

import math
import random
import threading
import time
import traceback
from pathlib import Path

import numpy as np
import sounddevice as sd
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient
from PyQt6.QtWidgets import QWidget

from .hud import blend, DISPLAY, font, ink, Skin, text
from .voice import louder

RATE = 24000
RED, HOT, PALE = "#ff2438", "#ff8a7a", "#ffe3df"
HERE = Path(__file__).parent


# ---------------------------------------------------------------- gerçek hata bilgisi
def report(error, said: str) -> dict:
    """Hatadan gösterilecek bilgiler: kod, tür, söz, satırlar [(ad, değer)], kaynak (dosya, satır, [(no, yazı)])."""
    cause = getattr(error, "cause", None) or error
    code = getattr(cause, "status_code", None)
    kind = type(cause).__name__
    if not code:
        code = "TIMEOUT" if "timeout" in kind.lower() else "OFFLINE" if "connect" in kind.lower() else "ERROR"
    place, number, where = HERE / "brain.py", 1, ""
    for frame in traceback.extract_tb(getattr(error, "__traceback__", None)):
        if Path(frame.filename).parent == HERE:
            place, number, where = Path(frame.filename), frame.lineno or 1, frame.name
    rows = [("Tür", kind)]
    if where:
        rows.append(("Yer", f"{place.name}:{number}"))
    rows += [("Model", m) for m in getattr(error, "tried", ())[:3]]
    if getattr(error, "wait", 0) >= 1:
        rows.append(("Bekleme", f"{int(error.wait // 3600):02d}:{int(error.wait % 3600 // 60):02d}:{int(error.wait % 60):02d}"))
    rows.append(("Saat", time.strftime("%H:%M:%S")))
    try:
        lines = place.read_text("utf-8").splitlines()
    except OSError:
        lines = []
    first = max(0, number - 17)
    return {"kod": str(code), "tur": kind, "soz": said, "satirlar": rows,
            "kaynak": (place.name, number, [(first + k + 1, line) for k, line in enumerate(lines[first:first + 26])])}


# ---------------------------------------------------------------- sesler
def _sweep(f0, f1, long, power, edge=.008, rich=.25):
    """f0'dan f1'e kayan ses."""
    n = int(RATE * long)
    t = np.arange(n) / RATE
    phase = math.tau * np.cumsum(f0 * (f1 / f0) ** (t / long)) / RATE
    soft = np.clip(np.minimum(t, long - t) / edge, 0, 1)
    return power * soft * (np.sin(phase) + rich * np.sin(2 * phase) + rich * .5 * np.sin(3 * phase)) / (1 + 1.5 * rich)


def sound(brief=False) -> np.ndarray:
    """Sahneyle aynı uzunlukta ses, -1..1: siren, sonra "biup"."""
    out = np.zeros(int(RATE * (Scene.BACK_BRIEF if brief else Scene.BACK) + RATE * .75))

    def put(at, part):
        k = int(at * RATE)
        out[k:k + len(part)] += part[:len(out) - k]
    if not brief:
        put(0, _sweep(1400, 90, .22, .30))                          # güç düşer
        for k in range(3):
            at = .28 + k * .98
            put(at, _sweep(520, 1040, .44, .26, .03, .45))          # siren: yükselir, iner
            put(at + .46, _sweep(1040, 520, .44, .26, .03, .45))
            put(at, _sweep(66, 62, .88, .20, .05))
        for k in range(24):                                         # veri tıkırtısı
            put(.4 + k * .118, _sweep(2400 + 300 * (k * 7 % 5), 2100, .018, .07, .004))
    back = Scene.BACK_BRIEF if brief else Scene.BACK
    put(back + .05, _sweep(300, 1500, .17, .34, .012, .18))         # "bi"
    put(back + .23, _sweep(1500, 2250, .10, .30, .010, .12))        # "up"
    put(back + .34, _sweep(2250, 2230, .30, .10, .05, .05) * np.linspace(1, 0, int(RATE * .30)))
    return np.clip(out, -1, 1)


class Alarm:
    """Sahnenin sesini çalar. on_piece(bytes): yankı ayıklayıcı bu sesi Jarvis'in sesi bilsin."""

    def __init__(self, settings, on_piece=lambda data: None):
        self.settings, self.on_piece, self._run_id = settings, on_piece, 0

    def ring(self, brief=False):
        self._run_id += 1
        if self.settings["konusma_acik"]:
            threading.Thread(target=self._play, args=(self._run_id, brief), daemon=True, name="alarm").start()

    def stop(self):
        self._run_id += 1

    def _play(self, run, brief):
        try:
            data, step = (sound(brief) * 32767).astype(np.int16).tobytes(), RATE // 25 * 2
            with sd.RawOutputStream(samplerate=RATE, channels=1, dtype="int16") as out:
                for i in range(0, len(data), step):
                    if run != self._run_id:
                        out.abort()
                        return
                    piece = louder(data[i:i + step], self.settings["asistan_ses"])
                    self.on_piece(piece)
                    out.write(piece)
        except Exception as e:
            print("Alarm çalınamadı:", type(e).__name__, str(e)[:100])


# ---------------------------------------------------------------- görüntü
def redden(image: QImage) -> QImage:
    """Görüntünün kırmızı tonlu hâli."""
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    w, h = image.width(), image.height()
    bits = image.constBits()
    bits.setsize(image.sizeInBytes())
    px = np.frombuffer(bits, np.uint8).reshape(h, image.bytesPerLine() // 4, 4)[:, :w].astype(np.uint16)
    light = (px[..., 0] * 29 + px[..., 1] * 90 + px[..., 2] * 137) >> 8
    out = np.empty((h, w, 4), np.uint8)
    out[..., 2] = np.minimum(255, 26 + light * 5 // 4)
    out[..., 1] = out[..., 0] = light // 5
    out[..., 3] = 255
    made = QImage(out.data, w, h, w * 4, QImage.Format.Format_RGB32).copy()
    made.setDevicePixelRatio(image.devicePixelRatio())
    return made


class Scene(QWidget):
    """Pencerenin üstünü kaplar; tıklayınca geçilir. Yazı alanı odağını kaybetmez."""
    BACK, BACK_BRIEF, FADE = 3.45, 1.1, .75       # dönüşün başladığı an; dönüşün süresi

    def __init__(self, parent, info, name, brief=False, on_end=lambda early: None):
        super().__init__(parent)
        self.began, self.over = None, False
        self.info, self.name, self.on_end = info, name, on_end
        self.back = self.BACK_BRIEF if brief else self.BACK
        self.clean = parent.grab()
        self.red = QPixmap.fromImage(redden(self.clean.toImage()))
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setAccessibleName("Hata: " + info["soz"])
        self.mono, self.small = font(13, 400, "Consolas"), font(11, 400, "Consolas")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.setGeometry(parent.rect())
        self.show()
        self.raise_()
        self.timer.start(33)

    @property
    def at(self) -> float:
        return 0.0 if self.began is None else time.monotonic() - self.began

    def _tick(self):
        if self.began is None:
            self.began = time.monotonic()
        if self.at > self.back + self.FADE:
            return self.finish(False)
        self.update()

    def finish(self, early=True):
        if not self.over:
            self.over = True
            self.timer.stop()
            self.hide()
            self.on_end(early)
            self.deleteLater()

    def mousePressEvent(self, _):
        self.finish()

    def resizeEvent(self, _):
        if self.began is not None:
            self.finish()

    def paintEvent(self, _):
        p, t, w, h = QPainter(self), self.at, self.width(), self.height()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        gone = max(0.0, (t - self.back) / self.FADE)
        if gone <= 0:
            self._alarm(p, t, w, h)
        else:
            self._return(p, min(1.0, gone), w, h)

    # -- alarm
    def _alarm(self, p, t, w, h):
        beat = .5 + .5 * math.cos(math.tau * (t - .28) / .98 + math.pi)       # sirenle aynı, yavaş nabız
        p.drawPixmap(0, 0, self.red)
        p.fillRect(self.rect(), ink("#1c0206", 118))
        rng = random.Random(int(t * 14))
        torn = 1.0 if t < .35 else .22 if rng.random() < .25 else 0.0          # görüntü yırtılması
        for _ in range(int(16 * torn)):
            y, tall = rng.randrange(h), rng.randint(3, 34)
            p.drawPixmap(QRectF(rng.randint(-60, 60) * torn, y, w, tall), self.red, QRectF(0, y * self.red.devicePixelRatio(), self.red.width(), tall * self.red.devicePixelRatio()))
        glow = QRadialGradient(w / 2, h / 2, max(w, h) * .62)
        glow.setColorAt(.45, ink(RED, 0))
        glow.setColorAt(1, ink(RED, int(60 + 120 * beat)))
        p.fillRect(self.rect(), glow)
        sweep = (t * .55 % 1) * (h + 160) - 80                                  # tarama çizgisi
        line = QLinearGradient(0, sweep - 80, 0, sweep)
        line.setColorAt(0, ink(RED, 0))
        line.setColorAt(1, ink(RED, 70))
        p.fillRect(QRectF(0, sweep - 80, w, 80), line)
        self._stripes(p, t, w, 0)
        self._stripes(p, -t, w, h - 16)
        come = 1 - (1 - min(1.0, max(0.0, t - .15) / .4)) ** 3
        self._code(p, t, w, h, come)
        self._card(p, t, w, h, come, beat)

    def _stripes(self, p, t, w, y):
        """Akan ikaz şeridi."""
        p.save()
        p.setClipRect(QRectF(0, y, w, 16))
        p.fillRect(QRectF(0, y, w, 16), ink("#14020a", 230))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink(RED, 215))
        shift = t * 60 % 44
        for k in range(-2, w // 44 + 3):
            x = k * 44 + shift
            p.drawPolygon(QPolygonF([QPointF(x, y + 16), QPointF(x + 16, y), QPointF(x + 36, y), QPointF(x + 20, y + 16)]))
        p.restore()

    def _plate(self, p, box, power=225):
        """Köşesi kesik koyu levha."""
        c = 14
        edge = QPolygonF([QPointF(box.left() + c, box.top()), box.topRight(), QPointF(box.right(), box.bottom() - c), QPointF(box.right() - c, box.bottom()), box.bottomLeft(), QPointF(box.left(), box.top() + c)])
        p.setPen(QPen(ink(RED, 210), 1.4))
        p.setBrush(ink("#150207", power))
        p.drawPolygon(edge)

    def _code(self, p, t, w, h, come):
        """Hatanın çıktığı gerçek satırlar; hatalı satır yanar."""
        name, bad, lines = self.info["kaynak"]
        box = QRectF(w * .035 - (1 - come) * w * .5, h * .11, w * .50, h * .78)
        self._plate(p, box)
        text(p, QRectF(box.x() + 18, box.y() + 8, box.width() - 36, 24), f"> {name}:{bad}", HOT, self.mono)
        row = (box.height() - 50) / max(1, len(lines))
        row = min(24.0, row)
        fit = max(8, int((box.width() - 70) / 7.2))
        typed = int(max(0.0, t - .3) * 900)                     # saniyede yazılan harf
        p.save()
        p.setClipRect(box.adjusted(2, 2, -2, -2))
        for k, (number, words) in enumerate(lines):
            if typed <= 0:
                break
            y, here = box.y() + 40 + k * row, number == bad
            if here:
                p.fillRect(QRectF(box.x() + 6, y, box.width() - 12, row), ink(RED, 120))
            p.setFont(self.small)
            p.setPen(ink(HOT, 130))
            p.drawText(QRectF(box.x() + 8, y, 36, row), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(number))
            p.setFont(self.mono)
            p.setPen(ink(PALE if here else "#ff9d93", 255 if here else 185))
            p.drawText(QRectF(box.x() + 54, y, box.width() - 60, row), Qt.AlignmentFlag.AlignVCenter, words[:min(fit, typed)])
            typed -= len(words) + 4
        p.restore()

    def _card(self, p, t, w, h, come, beat):
        """Sağda ikaz üçgeni, hata kodu, açıklama ve bilgiler."""
        box = QRectF(w * .565 + (1 - come) * w * .5, h * .11, w * .40, h * .78)
        self._plate(p, box, 205)
        cx, cy, r = box.center().x(), box.y() + h * .165, min(h * .115, box.width() * .22)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(3):                                      # yayılan halkalar
            go = (t / .98 + k / 3) % 1
            p.setPen(QPen(ink(RED, int(150 * (1 - go))), 1.6))
            p.drawEllipse(QPointF(cx, cy), r * (1 + go * .55), r * (1 + go * .55))
        tri = [QPointF(cx + r * .86 * math.sin(a), cy - r * .86 * math.cos(a)) for a in (0, math.tau / 3, 2 * math.tau / 3)]
        p.setPen(QPen(ink(RED), 5, join=Qt.PenJoinStyle.RoundJoin))
        p.setBrush(ink(RED, int(40 + 90 * beat)))
        p.drawPolygon(QPolygonF(tri))
        p.setPen(QPen(ink(PALE), max(5.0, r * .09), cap=Qt.PenCapStyle.RoundCap))
        p.drawLine(QLineF(cx, cy - r * .36, cx, cy + r * .08))
        p.drawPoint(QPointF(cx, cy + r * .27))
        mid = Qt.AlignmentFlag.AlignHCenter
        y = cy + r + 14
        text(p, QRectF(box.x(), y, box.width(), 24), "SİSTEM HATASI", HOT, font(15, 600, DISPLAY, 4), mid)
        size = int(min(76, h * .10, box.width() / max(4, len(self.info["kod"])) * 1.25))
        text(p, QRectF(box.x(), y + 24, box.width(), size * 1.25), self.info["kod"], PALE, font(size, 700, DISPLAY, 3), mid)
        y += 30 + size * 1.25
        p.setFont(font(16, 500))
        p.setPen(ink(PALE, 235))
        said = QRectF(box.x() + 28, y, box.width() - 56, max(46, h * .08))
        p.drawText(said, int(Qt.TextFlag.TextWordWrap | mid | Qt.AlignmentFlag.AlignTop), self.info["soz"])
        y = said.bottom() + 6
        for k, (label, value) in enumerate(self.info["satirlar"]):
            if t < .7 + k * .16 or y + 22 > box.bottom() - 22:
                break
            text(p, QRectF(box.x() + 30, y, 110, 20), label, HOT, self.mono)
            p.setFont(self.mono)
            p.setPen(ink(PALE, 230))
            p.drawText(QRectF(box.x() + 130, y, box.width() - 160, 20), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, value)
            y += 22
        share = min(1.0, t / self.back)                         # dönüşe kalan
        p.fillRect(QRectF(box.x() + 30, box.bottom() - 16, box.width() - 60, 3), ink(RED, 60))
        p.fillRect(QRectF(box.x() + 30, box.bottom() - 16, (box.width() - 60) * share, 3), ink(PALE, 230))

    # -- biup: kırmızı ortaya çöker, Jarvis'in kendi rengi dışarı açılır
    def _return(self, p, k, w, h):
        s, far = Skin.now, math.hypot(w, h) / 2
        p.drawPixmap(0, 0, self.clean)
        ease = 1 - (1 - k) ** 3
        r = far * ease
        p.save()
        ring = QRadialGradient(w / 2, h / 2, max(1.0, r))      # halkanın dışı hâlâ kırmızı
        p.setBrush(Qt.BrushStyle.NoBrush)
        outside = QPainterPath()
        outside.addRect(QRectF(self.rect()))
        hole = QPainterPath()
        hole.addEllipse(QPointF(w / 2, h / 2), r, r)
        p.setClipPath(outside.subtracted(hole))
        p.drawPixmap(0, 0, self.red)
        p.fillRect(self.rect(), ink("#1c0206", 118))
        p.restore()
        ring.setColorAt(.0, ink(s.accent, 0))
        ring.setColorAt(.82, ink(s.accent, 0))
        ring.setColorAt(1, ink(s.accent, int(150 * (1 - k))))
        p.setPen(QPen(ink(blend(s.accent, "#ffffff", .5), int(255 * (1 - k))), 2 + 10 * (1 - k)))
        p.setBrush(ring)
        p.drawEllipse(QPointF(w / 2, h / 2), r, r)
        flash = 1 - min(1.0, k / .5)                            # ortadan geçen ışık çizgisi
        if flash > 0:
            beam = QLinearGradient(0, 0, w, 0)
            for spot, power in ((0, 0), (.5, 255), (1, 0)):
                beam.setColorAt(spot, ink("#ffffff" if power else s.accent, int(power * flash)))
            p.fillRect(QRectF(0, h / 2 - 2 - 5 * flash, w, 4 + 10 * flash), beam)
        text(p, QRectF(0, h * .82, w, 40), self.name.upper(), blend(s.accent, "#ffffff", .4), font(30, 700, DISPLAY, 8), Qt.AlignmentFlag.AlignHCenter)
        text(p, QRectF(0, h * .82 + 40, w, 24), "Tekrar hazır", s.text, font(15, 500), Qt.AlignmentFlag.AlignHCenter)
