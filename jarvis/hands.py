"""Kamerayla el kontrolü: MediaPipe el noktaları -> hareketler -> fare ve pencereler."""
from __future__ import annotations

import math
import sys
import threading
import time
from collections import deque

import numpy as np

from .store import MODELS

WRIST, THUMB, INDEX, MIDDLE, RING, PINKY = 0, 4, 8, 12, 16, 20
BONES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11), (11, 12), (9, 13),
         (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]


class OneEuro:
    """Yavaş harekette titremeyi siler, hızlı harekette gecikmez."""

    def __init__(self, min_cutoff=1.4, beta=6.0):
        self.min_cutoff, self.beta = min_cutoff, beta
        self.reset()

    def reset(self):
        self.x = self.t = None
        self.dx = 0.0

    def __call__(self, x, t):
        x = np.asarray(x, float)
        if self.x is None or t <= self.t:
            self.x, self.t = x, t
            return x
        dt = t - self.t
        alpha = lambda cutoff: 1 / (1 + 1 / (2 * math.pi * cutoff * dt))
        self.dx = self.dx + alpha(1.0) * ((x - self.x) / dt - self.dx)
        self.x = self.x + alpha(self.min_cutoff + self.beta * float(np.linalg.norm(self.dx))) * (x - self.x)
        self.t = t
        return self.x


def _d(a, b):
    return float(np.linalg.norm(a[:2] - b[:2]))


class Pose:
    """Tek karedeki el duruşu. Noktalar en-boy oranı düzeltilmiş koordinatlardır."""

    def __init__(self, p: np.ndarray):
        self.p = p
        self.scale = max(1e-4, _d(p[0], p[9]))
        self.up = [_d(p[tip], p[0]) > 1.12 * _d(p[tip - 2], p[0]) for tip in (INDEX, MIDDLE, RING, PINKY)]
        self.fist = all(_d(p[tip], p[0]) < 1.15 * _d(p[tip - 3], p[0]) for tip in (INDEX, MIDDLE, RING, PINKY))
        self.palm = all(self.up) and _d(p[THUMB], p[5]) > 0.5 * self.scale and self.pinch(INDEX) > 0.5 and self.pinch(MIDDLE) > 0.5

        apart = _d(p[INDEX], p[MIDDLE])
        self.vee = self.up == [True, True, False, False] and apart > 0.4 * self.scale and apart > 1.5 * _d(p[5], p[9])    # iki parmak açık: V

    def pinch(self, tip) -> float:
        # Yumrukta başparmak parmak uçlarına değer; kapalı parmak kıstırma sayılmaz.
        if _d(self.p[tip], self.p[0]) < 1.12 * _d(self.p[tip - 3], self.p[0]):
            return 9.0
        return _d(self.p[THUMB], self.p[tip]) / self.scale


