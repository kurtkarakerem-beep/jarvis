"""El tanıma ve ses tanıma modellerini bir kez indirir."""
import sys

import requests

from jarvis.store import HOME, MODELS

HAND = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"

MODELS.mkdir(parents=True, exist_ok=True)
target = MODELS / "hand_landmarker.task"
if not target.exists():
    reply = requests.get(HAND, timeout=60)
    reply.raise_for_status()
    target.write_bytes(reply.content)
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