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
    """Bir karedeki yüzler: [(kutu, sayı özeti)], büyükten küçüğe. Örtülü ya da bulanık yüzün özeti None olur; ondan kimlik çıkarılmaz."""
    CLEAR = .8

    def __init__(self):
        import cv2
        read = lambda name: np.frombuffer((MODELS / name).read_bytes(), np.uint8)
        names = list(FILES)
        empty = np.zeros(0, np.uint8)
        self.cv2, self.size = cv2, (0, 0)
        self.detect = cv2.FaceDetectorYN.create("onnx", read(names[0]), empty, (320, 320), .5, .3, 20)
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
            box = row[0] / w, row[1] / h, row[2] / w, row[3] / h
            if row[14] < self.CLEAR:
                out.append((box, None))
                continue
            mark = self.know.feature(self.know.alignCrop(image, row)).flatten().astype(float)
            out.append((box, mark / np.linalg.norm(mark)))
        return out


def alike(mark, person) -> float:
    return max((float(np.dot(mark, np.asarray(m))) for m in person["izler"]), default=0.0)


def near(a, b) -> bool:
    """İki kutu aynı yüzün art arda iki yeri olabilir mi?"""
    far = max(abs(a[0] + a[2] / 2 - b[0] - b[2] / 2) / b[2], abs(a[1] + a[3] / 2 - b[1] - b[3] / 2) / b[3])
    return far < .8 and .5 < a[2] / b[2] < 2


class Judge:
    """Kim var? Tek kareye güvenmez: kilitlemek için yabancı 2 saniye, açmak için tanıdık yüz art arda 2 bakış görünmeli.

    Sahibi bir kez tanınınca yüzünün yeri izlenir. El, bardak ya da telefon yüzü örtünce sayı özeti bozulur; iz kopmadıysa
    o yüz yine sahibinindir. İzi kopmayan ama açıkça başkasına benzeyen yüz de sonunda kilitler: yer değiştirme fark edilsin."""
    STRANGER, NEED = 2.0, 4
    HELD = 20.0       # izlenen yüz bu kadar süre açıkça başkasıysa kilitlenir
    BREAK = 4.0       # yüz bu kadar görünmezse iz kopar
    AWAY = 12.0       # yüz bu kadar görünmezse sahibi gitmiştir
    QUIET, HOLD = 6.0, 60.0      # yüz görünmese de yerinde kıpırtı varken beklenir, en çok HOLD kadar

    def __init__(self):
        self.locked, self._since, self._count, self._known, self._told = False, None, 0, 0, -999.0
        self._met, self._gone, self._at = False, None, -999.0     # sahibi görüldü mü, ne zamandır kimse yok, son bakış
        self.spot, self._spotted, self._stir = None, -999.0, -999.0      # izlenen yüzün yeri, son görüldüğü ve son kıpırdadığı an

    def _follow(self, faces, best, now) -> bool:
        """Tanınmış yüzü izler; tanınmasa da aynı yerde süren yüz için doğru döner."""
        alive = self.spot is not None and now - self._spotted <= self.BREAK
        sure = [box for (box, _), b in zip(faces, best) if b is not None and b >= SAME]
        if sure:
            if self._known >= 2 or alive:
                self.spot, self._spotted = sure[0], now
            return False
        same = next((box for box, _ in faces if alive and near(box, self.spot)), None)
        if same is None:
            return False
        self.spot, self._spotted = same, now
        return True

    def __call__(self, faces, people, now, away=False, stir=False) -> str:
        """"kilitle", "ac", "misafir" ya da "" döner. faces: [(kutu, iz)]; iz None ise yüz var ama seçilmiyor. stir: yüzün son yerinde kıpırtı var"""
        best = [None if mark is None else max((alike(mark, p) for p in people), default=0.0) for _, mark in faces]
        clear = [b for b in best if b is not None]
        known, stranger = any(b >= SAME for b in clear), any(b < OTHER for b in clear)
        self._known = self._known + 1 if known else 0
        held = self._follow(faces, best, now)
        self._stir = now if stir else self._stir
        self._gone = None if clear or held else now if self._gone is None or now - self._at > 4 else self._gone    # kamera durduysa süre baştan
        self._at, self._met = now, self._met or self._known >= 2
        if self.locked:
            if self._known >= 2:
                self.locked, self._since, self._count = False, None, 0
                return "ac"
            return ""
        if away and people and self._met and self._gone is not None and now - self._gone >= self.AWAY and (
                now - self._stir >= self.QUIET or now - self._gone >= self.HOLD):
            return self._lock()
        if not people or known or not stranger:
            if known or held or not faces:
                self._since, self._count = None, 0
            if known and stranger and now - self._told > 300:
                self._told = now
                return "misafir"
            return ""
        self._since = self._since if self._since is not None else now
        self._count += 1
        if self._count >= self.NEED and now - self._since >= (self.HELD if held else self.STRANGER):
            return self._lock()
        return ""

    def _lock(self) -> str:
        self.locked, self.spot = True, None
        return "kilitle"


