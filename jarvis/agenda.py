"""Takvim ve anımsatıcılar. Bu bilgisayarda, şifreli kasada durur; vakti gelince sesli haber verir."""
from __future__ import annotations

import threading
from datetime import datetime, timedelta

from .tools import _DAYS, _MONTHS, ToolError, best_match


def when_text(when: datetime, now: datetime) -> str:
    days = (when.date() - now.date()).days
    day = {0: "bugün", 1: "yarın"}.get(days, f"{when.day} {_MONTHS[when.month - 1]} {_DAYS[when.weekday()]}")
    return f"{day} {when:%H:%M}"


class Agenda:
    def __init__(self, vault, on_due, clock=datetime.now, run=True):
        self.vault, self.on_due, self.clock = vault, on_due, clock
        self._lock = threading.Lock()
        self._stop = threading.Event()
        if run:
            threading.Thread(target=self._watch, daemon=True, name="takvim").start()

    def add(self, title: str, when: str, early: int = 0) -> str:
        title = " ".join(title.split())[:120]
        try:
            at = datetime.fromisoformat(when.strip())
            if at.tzinfo:       # "…Z" ya da "+03:00" ile gelirse yerel saate çevir
                at = at.astimezone().replace(tzinfo=None)
        except ValueError:
            raise ToolError("Tarihi anlayamadım. 2026-12-28T14:00 biçiminde olmalı.") from None
        now = self.clock()
        if not title:
            raise ToolError("Etkinliğin adı boş olamaz.")
        if at < now - timedelta(minutes=1):
            raise ToolError("Bu zaman geçmişte kalıyor.")
        with self._lock:
            items = [i for i in self.vault.get("takvim") if datetime.fromisoformat(i["zaman"]) > now - timedelta(days=30)]
            items.append({"ad": title, "zaman": at.isoformat(timespec="minutes"), "erken": max(0, int(early)), "soylendi": False})
            self.vault.set("takvim", sorted(items, key=lambda i: i["zaman"]))
        return f"{title}, {when_text(at, now)} için eklendi."

    def upcoming(self, days: int | None = None) -> list[tuple[datetime, str]]:
        now = self.clock()
        items = [(datetime.fromisoformat(i["zaman"]), i["ad"]) for i in self.vault.get("takvim")]
        end = None if days is None else (now + timedelta(days=days)).date()
        return [(t, n) for t, n in items if t >= now - timedelta(minutes=1) and (end is None or t.date() <= end)]

    def describe(self, period: str = "hepsi") -> str:
        now = self.clock()
        days = {"bugun": 0, "bugün": 0, "yarin": 1, "yarın": 1, "hafta": 7}.get(period)
        items = self.upcoming(days)
        if period in ("yarin", "yarın"):
            items = [i for i in items if i[0].date() == (now + timedelta(days=1)).date()]
        if not items:
            return "Takvimde bir şey yok."
        return ". ".join(f"{when_text(t, now)}: {n}" for t, n in items[:12]) + "."

    def remove(self, title: str) -> str:
        with self._lock:
            items = self.vault.get("takvim")
            coming = {i["ad"]: i for i in reversed(items) if datetime.fromisoformat(i["zaman"]) >= self.clock()}
            match = best_match(title, list(coming))
            if not match:
                raise ToolError(f"Takvimde {title} bulamadım.")
            items.remove(coming[match])
            self.vault.set("takvim", items)
        return f"{match} takvimden silindi."

    def check(self) -> None:
        """Vakti gelenleri bir kez söyler."""
        now, due, changed = self.clock(), [], False
        with self._lock:
            items = self.vault.get("takvim")
            for i in items:
                at = datetime.fromisoformat(i["zaman"])
                if not i["soylendi"] and now >= at - timedelta(minutes=i["erken"]):
                    i["soylendi"] = changed = True
                    if now - at < timedelta(hours=12):  # uygulama kapalıyken kaçanlar da söylensin
                        due.append((at, i["ad"]))
            if changed:
                self.vault.set("takvim", items)
        for at, title in due:
            late = now - at > timedelta(minutes=2)
            self.on_due(f"{'Sen yokken vakti geçti' if late else 'Hatırlatma'}: {title}, {when_text(at, now)}.")

    def _watch(self):
        while not self._stop.wait(10):
            try:
                self.check()
            except Exception as e:
                print("Takvim denetlenemedi:", e)

    def stop(self):
        self._stop.set()
