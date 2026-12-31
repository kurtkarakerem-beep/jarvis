"""Dispatch: bilgisayardan, sesle ya da telefondan verilen işlerin panosu.

Araştırma ve yazı işleri arka planda, fareye dokunmadan, ikişer ikişer yürür; ekran işleri sıradaki görev yürütücüsüne gider.
Sonuçlar şifreli kasada durur. Yarım kalan arka plan işi Jarvis yeniden açılınca sürer; ekran işi kendiliğinden başlamaz.
"""
from __future__ import annotations

import re
import threading
import time
from pathlib import Path

from .tools import ToolError, fold

BACK = re.compile(r"\b(?:arastir|ozet|karsilastir|rapor|listele|liste (?:hazirla|yap|cikar)|plan|cevir|dogrula|kompozisyon|makale|hikaye|siir|metin|yazi hazirla|acikla|hazirla|incele|yaz\b|kontrol et|oner)")
DESK = re.compile(r"\b(?:tikla|kapat|ekran|paint|telefon|oyna|gonder|indir|pencere|spotify|youtube|chrome|excel|not defteri|klasor|dosya|kaydir|yukle|doldur|giris yap|satin al)|\b(?:ac|acip|fare|fareyle|word|word['’]?(?:e|de)|bas|tasi|sil)\b")
TOOLS = ("bilgi", "arastir", "haber_dogrula", "mesajlar", "takvim", "depremler")       # arka planda yalnız okuyan araçlar
STATES = {"bekliyor": "Sırada", "suruyor": "Sürüyor", "bitti": "Bitti", "olmadi": "Olmadı", "durdu": "Durduruldu"}
RULE = ("[Arka plan görevi. Fare, klavye ve ekran yok; yalnız elindeki okuma araçlarını kullan. Araştırma gerekiyorsa arastir aracını birkaç farklı aramayla kullan, bulduğunun kaynağını adıyla yaz, "
        "bulamadığını uydurma, açıkça söyle. İlk cümle sonucu özetlesin. Ardından istenen metnin tamamını düz yazıyla ver.] ")
WORKERS, KEEP, TRIES = 2, 40, 3


def split(text: str) -> list[str]:
    """"a; b; c" üç ayrı iştir."""
    return [" ".join(x.split())[:600] for x in re.split(r"[;\n]+", text) if len(x.strip()) > 3][:8]


def quiet(text: str) -> bool:
    """İş ekrana dokunmadan yapılabilir mi?"""
    said = fold(text)
    return bool(BACK.search(said)) and not DESK.search(said)


def first(text: str, limit=220) -> str:
    """Sesli söylenecek ilk cümle."""
    text = " ".join(text.split())
    cut = re.match(rf".{{20,{limit}}}?[.!?](?=\s|$)", text)
    return cut[0] if cut else text[:limit].rstrip(" ,;:") + ("…" if len(text) > limit else "")


class Side:
    """Arka plan işinin gördüğü Jarvis: kendi "ekrana bakıldı" bilgisi vardır, ön plandakini değiştirmez."""

    def __init__(self, core, words):
        self._core, self.looked, self.own_words, self.last_heard, self.brain = core, True, "", words, None

    def __getattr__(self, name):
        return getattr(self._core, name)


