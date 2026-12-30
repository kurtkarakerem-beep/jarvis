"""Jarvis'in çekirdeği: sesle dalgalanan ışık noktalarından küre, içinden geçen teller, çevresinde iki yörünge.

Bu uygulama için hesapla çizildi; hiçbir hazır görsel ya da film görüntüsü kullanılmadı.
"""
from __future__ import annotations

import math

import numpy as np
from PyQt6.QtGui import QColor, QImage

WARM = "#ffb465"


def spin(points, yaw, pitch):
    cy, sy, cx, sx = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    return points @ np.array([[cy, 0, -sy], [sy * sx, cx, cy * sx], [sy * cx, -sx, cy * cx]], np.float32).T


def rgb(color) -> np.ndarray:
    return np.array(QColor(color).getRgbF()[:3], np.float32)


class Orb:
    COUNT, WIRES, DEEP = 9000, 7, 3.2        # nokta, tel sayısı, bakış uzaklığı

    def __init__(self):
        rng, k = np.random.default_rng(4), np.arange(self.COUNT)
        b, a = np.arccos(1 - 2 * (k + .5) / self.COUNT), k * 2.399963
        self.ball = np.stack([np.sin(b) * np.cos(a), np.cos(b), np.sin(b) * np.sin(a)], 1).astype(np.float32)
        self.u = np.linspace(0, math.tau, 700, dtype=np.float32)
        self.dust = []
        for radius, tx, ty, count, wide in ((1.34, .22, .35, 2600, .55), (1.45, .36, -.42, 1800, .4)):
            u, band = rng.uniform(0, math.tau, count), radius + .05 * rng.normal(0, wide, count)
            self.dust.append((u.astype(np.float32), np.stack([np.cos(u) * band, np.zeros(count), np.sin(u) * band], 1).astype(np.float32), tx, ty))

    def image(self, n, t, e, s, lean=(0.0, 0.0), born=1.0) -> QImage:
        """n piksellik kare. t saat, e ses gücü (0-1), s renkler, born açılışta 0'dan 1'e."""
        main, lit, white, warm = rgb(s.main) * (.35, .55, 1.0), rgb(s.accent), rgb(s.text), rgb(WARM)
        size, q = n * .285 * (.4 + .6 * born), self.ball
        f = np.sin(q[:, 0] * 3.1 + t) * np.cos(q[:, 1] * 2.7 - t * .7) + np.sin(q[:, 2] * 4.3 + t * 1.3 + q[:, 0] * 2) * .6 + np.sin((q[:, 1] + q[:, 0]) * 7 - t * 2) * .28
        q = spin(q * (1 + .075 * f * (1 + 2.6 * e) + (1 - born) * .8)[:, None], t * .25 + lean[0], .35 + lean[1])
        f = (f + 1.88) / 3.76
        z = q[:, 2]
        front, edge = np.clip((z + 1.1) / 2.2, 0, 1), 1 - np.abs(z) / np.linalg.norm(q, axis=1)
        hot = np.clip((f - .72) / .28, 0, 1)[:, None]
        shade = (.12 + .95 * front ** 2) * (.6 + 1.7 * edge ** 3) * (1.05 + .5 * e)
        spots, colors = [q], [((main * (1 - f[:, None]) + lit * f[:, None]) * (1 - hot) + white * hot) * shade[:, None]]
        u = self.u
        for k in range(self.WIRES):         # kürenin içinden geçen ışık telleri
            c = np.stack([np.cos(u) * (.62 + .13 * np.sin(3 * u + k + t)), (.34 + .2 * e) * np.sin(2 * u + k * 1.7 + t * .8), np.sin(u) * (.62 + .13 * np.cos(2 * u - k))], 1)
            c = spin(c, k * .9 + t * .5 + lean[0], k * .55 + lean[1])
            glow = (.30 + .7 * np.clip((c[:, 2] + 1) / 2, 0, 1)) * (.35 + .65 * np.sin(u * 1.5 + k * 2 + t * 2) ** 2)
            spots.append(c)
            colors.append((warm if k in (2, 5) else lit) * (glow * .95)[:, None])
        for k, (u, flat, tx, ty) in enumerate(self.dust):      # eğik yörüngeler
            c = spin(spin(flat, ty + t * .1, 0), lean[0], tx + lean[1])
            z = c[:, 2]
            glow = np.where((np.hypot(c[:, 0], c[:, 1]) < .98) & (z < 0), .05, .25 + .75 * np.clip((z + 1.4) / 2.8, 0, 1) ** 2) * (.3 + .7 * np.sin(u * 2 + t + k) ** 2)
            spots.append(c)
            colors.append((warm if k else lit) * (glow * .8)[:, None])
        c, color = np.concatenate(spots), np.concatenate(colors) * born * max(.3, min(1.0, (n / 420) ** 1.2))
        near = self.DEEP / (self.DEEP - c[:, 2]) * size
        x, y = n / 2 + c[:, 0] * near, n / 2 - c[:, 1] * near
        inside = (x > 1) & (y > 1) & (x < n - 2) & (y < n - 2)
        x, y, color = x[inside], y[inside], color[inside]
        i, j = x.astype(np.int32), y.astype(np.int32)
        fx, fy, at = x - i, y - j, j * n + i
        at = np.concatenate([at, at + 1, at + n, at + n + 1])
        share = np.concatenate([(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy])
        planes = []
        for band in (2, 1, 0):              # QImage'da sıra mavi, yeşil, kırmızı
            sheet = np.bincount(at, np.tile(color[:, band], 4) * share, n * n).astype(np.float32)
            planes.append(np.minimum(sheet * 255, 255, out=sheet).astype(np.uint8))
        planes.append(np.maximum(np.maximum(planes[0], planes[1]), planes[2]))
        out = np.stack(planes, 1)
        return QImage(out.data, n, n, n * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()
