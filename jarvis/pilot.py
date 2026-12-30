"""El doğrudan Jarvis'i yönetir: Windows faresi yerinde durur, ekranda elin ışıklı imleci gezer.

Haberler ve sohbet elle kaydırılır, düğmelere kıstırarak basılır, kartlar yumrukla taşınır, hologram çevrilir.
"""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QEasingCurve, QEvent, QPoint, QPointF, QPropertyAnimation, Qt, QTimer
from PyQt6.QtGui import QColor, QMouseEvent, QPainter, QPen
from PyQt6.QtWidgets import QAbstractScrollArea, QApplication, QWidget

from .hologram import HoloView
from .hud import arc, CoreView, ink, Panel, Skin


class HandCursor(QWidget):
    """Elin imleci: gezerken halka, basarken dolu nokta, tutarken köşeler."""
    SIDE = 76

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.resize(self.SIDE, self.SIDE)
        self.mood = "gez"
        self.hide()

    def paintEvent(self, _):
        p, s, c = QPainter(self), Skin.now, self.SIDE / 2
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        spin, r = time.monotonic() * 90, {"gez": 22, "bas": 13, "tut": 28, "kaydir": 18}[self.mood]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink(s.main, 46))
        p.drawEllipse(QPointF(c, c), r + 6, r + 6)
        p.setBrush(QColor(s.text if self.mood == "gez" else s.accent))
        p.drawEllipse(QPointF(c, c), 3.4 if self.mood == "gez" else 6, 3.4 if self.mood == "gez" else 6)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for n in range(3):
            arc(p, c, c, r, spin + 120 * n, 74, ink(s.accent, 255), 3)
        arc(p, c, c, r + 6, 0, 360, ink(s.main, 120), 1)
        if self.mood == "kaydir":
            p.setPen(QPen(QColor(s.accent), 2.5))
            for way in (-1, 1):
                p.drawPolyline([QPointF(c - 6, c + way * 25), QPointF(c, c + way * 32), QPointF(c + 6, c + way * 25)])


