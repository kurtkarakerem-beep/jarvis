"""Işık masası: elle, fareyle ve sesle döndürülen, parçalarına ayrılan üç boyutlu çizimler.

Bütün modeller bu uygulama için hesapla çizildi; hiçbir filmden, oyundan ya da hazır modelden alınmadı.
"""
from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, field

import numpy as np
from PyQt6 import sip
from PyQt6.QtCore import QLineF, QPoint, QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QLinearGradient, QPainter, QPen, QPolygonF, QRadialGradient
from PyQt6.QtWidgets import QWidget

from .anatomy import human, LAYERS
from .hud import bloom, cased, DISPLAY, font, ink, sheet_for, Skin, tag, text, TopItem
from .tools import fold

NONE = np.zeros((0, 3))


@dataclass
class Part:
    name: str
    lines: np.ndarray                       # (n, 2, 3)
    dots: np.ndarray = field(default_factory=lambda: NONE)
    pull: tuple = (0, 0, 0)                 # parçalara ayrılınca gideceği yön
    tint: str = "main"                      # main, accent, text ya da "#renk"
    turn: float = 0.0                       # kendi başına dönüş, saniyede radyan
    hub: tuple = (0, 0, 0)                  # bu dönüşün merkezi
    job: str = ""                           # ne işe yarar; parça tutulunca görünür
    layer: str = ""                         # anatomi katmanı; katmanlar ekranda yan yana açılır
    fade: float = 1.0                       # bütünken parlaklığı
    core: object = None                     # anatomide her çizginin ait olduğu uzvun ekseni
    move: object = None                     # move(noktalar, saniye) -> noktalar; fizik deneylerinde


def segments(rows) -> "sip.array":
    """(n, 4) sayıyı tek seferde çizgilere çevirir; binlerce çizgide tek tek kurmaktan kat kat hızlı."""
    lines = sip.array(QLineF, len(rows))
    np.frombuffer(sip.voidptr(sip.unwrapinstance(lines[0]), len(rows) * 32, True), dtype=np.float64).reshape(-1, 4)[:] = rows
    return lines


def path(points, closed=False) -> np.ndarray:
    points = np.asarray(points, float)
    after = np.roll(points, -1, 0) if closed else points[1:]
    return np.stack([points if closed else points[:-1], after], 1)


def ring(r, y=0.0, n=48, at=(0, 0, 0)) -> np.ndarray:
    a = np.linspace(0, math.tau, n, endpoint=False)
    return path(np.stack([r * np.cos(a), np.full(n, y), r * np.sin(a)], 1) + at, True)


def ball(r, at=(0, 0, 0), rows=5, columns=8, n=24) -> np.ndarray:
    out = [ring(r * math.cos(b), r * math.sin(b), n, at) for b in np.linspace(-math.pi / 2, math.pi / 2, rows + 2)[1:-1]]
    b = np.linspace(-math.pi / 2, math.pi / 2, n // 2)
    for a in np.linspace(0, math.tau, columns, endpoint=False):
        out.append(path(np.stack([r * np.cos(b) * math.cos(a), r * np.sin(b), r * np.cos(b) * math.sin(a)], 1) + at))
    return np.concatenate(out)


def box(x, z, w, d, h, y=0.0) -> np.ndarray:
    low = np.array([(x, y, z), (x + w, y, z), (x + w, y, z + d), (x, y, z + d)], float)
    high = low + (0, h, 0)
    return np.concatenate([path(low, True), path(high, True), np.stack([low, high], 1)])


def tilt(lines, a, b=0.0) -> np.ndarray:
    ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    return lines @ (np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]]) @ np.array([[cb, -sb, 0], [sb, cb, 0], [0, 0, 1]])).T


# ------------------------------------------------------------------ modeller
def solar():
    parts = [Part("Güneş", ball(.13, n=20), turn=.3, tint="accent")]
    planets = (("Merkür", .20, .014), ("Venüs", .27, .024), ("Dünya", .35, .026), ("Mars", .43, .019), ("Jüpiter", .57, .066),
               ("Satürn", .72, .054), ("Uranüs", .85, .036), ("Neptün", .97, .035))
    for k, (name, far, size) in enumerate(planets):
        a = k * 2.4
        at = (far * math.cos(a), 0, far * math.sin(a))
        lines = [ring(far, n=64), ball(size, at, 3, 5, 12)]
        if name == "Satürn":
            lines += [tilt(ring(size * k, n=28), .4) + at for k in (1.5, 1.9)]
        parts.append(Part(name, np.concatenate(lines), np.array([at]), (0, .42 * (1 if k % 2 else -1) * (.4 + far * .6), 0),
                          "text" if name == "Dünya" else "main", .5 / (far * 3) ** 1.5))
    return parts


