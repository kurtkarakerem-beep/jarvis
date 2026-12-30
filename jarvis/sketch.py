"""Paint'te fareyle resim çizme: resim çizgilere bölünür, fare basılı tutulup her çizgi tek tek çekilir.

Resmi Gemini parça parça tarif eder (yalnız isteğin yazısı gider). Hep yeni bir Paint penceresi açılır, açık resme dokunulmaz.
"""
from __future__ import annotations

import math
import os
import time

import win32con
import win32gui

from . import control, tools
from .tools import ToolError, fold

W, H = 1000, 560                      # tarifin kâğıdı; gerçek tuvale ölçeklenir
COLORS = ("siyah", "gri", "koyu kirmizi", "kirmizi", "turuncu", "sari", "yesil", "turkuaz", "civit", "mor",
          "beyaz", "acik gri", "kahverengi", "pembe", "altin sarisi", "acik sari", "limon yesili", "acik turkuaz", "mavi-gri", "lavanta")      # Paint paletindeki sıra
KINDS = ("cizgi", "egri", "daire", "dikdortgen", "cokgen")
GRIP = ((2, 3, 5, 7, 9, 12, 16, 21, 29, 45, 67, 88), (1, 2, 4, 6, 8, 11, 15, 20, 26, 34, 44, 60))      # Paint'te ölçüldü: çizgi kalınlığı (piksel) ve kaydırıcının değeri
MOST = 90                             # en çok parça
PLAN = {"type": "object", "required": ["parcalar"], "properties": {"parcalar": {"type": "array", "items": {
    "type": "object", "required": ["ad", "tur", "renk", "dolu", "kenar", "kalin", "noktalar"], "properties": {
        "ad": {"type": "string"}, "tur": {"type": "string", "enum": list(KINDS)}, "renk": {"type": "string", "enum": list(COLORS)},
        "dolu": {"type": "boolean"}, "kenar": {"type": "boolean"}, "kalin": {"type": "integer"}, "noktalar": {"type": "array", "items": {"type": "number"}}}}}}}
PROMPT = """Paint'te fareyle çizilecek bir resmi parçalara böl. Kâğıt {w} x {h}; x soldan sağa, y yukarıdan aşağıya.
İstek: {wish}

Parçalar verdiğin sırayla çizilir, sonraki öncekinin üstünü boyar: önce arka plan, sonra büyük gövdeler, en son ayrıntılar.
tur ve noktalar (düz sayı listesi):
- cizgi: x1,y1,x2,y2,... köşeli çizgi
- egri: x1,y1,x2,y2,... noktalardan yumuşak geçer; dolu true ise kapalı şekildir (yaprak, bulut, hayvan gövdesi için)
- daire: merkez x, merkez y, yatay yarıçap, dikey yarıçap
- dikdortgen: sol, üst, sağ, alt
- cokgen: x1,y1,x2,y2,... kapalı köşeli şekil
dolu: içi boyansın mı. kenar: dolu şeklin çevresine siyah çizgi çekilsin mi; gökyüzü, yer, güneş, gölge gibi şeylerde false, nesnelerde true. kalin: çizgi kalınlığı 2-14.

Kurallar: Resim tanınır, oranları doğru ve sevimli olsun, kâğıdı doldursun. En az 25, en çok 55 parça kullan. Aynı nesnenin parçaları birbirine değsin, havada kalmasın.
Dış çizgiyi ayrı parça olarak verme, kenar yeter. Uzaktaki şeyler küçük ve yukarıda, yakındakiler büyük ve aşağıda olsun. Göz, kapı, pencere, gölge, yaprak gibi ayrıntıları unutma.
Yazı istenmedikçe yazı çizme."""


