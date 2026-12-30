"""Yüz takibi ve yüz kilidi. Görüntü ve yüz bilgisi bilgisayardan çıkmaz; fotoğraf değil, yüzün sayı özeti şifreli kasada durur.

Bu bir kolaylıktır, Windows parolasının yerine geçmez: düz bir kamera iyi bir fotoğrafla kandırılabilir.
Modeller: YuNet (MIT, Shiqi Yu), SFace (Apache 2.0, OpenCV Zoo), MediaPipe Face Landmarker (Apache 2.0, Google).
"""
from __future__ import annotations

import hashlib
import threading
import time

import numpy as np

from .store import MODELS

HUB = "https://huggingface.co/opencv/"
FILES = {       # ad: (adres, boyut, özet)
    "face_detection_yunet_2023mar.onnx": (HUB + "face_detection_yunet/resolve/main/face_detection_yunet_2023mar.onnx", 232589, "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"),
    "face_recognition_sface_2021dec.onnx": (HUB + "face_recognition_sface/resolve/main/face_recognition_sface_2021dec.onnx", 38696353, "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"),
    "face_landmarker.task": ("https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task", 3758596, ""),
}
SAME, OTHER = .45, .30       # benzerlik: bundan büyükse aynı kişi, küçükse başkası; arası belirsiz sayılır


def ready() -> bool:
    return all((MODELS / name).exists() for name in FILES)


def fetch(on_step=lambda text: None) -> None:
    """Modelleri indirir; boyutu ve özeti tutmayan dosya kullanılmaz."""
    import requests
    MODELS.mkdir(parents=True, exist_ok=True)
    for n, (name, (url, size, digest)) in enumerate(FILES.items(), 1):
        target = MODELS / name
        if target.exists():
            continue
        on_step(f"Yüz modeli {n} / {len(FILES)} iniyor")
        data = requests.get(url, timeout=120).content
        if len(data) != size or digest and hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError("Yüz modeli bozuk indi, kullanmadım.")
        part = target.with_suffix(".part")
        part.write_bytes(data)
        part.replace(target)


class Finder:
    """Bir karedeki yüzler: [(kutu, sayı özeti)], büyükten küçüğe."""

    def __init__(self):
        import cv2
        read = lambda name: np.frombuffer((MODELS / name).read_bytes(), np.uint8)
        names = list(FILES)
        empty = np.zeros(0, np.uint8)
        self.cv2, self.size = cv2, (0, 0)
        self.detect = cv2.FaceDetectorYN.create("onnx", read(names[0]), empty, (320, 320), .8, .3, 20)
        self.know = cv2.FaceRecognizerSF.create("onnx", read(names[1]), empty)

    def __call__(self, frame):
        h, w = frame.shape[:2]
        image = self.cv2.cvtColor(frame, self.cv2.COLOR_RGB2BGR)
        if self.size != (w, h):
            self.size = w, h
            self.detect.setInputSize((w, h))
        _, rows = self.detect.detect(image)
        out = []
        for row in sorted([] if rows is None else rows, key=lambda r: -r[2] * r[3]):
            if row[2] < w * .09:               # çok uzaktaki yüzden karar verilmez
                continue
            mark = self.know.feature(self.know.alignCrop(image, row)).flatten().astype(float)
            out.append(((row[0] / w, row[1] / h, row[2] / w, row[3] / h), mark / np.linalg.norm(mark)))
        return out


def alike(mark, person) -> float:
    return max((float(np.dot(mark, np.asarray(m))) for m in person["izler"]), default=0.0)


class Judge:
    """Kim var? Tek kareye güvenmez: kilitlemek için yabancı 2 saniye, açmak için tanıdık yüz art arda 2 bakış görünmeli."""
    STRANGER, NEED = 2.0, 4
    AWAY = 8.0        # yüz bu kadar görünmezse sahibi gitmiştir

    def __init__(self):
        self.locked, self._since, self._count, self._known, self._told = False, None, 0, 0, -999.0
        self._met, self._gone, self._at = False, None, -999.0     # sahibi görüldü mü, ne zamandır kimse yok, son bakış

    def __call__(self, faces, people, now, away=False) -> str:
        """"kilitle", "ac", "misafir" ya da "" döner. faces: [(kutu, iz)]"""
        best = [max((alike(mark, p) for p in people), default=0.0) for _, mark in faces]
        known, stranger = any(b >= SAME for b in best), any(b < OTHER for b in best)
        self._known = self._known + 1 if known else 0
        self._gone = None if faces else now if self._gone is None or now - self._at > 4 else self._gone    # kamera durduysa süre baştan
        self._at, self._met = now, self._met or self._known >= 2
        if self.locked:
            if self._known >= 2:
                self.locked, self._since, self._count = False, None, 0
                return "ac"
            return ""
        if away and people and self._met and self._gone is not None and now - self._gone >= self.AWAY:
            self.locked = True
            return "kilitle"
        if not people or known or not stranger:
            if known or not faces:
                self._since, self._count = None, 0
            if known and stranger and now - self._told > 300:
                self._told = now
                return "misafir"
            return ""
        self._since = self._since if self._since is not None else now
        self._count += 1
        if self._count >= self.NEED and now - self._since >= self.STRANGER:
            self.locked = True
            return "kilitle"
        return ""


