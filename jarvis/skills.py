"""JARVIS'ın kendine eklediği özellikler.

Akış: istek -> Gemini kodu yazar -> kod denetlenir -> kullanıcı kodu görüp onaylar -> ayrı süreçte denenir -> eklenir.
Onaylanmayan ya da onaydan sonra değiştirilmiş kod hiçbir zaman çalışmaz.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
import sys
import threading
from pathlib import Path

from .store import HOME
from .tools import ToolError, fold

FOLDER = HOME / "ozellikler"
TIMEOUT = 40
FIXES = 2

SCHEMA = {
    "type": "object", "required": ["ad", "aciklama", "cagrilar", "ornek", "kod"],
    "properties": {
        "ad": {"type": "string", "description": "Kısa Türkçe ad"},
        "aciklama": {"type": "string", "description": "Ne yaptığını anlatan tek cümle"},
        "cagrilar": {"type": "array", "items": {"type": "string"}, "description": "Özelliği başlatan 2-5 kısa söz, en az iki kelime"},
        "ornek": {"type": "string", "description": "Denemede kullanılacak, zararsız örnek cümle"},
        "kod": {"type": "string", "description": "Tam Python modülü"}}}

PROMPT = """Bir Windows masaüstü asistanına yeni bir özellik yaz.

İstek: {request}

Kurallar:
- Tek dosyalık Python 3.12 modülü. Zorunlu işlev: def calistir(metin: str) -> str
- metin kullanıcının söylediği cümlenin tamamıdır. Dönen metin sesli okunur: kısa, doğal Türkçe.
- Standart kütüphane ile requests, psutil, numpy ve PIL dışında paket kullanma.
- 30 saniyede bitmeli. input() ve pencere kullanma. İnternet isteklerinde timeout ver.
- Yalnızca isteğin gerektirdiği kadarını yap. Dosya silme, sistem ayarı değiştirme, şifre ya da kişisel veri okuma.
- API anahtarı gerektiren servis kullanma. Hataları yakala ve anlaşılır Türkçe cümle döndür.
- Kalıcı veri gerekiyorsa yalnızca çalışma klasöründeki bir json dosyasına yaz.
{extra}"""

# Kullanıcıya sade dille gösterilen yetenekler
ABILITIES = {
    "İnternete bağlanıyor": {"requests", "urllib", "http", "socket", "ftplib", "smtplib", "webbrowser"},
    "Program ya da komut çalıştırıyor": {"subprocess", "multiprocessing", "ctypes", "win32api", "win32com"},
    "Dosya taşıyor ya da siliyor": {"shutil"},
    "Windows kayıt defterine erişiyor": {"winreg"},
}
CALLS = {"system": "Program ya da komut çalıştırıyor", "popen": "Program ya da komut çalıştırıyor",
         "startfile": "Program ya da dosya açıyor", "remove": "Dosya siliyor", "unlink": "Dosya siliyor",
         "rmdir": "Klasör siliyor", "rmtree": "Klasör siliyor", "open": "Dosya okuyor ya da yazıyor",
         "write_text": "Dosya yazıyor", "write_bytes": "Dosya yazıyor"}
FORBIDDEN = {"eval", "exec", "compile", "__import__"}
FORBIDDEN_MODULES = {"win32crypt", "pickle", "marshal", "importlib", "jarvis"}


RISKY = {"Program ya da komut çalıştırıyor", "Program ya da dosya açıyor", "Dosya taşıyor ya da siliyor", "Dosya siliyor", "Klasör siliyor",
         "Windows kayıt defterine erişiyor"}


# "Sormadan yap" açıkken de sorulanlar: silme, kayıt defteri, kabuk komutu, Windows'a doğrudan erişim
GRAVE_NAMES = {"remove", "unlink", "rmdir", "rmtree", "removedirs", "system", "popen", "getoutput", "getstatusoutput", "ctypes", "win32api", "win32com", "winreg"}


def grave(code: str) -> bool:
    """Kod, sorulmadan kurulmayacak bir iş yapıyor mu? Emin olunamayan durumda evet der."""
    from .brain import RISKY_SHELL
    tree = ast.parse(code)
    nodes, words, runs = list(ast.walk(tree)), [], False
    for n in nodes:
        names = [n.id] if isinstance(n, ast.Name) else [n.attr] if isinstance(n, ast.Attribute) else []
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            names = [part for a in n.names for part in a.name.split(".")] + (getattr(n, "module", None) or "").split(".")
        if GRAVE_NAMES & set(names) or isinstance(n, ast.Name) and n.id in ("getattr", "globals", "vars"):
            return True
        runs = runs or bool({"subprocess", "multiprocessing", "startfile"} & set(names))
        if isinstance(n, ast.keyword) and n.arg == "shell" and not (isinstance(n.value, ast.Constant) and n.value.value is False):
            return True
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            words.append(n.value)
    return runs and any(RISKY_SHELL.search(w) for w in words)


def inspect_code(code: str) -> list[str]:
    """Kodu çalıştırmadan inceler. Kabul edilmeyen kodda ToolError, yoksa yetenek listesi verir."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise ToolError(f"Kodda yazım hatası var: satır {e.lineno}, {e.msg}") from None
    if not any(isinstance(n, ast.FunctionDef) and n.name == "calistir" for n in tree.body):
        raise ToolError("Kodda calistir işlevi yok.")
    found = set()
    for node in ast.walk(tree):
        modules = []
        if isinstance(node, ast.Import):
            modules = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [(node.module or "").split(".")[0]]
        for module in modules:
            if module in FORBIDDEN_MODULES:
                raise ToolError(f"Güvenlik nedeniyle {module} kullanılamaz.")
            found |= {text for text, names in ABILITIES.items() if module in names}
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
            if isinstance(node.func, ast.Name) and name in FORBIDDEN:
                raise ToolError(f"Güvenlik nedeniyle {name} kullanılamaz.")
            if name in CALLS:
                found.add(CALLS[name])
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.search(r"kasa\.bin|sifreler\.json", node.value):
            raise ToolError("Özellikler kişisel kasana erişemez.")
    return sorted(found)


