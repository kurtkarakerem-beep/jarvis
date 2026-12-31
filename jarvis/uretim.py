"""Işık masasındaki modeli 3B yazıcının okuduğu STL dosyasına çevirir. Yazdırmayı dilimleyici programda kullanıcı başlatır."""
from __future__ import annotations

import math
import os
import re
from pathlib import Path

import numpy as np

from .hologram import pieces

SHAPE = {"kup": "kutu", "kutu": "kutu", "kure": "kure", "top": "kure", "silindir": "silindir", "koni": "koni", "halka": "halka", "simit": "halka", "tup": "tup", "boru": "tup"}
SLICERS = ("Bambu Studio/bambu-studio.exe", "OrcaSlicer/orca-slicer.exe", "Prusa3D/PrusaSlicer/prusa-slicer.exe", "UltiMaker Cura*/UltiMaker-Cura.exe", "Ultimaker Cura*/Ultimaker-Cura.exe", "Creality/Creality Print*/CrealityPrint.exe")
AROUND = 48


def _band(low, high) -> np.ndarray:
    """Aynı sayıda noktalı iki halka arasını üçgenle örer."""
    a, b = np.roll(low, -1, 0), np.roll(high, -1, 0)
    return np.concatenate([np.stack([low, high, b], 1), np.stack([low, b, a], 1)])


def _circle(r, y) -> np.ndarray:
    a = np.linspace(0, math.tau, AROUND, endpoint=False)
    return np.stack([r * np.cos(a), np.full(AROUND, y), r * np.sin(a)], 1)


def _cap(ring, up) -> np.ndarray:
    middle, after = np.broadcast_to(ring.mean(0), ring.shape), np.roll(ring, -1, 0)
    return np.stack([middle, after, ring] if up else [middle, ring, after], 1)


def solid(kind: str, w, h, d) -> np.ndarray:
    """Kapalı yüzeyli cisim: (n, 3, 3) üçgen, dışa bakan. hologram.solid ile aynı yer ve ölçüde."""
    if kind == "kutu":
        c = np.array([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)])
        faces = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
        out = np.array([t for a, b, e, f in faces for t in ((c[a], c[b], c[e]), (c[a], c[e], c[f]))])
    elif kind == "kure":
        rows = [_circle(.5 * math.cos(b), .5 * math.sin(b)) for b in np.linspace(-math.pi / 2, math.pi / 2, 26)[1:-1]]
        foot, head = (np.broadcast_to([0, y, 0], rows[0].shape) for y in (-.5, .5))
        out = np.concatenate([np.stack([foot, rows[0], np.roll(rows[0], -1, 0)], 1), *(_band(a, b) for a, b in zip(rows, rows[1:])), np.stack([head, np.roll(rows[-1], -1, 0), rows[-1]], 1)])
    elif kind == "halka":
        thin = min(.35, h / max(w, d, 1e-3) / 2)
        rows = [_circle(.5 - thin + thin * math.cos(b), .5 * math.sin(b)) for b in np.linspace(0, math.tau, 20, endpoint=False)]
        out = np.concatenate([_band(a, b) for a, b in zip(rows, rows[1:] + rows[:1])])
    else:
        top = .02 if kind == "koni" else .5
        low, high = _circle(.5, -.5), _circle(top, .5)
        if kind == "tup":
            inner_low, inner_high = _circle(.38, -.5), _circle(.38, .5)
            out = np.concatenate([_band(low, high), _band(high, inner_high), _band(inner_high, inner_low), _band(inner_low, low)])
        else:
            out = np.concatenate([_band(low, high), _cap(high, True), _cap(low, False)])
    return out * (w, h, d)


def mesh(spec, moved=None) -> np.ndarray:
    """Bütün model, tek üçgen yığını. moved: elle taşınan parçalar {sıra: yer değişimi, modelin kendi ölçüsünde}."""
    moved, out = moved or {}, []
    for n, (item, size, place) in enumerate(pieces(spec)):
        if item.get("ic") and n not in moved:       # gövdenin içinde kalan parça baskıda görünmez
            continue
        out.append(place(solid(item["sekil"], *size)) + moved.get(n, 0.0))
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def stl(triangles, longest=80.0) -> bytes:
    """Milimetre, z yukarı, tabana oturmuş ikili STL. longest: en uzun kenar."""
    points = triangles[..., [0, 2, 1]] * (1, -1, 1)
    low, high = points.reshape(-1, 3).min(0), points.reshape(-1, 3).max(0)
    points = (points - [(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]]) * (longest / max(1e-6, float((high - low).max())))
    side = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
    long = np.linalg.norm(side, axis=1, keepdims=True)
    keep = long[:, 0] > 1e-9
    points, side = points[keep], side[keep] / long[keep]
    rows = np.zeros(len(points), dtype=[("n", "<f4", 3), ("p", "<f4", (3, 3)), ("x", "<u2")])
    rows["n"], rows["p"] = side, points
    return b"Jarvis".ljust(80, b" ") + len(rows).to_bytes(4, "little") + rows.tobytes()


def save(spec, title: str, moved=None, longest=80.0, folder=None) -> Path:
    folder = folder or Path.home() / "Documents" / "Jarvis" / "Modeller"
    folder.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^\w -]", "", title).strip()[:40] or "model"
    path = next(p for p in (folder / f"{name}{x}.stl" for x in ("", *(f" ({n})" for n in range(2, 999)))) if not p.exists())
    path.write_bytes(stl(mesh(spec, moved), longest))
    return path


def slicer() -> Path | None:
    """Kurulu dilimleyici program."""
    for base in filter(None, map(os.environ.get, ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"))):
        for pattern in SLICERS:
            for path in sorted(Path(base).glob(pattern), reverse=True):
                return path
    return None