def atom():
    rng, core = np.random.default_rng(6), []
    for k in range(12):
        b, a = math.acos(1 - 2 * (k + .5) / 12), k * 2.399
        core.append((np.array([math.sin(b) * math.cos(a), math.cos(b), math.sin(b) * math.sin(a)]) * .10, k % 2))
    kinds = [np.concatenate([ball(.052, at, 2, 4, 12) for at, kind in core if kind == want]) for want in (0, 1)]
    parts = [Part("Proton (6)", kinds[0], pull=(-.32, .12, 0), tint="accent"), Part("Nötron (6)", kinds[1], pull=(.32, -.12, 0), tint="text")]
    for name, r, count, sizes, up in (("İç kabuk: 2 elektron", .42, 2, (.5, -.5), .30), ("Dış kabuk: 4 elektron", .86, 4, (.95, -.95, 0, 1.6), -.12)):
        for k in range(count):
            a = rng.uniform(0, math.tau)
            spot = np.array([[r * math.cos(a), 0, r * math.sin(a)]])
            lines = np.concatenate([ring(r, n=72), ball(.028, spot[0], 2, 4, 10)])
            parts.append(Part(name if k == 0 else "", tilt(lines, sizes[k], .6 * k), tilt(spot, sizes[k], .6 * k), (0, up, 0), turn=.7 - .1 * k))
    return parts


def dna():
    n = 120
    y, a = np.linspace(-.95, .95, n), np.linspace(0, 5.2 * math.pi, n)
    one, two = (np.stack([.34 * np.cos(a + s), y, .34 * np.sin(a + s)], 1) for s in (0, 2.3))
    steps = np.arange(3, n, 5)
    middle = (one[steps] + two[steps]) / 2
    return [Part("Şeker-fosfat omurga", np.concatenate([path(one), path(one * (1.09, 1, 1.09))]), one[::4], (-.5, 0, 0)),
            Part("Karşı iplik", np.concatenate([path(two), path(two * (1.09, 1, 1.09))]), two[::4], (.5, 0, 0)),
            Part("Bazlar: A ve G", np.stack([one[steps], middle], 1), middle, (-.2, 0, 0), "accent"),
            Part("Bazlar: T ve C", np.stack([middle, two[steps]], 1), NONE, (.2, 0, 0), "text")]


def city():
    rng, homes, towers, roads, trees = np.random.default_rng(11), [], [], [], []
    for i in range(-4, 4):
        for j in range(-4, 4):
            x, z, near = i * .22 + .03, j * .22 + .03, math.hypot(i + .5, j + .5)
            if (i, j) in ((1, -3), (2, -3), (1, -2), (2, -2)):
                trees += [(x + rng.uniform(0, .16), -.38 + rng.uniform(.03, .07), z + rng.uniform(0, .16)) for _ in range(9)]
            elif near < 2.2:
                h = rng.uniform(.45, .95) * (1.25 - near * .28)
                towers += [box(x, z, .15, .15, h, -.4)] + [ring_box(x, z, .15, -.4 + h * s) for s in (.3, .6, .85)]
            else:
                homes += [box(x + dx, z + dz, .065, .065, rng.uniform(.06, .2), -.4) for dx in (0, .085) for dz in (0, .085)]
    for k in range(-4, 5):
        roads += [path([(k * .22, -.4, -.88), (k * .22, -.4, .88)]), path([(-.88, -.4, k * .22), (.88, -.4, k * .22)])]
    return [Part("Kuleler", np.concatenate(towers), pull=(0, .45, 0), tint="accent"), Part("Evler", np.concatenate(homes), pull=(0, .16, 0)),
            Part("Park", np.zeros((0, 2, 3)), np.array(trees), (0, .3, 0), "text"), Part("Yollar", np.concatenate(roads), pull=(0, -.22, 0))]


def ring_box(x, z, w, y):
    return path([(x, y, z), (x + w, y, z), (x + w, y, z + w), (x, y, z + w)], True)


def scout():
    """Üç pervaneli keşif aracı: gövde, pervaneler, göz, pil, ayaklar."""
    hull = [ring(r, y, 40) for r, y in ((.12, .17), (.24, .13), (.32, .05), (.33, 0), (.28, -.07), (.17, -.12))]
    for a in np.linspace(0, math.tau, 12, endpoint=False):
        hull.append(path([(r * math.cos(a), y, r * math.sin(a)) for r, y in ((.12, .17), (.24, .13), (.32, .05), (.33, 0), (.28, -.07), (.17, -.12))]))
    parts = [Part("Gövde", np.concatenate(hull))]
    for k in range(3):
        a = k * math.tau / 3 + math.pi / 6
        out = np.array([math.cos(a), 0, math.sin(a)])
        side, hub = np.array([-out[2], 0, out[0]]), out * .70
        arm = [np.array([out * .31 + side * s, out * .47 + side * s]) + (0, y, 0) for s in (-.035, .035) for y in (-.02, .02)]
        duct = [ring(r, y, 44, hub) for r, y in ((.23, .045), (.23, -.045), (.20, 0))]
        parts.append(Part("Taşıyıcı kol ve halka" if k == 0 else "", np.concatenate([np.array(arm), *duct]), pull=tuple(out * .42)))
        blades = [path([hub, hub + .19 * np.array([math.cos(b - .16), .02, math.sin(b - .16)]), hub + .19 * np.array([math.cos(b + .16), -.02, math.sin(b + .16)])], True)
                  for b in np.linspace(0, math.tau, 5, endpoint=False)]
        parts.append(Part("Pervane" if k == 0 else "", np.concatenate(blades), pull=tuple(out * .42 + (0, .34, 0)), tint="accent", turn=7.0, hub=tuple(hub)))
    parts += [Part("Pil", np.concatenate([ring(.09, y, 20) for y in np.linspace(-.05, .08, 5)]), pull=(0, .62, 0), tint="accent"),
              Part("Kamera gözü", np.concatenate([ball(.075, (0, -.17, 0), 4, 6, 18), ring(.10, -.13, 24)]), np.array([(0, -.24, 0)]), (0, -.42, 0), "text")]
    legs = [path([(.20 * math.cos(a), -.10, .20 * math.sin(a)), (.33 * math.cos(a), -.34, .33 * math.sin(a)), (.42 * math.cos(a), -.34, .42 * math.sin(a))])
            for a in np.linspace(-math.pi / 6, math.tau - math.pi / 6, 3, endpoint=False)]
    parts.append(Part("Ayaklar", np.concatenate(legs), pull=(0, -.22, 0)))
    return parts