# ------------------------------------------------------------------ şekilden çizgiye
def smooth(points, closed=False, step=9.0):
    """Noktalardan geçen yumuşak eğri (Catmull-Rom)."""
    n = len(points)
    if n < 3:
        return list(points)
    out = []
    for k in range(n if closed else n - 1):
        a, b, c, d = (points[(k + i) % n] if closed else points[max(0, min(n - 1, k + i))] for i in (-1, 0, 1, 2))
        count = max(2, int(math.dist(b, c) / step))
        for j in range(count):
            t = j / count
            out.append(tuple(.5 * (2 * b[i] + (c[i] - a[i]) * t + (2 * a[i] - 5 * b[i] + 4 * c[i] - d[i]) * t * t + (3 * b[i] - a[i] - 3 * c[i] + d[i]) * t ** 3) for i in (0, 1)))
    out.append(out[0] if closed else tuple(points[-1]))
    return out


def outline(kind, numbers, filled=False):
    """Parçanın çevresi: nokta listesi. Bozuk tarifte None."""
    try:
        v = [float(x) for x in numbers]
    except (TypeError, ValueError):
        return None
    if not all(map(math.isfinite, v)):
        return None
    if kind == "daire":
        if len(v) < 3:
            return None
        cx, cy, rx, ry = (*v, v[2])[:4]
        rx, ry = abs(rx), abs(ry)
        count = max(16, int((rx + ry) / 3))
        return [(cx + rx * math.cos(a), cy + ry * math.sin(a)) for a in (math.tau * k / count for k in range(count + 1))]
    if kind == "dikdortgen":
        if len(v) < 4:
            return None
        l, r, t, b = *sorted((v[0], v[2])), *sorted((v[1], v[3]))
        return [(l, t), (r, t), (r, b), (l, b), (l, t)]
    points = list(zip(v[::2], v[1::2]))
    if len(points) < (3 if filled or kind == "cokgen" else 2):
        return None
    if kind == "egri":
        return smooth(points, closed=filled or math.dist(points[0], points[-1]) < 12 and len(points) > 3)
    return points + [points[0]] if filled or kind == "cokgen" else points