class Board:
    def __init__(self, vault, think, desk, reply, changed=lambda: None, private=lambda: False, folder=None):
        """think(iş, sürüyor mu) -> sonuç; desk(iş, söz) ekran işini sıraya koyar; reply(söz) sesli."""
        self.vault, self.think, self.desk, self.reply, self.changed, self.private = vault, think, desk, reply, changed, private
        self.folder = folder or Path.home() / "Documents" / "Jarvis"
        self.jobs: list[dict] = [dict(j) for j in vault.get("gorevler")]
        self._lock, self._gate, self._count = threading.RLock(), threading.Semaphore(WORKERS), max((j["no"] for j in self.jobs), default=0)

    def resume(self) -> None:
        """Açılışta: yarım kalan arka plan işleri baştan sürer, ekran işleri durdurulmuş sayılır."""
        for job in self.jobs:
            if job["durum"] in ("bekliyor", "suruyor"):
                job["durum"] = "bekliyor" if job["yer"] == "arka" else "durdu"
                if job["yer"] == "arka":
                    self._launch(job)

    # -- kayıt
    def _save(self):
        with self._lock:
            done = [j for j in self.jobs if j["durum"] not in ("bekliyor", "suruyor")]
            for old in done[:max(0, len(self.jobs) - KEEP)]:
                self.jobs.remove(old)
            self.vault.set("gorevler", [{k: v for k, v in j.items()} for j in self.jobs if not j.get("gizli")])
        self.changed()

    def _new(self, text, where) -> dict:
        with self._lock:
            self._count += 1
            job = {"no": self._count, "is": text, "yer": where, "durum": "bekliyor", "sonuc": "", "zaman": time.strftime("%d.%m %H:%M")}
            if self.private():
                job["gizli"] = True
            self.jobs.append(job)
        return job

    def forget_private(self):
        with self._lock:
            self.jobs = [j for j in self.jobs if not j.get("gizli")]
        self.changed()

    def rows(self) -> list[dict]:
        """Yeniden eskiye."""
        with self._lock:
            return [{**j, "is": j["is"].split("|")[0]} for j in reversed(self.jobs)]       # oyun görevinin iç alanları görünmesin

    # -- verme
    def add(self, text: str, words=None, back=None) -> str:
        """Bir ya da ";" ile ayrılmış birkaç iş. back: True ise ekrana dokunmadan yapılır."""
        wishes = split(text)
        if not wishes:
            return "Ne yapayım? İşi biraz daha açık söyle."
        behind = 0
        for wish in wishes:
            if quiet(wish) if back is None else back:
                behind += 1
                self._launch(self._new(wish, "arka"))
            else:
                self.desk(wish, words or wish)              # panoya control.Dispatch üzerinden düşer
        self._save()
        if len(wishes) > 1:
            return f"{len(wishes)} işi aldım" + (f", {behind} tanesi arka planda yürüyor." if behind else ", sırayla yapıyorum.")
        return "Aldım, arka planda yapıyorum. Bitince söylerim." if behind else "Aldım, yapıyorum."

    def _launch(self, job):
        threading.Thread(target=self._work, args=(job,), daemon=True, name="dispatch").start()

    def _work(self, job):
        alive = lambda: job["durum"] == "suruyor"
        with self._gate:
            if job["durum"] != "bekliyor":
                return
            job["durum"] = "suruyor"
            self._save()
            answer, good = "", False
            for turn in range(TRIES):
                try:
                    answer, good = self.think(RULE + job["is"], job, alive), True
                    break
                except Exception as e:
                    answer = str(e) if isinstance(e, ToolError) or type(e).__name__ == "BrainError" else "Bu işi bitiremedim."
                    print("Dispatch:", type(e).__name__)
                    if type(e).__name__ != "BrainError":
                        break
                    end = time.monotonic() + (min(90.0, max(20.0, getattr(e, "wait", 0.0))) if turn < TRIES - 1 else 0)
                    while alive() and time.monotonic() < end:       # Gemini yoğun: biraz bekleyip sürdür
                        time.sleep(.2)
                if not alive():
                    break
            if not alive():
                return
            job["sonuc"], job["durum"] = answer[:12000], "bitti" if good else "olmadi"
            if good and len(answer) > 500 and not job.get("gizli"):
                job["dosya"] = self._file(job, answer)
        self._save()
        self.reply(f"{first(job['is'], 60).rstrip('.')}: {first(answer)}" + (" Tamamı Dispatch'te." if good and len(answer) > 230 else ""))

    def _file(self, job, text) -> str:
        """Uzun sonuç Belgeler içindeki Jarvis klasörüne de yazılır."""
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            name = re.sub(r"[^\w -]", "", job["is"])[:50].strip() or "görev"
            path = next(p for p in (self.folder / f"{name}{x}.txt" for x in ("", *(f" ({n})" for n in range(2, 99)))) if not p.exists())
            path.write_text(f"{job['is']}\n\n{text}\n", "utf-8")
            return str(path)
        except (OSError, StopIteration):
            return ""

    # -- ekran işlerinin durumu (control.Dispatch bildirir)
    def desk_event(self, what: str, task: str = "", answer: str = "", good=True) -> None:
        with self._lock:
            mine = [j for j in self.jobs if j["yer"] == "masa" and j["durum"] in ("bekliyor", "suruyor")]
            if what == "ekle":
                self._new(task, "masa")
            elif what == "basla":
                job = next((j for j in mine if j["durum"] == "bekliyor" and j["is"] == task), None)
                if job:
                    job["durum"] = "suruyor"
            elif what == "bitti":
                job = next((j for j in mine if j["durum"] == "suruyor"), None)
                if job:
                    job["durum"], job["sonuc"] = "bitti" if good else "olmadi", answer[:2000]
            elif what == "dur":
                for job in mine:
                    job["durum"] = "durdu"
        self._save()

    # -- durdurma, silme
    def stop(self, number: int) -> str:
        """desk işiyse "masa" döner: onu görev yürütücüsü durdurur."""
        with self._lock:
            job = next((j for j in self.jobs if j["no"] == number and j["durum"] in ("bekliyor", "suruyor")), None)
            if job is None:
                return ""
            if job["yer"] == "masa":
                return "masa"
            job["durum"] = "durdu"
        self._save()
        return "arka"

    def stop_back(self) -> int:
        with self._lock:
            busy = [j for j in self.jobs if j["yer"] == "arka" and j["durum"] in ("bekliyor", "suruyor")]
            for job in busy:
                job["durum"] = "durdu"
        if busy:
            self._save()
        return len(busy)

    def remove(self, number: int) -> None:
        """Bitmiş işi panodan kaldırır; Belgeler'deki dosyasına dokunmaz."""
        with self._lock:
            self.jobs = [j for j in self.jobs if j["no"] != number or j["durum"] in ("bekliyor", "suruyor")]
        self._save()

    def describe(self) -> str:
        rows = self.rows()
        busy = [j["is"][:60] for j in rows if j["durum"] in ("bekliyor", "suruyor")]
        if busy:
            return f"{len(busy)} iş sürüyor: " + "; ".join(busy[:5]) + "."
        return f"Bekleyen görev yok. Son biten: {rows[0]['is'][:60]}." if rows else "Bekleyen görev yok."
