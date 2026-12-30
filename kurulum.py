"""El tanıma ve ses tanıma modellerini bir kez indirir."""
import os
import shutil
import sys
from pathlib import Path

import requests

from jarvis.store import HOME, MODELS

HAND = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"



def runtime(base=Path(sys.base_prefix), system=Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32", packs=Path(sys.prefix) / "Lib/site-packages"):
    """Hiç program kurulmamış Windows'ta ses tanımanın istediği Microsoft dosyaları yoktur; PyQt6 ile gelen kopyası konur."""
    if base != HOME / "python":            # yalnız Jarvis'in kendi getirdiği Python'a dokunur
        return
    for file in (packs / "PyQt6/Qt6/bin").glob("*140*.dll"):
        if not (system / file.name).exists() and not (base / file.name).exists():
            shutil.copy2(file, base)


runtime()
MODELS.mkdir(parents=True, exist_ok=True)
target = MODELS / "hand_landmarker.task"
if not target.exists():
    reply = requests.get(HAND, timeout=60)
    reply.raise_for_status()
    part = target.with_suffix(".yarim")     # yarıda kesilirse bozuk model kalmasın
    part.write_bytes(reply.content)
    part.replace(target)
if not (MODELS / "whisper-small" / "model.bin").exists():
    from faster_whisper import download_model
    download_model("small", output_dir=str(MODELS / "whisper-small"))
(HOME / "kurulum-tamam").touch()
try:                                       # masaüstüne ve Başlat menüsüne simge
    if sys.platform == "darwin":
        from jarvis import mac
        mac.adapt()
    from jarvis.uyan import link
    for folder in ("Desktop", "Programs"):
        link(folder, "Jarvis", note="Jarvis masaüstü asistanı")
except Exception as e:
    print("Kısayol yapılamadı:", type(e).__name__)
print("Kurulum tamam.")