"""Görsel oluşturma. Ücretsiz Gemini anahtarı görsel üretmediği için tarif, anahtarsız çalışan Pollinations servisine gider."""
from __future__ import annotations

import io
import re
from urllib.parse import quote

import requests
from PIL import Image

from .tools import ToolError, fold

URL = "https://image.pollinations.ai/prompt/"
SCHEMA = {"type": "object", "required": ["uygun", "tarif"], "properties": {"uygun": {"type": "boolean"}, "tarif": {"type": "string"}}}
PROMPT = """Bir görsel üreticisi için kısa İngilizce tarif yaz (en çok 60 söz): konu, ortam, ışık, üslup. Kişisel bilgi (tam ad, adres, telefon) koyma.
Uygun değilse uygun=false ver: cinsel ya da çıplak içerik, kanlı şiddet, nefret, gerçek bir kişiyi gösteren görsel, sahte belge.

İstek: {wish}"""
BAD = re.compile(r"\b(ciplak|seks|sex|porn|erotik|nude|naked|nsfw|bikini|ic camasir)")


def paint(wish: str, write_json=None) -> Image.Image:
    if BAD.search(fold(wish)):
        raise ToolError("Bunu çizemem. Başka bir şey dene.")
    text = wish
    if write_json:
        plan = write_json(PROMPT.format(wish=wish), SCHEMA)
        text = str(plan.get("tarif", "")).strip()
        if not plan.get("uygun") or not text or BAD.search(fold(text)):
            raise ToolError("Bunu çizemem. Başka bir şey dene.")
    try:
        reply = requests.get(URL + quote(text[:600], safe=""), timeout=75, headers={"User-Agent": "Mozilla/5.0"},
                             params={"width": 1024, "height": 1024, "nologo": "true", "safe": "true", "private": "true"})
        reply.raise_for_status()
        return Image.open(io.BytesIO(reply.content)).convert("RGB")
    except (requests.RequestException, OSError):
        raise ToolError("Görsel servisi şu an cevap vermiyor, birazdan yeniden dene.") from None