class Stir:
    """Yüzün son görüldüğü yerde biri kıpırdıyor mu? Boş koltuk kıpırdamaz; ışığın değişmesi sayılmaz."""

    def __init__(self):
        self._old, self._at, self._box = None, -999.0, None

    def __call__(self, frame, box, now) -> bool:
        if box is None:
            self._old = None
            return False
        h, w = frame.shape[:2]
        x, y, bw, bh = box
        cut = frame[int(max(0, y - .5 * bh) * h):int(min(1, y + 3 * bh) * h), int(max(0, x - bw) * w):int(min(1, x + 2 * bw) * w)]
        if min(cut.shape[:2]) < 32:
            return False
        import cv2
        small = cv2.resize(cut, (32, 32), interpolation=cv2.INTER_AREA).mean(2)
        old, same = self._old, self._box == box
        if old is None or not same or now - self._at >= 1.5:       # yavaş hareket de görünsün diye biraz eskiyle karşılaştırılır
            self._old, self._at, self._box = small, now, box
        if old is None or not same:
            return False
        change = small - old
        return float((np.abs(change - np.median(change)) > 6).mean()) >= .03


class FaceWatch:
    """Kameranın son karesine saniyede birkaç kez bakar. get_frame() -> RGB kare ya da None."""

    def __init__(self, vault, get_frame, wanted, on_change, on_place=lambda x, y: None, finder=Finder):
        """wanted() -> (takip, kilit); on_change: "kilitle", "ac", "misafir"; on_place: yüzün yeri, -1..1"""
        self.vault, self.get_frame, self.wanted, self.on_change, self.on_place, self.finder = vault, get_frame, wanted, on_change, on_place, finder
        self.judge, self.seen, self._find, self._thread, self._stop = Judge(), [], None, None, threading.Event()
        self._busy, self._stir = threading.Lock(), Stir()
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
                now = time.monotonic()
                self.step(self.look(frame), guard, now, guard and self._stir(frame, self.judge.spot, now))
            except Exception as e:
                print("Yüze bakılamadı:", type(e).__name__, str(e)[:120])
                self._stop.wait(5)

    def step(self, faces, guard, now, stir=False):
        self.seen = faces
        if faces:
            x, y, w, h = faces[0][0]
            self.on_place(2 * (x + w / 2) - 1, 2 * (y + h / 2) - 1)
        if guard or self.judge.locked:
            what = self.judge(faces, self.people, now, self.away(), stir)
            if what:
                self.on_change(what)

    def enroll(self, name, frames, owner=False) -> str:
        """Yüzü tanır: her karede tek yüz olmalı ve hepsi aynı kişi çıkmalı. Sorunu söz olarak döndürür, olmuşsa boş."""
        marks = []
        for frame in frames:
            faces = [f for f in self.look(frame) if f[1] is not None]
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
        marks = [m for _, m in self.seen if m is not None]
        if not any(alike(m, owner) >= SAME for m in marks):
            return "Bunun için senin yüzünü de görmem gerekiyor. İkiniz birlikte kameraya bakın."
        guests = [m for m in marks if max(alike(m, p) for p in people) < SAME]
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
