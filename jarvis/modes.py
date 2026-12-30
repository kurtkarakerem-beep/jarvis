"""Modlar: tek sözle birkaç hazır komut birden. Kullanıcı kendi modunu da ekleyebilir."""
from __future__ import annotations

import re

from . import tools
from .tools import ToolError, fold

READY = {
    "ders": ["sesi 20 yap", "40 dakika sonra mola zamanı, biraz kalk dolaş"],
    "oyun": ["sesi 60 yap", "el kontrolünü kapat", "mikrofonu kapat"],
    "film": ["sesi 50 yap", "parlaklığı 45 yap"],
    "gece": ["sesi 15 yap", "parlaklığı 20 yap"],
}
# Bir modun içine konamayacaklar: başka mod, kapatma, yazı yazma, tuşa basma, özellik ekleme
FORBIDDEN = re.compile(r"\bmod(u|una|unu|lar)?\b|bilgisayari|pcyi|yeniden baslat|uyut|^(sunu )?yaz\b| bas$|ozellik|toplanti|foto|kendini|masaustunu|\bnot\b|bilmece|tahmin")


class Modes:
    def __init__(self, vault, router):
        self.vault, self.router = vault, router
        self.before = None      # mod açılmadan önceki (ses, parlaklık)

    def all(self) -> dict:
        return {**READY, **self.vault.get("modlar")}

    def _key(self, name: str) -> str:
        return re.sub(r"\s+mod\w*$", "", fold(name).strip(" .,:"))

    def _find(self, name: str) -> str | None:
        key = self._key(name)
        return next((k for k in self.all() if fold(k) == key), None)

    def describe(self) -> str:
        return "Modların: " + ", ".join(self.all()) + ". Eski haline dönmek için normal mod de."

    def save(self, name: str, steps: str) -> str:
        name = re.sub(r"\s+mod\w*$", "", " ".join(name.split()), flags=re.I).strip(" .,:").lower()[:30]
        parts = [self.router._tidy(x) for x in re.split(r"[,;\n]|\s+ve\s+", steps)]
        parts = [x for x in parts if x][:10]
        if not name or not parts:
            raise ToolError("Şöyle söyle: çizim modu ekle: sesi 20 yap, Paint'i aç.")
        if self._key(name) in ("normal", "savas", "ozel"):
            raise ToolError("Bu ad kullanımda, başka bir ad seç.")
        for part in parts:
            if FORBIDDEN.search(fold(part)) or not self.router._match(part):
                raise ToolError(f"Moda ekleyemediğim adım: {part}. Hazır komutlardan seç: ses, parlaklık, uygulama ya da site açma, hatırlatma gibi.")
        own = {k: v for k, v in self.vault.get("modlar").items() if fold(k) != fold(name)}
        self.vault.set("modlar", {**own, name: parts})
        return f"{name.capitalize()} modu hazır. {name.capitalize()} modunu aç demen yeter."

    def remove(self, name: str) -> str | None:
        own = self.vault.get("modlar")
        key = next((k for k in own if fold(k) == self._key(name)), None)
        if key is None:
            return "Hazır modlar silinmez." if self._find(name) else None
        del own[key]
        self.vault.set("modlar", own)
        return f"{key.capitalize()} modunu sildim."

    def _now(self):
        values = []
        for read in (tools.get_volume, tools.get_brightness):
            try:
                values.append(read())
            except Exception:       # harici ekranda parlaklık okunamaz
                values.append(None)
        return tuple(values)

    def run(self, name: str) -> str | None:
        """Modu açar. Böyle bir mod yoksa None: söz başka bir şey demek olabilir."""
        key = self._find(name)
        if key is None:
            return None
        if self.before is None:
            self.before = self._now()
        failed = []
        for step in self.all()[key]:
            try:
                if self.router._run_one(step) is None:
                    failed.append(step)
            except Exception:       # ses aygıtı yok, ekran desteklemiyor…
                failed.append(step)
        return f"{key.capitalize()} modu açık." + (f" Şunu yapamadım: {', '.join(failed)}." if failed else "")

    def normal(self) -> str:
        if self.before is None:
            return "Zaten normal moddayız."
        (volume, light), self.before = self.before, None
        for value, write in ((volume, tools.set_volume), (light, tools.set_brightness)):
            if value is not None:
                try:
                    write(value)
                except Exception:
                    pass
        return "Normal moda döndüm, ses ve parlaklık eski halinde."