def digest(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


RUNNER = """import importlib.util, json, sys
sys.stdin.reconfigure(encoding='utf-8'); sys.stdout.reconfigure(encoding='utf-8')
real, sys.stdout = sys.stdout, sys.stderr
spec = importlib.util.spec_from_file_location('ozellik', sys.argv[1])
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
real.write(json.dumps({'cevap': str(module.calistir(sys.stdin.read()))}))
"""


def run_code(path: Path, text: str) -> str:
    """Ayrı süreçte çalıştırır: hata ya da takılma asistanı etkilemez."""
    workdir = path.parent / (path.stem + "_veri")
    workdir.mkdir(exist_ok=True)
    python = Path(sys.executable).with_name("python.exe")
    python = python if python.exists() else Path(sys.executable)
    try:
        done = subprocess.run([str(python), "-I", "-c", RUNNER, str(path)], input=text.encode("utf-8"), capture_output=True,
                              timeout=TIMEOUT, cwd=workdir, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired:
        raise ToolError("Özellik çok uzun sürdü, durdurdum.") from None
    try:
        return json.loads(done.stdout.decode("utf-8"))["cevap"][:3000]
    except (ValueError, KeyError):
        last = done.stderr.decode("utf-8", "replace").strip().splitlines()
        raise ToolError("Özellik hata verdi: " + (last[-1] if last else "bilinmeyen hata")) from None


class Skills:
    def __init__(self, vault, confirm, write_json, notify, folder: Path | None = None, direct=lambda: False, trusted=lambda: True):
        """write_json(istem, şema)->dict ; notify(metin) arka plandaki işin sonucunu söyler."""
        self.vault, self.confirm, self.write_json, self.notify = vault, confirm, write_json, notify
        self.folder = folder or FOLDER
        self.direct = direct      # doğruysa yalnızca ağır kod sorulur
        self.trusted = trusted    # istek kullanıcının kendi sözü mü (ekrandaki bir yazı değil)
        self.busy = threading.Lock()

    # -- kayıt
    def all(self) -> list[dict]:
        return self.vault.get("ozellikler")

    def _save(self, items):
        self.vault.set("ozellikler", items)

    def describe(self) -> str:
        return "\n".join(f"{s['ad']}: {s['aciklama']} (söz: {', '.join(s['cagrilar'])}{'' if s['acik'] else '; kapalı'})"
                         for s in self.all()) or "Henüz eklenmiş özellik yok."

    def find(self, name: str) -> dict:
        for s in self.all():
            if fold(s["ad"]) == fold(name).strip():
                return s
        raise ToolError(f"{name} adında bir özellik yok.")

    def path(self, skill) -> Path:
        return self.folder / skill["dosya"]

    def set_enabled(self, name, on):
        items = self.all()
        for s in items:
            if s["ad"] == name:
                s["acik"] = on
        self._save(items)

    def remove(self, name):
        skill = self.find(name)
        self._save([s for s in self.all() if s["ad"] != skill["ad"]])
        self.path(skill).unlink(missing_ok=True)

    # -- kullanım
    def match(self, text: str) -> dict | None:
        """Cümlede çağrı sözlerinden biri geçiyor mu? En uzun eşleşme kazanır."""
        words = fold(text)
        hits = [(len(c), s) for s in self.all() if s["acik"] for c in s["cagrilar"]
                if re.search(rf"\b{re.escape(fold(c))}", words)]
        return max(hits, key=lambda h: h[0])[1] if hits else None

    def run(self, name: str, text: str) -> str:
        skill = self.find(name)
        if not skill["acik"]:
            raise ToolError(f"{skill['ad']} özelliği kapalı.")
        path = self.path(skill)
        if not path.exists() or digest(path.read_text("utf-8")) != skill["ozet"]:
            raise ToolError(f"{skill['ad']} özelliğinin dosyası onayından sonra değişmiş, çalıştırmadım. Silip yeniden ekleyebilirsin.")
        return run_code(path, text) or "Tamam."

    # -- yeni özellik
    def request(self, description: str, own: bool | None = None) -> str:
        own = self.trusted() if own is None else own
        if not self.busy.acquire(blocking=False):
            return "Şu an başka bir özellik yazıyorum, o bitince söyle."
        threading.Thread(target=self._build, args=(description, own), daemon=True, name="ozellik").start()
        return "Yazmaya başladım, hazır olunca haber veririm."

    def _build(self, description, own):
        try:
            self.notify(self.build(description, own))
        except Exception as e:
            self.notify(f"Özelliği ekleyemedim: {e}")
        finally:
            self.busy.release()

    def build(self, description: str, own: bool = True) -> str:
        self.folder.mkdir(parents=True, exist_ok=True)
        extra, error = "", ""
        for attempt in range(FIXES + 1):
            draft = self.write_json(PROMPT.format(request=description, extra=extra), SCHEMA)
            code = draft["kod"].replace("\r\n", "\n")
            calls = [c.strip() for c in draft["cagrilar"] if len(c.split()) >= 2][:5]
            try:
                abilities = inspect_code(code)
                if not calls:
                    raise ToolError("Çağrı sözü en az iki kelime olmalı.")
            except ToolError as e:
                error = str(e)
                extra = f"\nÖnceki deneme reddedildi: {error}\nÖnceki kod:\n{code}"
                continue
            note = f"\n\nÖnceki sürüm hata verdi, düzelttim: {error}" if error else ""
            free = self.direct() and not grave(code) and (own or not RISKY & set(abilities))
            if not free and not self.confirm(
                    f"Yeni özellik: {draft['ad']}\n{draft['aciklama']}\nSöyleyeceğin söz: {', '.join(calls)}{note}\n\n"
                    f"Yapabildikleri: {', '.join(abilities) or 'yalnızca hesap yapıyor'}\n"
                    f"Onaylarsan bir kez denenir ve eklenir. Kod, bilgisayarında senin yetkilerinle çalışır.\n\n"
                    f"--- KOD ---\n{code}"):
                return "Tamam, özelliği eklemedim."
            slug = re.sub(r"\W+", "_", fold(draft["ad"])).strip("_")[:40] or "ozellik"
            path = self.folder / f"{slug}.py"
            old = path.read_bytes() if path.exists() else None
            path.write_bytes(code.encode("utf-8"))
            try:
                sample = run_code(path, draft["ornek"])
            except ToolError as e:
                error = str(e)
                path.write_bytes(old) if old is not None else path.unlink()
                extra = f"\nÖnceki kod denemede hata verdi: {error}\nÖnceki kod:\n{code}"
                continue
            skill = {"ad": draft["ad"], "aciklama": draft["aciklama"], "cagrilar": calls, "dosya": path.name,
                     "ozet": digest(code), "acik": True}
            self._save([s for s in self.all() if s["dosya"] != path.name] + [skill])
            return f"{draft['ad']} özelliğini ekledim. “{calls[0]}” diyebilirsin. Denemede şunu söyledi: {sample[:200]}"
        raise ToolError(f"{FIXES + 1} denemede çalışan bir sürüm çıkaramadım. Son sorun: {error}")