def turbine():
    """Jet motoru: hava önden girer, sıkışır, yanar, arkadan çıkar. Ekseni x."""
    def round_(r, x, n=44):
        return ring(r, x, n)[..., [1, 0, 2]]

    def shell(profile, ribs):
        out = [round_(r, x) for x, r in profile]
        for a in np.linspace(0, math.tau, ribs, endpoint=False):
            out.append(path([(x, r * math.cos(a), r * math.sin(a)) for x, r in profile]))
        return np.concatenate(out)

    def wheel(x, r0, r1, count, deep):
        out = [round_(r0, x, 30), round_(r1, x, 56)]
        for a in np.linspace(0, math.tau, count, endpoint=False):
            f = np.linspace(0, 1, 5)
            r, b = r0 + (r1 - r0) * f, a + .35 * f
            out.append(path(np.stack([x + deep * (1 - .5 * f), r * np.cos(b), r * np.sin(b)], 1)))
            out.append(path(np.stack([x - deep * (1 - .5 * f), r * np.cos(b + .12), r * np.sin(b + .12)], 1)))
        return np.concatenate(out)

    def whirl(speed):
        def move(points, t):
            ca, sa = math.cos(t * speed), math.sin(t * speed)
            return points @ np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]]).T
        return move
    return [Part("Burun", shell(((-1.02, .02), (-.99, .07), (-.93, .12), (-.86, .15)), 14), pull=(-.62, 0, 0), tint="text", job="Havayı fana yumuşakça yönlendirir"),
            Part("Fan", wheel(-.76, .15, .60, 20, .05), pull=(-.46, 0, 0), move=whirl(1.6), job="Havayı içeri çeker, itişin çoğunu verir"),
            Part("Gövde", shell(((-.66, .65), (-.5, .67), (-.3, .66), (-.14, .61)), 28), pull=(-.24, 0, 0), fade=.45, job="Fanı sarar, havayı yönlendirir"),
            Part("Sıkıştırıcı", np.concatenate([wheel(x, .14, r, 20, .025) for x, r in ((-.42, .44), (-.29, .40), (-.16, .35))]), pull=(0, 0, 0), tint="accent", move=whirl(-2.2), job="Havayı sıkıştırır, ısıtır"),
            Part("Yanma odası", shell(((.0, .22), (.05, .36), (.18, .39), (.31, .36), (.37, .22)), 22), pull=(.24, 0, 0), tint="#ffb465", job="Yakıt burada yanar"),
            Part("Türbin çarkı", np.concatenate([wheel(x, .13, .40, 24, .025) for x in (.48, .60)]), pull=(.44, 0, 0), tint="accent", move=whirl(-2.2), job="Sıcak gazla döner, öndeki çarkları çevirir"),
            Part("Egzoz", shell(((.70, .44), (.84, .38), (1.0, .30)), 24), pull=(.62, 0, 0), job="Gazı hızla dışarı atar"),
            Part("Mil", path([(-.9, 0, 0), (.8, 0, 0)]), tint="text", job="Ön ve arka çarkları birbirine bağlar")]


# kimlik: (görünen ad, yapan, kısa bilgi, sesle söylenen adlar)
MODELS = {
    "gunes": ("Güneş sistemi", solar, "Boyut ve uzaklıklar ölçekli değil", ("gunes sistemi", "gezegenler")),
    "atom": ("Karbon atomu", atom, "6 proton, 6 nötron, 6 elektron", ("karbon atomu", "atom")),
    "dna": ("DNA", dna, "A ile T, G ile C eşleşir", ("dna",)),
    "sehir": ("Şehir", city, "Hesapla kurulmuş hayali şehir", ("sehir",)),
    "gozcu": ("Gözcü keşif aracı", scout, "Bizim tasarımımız", ("gozcu", "kesif araci", "drone")),
    "turbin": ("Jet motoru", turbine, "Hava önden girer, arkadan itiş çıkar", ("turbin", "jet motoru", "ucak motoru")),
    "insan": ("İnsan anatomisi", human, "Genel ders maketi", ("insan vucud", "insan beden", "insan anatomi", "insan maketi", "anatomi")),
}