class GestureEngine:
    """update(eller, zaman) -> [(eylem, *değerler)]. Kamera ve fareden bağımsız, test edilebilir."""

    PINCH_ON, PINCH_OFF = 0.26, 0.40
    FREEZE = 0.22          # tıklarken imleç bu süre kıpırdamaz
    LOST = 0.35
    LOCK_TIME = 0.4        # açık avuç bu kadar durunca el devreye girer
    GRAB = 0.10            # yumruk bu kadar durunca pencereyi tutar
    VEE = 0.25             # iki parmak bu kadar durunca sıradaki video gelir
    LET_GO = 0.12          # bir iki karelik yanlış okuma pencereyi düşürmesin

    def __init__(self, aspect=4 / 3, lock=True):
        self.aspect = aspect
        self.lock = lock
        self.reset()

    def reset(self):
        self.filter = OneEuro()
        self.left = self.right = False
        self.pinch_at = 0.0
        self.scroll_y = None
        self.scroll_rest = 0.0
        self.pinch_seen = self.fist_at = self.open_at = None
        self.holding = False       # bir pencere elde mi
        self.fists = None          # iki yumruğun başlangıç aralığı
        self.point = (0.5, 0.5)
        self.anchor = None         # takip edilen elin yeri
        self.trail: deque = deque()
        self.swipe_until = 0.0
        self.span = None
        self.seen = 0.0
        self.active = not self.lock
        self.palm_at = None
        self.vee_at = self.vee_gone = None
        self.vee_done = False      # aynı gösterişte bir kez kaydır
        self.label = "El yok"

    def release(self):
        out = [("birak",)] if self.left else []
        if self.holding:
            out.append(self._throw())
        self.reset()
        return out

    def _throw(self):
        """El açılınca: son anların hızıyla bırak."""
        (t0, a), (t1, b) = (self.trail[0], self.trail[-1]) if self.trail else ((0, (0, 0)), (0, (0, 0)))
        dt = max(0.05, t1 - t0)
        return "dusur", (b[0] - a[0]) / dt, (b[1] - a[1]) / dt

    def _cursor(self, p):
        """Rahat ulaşılan bölgeyi (kare içi) tüm ekrana yayar; 0..1 döner."""
        x, y = p[5][0] / self.aspect, p[5][1]
        return np.clip([(x - 0.18) / 0.64, (y - 0.22) / 0.5], 0, 1)

    def update(self, hands: list[np.ndarray], t: float) -> list[tuple]:
        if not hands:
            self._vee([], t)
            if self.seen and t - self.seen > self.LOST:
                return self.release()
            return []
        self.seen = t
        poses = []
        for h in hands[:2]:
            p = np.array(h, float)
            p[:, 0] *= self.aspect
            poses.append(Pose(p))
        shown = [] if self.holding or self.left else self._vee(poses, t)
        if not self.active:
            self.label = "İki parmak: sıradaki video" if self.vee_at else "Avucunu göster"
            self.palm_at = (self.palm_at or t) if any(q.palm for q in poses) else None
            if self.palm_at and t - self.palm_at >= self.LOCK_TIME:
                self.active, self.swipe_until = True, t + 0.6
            return shown
        if len(poses) == 2:
            out = self._two(poses)
            if out is not None:
                return shown + out
        self.span = None
        if self.fists and len(poses) == 1:  # boyutlandırırken bir el çekildi
            self.fists, self.holding = None, False
            return [("dusur", 0.0, 0.0)]
        if self.anchor is not None:  # ekranda ikinci el varsa takip edileni bırakma
            poses.sort(key=lambda q: _d(q.p[5], self.anchor))
        self.anchor = poses[0].p[5]
        return shown + self._one(poses[0], t)

    def _vee(self, poses, t):
        """İki parmağı V gibi gösterince bir video ilerler; parmaklar aşağı bakıyorsa geri gelir. Yenisi için eli indirip yeniden göster."""
        q = next((q for q in poses if q.vee), None)
        if q is None:
            self.vee_gone = self.vee_gone or t
            if t - self.vee_gone > 0.2:
                self.vee_at, self.vee_done = None, False
            return []
        self.vee_at, self.vee_gone = self.vee_at or t, None
        if self.vee_done or t - self.vee_at < self.VEE:
            return []
        self.vee_done = True
        return [("video", -1 if q.p[MIDDLE][1] > q.p[WRIST][1] else 1)]

    def _two(self, poses):
        if self.holding:
            if all(q.fist for q in poses):
                span = _d(poses[0].p[9], poses[1].p[9])
                self.fists = self.fists or span
                self.label = "İki el: boyut"
                self.trail.clear()
                return [("boyut", span / max(1e-3, self.fists))]
            if self.fists:
                self.fists, self.holding = None, False
                self.trail.clear()
                return [("dusur", 0.0, 0.0)]
            return None
        limit = self.PINCH_OFF if self.span else self.PINCH_ON
        if not all(q.pinch(INDEX) < limit for q in poses):
            return None
        span = _d(poses[0].p[INDEX], poses[1].p[INDEX])
        out = [("birak",)] if self.left else []
        self.left = False
        self.label = "İki el: ses ya da katman"
        if self.span is None:
            self.span = span
        elif abs(span - self.span) > 0.012:
            out.append(("ses", span - self.span))
            self.span = span
        return out

    def _one(self, q: Pose, t):
        out = []
        pos = self.filter(self._cursor(q.p), t)

        # Elde pencere var: taşı, el açılınca bırak
        if self.holding:
            self.label = "Tutuyorsun: taşı, savur, bırak"
            self.trail.append((t, (float(pos[0]), float(pos[1]))))
            while t - self.trail[0][0] > 0.16:
                self.trail.popleft()
            self.open_at = None if q.fist else self.open_at or t
            if q.palm or (self.open_at and t - self.open_at > self.LET_GO):
                self.holding, self.open_at, self.fist_at = False, None, None
                out.append(self._throw())
                self.trail.clear()
                self.swipe_until = t + 0.8
                return out
            out.append(("tasi", float(pos[0]), float(pos[1])))
            return out

        # Sol tık / sürükleme: başparmak + işaret. Yumruk kapanırken parmaklar değer; o tık sayılmaz.
        pinched = q.pinch(INDEX) < (self.PINCH_OFF if self.left else self.PINCH_ON) and (self.left or any(q.up[1:]))
        self.pinch_seen = (self.pinch_seen or t) if pinched else None
        if pinched and not self.left:
            if t - self.pinch_seen < 0.03:
                return out
            self.left, self.pinch_at = True, t
            out.append(("bas",))
        elif not pinched and self.left:
            self.left = False
            out.append(("birak",))
        if self.left:
            self.fist_at = self.scroll_y = None
            self.trail.clear()
            self.label = "Tıkla / sürükle"
            if t - self.pinch_at > self.FREEZE:
                out.append(("git", float(pos[0]), float(pos[1])))
            return out

        # Sağ tık: başparmak + orta
        right = q.pinch(MIDDLE) < (self.PINCH_OFF if self.right else self.PINCH_ON)
        if right and not self.right:
            out.append(("sag_tik",))
        self.right = right
        if right:
            self.label = "Sağ tık"
            return out

        # Yumruk: imlecin altındaki pencereyi ya da paneli tut
        if q.fist:
            self.label = "Yumruk: tut"
            self.fist_at = self.fist_at or t
            if t - self.fist_at >= self.GRAB:
                self.holding = True
                self.trail.clear()
                out.append(("tut", *self.point))
            return out
        self.fist_at = None

        # Açık el: imleci gezdir; hızla yana savurunca altındaki pencereyi o yana al
        if q.palm:
            self.scroll_y = None
            self.label = "Açık el: gez / savur"
            x = q.p[9][0]
            self.trail.append((t, x, self.point, q.p[9][1]))
            while self.trail and t - self.trail[0][0] > 0.35:
                self.trail.popleft()
            move, start = x - self.trail[0][1], self.trail[0][2]
            if t > self.swipe_until and abs(move) > 0.32:
                self.swipe_until = t + 0.9
                self.trail.clear()
                out.append(("savur", 1 if move > 0 else -1, *start))
                return out
            rise = q.p[9][1] - self.trail[0][3]
            if t > self.swipe_until and abs(rise) > 0.30 and abs(rise) > 2 * abs(move):
                self.swipe_until = t + 0.6
                self.trail.clear()
                out.append(("firlat", 1 if rise > 0 else -1, *start))      # 1 aşağı, -1 yukarı
                return out
            self.point = float(pos[0]), float(pos[1])
            out.append(("git", *self.point))
            return out
        self.trail.clear()

        index, middle, ring, pinky = q.up
        if index and middle and not ring and not pinky:  # iki parmak: kaydır
            self.label = "Kaydır"
            y = (q.p[INDEX][1] + q.p[MIDDLE][1]) / 2
            if self.scroll_y is not None and not (q.vee and self.vee_at and t - self.vee_at < 0.7):     # V ise önce video kaysın
                self.scroll_rest += (self.scroll_y - y) * 2600
                if abs(self.scroll_rest) >= 30:
                    out.append(("kaydir", int(self.scroll_rest)))
                    self.scroll_rest = 0.0
            self.scroll_y = y
            return out
        self.scroll_y = None

        if index and not middle:
            self.label = "İmleç"
            self.point = float(pos[0]), float(pos[1])
            out.append(("git", *self.point))
        else:
            self.label = "El görünüyor"
        return out


