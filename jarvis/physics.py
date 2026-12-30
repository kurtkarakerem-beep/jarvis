"""Işık masasındaki fizik deneyleri: eğik atış, serbest düşme, sarkaç. Hava direnci yok, g = 9,81 m/s²."""
from __future__ import annotations

import math
import re

import numpy as np

from .hologram import Part, ball, path, ring
from .tools import ToolError, fold

G = 9.81
KINDS = {"egik atis": "atis", "serbest dusme": "dusme", "sarkac": "sarkac"}


def tr(value, digits=1) -> str:
    return f"{value:.{digits}f}".rstrip("0").rstrip(".").replace(".", ",") if digits else f"{value:.0f}"


def read(words: str) -> tuple:
    """"20 metre 45 derece" -> (20.0, 45.0). Söylenmeyen None kalır."""
    value = angle = None
    for number, unit in re.findall(r"(\d+(?:[.,]\d+)?)\s*([a-z]*)", fold(words)):
        number = float(number.replace(",", "."))
        if unit.startswith("derece"):
            angle = number
        elif value is None:
            value = number / 100 if unit.startswith("santim") or unit == "cm" else number
    return value, angle


def _within(value, low, high, what):
    if not low <= value <= high:
        raise ToolError(f"{what} {tr(low, 2)} ile {tr(high, 2)} arasında olmalı.")
    return value


def _shift(place, period):
    """Parçayı zamana bağlı yere taşır; uçta kısa bir an bekler."""
    def move(points, clock):
        return points + place(min(1.0, clock % (period + .8) / period))
    return move


def _grid(y=-.6):
    lines = [path([(k, y, -.35), (k, y, .35)]) for k in np.linspace(-.9, .9, 10)] + [path([(-.9, y, k), (.9, y, k)]) for k in (-.35, 0, .35)]
    return Part("Zemin", np.concatenate(lines))


def build(kind: str, value=None, angle=None) -> tuple:
    """(ad, bilgi, parçalar, söylenecek sonuç)"""
    if kind == "atis":
        speed = _within(20.0 if value is None else value, 1, 300, "Hız saniyede")
        deg = _within(45.0 if angle is None else angle, 1, 89, "Açı")
        a = math.radians(deg)
        time_, far, high = 2 * speed * math.sin(a) / G, speed ** 2 * math.sin(2 * a) / G, (speed * math.sin(a)) ** 2 / (2 * G)
        k = min(1.8 / far, 1.3 / high)
        place = lambda u: np.array([-far * k / 2 + far * k * u, -.6 + 4 * high * k * u * (1 - u), 0])
        top = place(.5)
        parts = [_grid(), Part("Yörünge", path([place(u) for u in np.linspace(0, 1, 61)]), tint="accent"),
                 Part("Tepe noktası", path([top, (top[0], -.6, 0)])[:, :, :], np.array([top])),
                 Part("Cisim", ball(.045, rows=3, columns=6, n=14), tint="text", move=_shift(place, min(8.0, max(1.2, time_))))]
        about = f"{tr(speed)} m/s, {tr(deg)}°  ·  menzil {tr(far)} m  ·  tepe {tr(high)} m  ·  süre {tr(time_)} s"
        return "Eğik atış", about, parts, (f"Saniyede {tr(speed)} metre hızla, {tr(deg)} derece açıyla atılan cisim {tr(far)} metre uzağa düşer, "
                                          f"en çok {tr(high)} metre yükselir ve {tr(time_)} saniye havada kalır. Hava direncini saymadım.")
    if kind == "dusme":
        high = _within(20.0 if value is None else value, .5, 5000, "Yükseklik metre olarak")
        time_, speed = math.sqrt(2 * high / G), math.sqrt(2 * G * high)
        place = lambda u: np.array([0, .75 - 1.35 * u * u, 0])
        marks = np.array([place(u) for u in np.linspace(0, 1, 6)])
        ticks = [ring(.05, m[1], 16) for m in marks]
        parts = [_grid(), Part("Eşit zaman aralıkları", np.concatenate([path([(0, .75, 0), (0, -.6, 0)]), *ticks]), tint="accent"),
                 Part("Cisim", ball(.07, rows=3, columns=6, n=14), tint="text", move=_shift(place, min(8.0, max(.8, time_))))]
        about = f"{tr(high)} m  ·  süre {tr(time_)} s  ·  çarpma hızı {tr(speed)} m/s"
        return "Serbest düşme", about, parts, (f"{tr(high)} metreden bırakılan cisim {tr(time_)} saniyede düşer ve yere saniyede {tr(speed)} metre, "
                                              f"yani saatte {tr(speed * 3.6, 0)} kilometre hızla çarpar. Hava direncini saymadım.")
    if kind == "sarkac":
        long = _within(1.0 if value is None else value, .05, 100, "İp metre olarak")
        period = 2 * math.pi * math.sqrt(long / G)
        hub, wide = np.array([0, .8, 0]), math.radians(12)

        def swing(points, clock):
            a = wide * math.cos(clock * math.tau / period)
            ca, sa = math.cos(a), math.sin(a)
            return (points - hub) @ np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]]).T + hub
        reach = np.linspace(-wide, wide, 25)
        parts = [Part("Askı", path([(-.3, .8, 0), (.3, .8, 0)])), Part("Yay", path([hub + 1.3 * np.array([math.sin(a), -math.cos(a), 0]) for a in reach])),
                 Part("İp", path([hub, (0, -.42, 0)]), tint="accent", move=swing), Part("Ağırlık", ball(.09, (0, -.5, 0)), tint="text", move=swing)]
        about = f"İp {tr(long, 2)} m  ·  periyot {tr(period, 2)} s"
        return "Sarkaç", about, parts, (f"{tr(long, 2)} metrelik sarkaç bir gidiş gelişi {tr(period, 2)} saniyede tamamlar. "
                                       "Ağırlığın kütlesi bunu değiştirmez; hesap küçük salınımlar içindir.")
    raise ToolError("Eğik atış, serbest düşme ve sarkaç deneylerini yapabilirim.")