class HandPilot:
    TAP = 26            # kıstırıp bu kadar kıpırdamadan bırakmak basmaktır, fazlası sürüklemek (piksel)

    def __init__(self, window):
        self.w = window
        self.cursor = HandCursor(window)
        self.x = self.y = 0.0
        self.press = None           # kıstırma: (x, y, altındaki pencere öğesi)
        self.dragging = self.card = self.holo = None
        self.grip, self.first = (0.0, 0.0), None
        self.flow, self.rest, self.area = 0.0, 0.0, None      # kaydırma hızı (piksel/saniye), biriken kesir, kayan liste
        self.last = self.seen = time.monotonic()
        self.timer = QTimer(window)
        self.timer.timeout.connect(self._glide)

    # -- yer bulma
    def _spot(self, x, y):
        c = self.w.centralWidget()
        at = c.mapTo(self.w, QPoint(0, 0))
        return at.x() + x * (c.width() - 1), at.y() + y * (c.height() - 1)

    def under(self, x, y):
        """Noktadaki öğe. Açık bir menü ya da iletişim kutusu varsa yalnızca ona bakılır."""
        spot = self.w.mapToGlobal(QPoint(round(x), round(y)))
        top = QApplication.activePopupWidget() or QApplication.activeModalWidget() or self.w
        at = top.mapFromGlobal(spot)
        if not top.rect().contains(at):
            return None
        return top.childAt(at) or top

    @staticmethod
    def _up(widget, kind):
        while widget is not None and not isinstance(widget, kind):
            widget = widget.parentWidget()
        return widget

    def _send(self, kind, widget, x, y):
        spot = self.w.mapToGlobal(QPointF(x, y))
        held = Qt.MouseButton.NoButton if kind == QEvent.Type.MouseButtonRelease else Qt.MouseButton.LeftButton
        button = Qt.MouseButton.NoButton if kind == QEvent.Type.MouseMove else Qt.MouseButton.LeftButton
        QApplication.sendEvent(widget, QMouseEvent(kind, widget.mapFromGlobal(spot), spot, button, held, Qt.KeyboardModifier.NoModifier))

    def _click(self, widget, x, y):
        try:
            widget.setFocus(Qt.FocusReason.MouseFocusReason)
            self._send(QEvent.Type.MouseButtonPress, widget, x, y)
            self._send(QEvent.Type.MouseButtonRelease, widget, x, y)
        except RuntimeError:        # basınca kapanan pencere
            pass

    # -- el hareketleri
    def act(self, actions):
        for name, *args in actions:
            getattr(self, "on_" + name, lambda *a: None)(*args)
        self.seen = time.monotonic()
        self.cursor.mood = "tut" if self.card or self.holo and not self.press else "bas" if self.press and not self.dragging else "kaydir" if self.dragging or abs(self.flow) > 60 else "gez"
        self.cursor.move(round(self.x - self.cursor.SIDE / 2), round(self.y - self.cursor.SIDE / 2))
        if self.cursor.isHidden():
            self.cursor.show()
        self.cursor.raise_()
        self.cursor.update()
        if not self.timer.isActive():
            self.last = time.monotonic()
            self.timer.start(16)

    def on_git(self, x, y):
        before = self.x, self.y
        self.x, self.y = self._spot(x, y)
        if not self.press:
            return
        x0, y0, widget = self.press
        if self.holo:
            self._send(QEvent.Type.MouseMove, self.holo, self.x, self.y)
        elif self.dragging:
            self._pull(self.y - before[1])
        elif math.hypot(self.x - x0, self.y - y0) > self.TAP:
            self.dragging = self._up(widget, QAbstractScrollArea)
            if self.dragging:
                self.area = self.dragging
                self._pull(self.y - y0)

    def on_bas(self):
        self.flow = 0.0
        widget = self.under(self.x, self.y)
        if widget is None:
            return
        self.press = self.x, self.y, widget
        if isinstance(widget, HoloView):       # parça hemen tutulsun
            self.holo = widget
            self._send(QEvent.Type.MouseButtonPress, widget, self.x, self.y)

    def on_birak(self):
        press, self.press = self.press, None
        if self.holo:
            self._send(QEvent.Type.MouseButtonRelease, self.holo, self.x, self.y)
            self.holo = None
        elif press and not self.dragging and math.hypot(self.x - press[0], self.y - press[1]) <= self.TAP * 2:
            x, y, widget = press
            QTimer.singleShot(0, lambda: self._click(widget, x, y))
        self.dragging = None

    def on_sag_tik(self):
        if self.w.holo.isVisible():
            self.w.holo.toggle()

    # -- kaydırma
    def _scroller(self, anywhere=True):
        """İmlecin altındaki liste; yoksa haberler."""
        found = self._up(self.under(self.x, self.y), QAbstractScrollArea)
        if found and found.verticalScrollBar().maximum():
            return found
        news = self.w.news_card.list
        return news if anywhere and news.isVisible() else None

    def _pull(self, dy):
        """Parmakla sürükleme: yazı elle birlikte gider, bırakınca sürüklenmeye devam eder."""
        now = time.monotonic()
        self._roll(-dy)
        self.flow = .6 * self.flow + .4 * max(-3200.0, min(3200.0, -dy / max(.012, now - self.seen)))

    def _roll(self, pixels):
        try:
            bar = self.area.verticalScrollBar()
        except (RuntimeError, AttributeError):
            self.flow, self.area = 0.0, None
            return
        self.rest += pixels
        whole = int(self.rest)
        self.rest -= whole
        bar.setValue(bar.value() + whole)
        if self.flow and bar.value() in (bar.minimum(), bar.maximum()) and (bar.value() == bar.maximum()) == (self.flow > 0):
            self.flow = 0.0

    def on_kaydir(self, amount):
        """İki parmak yukarı giderse liste ilerler, telefondaki gibi."""
        self.area = self._scroller()
        self.flow = max(-2600.0, min(2600.0, self.flow + amount * 3.2))

    def on_firlat(self, way, x, y):
        """Açık avucu hızla yukarı ya da aşağı savurma: listeyi fırlatır."""
        self.x, self.y = self._spot(x, y)
        area = self._scroller(anywhere=False)
        if area:
            self.area, self.flow = area, 3000.0 * -way

    def on_savur(self, way, x, y):
        x, y = self._spot(x, y)
        widget = self.under(x, y)
        if isinstance(widget, HoloView):
            widget.step(way)
        elif isinstance(widget, CoreView):
            self.w.core.submit(self._next_face(way) + " gel")

    def _next_face(self, way):
        from . import persona
        names = list(persona.ALL)
        return names[(names.index(self.w.core.settings["kisilik"]) + way) % len(names)]

    # -- yumruk: kart taşıma, hologram çevirme
    def on_tut(self, x, y):
        self.x, self.y = self._spot(x, y)
        widget, self.flow = self.under(self.x, self.y), 0.0
        self.card = self.holo = None
        if isinstance(widget, HoloView):
            self.holo = widget
            widget.take(self.x, self.y)
            return
        card = self._up(widget, Panel)
        if card is not None and not card.floating:
            self.card, self.grip, self.first = card, (self.x - card.x(), self.y - card.y()), card.geometry()
            card.highlight(2)

    def on_tasi(self, x, y):
        self.x, self.y = self._spot(x, y)
        if self.holo:
            self.holo.drag(self.x, self.y)
        elif self.card:
            self._place(self.x - self.grip[0], self.y - self.grip[1])

    def _place(self, x, y):
        card, home = self.card, self.card.home
        card.moved = True
        card.move(round(max(0, min(home.width() - card.width(), x))), round(max(0, min(home.height() - 60, y))))

    def on_boyut(self, share):
        if self.holo:
            self.holo.spread(share)
        elif self.card:
            g, home = self.first, self.card.home
            wide, tall = (round(max(low, min(top, v * share))) for v, low, top in ((g.width(), 220, home.width() * .7), (g.height(), 110, home.height() * .85)))
            self.card.resize(wide, tall)
            self._place(g.center().x() - wide / 2, g.center().y() - tall / 2)

    def on_dusur(self, vx=0.0, vy=0.0):
        if self.holo:
            self.holo.drop(vx, vy)
        elif self.card and math.hypot(vx, vy) > .9:        # savrulan kart kayarak durur
            card, home = self.card, self.card.home
            slide = QPropertyAnimation(card, b"pos", card)
            slide.setDuration(420)
            slide.setEasingCurve(QEasingCurve.Type.OutCubic)
            slide.setEndValue(QPoint(round(max(0, min(home.width() - card.width(), card.x() + vx * home.width() * .28))),
                                     round(max(0, min(home.height() - 60, card.y() + vy * home.height() * .28)))))
            slide.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        self.card = self.holo = None

    def _glide(self):
        now = time.monotonic()
        dt, self.last = min(.05, now - self.last), now
        if abs(self.flow) > 20 and not self.dragging:
            self._roll(self.flow * dt)
            self.flow *= math.exp(-2.6 * dt)
        elif not self.dragging:
            self.flow = 0.0
        if now - self.seen > 1.2:
            self.cursor.hide()
            if not self.flow:
                self.timer.stop()

    def off(self):
        """El kapandı: elde ne varsa bırakılır, basış sayılmaz."""
        if self.holo:
            self.holo.piece = None
            self.holo.drop()
        self.press = self.dragging = self.card = self.holo = None
        self.flow = 0.0
        self.cursor.hide()
        self.timer.stop()
