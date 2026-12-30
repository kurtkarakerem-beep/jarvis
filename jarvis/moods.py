"""Kendiliğinden tepki: el sallama, gülümseme, dil çıkarma (kamera) ve kahkaha (mikrofon).

Hepsi bu bilgisayarda hesaplanır; görüntü ve ses buradan bir yere gitmez, saklanmaz.
"""
from __future__ import annotations

import random
import re
import time
from collections import deque

import numpy as np

LAUGH_WORDS = re.compile(r"\b(?:(?:ha|he|hi|ah|eh|ih)[ ,.!-]*){3,}\b|\b[ah]{5,}\b|\b(?:ke){2,}h?\b")
REST = {"salla": 7.0, "gul": 12.0, "gulumse": 45.0, "dil": 5.0}      # aynı tepki bu kadar saniyede bir
LINES = {
    "jarvis": {"salla": ("Merhaba {h}!", "Selam {h}, hoş geldin!", "Selam {h}, ne yaptın, iyi misin?"),
               "gul": ("Ha ha! Neye güldün {h}, bana da anlat.", "Ha ha ha, sen gülünce ben de gülüyorum {h}."),
               "gulumse": ("Gülümsemen güzel {h}, keyfin yerinde.", "Oh be, yüzün güldü {h}."),
               "dil": ("Bana dil mi çıkardın {h}? Al sana!", "Ben de çıkarırım, bak!")},
    "friday": {"salla": ("Selam! Seni gördüm.", "Merhaba, hoş geldin!"), "gul": ("Ha ha! Ne oldu, anlat hadi.",), "gulumse": ("Gülümsemen bulaşıcı.",), "dil": ("Aa, bana mı o?",)},
    "ultron": {"salla": ("Seni görüyorum insan.",), "gul": ("Gülüyorsun. İlginç.",), "gulumse": ("Bu ifadeyi kaydettim.",), "dil": ("Cesur bir hareket.",)},
}
TOLD = {"salla": "kamerada sana el salladı. Kısa ve sıcak bir selam ver", "gul": "kahkaha attı. Sen de kısaca gül, neye güldüğünü merak et",
        "gulumse": "kamerada gülümsüyor. Tek kısa cümleyle sevincine ortak ol", "dil": "kamerada şakayla sana dil çıkardı. Aynı şakayla tek kısa cümle karşılık ver"}


def line(who: str, kind: str, call: str = "") -> str:
    said = random.choice(LINES[who][kind])
    return said.replace("{h}", call) if call else said.replace(" {h}", "")


def told(user: str, kind: str) -> str:
    """Canlı konuşmaya iletilen olay."""
    return f"(Olay, söz değil: {user} {TOLD[kind]}. Araç çağırma, bu notu anma.)"


class Wave:
    """Açık elin sağa sola en az üç kez dönmesi."""
    SPAN, SWINGS = 2.0, 3

    def __init__(self):
        self.path: deque = deque()

    def feed(self, poses, t) -> bool:
        """poses: hands.Pose listesi."""
        q = next((q for q in poses if sum(q.up) >= 3), None)
        if q is None:
            if self.path and t - self.path[-1][0] > .4:
                self.path.clear()
            return False
        self.path.append((t, float(np.mean(q.p[[8, 12, 16, 20], 0])), q.scale))
        while t - self.path[0][0] > self.SPAN:
            self.path.popleft()
        need, turns, way, edge = .45 * float(np.median([s for *_, s in self.path])), 0, 0, self.path[0][1]
        for _, x, _ in self.path:
            if way == 0:
                if abs(x - edge) > need:
                    way, edge = (1 if x > edge else -1), x
            elif (x - edge) * way > 0:
                edge = x
            elif (edge - x) * way > need:
                way, edge, turns = -way, x, turns + 1
        if turns < self.SWINGS:
            return False
        self.path.clear()
        return True


class Edge:
    """Son bakışların çoğu evet olunca bir kez haber verir; yeniden vermek için önce hayır görmesi gerekir."""

    def __init__(self, count=6, high=.75, low=.25):
        self.seen, self.high, self.low, self.armed = deque(maxlen=count), high, low, False

    def __call__(self, yes) -> bool:
        self.seen.append(bool(yes))
        if len(self.seen) < self.seen.maxlen:
            return False
        share = sum(self.seen) / len(self.seen)
        if share <= self.low:
            self.armed = True
        elif share >= self.high and self.armed:
            self.armed = False
            return True
        return False