def find(words: str) -> str | None:
    """"Atomun", "DNA'yı" gibi eklerle söylense de modeli bulur."""
    words = fold(words)
    if "anatomi" in words or re.fullmatch(r"(insan(in|i)?|iskelet(in|i)?|kaslar(in|i)?|organlar(in|i)?|damarlar(in|i)?|sinirler(in|i)?)", words.strip()):
        return "insan"
    return next((key for key, (*_, names) in MODELS.items() if any(n in words or n[:-1] + "r" in words for n in names)
                 or key == "sehir" and "sehr" in words), None)


# ------------------------------------------------------------------ fotoğraftan model
SHAPES = ("kutu", "silindir", "tup", "koni", "kure", "halka")
NUMBERS = ("x", "y", "z", "en", "boy", "derinlik", "don_x", "don_y", "don_z", "cek_x", "cek_y", "cek_z")
SCHEMA = {"type": "object", "required": ["uygun", "tur", "ad", "bilgi", "parcalar"], "properties": {
    "uygun": {"type": "boolean"}, "tur": {"type": "string", "enum": ["esya", "insan", "hayvan", "bitki", "yiyecek"]}, "ad": {"type": "string"}, "bilgi": {"type": "string"},
    "parcalar": {"type": "array", "items": {"type": "object", "required": ["ad", "gorev", "sekil", "ic", *NUMBERS], "properties": {
        "ad": {"type": "string"}, "gorev": {"type": "string"}, "sekil": {"type": "string", "enum": list(SHAPES)}, "ic": {"type": "boolean"}, **{n: {"type": "number"} for n in NUMBERS}}}}}}
PROMPT = """{what} üç boyutlu, parçalarına ayrılabilen basit bir çizime çevir.

tur: ana konu eşya, alet, araç ya da yapı ise esya; bir kişi, yüz ya da insan bedeni ise insan; öteki canlılar hayvan ya da bitki; yemek ise yiyecek.
uygun: çizilebiliyorsa true. Manzara, yazı, silah ya da patlayıcı ise ya da film, dizi, oyun karakteri veya onun eşyası ise uygun false olsun, \
parcalar boş kalsın, bilgi'ye nedenini tek cümleyle yaz.
İnsan ise uygun true, parcalar boş olsun: hazır anatomi maketi açılacak. Kişinin kim olduğunu ya da görünüşünü yazma.
Hayvan ise anatomik ayır: gövde, baş, bacaklar, kuyruk ya da kanatlar dış parça; omurga, kaburgalar, kafatası, beyin, kalp, akciğer, mide, bağırsak iç parça (ic: true) olsun.
Bitki ise kök, gövde, damar, yaprak, çiçek, tohum; yiyecek ise kabuk, iç, çekirdek, katman gibi gerçek bölümlerine ayır.
ad: konunun kısa Türkçe adı. bilgi: ne işe yaradığı, en çok 8 kelime.
parcalar: 8 ile 28 parça. Hem görünen dış parçaları hem de böyle bir eşyanın içinde genellikle bulunan parçaları (ic: true) yaz. Emin olmadığın iç parçayı uydurma. \
Aynı parçadan birkaç tane varsa her birini aynı adla ayrı yaz. Adlar kısa Türkçe olsun. gorev: o parça ne işe yarar, en çok 9 kelime.

Ölçü: bütün eşya -1 ile 1 arasına sığsın, oranları gerçeğine benzesin. Eşya dediğim, çizdiğin konudur. x sağ, y yukarı, z izleyene doğru; x, y, z parçanın merkezidir.
en, boy, derinlik: x, y, z yönündeki tam uzunluk. silindir, tup (içi boş) ve koni y ekseninde dikey durur, halka yatay durur; yatırmak için don_x ya da don_z'yi 90 yap.
don_x, don_y, don_z: derece. Parçalar yerinde birbirine değsin, iç parçalar gerçekten gövdenin içinde olsun.
cek_x, cek_y, cek_z: söküldüğünde gideceği yön (-1 ile 1); sökülme sırasına uygun olsun ve parçalar üst üste binmesin."""


