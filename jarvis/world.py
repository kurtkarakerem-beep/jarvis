"""Ultron'un küresi için kara noktaları (Natural Earth, kamu malı) ve son 24 saatin depremleri (USGS)."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from . import tools

FEED = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson"
_cache: tuple[float, list[dict]] = (0.0, [])


def sphere(lat, lon) -> np.ndarray:
    """Enlem boylam (derece) -> birim küre üstünde x, y, z."""
    lat, lon = np.radians(lat), np.radians(lon)
    return np.stack([np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)], -1)


def land() -> np.ndarray:
    dots = np.array(json.loads((Path(__file__).parent / "kara.json").read_text("utf-8")), float)
    return sphere(dots[:, 0], dots[:, 1])


def quakes() -> list[dict]:
    """Büyükten küçüğe: buyukluk, yer (İngilizce), enlem, boylam, zaman."""
    global _cache
    if _cache[1] and time.monotonic() - _cache[0] < 300:
        return _cache[1]
    found = []
    for f in tools._get_json(FEED)["features"]:
        lon, lat = f["geometry"]["coordinates"][:2]
        p = f["properties"]
        if p.get("mag") is not None:
            found.append({"buyukluk": round(p["mag"], 1), "yer": p.get("place") or "", "enlem": lat, "boylam": lon,
                          "zaman": time.strftime("%d.%m %H:%M", time.localtime(p["time"] / 1000))})
    found.sort(key=lambda q: -q["buyukluk"])
    _cache = (time.monotonic(), found)
    return found


def describe(limit: int = 10) -> str:
    rows = quakes()
    if not rows:
        return "Son 24 saatte 4,5 ve üstü deprem kaydı yok."
    return f"Son 24 saatte 4,5 ve üstü {len(rows)} deprem (kaynak USGS):\n" + "\n".join(
        f"{q['buyukluk']} - {q['yer']} - {q['zaman']}" for q in rows[:limit])