def fill(shape, wide, high):
    """Kapalı şekli boyayan (fırça, çizgiler) geçişleri: önce kalın fırça içini doldurur, sonra incesi köşelere girer. Şeklin dışına taşmaz."""
    import cv2
    import numpy as np
    mask = np.zeros((high, wide), np.uint8)
    cv2.fillPoly(mask, [np.round(np.array(shape)).astype(np.int32)], 1)
    area = int(mask.sum())
    if not area:
        return []
    thick = float(cv2.distanceTransform(np.pad(mask, 1, constant_values=1), cv2.DIST_L2, 5)[1:-1, 1:-1].max()) * 2       # en geniş yeri
    brush, out = max(2, min(60, round(thick * .42))), []
    done = None
    for size in dict.fromkeys((brush, max(2, brush // 4))):
        tip = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
        inner = cv2.erode(mask, tip)        # fırçanın ortası buradan çıkmaz; kâğıdın kenarı engel değil
        lines = [[tuple(map(float, p[0])) for p in cv2.approxPolyDP(c, .6, True)] for c in cv2.findContours(inner, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)[0]]
        lines = [line + [line[0]] for line in lines]
        lines += rows(inner if done is None else inner & (1 - done), size)       # ikinci geçiş yalnız boş kalan köşeleri tarar
        done = cv2.dilate(inner, tip)
        if lines:
            out.append((size, lines))
    return out


def rows(inner, size):
    """Maskenin içini tarayan, komşu satırları fareyi kaldırmadan birleştiren gidiş gelişler."""
    import numpy as np
    gap, out = max(1, int(size * .75)), []
    ys = np.flatnonzero(inner.any(1))
    for y in range(int(ys[0]) + gap, int(ys[-1]) + 1, gap) if len(ys) else ():
        turns = np.flatnonzero(np.diff(np.concatenate([[0], inner[y], [0]]).astype(np.int8)))
        for l, r in zip(turns[::2].tolist(), (turns[1::2] - 1).tolist()):
            row = [(float(l), float(y)), (float(r), float(y))]
            near = next((line for line in out[-3:] if line[-1][1] == y - gap and min(abs(line[-1][0] - l), abs(line[-1][0] - r)) < size * .5), None)
            if near:
                near += row if abs(near[-1][0] - l) < abs(near[-1][0] - r) else row[::-1]
            else:
                out.append(row)
    return out


def clip(line, wide, high, edge):
    """Kâğıdın dışına çıkan çizgiyi kenarda tutar."""
    return [(min(max(x, edge), wide - edge), min(max(y, edge), high - edge)) for x, y in line]


def strokes(plan, wide, high):
    """Tarif -> (renk, kalınlık, çizgiler) listesi; tuvalin kendi pikseliyle."""
    k, out = min(wide / W, high / H), []
    dx, dy = (wide - W * k) / 2, (high - H * k) / 2
    for part in (plan.get("parcalar") or [])[:MOST]:
        kind, color, full = part.get("tur"), part.get("renk"), bool(part.get("dolu"))
        shape = outline(kind, part.get("noktalar") or [], full) if kind in KINDS and color in COLORS else None
        if not shape:
            continue
        shape = [(dx + x * k if 2 < x < W - 2 else x / W * wide, dy + y * k if 2 < y < H - 2 else y / H * high) for x, y in shape]     # kenara değen, tuvalin kenarına kadar gider
        pen = max(2, min(16, round(float(part.get("kalin") or 4) * k)))
        if full:
            out += [(color, size, lines) for size, lines in fill(clip(shape, wide, high, 0), int(wide), int(high))]
            if part.get("kenar"):
                out.append(("siyah", max(2, min(pen, 7)), [clip(shape, wide, high, 1)]))
        else:
            out.append((color, pen, [clip(shape, wide, high, 1)]))
    return out


# ------------------------------------------------------------------ Paint
def value(wide) -> float:
    """Piksel kalınlığı -> kaydırıcının değeri."""
    pixels, grips = GRIP
    if wide <= pixels[0]:
        return grips[0]
    for a, b, x, y in zip(pixels, pixels[1:], grips, grips[1:]):
        if wide <= b:
            return x + (wide - a) * (y - x) / (b - a)
    return grips[-1]


class Easel:
    """Açık bir Paint penceresi: renk, kalınlık seçer; fareyle çizer."""

    def __init__(self):
        self.color = self.wide = None
        self.fresh = False                # kalınlık yeni değişti: Paint ilk basışı yutar
        old = {h for h, *_ in tools.windows()}
        os.startfile("mspaint.exe")
        end, self.hwnd = time.monotonic() + 15, None
        while self.hwnd is None:
            if time.monotonic() > end:
                raise ToolError("Paint açılmadı.")
            time.sleep(.2)
            self.hwnd = next((h for h, _, program in tools.windows() if h not in old and program.lower().removesuffix(".exe") == "mspaint"), None)
        win32gui.ShowWindow(self.hwnd, win32con.SW_MAXIMIZE)
        self.ua, self.api = control._automation()
        while True:
            time.sleep(.3)
            self.root = self.ua.ElementFromHandle(self.hwnd)
            self.paper, self.slider = self._one(30011, "image"), self._size()
            self.items = [i for i in control.buttons(self.hwnd)]
            first = next((n for n, i in enumerate(self.items) if i["tur"] == "satır" and fold(i["ad"]) in ("siyah", "black")), None)
            if self.paper and first is not None:
                break
            if time.monotonic() > end:
                raise ToolError("Paint'in renklerini ve tuvalini göremedim.")
        palette = [i for i in self.items[first:] if i["tur"] == "satır"]
        self.palette = dict(zip(COLORS, palette))
        self.brush()

    def _one(self, what, value):
        found = self.root.FindFirst(self.api.TreeScope_Descendants, self.ua.CreatePropertyCondition(what, value))
        return found if found else None

    def _size(self):
        for name in ("Boyut", "Size"):
            both = self.ua.CreateAndCondition(self.ua.CreatePropertyCondition(control.NAME, name), self.ua.CreatePropertyCondition(control.KIND, 50015))
            found = self.root.FindFirst(self.api.TreeScope_Descendants, both)
            if found:
                return found
        return None

    def front(self):
        if win32gui.GetForegroundWindow() != self.hwnd:
            if not win32gui.IsWindow(self.hwnd):
                raise ToolError("Paint kapandı, çizmeyi bıraktım.")
            control._front(self.hwnd)
            if win32gui.GetForegroundWindow() != self.hwnd:
                raise ToolError("Paint öne gelmedi, çizmeyi bıraktım.")

    def brush(self):
        item = next((i for i in self.items if fold(i["ad"]) in ("fircalar", "brushes")), None)
        if item is None:
            raise ToolError("Paint'in fırçasını bulamadım.")
        self.front()
        l, t, r, b = item["kutu"]
        tools.mouse.glide((l + r) // 2, t + (b - t) // 3)        # alt yarısı menü açar
        tools.mouse.click()
        time.sleep(.6)                                           # Paint yeni açıldı, ilk çizgiyi kaçırmasın
        self.slider = self._size()

    def area(self):
        """Tuvalin görünen yeri: sol, üst, en, boy (fiziksel piksel)."""
        box, view = self.paper.CurrentBoundingRectangle, self._one(30011, "scrollViewer")
        l, t, r, b = box.left, box.top, box.right, box.bottom
        if view:
            v = view.CurrentBoundingRectangle
            l, t, r, b = max(l, v.left), max(t, v.top), min(r, v.right), min(b, v.bottom)
        if r - l < 200 or b - t < 150:
            raise ToolError("Paint'in tuvali çok küçük görünüyor.")
        return l + 1, t + 1, r - l - 2, b - t - 2

    def settle(self, wait):
        """Paint sıradaki fare hareketlerini bitirsin; ayar, çekilen çizginin ortasında değişmesin."""
        time.sleep(wait)
        try:
            win32gui.SendMessageTimeout(self.hwnd, 0, 0, 0, win32con.SMTO_ABORTIFHUNG, 3000)
        except win32gui.error:
            pass

    def use(self, color, wide):
        if color != self.color or wide != self.wide:
            self.settle(.05)
        if color != self.color:
            l, t, r, b = self.palette[color]["kutu"]
            tools.mouse.glide((l + r) // 2, (t + b) // 2)
            tools.mouse.click()
            self.color = color
            self.settle(.08)
        if wide != self.wide and self.slider:
            grip = self.slider.GetCurrentPattern(10003).QueryInterface(self.api.IUIAutomationRangeValuePattern)
            grip.SetValue(max(grip.CurrentMinimum, min(grip.CurrentMaximum, value(wide))))
            self.wide = wide
            self.settle(.15)
            self.fresh = True


def draw(plan, alive=lambda: True) -> int:
    """Tarifi yeni bir Paint penceresine çizer, çizilen çizgi sayısını verir. alive() yanlış olunca durur."""
    easel = Easel()
    left, top, wide, high = easel.area()
    work = strokes(plan, wide, high)
    if not work:
        raise ToolError("Bu resmi çizgilere bölemedim, başka türlü söyler misin?")
    count = 0
    for color, size, lines in work:
        for line in lines:
            if not alive():
                raise ToolError("Çizmeyi bıraktım.")
            easel.front()
            easel.use(color, size)
            if easel.fresh:                    # çizginin başına bir kez dokun, sonra çek
                tools.mouse.move(left + line[0][0], top + line[0][1])
                time.sleep(.03)
                tools.mouse.click()
                easel.settle(.06)
                easel.fresh = False
            tools.mouse.trace([(left + x, top + y) for x, y in line], pace=16 if size > 10 else 10, alive=alive)
            count += 1
    return count