def solid(kind, w, h, d) -> np.ndarray:
    """Merkezi sıfırda, verilen genişlik, yükseklik ve derinlikte bir cisim."""
    if kind == "kutu":
        return box(-.5, -.5, 1, 1, 1, -.5) * (w, h, d)
    if kind == "kure":
        return ball(.5, rows=5, columns=8, n=24) * (w, h, d)
    if kind == "halka":
        thin = min(.35, h / max(w, d, 1e-3) / 2)
        rows = [ring(.5 - thin + thin * math.cos(b), .5 * math.sin(b), 32) for b in np.linspace(0, math.tau, 6, endpoint=False)]
        return np.concatenate(rows) * (w, h, d)
    top = .02 if kind == "koni" else .5
    a = np.linspace(0, math.tau, 12, endpoint=False)
    foot, head = (np.stack([r * np.cos(a), np.full(12, y), r * np.sin(a)], 1) for r, y in ((.5, -.5), (top, .5)))
    rows = [ring(.5, -.5, 32), ring(top, .5, 32), np.stack([foot, head], 1)]
    if kind == "tup":
        rows += [ring(.38, -.5, 32), ring(.38, .5, 32)]
    return np.concatenate(rows) * (w, h, d)


def pieces(spec) -> list[tuple]:
    """Tarifteki geçerli parçalar: (tarif, ölçü, yerine koyan işlev). Çizim ve STL aynı yeri kullanır."""
    out = []
    for item in (spec.get("parcalar") or [])[:40]:
        try:
            n = {k: float(item.get(k) or 0) for k in NUMBERS}
        except (TypeError, ValueError):
            continue
        if item.get("sekil") not in SHAPES or not all(map(math.isfinite, n.values())):
            continue
        size = [max(.012, min(4.0, abs(n[k]))) for k in ("en", "boy", "derinlik")]

        def place(points, n=n):
            a = math.radians(n["don_y"])
            points = tilt(points, math.radians(n["don_x"]), math.radians(n["don_z"])) @ np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]]).T
            return points + np.clip([n["x"], n["y"], n["z"]], -4, 4)
        out.append((item, size, place))
    return out


def fit(spec) -> tuple[np.ndarray, float]:
    """Modelin ekrana sığması için (orta, ölçek). Elle yapılan tasarım kaymasın diye olduğu yerde durur."""
    if spec.get("tasarim"):
        return np.zeros(3), 1.0
    every = np.concatenate([place(solid(item["sekil"], *size)).reshape(-1, 3) for item, size, place in pieces(spec)])
    middle = (every.min(0) + every.max(0)) / 2
    return middle, .88 / max(1e-3, float(np.linalg.norm(every - middle, axis=1).max()))


def build(spec) -> list[Part]:
    """Gemini'nin tarifinden parçalar. Bozuk ya da ölçüsüz sayılar düzeltilir, bütün ekrana sığdırılır."""
    parts = [(str(item.get("ad") or "Parça")[:32], place(solid(item["sekil"], *size)), np.array([float(item.get(k) or 0) for k in ("cek_x", "cek_y", "cek_z")]), bool(item.get("ic")), str(item.get("gorev") or "")[:90])
             for item, size, place in pieces(spec)]
    if len(parts) < (1 if spec.get("tasarim") else 2):
        return []
    middle, share = fit(spec)
    out, told = [], set()
    for name, lines, pull, inside, job in parts:
        lines = (lines - middle) * share
        far = float(np.linalg.norm(pull))
        if far < .05:           # yön verilmemiş: merkezden dışarı
            pull = lines.reshape(-1, 3).mean(0)
            far = float(np.linalg.norm(pull))
        pull = pull / far * max(.2, min(.6, far)) if far > 1e-3 else np.array([0, .3, 0])
        if len(name) and name in told:
            job = f"{name}: {job}" if job else name
        out.append(Part("" if name in told else name, lines, pull=tuple(pull), tint="accent" if inside else "main", job=job))
        told.add(name)
    return out


