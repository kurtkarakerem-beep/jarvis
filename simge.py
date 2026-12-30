"""Jarvis'in simge dosyasını yapar:  python simge.py   ->  jarvis/jarvis.ico"""
import os
import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parent / "jarvis" / "jarvis.ico"


def icon(target: Path = TARGET) -> Path:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import QBuffer, QIODevice
    from PyQt6.QtWidgets import QApplication
    from jarvis import logo
    keep = QApplication.instance() or QApplication([])
    assert keep
    pictures = []
    for size in (16, 24, 32, 48, 64, 128, 256):
        room = QBuffer()
        room.open(QIODevice.OpenModeFlag.WriteOnly)
        logo.pixmap(size).save(room, "PNG")
        pictures.append((size, bytes(room.data())))
    at, head, body = 6 + 16 * len(pictures), b"", b""
    for size, data in pictures:
        head += bytes([size % 256, size % 256, 0, 0, 1, 0, 32, 0]) + len(data).to_bytes(4, "little") + at.to_bytes(4, "little")
        body += data
        at += len(data)
    target.write_bytes(b"\0\0\1\0" + len(pictures).to_bytes(2, "little") + head + body)
    return target


if __name__ == "__main__":
    print("Hazır:", icon())
    sys.exit(0)