class FaceWatch:
    """Kameranın son karesine saniyede birkaç kez bakar. get_frame() -> RGB kare ya da None."""

    def __init__(self, vault, get_frame, wanted, on_change, on_place=lambda x, y: None, finder=Finder):
        """wanted() -> (takip, kilit); on_change: "kilitle", "ac", "misafir"; on_place: yüzün yeri, -1..1"""
        self.vault, self.get_frame, self.wanted, self.on_change, self.on_place, self.finder = vault, get_frame, wanted, on_change, on_place, finder
        self.judge, self.seen, self._find, self._thread, self._stop = Judge(), [], None, None, threading.Event()
        self._busy = threading.Lock()
        self.away = lambda: False       # yüz kaybolunca da kilitlensin mi

    @property
    def people(self) -> list:
        return self.vault.get("yuzler") or []

    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name="yuz")
            self._thread.start()

    def stop(self):
        self._stop.set()

    def look(self, frame):
        with self._busy:
            self._find = self._find or self.finder()
            return self._find(frame)

    def _run(self):
        while not self._stop.wait(.35 if self.judge.locked or self.seen else .6):
            try:
                follow, guard = self.wanted()
                frame = self.get_frame() if follow or guard else None
                if frame is None:
                    self.seen = []
                    continue
                self.step(self.look(frame), guard, time.monotonic())
            except Exception as e:
                print("Yüze bakılamadı:", type(e).__name__, str(e)[:120])
                self._stop.wait(5)

    def step(self, faces, guard, now):
        self.seen = faces
        if faces:
            x, y, w, h = faces[0][0]
            self.on_place(2 * (x + w / 2) - 1, 2 * (y + h / 2) - 1)
        if guard or self.judge.locked:
            what = self.judge(faces, self.people, now, self.away())
            if what:
                self.on_change(what)

    def enroll(self, name, frames, owner=False) -> str:
        """Yüzü tanır: her karede tek yüz olmalı ve hepsi aynı kişi çıkmalı. Sorunu söz olarak döndürür, olmuşsa boş."""
        marks = []
        for frame in frames:
            faces = self.look(frame)
            if len(faces) != 1:
                return "Kamerada yalnız bir yüz görünsün." if faces else "Yüzünü göremedim. Işığı aç, kameraya bak."
            marks.append(faces[0][1])
        if len(marks) < 3 or min(float(np.dot(a, b)) for a in marks for b in marks) < SAME:
            return "Görüntüler birbirini tutmadı. Kıpırdamadan yeniden deneyelim."
        people = [p for p in self.people if p["ad"] != name and not (owner and p.get("sahip"))]
        people.append({"ad": name, "sahip": owner, "izler": [m.tolist() for m in marks]})
        self.vault.set("yuzler", people)
        return ""

    def allow_guest(self) -> str:
        """Şu an kameradaki yabancıya izin verir; yalnız sahibinin yüzü de görünürken."""
        people = self.people
        owner = next((p for p in people if p.get("sahip")), None)
        if owner is None:
            return "Önce kendi yüzünü tanıt."
        if not any(alike(m, owner) >= SAME for _, m in self.seen):
            return "Bunun için senin yüzünü de görmem gerekiyor. İkiniz birlikte kameraya bakın."
        guests = [m for _, m in self.seen if max(alike(m, p) for p in people) < SAME]
        if len(guests) != 1:
            return "Yanında tanımadığım tek bir kişi olsun." if guests else "Yanında tanımadığım kimse görünmüyor."
        number = sum(not p.get("sahip") for p in people) + 1
        self.vault.set("yuzler", [*people, {"ad": f"Misafir {number}", "sahip": False, "izler": [guests[0].tolist()]}])
        return "Tamam, bu kişiye izin verdim. Vazgeçersen “misafirleri unut” de."

    def forget(self, everyone=False) -> str:
        self.vault.set("yuzler", [] if everyone else [p for p in self.people if p.get("sahip")])
        return "Bütün yüzleri sildim." if everyone else "Misafirlerin izinlerini kaldırdım."


def mesh(frame) -> list | None:
    """Yüzün 3 boyutlu modeli: 478 nokta, ışık masasının parçaları olarak."""
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    from .hologram import Part
    options = vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=(MODELS / "face_landmarker.task").read_bytes()), num_faces=1)
    with vision.FaceLandmarker.create_from_options(options) as finder:
        found = finder.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(frame))).face_landmarks
    if not found:
        return None
    h, w = frame.shape[:2]
    points = np.array([(p.x * w, -p.y * h, -p.z * w) for p in found[0]])
    points = (points - points.mean(0)) / np.abs(points - points.mean(0)).max() * .85
    lines = web(points)
    middle = lines.mean(1)
    eyes = middle[:, 1] > .12
    mouth = (middle[:, 1] < -.18) & (np.abs(middle[:, 0]) < .32)
    rest = ~eyes & ~mouth
    return [Part("Alın ve gözler", lines[eyes], pull=(0, .3, 0)), Part("Burun ve yanaklar", lines[rest], points, tint="accent"), Part("Ağız ve çene", lines[mouth], pull=(0, -.3, 0), tint="text")]


def web(points) -> np.ndarray:
    """Noktaları en yakın komşularına bağlar."""
    far = np.linalg.norm(points[:, None] - points[None], axis=2)
    near = np.argsort(far, 1)[:, 1:6]
    pairs = {tuple(sorted((a, int(b)))) for a in range(len(points)) for b in near[a]}
    return np.array([(points[a], points[b]) for a, b in sorted(pairs)])