class HandCamera:
    """Kamerayı ayrı iş parçacığında okur. El takibinin görüntüsü bilgisayardan çıkmaz."""

    def __init__(self, settings, on_frame, on_actions, on_error, on_stop=lambda: None):
        self.settings = settings
        self.on_frame, self.on_actions, self.on_error, self.on_stop = on_frame, on_actions, on_error, on_stop
        self.engine = GestureEngine()
        self.sense, self.sensing = None, lambda: False      # sense(kare, duruşlar, an): el sallama, gülme; Core doldurur
        self.lively = lambda: True
        self.tracking = True    # kapalıyken yalnızca görüntü okunur, el aranmaz
        self.latest = None  # son kare (RGB); yalnızca Jarvis'in kamerayı görmesi istenince kullanılır
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive() and not self._stop.is_set()

    def start(self, tracking=True):
        self.tracking = tracking or self.tracking and self.running
        if not self.running:
            self._stop, before = threading.Event(), self._thread     # kapanmakta olan kamerayı bekler, isteği yutmaz
            self._thread = threading.Thread(target=self._run, args=(self._stop, before), daemon=True, name="kamera")
            self._thread.start()

    def stop(self, wait=False):
        self._stop.set()
        if wait and self._thread:
            self._thread.join(4)

    @staticmethod
    def poses(hands, aspect):
        return [Pose(np.array(h, float) * (aspect, 1, 1)) for h in hands]

    def _open(self, cv2):
        number = int(self.settings["kamera_no"])
        for backend in (cv2.CAP_AVFOUNDATION,) if sys.platform == "darwin" else (cv2.CAP_DSHOW, cv2.CAP_MSMF):
            cap = cv2.VideoCapture(number, backend)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if cap.isOpened() and cap.read()[0]:
                return cap
            cap.release()
        raise RuntimeError("Kamera açılamadı. Başka bir uygulama kullanıyor olabilir ya da kamera izni kapalı.")

    @staticmethod
    def _finder():
        from mediapipe.tasks.python import BaseOptions, vision
        return vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=(MODELS / "hand_landmarker.task").read_bytes()),
            running_mode=vision.RunningMode.VIDEO, num_hands=2, min_hand_detection_confidence=0.6,
            min_hand_presence_confidence=0.6, min_tracking_confidence=0.6))

    def _run(self, stop, before=None):
        cap = finder = None
        if before:
            before.join(8)
        try:
            if stop.is_set():
                return
            import cv2

            cap = self._open(cv2)
            began, last_ms, misses, was_tracking = time.monotonic(), -1, 0, False
            while not stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    misses += 1
                    if misses > 30:
                        raise RuntimeError("Kamera görüntüsü kesildi.")
                    time.sleep(0.03)
                    continue
                misses = 0
                frame = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
                self.latest = frame
                h, w = frame.shape[:2]
                small = cv2.resize(frame, (320, round(320 * h / w)))
                watching = bool(self.sense and self.sensing())
                if not self.tracking:
                    if was_tracking:
                        was_tracking = False
                        self.on_actions(self.engine.release())
                    if finder and not watching:
                        finder.close()
                        finder = None
                    self.on_frame(small, "Seni görüyorum")
                    if not watching:
                        stop.wait(0.05 if self.lively() else 0.25)      # yalnız yüz izleniyorsa işlemciyi yormaz
                        continue
                was_tracking = self.tracking
                if finder is None:
                    finder = self._finder()
                now = time.monotonic()
                last_ms = max(last_ms + 1, int((now - began) * 1000))
                import mediapipe as mp
                result = finder.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=frame), last_ms)
                self.engine.aspect = w / h
                hands = [np.array([[p.x, p.y, p.z] for p in hand]) for hand in result.hand_landmarks]
                if watching:
                    try:
                        self.sense(frame, self.poses(hands, w / h), now)
                    except Exception as e:
                        print("Tepki hesaplanamadı:", type(e).__name__, str(e)[:120])
                if not self.tracking:
                    stop.wait(0.05)
                    continue
                actions = self.engine.update(hands, now)
                if stop.is_set():
                    break
                if actions:
                    self.on_actions(actions)
                small = (small * 0.55).astype(np.uint8)
                sh, sw = small.shape[:2]
                for hand in hands:
                    pts = [(int(x * sw), int(y * sh)) for x, y, _ in hand]
                    for a, b in BONES:
                        cv2.line(small, pts[a], pts[b], (0, 212, 192), 1, cv2.LINE_AA)
                    for i, pt in enumerate(pts):
                        cv2.circle(small, pt, 4 if i in (4, 8) else 2, (255, 153, 0), -1, cv2.LINE_AA)
                self.on_frame(small.copy(), self.engine.label)
        except Exception as e:
            self.on_error(str(e))
        finally:
            leftover = self.engine.release()
            if leftover:
                self.on_actions(leftover)
            self.latest = None
            if finder:
                finder.close()
            if cap is not None:
                cap.release()
            if stop is self._stop:      # hemen yeniden açıldıysa kart kapanmasın
                stop.set()
                self.on_stop()