class HoloView(QWidget):
    """Seçili modeli çizer. Görünmüyorken hiç çalışmaz."""
    closed = pyqtSignal()

    def __init__(self, parent):
        super().__init__(parent)
        self.model, self.parts, self.made = "gozcu", [], {}
        self.yaw, self.pitch, self.zoom, self.base = .6, .42, 1.0, 1.0
        self.speed = [0.0, 0.0]                  # savrulunca kalan hız
        self.apart = self.apart_to = 0.0         # 0 bütün, 1 ayrılmış
        self.piece, self.shifts, self.photo = None, {}, None     # elde tutulan parça, parçaların yeri, fotoğraftan çıkan (ad, bilgi)
        self.focus = ""                          # öne çıkarılan anatomi katmanı
        self.held, self.born, self.last, self.clock = None, 0.0, time.monotonic(), 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setAccessibleName("Işık masası")
        self.buttons = [TopItem(self, words, slot) for words, slot in (
            ("Önceki", lambda: self.step(-1)), ("Ayır", self.toggle), ("Sonraki", lambda: self.step(1)), ("Kapat", self.closed.emit))]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.hide()

    # -- yönetim
    def open(self, model=None):
        if model or not self.parts:
            self.model = model or self.model
            self.piece, self.shifts, self.merging, self.focus = None, {}, False, ""
            if self.model not in self.made:
                self.made[self.model] = MODELS[self.model][1]()
            self.parts, self.born, self.apart, self.apart_to = self.made[self.model], time.monotonic(), 0.0, 0.0
            self.yaw, self.pitch, self.zoom, self.speed = .6, .42, 1.0, [0.0, 0.0]
            if self.model == "insan":
                self.yaw, self.pitch = .3, .05
            self._name_button()
        self.show()

    def open_photo(self, title, about, parts):
        self.photo, self.made["foto"] = (title, about), parts
        self.open("foto")

    def step(self, way):
        names = [*MODELS, *(["foto"] if self.photo else [])]
        self.open(names[(names.index(self.model) + way) % len(names)])

    def show_layer(self, key):
        """Tek bir anatomi katmanını parlatır, ötekileri söndürür. Aynı katman ya da "" hepsini geri getirir."""
        if self.model != "insan":
            self.open("insan")
        self.focus = "" if key == self.focus else key
        self.show()

    def split(self, on):
        self.apart_to, self.merging = float(on), not on
        self.piece = None
        self._name_button()

    def peel(self, amount):
        """İki elin arası açıldıkça katmanlar açılır, kapandıkça kapanır."""
        self.apart_to, self.merging, self.piece = max(0.0, min(1.0, self.apart_to + amount)), False, None
        if self.apart_to < .02:
            self.apart_to, self.merging = 0.0, True
        self._name_button()

    def toggle(self):
        self.split(not (self.apart_to or self.shifts))

    def _name_button(self):
        self.buttons[1].set("Birleştir" if self.apart_to or self.shifts else "Ayır")
        self._place_buttons()

    def scale(self, factor):
        self.zoom = max(.45, min(3.0, self.zoom * factor))

    def turn_by(self, dx, dy):
        self.yaw += dx
        self.pitch = max(-1.5, min(1.5, self.pitch + dy))

    # el: ekran noktaları piksel, hız ekran genişliği/saniye
    def take(self, x, y):
        self.held, self.base, self.speed = (x, y), self.zoom, [0.0, 0.0]

    def drag(self, x, y):
        if self.held:
            self.turn_by((x - self.held[0]) * .006, (y - self.held[1]) * .006)
            self.held = (x, y)

    def spread(self, share):
        """İki yumruğun aralığı, başlangıca göre."""
        self.zoom = max(.45, min(3.0, self.base * share))

    def drop(self, vx=0.0, vy=0.0):
        self.held, self.speed = None, [max(-7.0, min(7.0, vx * 3)), max(-4.0, min(4.0, vy * 2))]

    # -- parça: kıstırınca ya da fareyle basınca o parça tutulur
    def _frame(self):
        """Çizimin ortası ve ölçüsü."""
        size = min(self.width(), self.height() - 90) * .42
        if self.model == "insan":       # açılınca altı beden yan yana sığsın
            size *= 1.08 + (min(1.0, self.width() / 2 / 1.78 / max(1, size)) - 1.08) * min(1.0, self.apart)
        return self.width() / 2, 30 + (self.height() - 80) / 2, size

    def pick(self, x, y, reach=16.0):
        """Noktanın altındaki parça; üst üsteyse öndeki."""
        best = None
        for n, part in enumerate(self.parts):
            ends = self.project(self._moved(n, part.lines.reshape(-1, 3)), *self._frame()) if len(part.lines) else NONE
            if not len(ends):
                continue
            a, b, spot = ends[::2, :2], ends[1::2, :2], np.array([x, y])
            way = b - a
            t = np.clip(((spot - a) * way).sum(1) / np.maximum(1e-6, (way ** 2).sum(1)), 0, 1)
            far = np.linalg.norm(a + way * t[:, None] - spot, axis=1)
            near = far < reach
            if near.any():
                score = float(ends[::2, 2][near].max()) - float(far.min()) / reach * .5
                if best is None or score > best[0]:
                    best = score, n
        return best and best[1]

    def pull_piece(self, dx, dy):
        """Tutulan parçayı ekran düzleminde taşır."""
        k = self._frame()[2] * self.zoom
        self.shifts[self.piece] = self.shifts.get(self.piece, np.zeros(3)) + self._view().T @ np.array([dx / k, -dy / k, 0])

    # -- fare
    def mousePressEvent(self, e):
        x, y = e.position().x(), e.position().y()
        self.piece = self.pick(x, y) if e.button() == Qt.MouseButton.LeftButton else None
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.take(x, y)

    def mouseMoveEvent(self, e):
        x, y = e.position().x(), e.position().y()
        if self.piece is None or not self.held:
            self.drag(x, y)
        else:
            self.pull_piece(x - self.held[0], y - self.held[1])
            self.held = (x, y)
            if len(self.shifts) == 1:
                self._name_button()

    def mouseReleaseEvent(self, _):
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.piece = None
        self.drop()

    def mouseDoubleClickEvent(self, _):
        self.toggle()

    def wheelEvent(self, e):
        self.scale(1.0012 ** e.angleDelta().y())

    # -- çizim
    def showEvent(self, _):
        self.last = time.monotonic()
        self.timer.start(33)

    def hideEvent(self, _):
        self.timer.stop()
        self.held = None

    def resizeEvent(self, _):
        self._place_buttons()

    def _place_buttons(self):
        wide = [b.need(b.letter) for b in self.buttons]
        x = (self.width() - sum(wide)) // 2
        for b, w in zip(self.buttons, wide):
            b.setGeometry(x, self.height() - 34, w, 32)
            x += w

    def animate(self):
        now = time.monotonic()
        dt, self.last = min(.1, now - self.last), now
        if self.window().isMinimized():
            return
        self.timer.setInterval(40 if self.model == "insan" else 33)
        self.clock += dt
        self.apart += (self.apart_to - self.apart) * min(1, dt * 5)
        if self.merging:        # elle taşınanlar yerine döner
            self.shifts = {n: v * max(0.0, 1 - dt * 6) for n, v in self.shifts.items() if np.abs(v).max() > .004}
            self.merging = bool(self.shifts)
        if not self.held:
            self.turn_by((.22 + self.speed[0]) * dt, self.speed[1] * dt)
            self.speed = [v * max(0.0, 1 - 1.6 * dt) for v in self.speed]
        self.update()

    def _view(self) -> np.ndarray:
        a, b = self.yaw, self.pitch
        ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
        return np.array([[ca, 0, sa], [sb * sa, cb, -sb * ca], [-cb * sa, sb, cb * ca]])

    def project(self, points, cx, cy, size):
        """(n, 3) -> ekran x, y ve derinlik (-1 arka, 1 ön)."""
        spun = points @ self._view().T
        k = size * self.zoom * 3.4 / np.maximum(.8, 3.4 - spun[:, 2] * self.zoom)
        return np.stack([cx + spun[:, 0] * k, cy - spun[:, 1] * k, spun[:, 2]], 1)

    def _moved(self, n, points):
        part = self.parts[n]
        if part.move:
            points = part.move(points, self.clock)
        if part.turn:
            a = self.clock * part.turn
            ca, sa = math.cos(a), math.sin(a)
            points = (points - part.hub) @ np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]]).T + part.hub
        # katman katman: önce dış parçalar açılır, içtekiler arkalarından gelir
        if part.layer:          # katmanlar bakış ne olursa olsun yan yana durur, her beden kendi ekseninde döner
            return points + self._view().T @ (np.array(part.pull) * min(1.0, self.apart)) + self.shifts.get(n, 0.0)
        far = max(0.0, self.apart * 1.6 - .6) if part.tint == "accent" else min(1.0, self.apart * 1.6)
        return points + np.array(part.pull) * far + self.shifts.get(n, 0.0)

    def paintEvent(self, _):
        p, s, w, h = QPainter(self), Skin.now, self.width(), self.height()
        self.parent().lay_back(p, self.geometry())
        cx, cy, size = self._frame()
        if size < 30:
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        born = min(1.0, (time.monotonic() - self.born) / 1.1)
        self._beam(p, s, cx, h - 74, size)
        screen, sheet = p, sheet_for(self)
        p = QPainter(sheet)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._table(p, s, cx, h - 74, size)
        scan = -1.2 + 2.5 * born            # açılırken aşağıdan yukarıya örülür
        tags = []
        for n, part in enumerate(self.parts):
            color = s.text if n == self.piece else part.tint if part.tint[0] == "#" else getattr(s, part.tint)
            shine = part.fade + (1 - part.fade) * min(1.0, self.apart * 1.4)
            if self.focus:
                shine = 1.0 if part.layer == self.focus else .10 + .3 * min(1.0, self.apart)
            if n == self.piece:
                shine = 1.0
            lines = self._moved(n, part.lines.reshape(-1, 3))
            keep = lines[1::2, 1] <= scan if born < 1 else np.ones(len(lines) // 2, bool)
            flat = self.project(lines, cx, cy, size).reshape(-1, 6)[keep]
            depth = (flat[:, 2] + flat[:, 5]) / 2
            if part.layer:          # beden incedir: ön ve arka kendi içinde ayrılır; dolu katmanların arkası görünmez
                depth = (depth - (part.core @ self._view()[2])[keep]) * 6
                keep = depth > (-.2 if part.layer == "deri" else -.34 if part.layer == "kas" else -.45 if part.layer == "iskelet" else -9)
                flat, depth = flat[keep], depth[keep]
                if shine < .5:
                    flat, depth = flat[::2], depth[::2]
            for low, high, alpha, wide in ((-9, -.25, 62, 1.0), (-.25, .25, 125, 1.2), (.25, 9, 215, 1.5)):
                rows = flat[(depth > low) & (depth <= high)]
                if len(rows):
                    pen = QPen(ink(color, int(alpha * shine)), wide if not part.layer else 1)
                    pen.setCosmetic(bool(part.layer))       # ince çizgi çok daha hızlı çizilir
                    p.setPen(pen)
                    p.drawLines(segments(rows[:, (0, 1, 3, 4)]))
            if len(part.dots):
                spots = self._moved(n, part.dots)
                spots = self.project(spots[spots[:, 1] <= scan] if born < 1 else spots, cx, cy, size)[:, :2].tolist()
                for wide, alpha in ((9, 50), (3.5, 255)):
                    p.setPen(QPen(ink(color, alpha), wide, cap=Qt.PenCapStyle.RoundCap))
                    p.drawPoints(QPolygonF([QPointF(*x) for x in spots]))
            if part.name and (self.apart > .5 and not part.layer or n in self.shifts or n == self.piece):
                source = part.dots if len(part.dots) and self.model == "gunes" else part.lines.reshape(-1, 3)
                x, y, _ = self.project(self._moved(n, source.mean(0, keepdims=True)), cx, cy, size)[0]
                tags.append((x, y, part.name, color, 1.0 if n in self.shifts or n == self.piece else min(1.0, (self.apart - .5) * 3)))
        p.end()
        p = screen
        bloom(p, sheet, .6)
        p.setOpacity(.93 + .07 * math.sin(self.clock * 31) * math.sin(self.clock * 7))     # ışığın çok hafif titremesi
        p.drawPixmap(0, 0, sheet)
        p.setOpacity(1)
        self._tags(p, s, tags, cx, w)
        if self.model == "insan" and self.apart > .5:
            for key, name, x in LAYERS:
                at = self.project((self._view().T @ np.array([x * self.apart, 0, 0]))[None], cx, cy, size)[0]
                lit = key == self.focus
                text(p, QRectF(at[0] - 60, h - 58, 120, 20), name, ink(s.accent if lit else s.text, 255 * min(1.0, (self.apart - .5) * 3)), font(14, 600, DISPLAY), Qt.AlignmentFlag.AlignHCenter)
        title, about = self.photo if self.model == "foto" else MODELS[self.model][::2]
        middle = Qt.AlignmentFlag.AlignHCenter
        text(p, QRectF(0, 0, w, 26), cased(title), s.text, font(24, 300, DISPLAY), middle)
        held = self.parts[self.piece] if self.piece is not None and self.piece < len(self.parts) else None
        if held and held.job:       # tutulan parçanın görevi
            text(p, QRectF(0, 25, w, 20), held.job, s.accent, font(14, 600), middle)
        else:
            text(p, QRectF(0, 25, w, 18), about, s.dim, font(12), middle)

    def _beam(self, p, s, cx, y, size):
        """Masadan yükselen ışık konisi ve içinde yukarı süzülen tarama çizgileri."""
        top, wide = y - size * 2.1, size * 1.25
        light = QLinearGradient(0, y, 0, top)
        for at, alpha in ((0, 80), (.4, 24), (1, 0)):
            light.setColorAt(at, ink(s.main, alpha))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(light)
        p.drawPolygon(QPolygonF([QPointF(cx - size * .55, y), QPointF(cx + size * .55, y), QPointF(cx + wide, top), QPointF(cx - wide, top)]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(14):
            up = (k / 14 + self.clock * .06) % 1
            half = size * .55 + (wide - size * .55) * up
            p.setPen(QPen(ink(s.accent, 34 * (1 - up)), 1))
            p.drawLine(QLineF(cx - half, y + (top - y) * up, cx + half, y + (top - y) * up))

    def _table(self, p, s, cx, y, size):
        """Işığın çıktığı yer."""
        p.save()
        p.translate(cx, y)
        p.scale(1, .22)
        glow = QRadialGradient(0, 0, size * 1.1)
        glow.setColorAt(0, ink(s.main, 95))
        glow.setColorAt(1, ink(s.main, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(0, 0), size * 1.1, size * 1.1)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k, count in ((.6, 40), (.85, 56), (1.08, 72)):      # içten dışa dönen ışık damlaları
            a = np.arange(count) * math.tau / count + self.clock * (.25 if k != .85 else -.2)
            p.setPen(QPen(ink(s.accent if k == .85 else s.main, 230 - 150 * k), 5 - 2 * k, cap=Qt.PenCapStyle.RoundCap))
            p.drawPoints(QPolygonF([QPointF(*x) for x in np.stack([size * k * np.cos(a), size * k * np.sin(a)], 1).tolist()]))
        p.restore()

    def _tags(self, p, s, tags, cx, w):
        """Parça adları iki yanda alt alta durur, birbirine binmez."""
        for right in (False, True):
            last = 48.0 if right else 150.0        # sol üstte küçülen çekirdek durur
            for x, y, name, color, fade in sorted((t for t in tags if (t[0] >= cx) == right), key=lambda t: t[1]):
                spot = min(max(y, last), self.height() - 60)
                last = spot + 20
                edge = w - 6 if right else 6
                f = tag(12)
                p.setFont(f)
                wide = p.fontMetrics().horizontalAdvance(name) + 6
                p.setPen(QPen(ink(color, 110 * fade), 1))
                p.drawLine(QLineF(x, y, edge - wide if right else edge + wide, spot))
                text(p, QRectF(edge - wide if right else edge, spot - 10, wide, 20), name, ink(s.text, 235 * fade), f,
                     Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft)
