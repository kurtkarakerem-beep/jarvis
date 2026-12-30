"""Yeni sürüm: GitHub Releases'e bakar, kullanıcı isterse indirir, özetini doğrular, eskisini yedekleyip kurar."""
from __future__ import annotations

import hashlib
import io
import re
import shutil
import time
import zipfile
from pathlib import Path, PurePosixPath

import requests

from .about import REPO, VERSION
from .store import HOME
from .tools import ToolError

ROOT = Path(__file__).resolve().parent.parent
PARTS = ("jarvis", "simge.py", "main.py", "kurulum.py", "yayin.py", "requirements.txt", "requirements-mac.txt", "BASLAT.bat", "BASLAT.command", "KULLANIM.md", "README.md", "LICENSE.md", "LISANS-JARVIS-V3.md", "sertifikalar")
MOST = 60_000_000


def number(text: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", text)[:3])


def latest(repo=REPO, now=VERSION) -> dict | None:
    """Yeni sürüm varsa {"surum", "not", "adres", "ozet", "boyut"}."""
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo or ""):
        return None
    try:
        reply = requests.get(f"https://api.github.com/repos/{repo}/releases/latest", headers={"Accept": "application/vnd.github+json", "User-Agent": "jarvis-desktop"}, timeout=12)
        if reply.status_code == 404:
            return None
        reply.raise_for_status()
        data = reply.json()
    except (requests.RequestException, ValueError) as e:
        raise ToolError("Güncellemeye bakamadım.") from e
    if data.get("draft") or data.get("prerelease") or number(data.get("tag_name", "")) <= number(now):
        return None
    for file in data.get("assets", []):
        digest = str(file.get("digest") or "")
        if re.fullmatch(r"jarvis-[\d.]+\.zip", file["name"]) and digest.startswith("sha256:") and file["size"] < MOST and file["browser_download_url"].startswith(f"https://github.com/{repo}/"):
            return {"surum": data["tag_name"].lstrip("v"), "not": str(data.get("body") or "")[:600], "adres": file["browser_download_url"], "ozet": digest[7:], "boyut": file["size"]}
    return None


def install(found: dict, root=ROOT, keep=None) -> bool:
    """İndirir ve kurar. True: yeni kitaplıklar da gerekiyor (bir sonraki açılışta BASLAT.bat kurar)."""
    try:
        data = requests.get(found["adres"], headers={"User-Agent": "jarvis-desktop"}, timeout=180).content
    except requests.RequestException as e:
        raise ToolError("Güncelleme inmedi. Eski sürüm duruyor.") from e
    if len(data) != found["boyut"] or hashlib.sha256(data).hexdigest() != found["ozet"]:
        raise ToolError("Güncelleme dosyası doğrulanamadı, kurmadım. Eski sürüm duruyor.")
    return unpack(data, root, keep or HOME / "onceki")


def unpack(data: bytes, root: Path, keep: Path) -> bool:
    with zipfile.ZipFile(io.BytesIO(data)) as pack:
        names = [n for n in pack.namelist() if not n.endswith("/")]
        for name in names:
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name or path.parts[0] not in PARTS:
                raise ToolError("Güncelleme beklenmeyen bir dosya taşıyor, kurmadım.")
        if "main.py" not in names or "jarvis/core.py" not in names or sum(i.file_size for i in pack.infolist()) > 4 * MOST:
            raise ToolError("Güncelleme eksik, kurmadım.")
        for name in names:                       # bozuk kod kurulmasın
            if name.endswith(".py"):
                try:
                    compile(pack.read(name), name, "exec")
                except SyntaxError as e:
                    raise ToolError("Güncellemedeki kod bozuk, kurmadım.") from e
        saved = keep / time.strftime("%Y%m%d-%H%M%S")
        saved.mkdir(parents=True)
        for part in PARTS:
            old = root / part
            if old.is_dir():
                shutil.copytree(old, saved / part, ignore=shutil.ignore_patterns("__pycache__"))
            elif old.exists():
                shutil.copy2(old, saved / part)
        needs = pack.read("requirements.txt") if "requirements.txt" in names else b""
        changed = bool(needs) and needs.split() != ((root / "requirements.txt").read_bytes().split() if (root / "requirements.txt").exists() else [])
        try:
            for name in names:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(pack.read(name))
        except OSError as e:
            for part in PARTS:                   # yarım kalan kurulum geri alınır
                if (saved / part).is_dir():
                    shutil.copytree(saved / part, root / part, dirs_exist_ok=True)
                elif (saved / part).exists():
                    shutil.copy2(saved / part, root / part)
            raise ToolError("Güncelleme yazılamadı, eski sürüme döndüm.") from e
    if changed:
        (HOME / "kitaplik-guncelle").touch()
    return changed