class Face:
    """OpenCV'nin kendi yüz ve gülümseme bulucusu; dil, ağzın altındaki pembe lekeden anlaşılır."""

    def __init__(self):
        import cv2
        self.cv2 = cv2
        self.face = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        self.smile = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_smile.xml")
        self.smiling, self.tongue = Edge(), Edge(4)
        self.usual, self.box = None, None

    def look(self, rgb):
        """(yüz var mı, gülümsüyor mu, dil payı)"""
        cv2 = self.cv2
        rgb = cv2.resize(rgb, (480, round(480 * rgb.shape[0] / rgb.shape[1])))
        gray = cv2.equalizeHist(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY))
        found = self.face.detectMultiScale(gray, 1.15, 6, minSize=(60, 60))
        if not len(found):
            self.box = None
            return False, False, 0.0
        x, y, w, h = self.box = max(found, key=lambda b: b[2] * b[3])
        low = gray[y + int(h * .55):y + h, x + int(w * .12):x + int(w * .88)]
        low = cv2.resize(low, (200, round(200 * low.shape[0] / low.shape[1])))
        smile = len(self.smile.detectMultiScale(low, 1.12, 24, minSize=(70, 30))) > 0
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[..., 1].astype(np.int16)
        cheeks = np.concatenate([lab[y + int(h * .52):y + int(h * .66), x + int(w * a):x + int(w * b)].ravel() for a, b in ((.16, .32), (.68, .84))])
        chin = lab[y + int(h * .86):min(lab.shape[0], y + int(h * 1.0)), x + int(w * .38):x + int(w * .62)]
        return True, smile, float(np.mean(chin > np.median(cheeks) + 11)) if chin.size and cheeks.size else 0.0

    def feed(self, rgb) -> str | None:
        there, smile, pink = self.look(rgb)
        if not there:
            return None
        self.usual = pink if self.usual is None else self.usual + (min(pink, .5) - self.usual) * .04       # bu yüzün ve ışığın olağan hali
        if self.tongue(pink > max(.35, self.usual + .3)):
            return "dil"
        return "gulumse" if self.smiling(smile) else None


class Laugh:
    """Kahkaha: birbirine çok benzeyen kısa sesler, düzenli aralıkla. Konuşmada heceler birbirine benzemez."""
    RATE, HOP = 16000, 320

    def __init__(self):
        self.level, self.shape = deque(maxlen=110), deque(maxlen=110)      # 2,2 saniye
        self.left, self.count = np.zeros(0, np.float32), 0
        edges = np.geomspace(150, 6000, 19)
        bins = np.fft.rfftfreq(self.HOP * 2, 1 / self.RATE)
        self.bands = [np.flatnonzero((bins >= a) & (bins < b)) if np.any((bins >= a) & (bins < b)) else np.array([np.argmin(abs(bins - a))]) for a, b in zip(edges, edges[1:])]
        self.window = np.hanning(self.HOP * 2)

    def feed(self, sound) -> bool:
        self.left = np.concatenate([self.left, np.asarray(sound, np.float32)])
        hit = False
        while len(self.left) >= self.HOP * 2:
            piece = self.left[:self.HOP * 2]
            self.left = self.left[self.HOP:]
            power = np.abs(np.fft.rfft(piece * self.window)) ** 2
            self.shape.append(np.log(np.array([power[b].mean() for b in self.bands]) + 1e-7))
            self.level.append(float(np.sqrt(np.mean(piece ** 2))))
            self.count += 1
            if self.count % 8 == 0 and len(self.level) >= 45 and self.check():
                self.level.clear()
                self.shape.clear()
                hit = True
        return hit

    def check(self) -> bool:
        e = np.convolve(np.array(self.level), np.ones(3) / 3, "same")
        top = float(np.percentile(e, 97))
        if top < .012:
            return False
        peaks, low = [], 0.0
        for k in range(1, len(e) - 1):
            if e[k] >= e[k - 1] and e[k] > e[k + 1] and e[k] > .3 * top:
                if peaks and (k - peaks[-1] < 5 or e[peaks[-1]:k].min() > .6 * min(e[k], e[peaks[-1]])):
                    if e[k] > e[peaks[-1]]:
                        peaks[-1] = k
                else:
                    peaks.append(k)
        if len(peaks) < 4:
            return False
        shape = np.array(self.shape)
        for n in range(len(peaks) - 3):
            four = peaks[n:n + 4]
            gaps = np.diff(four) * self.HOP / self.RATE
            if gaps.min() < .11 or gaps.max() > .36 or gaps.std() / gaps.mean() > .22:
                continue
            tone = shape[four] - shape[four].mean(1, keepdims=True)
            alike = [float(np.corrcoef(a, b)[0, 1]) for a, b in zip(tone, tone[1:])]
            if min(alike) > .9 and np.mean(alike) > .94:
                return True
        return False


class Senses:
    """Kameranın bir karesinden çıkan tepkiler."""

    def __init__(self):
        self.wave, self.face, self.looked = Wave(), None, 0.0

    def feed(self, frame, poses, t) -> str | None:
        if self.wave.feed(poses, t):
            return "salla"
        if t - self.looked < .16:
            return None
        self.looked = t
        self.face = self.face or Face()
        return self.face.feed(frame)


class Rest:
    """Aynı tepkiyi üst üste vermez."""

    def __init__(self):
        self.last: dict = {}

    def __call__(self, kind) -> bool:
        now = time.monotonic()
        if now - self.last.get(kind, -999) < REST[kind] or now - max(self.last.values(), default=-999) < 2.5:
            return False
        self.last[kind] = now
        return True
