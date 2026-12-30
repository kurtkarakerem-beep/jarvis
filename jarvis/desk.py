"""Masaüstünü düzenler: dağınık belge, resim, video, müzik ve arşivleri türüne göre klasörlere taşır. Hiçbir şey silinmez, geri alınabilir."""
from __future__ import annotations

import json
import shutil
import stat
from pathlib import Path

from . import tools
from .store import DATA, _write_atomic
from .tools import ToolError

KINDS = {"Resimler": "jpg jpeg png gif webp bmp heic svg", "Belgeler": "pdf doc docx xls xlsx ppt pptx txt csv odt rtf",
         "Videolar": "mp4 mkv mov avi webm wmv", "Müzik": "mp3 wav m4a flac ogg aac", "Arşivler": "zip rar 7z tar gz"}
PLACE = {"." + e: kind for kind, ends in KINDS.items() for e in ends.split()}
FOLDER = "Düzenli"


def _desk() -> Path:
    return tools.special_folder("masaustu") or Path.home() / "Desktop"


def _log() -> Path:
    return DATA / "masaustu.json"


def loose(desk: Path | None = None) -> list[Path]:
    """Taşınacak dosyalar. Klasörlere, kısayollara, programlara ve kod dosyalarına dokunulmaz."""
    found = []
    for p in sorted((desk or _desk()).iterdir()):
        try:
            if p.is_file() and p.suffix.lower() in PLACE and not p.name.startswith("~$") and not p.stat().st_file_attributes & (
                    stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM):
                found.append(p)
        except OSError:
            pass
    return found


def _free(path: Path) -> Path:
    n, free = 2, path
    while free.exists():
        free, n = path.with_name(f"{path.stem} ({n}){path.suffix}"), n + 1
    return free


def question(files) -> str:
    names = ", ".join(p.name for p in files[:8]) + (f" ve {len(files) - 8} dosya daha" if len(files) > 8 else "")
    return (f"Masaüstündeki {len(files)} dosya, masaüstünde açılacak \"{FOLDER}\" klasöründe türlerine göre ayrılacak:\n\n{names}\n\n"
            "Hiçbir şey silinmez. \"Masaüstünü geri al\" dersen eski yerlerine dönerler.")


def tidy(files) -> str:
    desk, moved, stuck = _desk(), [], 0
    for p in files:
        target = _free(desk / FOLDER / PLACE[p.suffix.lower()] / p.name)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(p, target)
            moved.append([str(p), str(target)])
        except OSError:     # açık ya da kilitli dosya
            stuck += 1
    if moved:
        _write_atomic(_log(), json.dumps(moved, ensure_ascii=False).encode("utf-8"))
    return f"{len(moved)} dosyayı düzenledim." + (f" {stuck} dosya açık olduğu için yerinde kaldı." if stuck else "")


def undo() -> str:
    try:
        moved = json.loads(_log().read_text("utf-8"))
    except (OSError, ValueError):
        raise ToolError("Geri alacak bir masaüstü düzeni yok.") from None
    back, left = 0, []
    for old, new in moved:
        try:
            if Path(new).exists():
                shutil.move(new, _free(Path(old)))
                back += 1
        except OSError:
            left.append([old, new])
    if left:
        _write_atomic(_log(), json.dumps(left, ensure_ascii=False).encode("utf-8"))
    else:
        _log().unlink(missing_ok=True)
    return f"{back} dosyayı eski yerine koydum." + (f" {len(left)} dosyayı taşıyamadım, açık olabilir." if left else "")
