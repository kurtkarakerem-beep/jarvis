"""Toplantı masası: üç karakter sırayla konuşur; kullanıcı söze girince susar, onu dinler ve sözüne cevap verip devam ederler."""
from __future__ import annotations

import re
import threading
import time

from . import persona
from .brain import BrainError
from .tools import fold

END = re.compile(r"^((tamam|jarvis|artik),? )*(toplanti(yi)? (bitir(in)?|kapat(in)?|bitti|sonlandir(in)?|yeter)|dur(un)?|sus(un)?|sessiz ol(un)?|yeter|bu kadar)( jarvis| artik)?$")


class Meeting:
    WAIT = 7.0      # saniye; söz kesilip bir şey denmezse kaldıkları yerden sürdürürler

    def __init__(self, write_json, user, perform, quiet, busy, tell):
        """perform(replikler, alive, on_line(i), on_done(bitti)); quiet(): sesleri sustur; busy(): biri konuşuyor mu; tell(metin)."""
        self.write_json, self.user, self.perform, self.quiet, self.busy, self.tell = write_json, user, perform, quiet, busy, tell
        self.fail = lambda error: self.tell(str(error))
        self.topic = None
        self.said: list = []
        self._lines, self._at, self._turn = [], -1, 0
        self._lock = threading.RLock()

    @property
    def active(self) -> bool:
        return self.topic is not None

    def start(self, topic: str) -> None:
        with self._lock:
            self.topic, self.said, self._lines, self._at = topic, [], [], -1
            turn = self._next()
        self._ask(turn, persona.MEETING.format(user=self.user(), topic=topic))

    def end(self) -> None:
        with self._lock:
            self.topic = None
            self._next()

    def cut(self) -> None:
        """Kullanıcı söze girdi. Bir şey demezse yarım kalan replikten devam edilir."""
        with self._lock:
            if not self.active:
                return
            turn, left = self._next(), self._remember()
        if left:
            threading.Thread(target=self._wait, args=(turn, left), daemon=True, name="toplanti-bekle").start()
        else:       # replikler daha yazılırken söze girildi: konu aynı, baştan sor
            self._ask(turn, persona.MEETING.format(user=self.user(), topic=self.topic))

    def say(self, text: str) -> None:
        """Kullanıcının toplantıdaki sözü."""
        self.quiet()
        if END.match(fold(text).strip(" .,!?")):
            self.end()
            self.tell("Toplantıyı bitirdim.")
            return
        with self._lock:
            turn = self._next()
            self._remember()
            self.said.append((self.user(), text))
            talk = "\n".join(f"{persona.ALL[w].name if w in persona.ALL else w}: {t}" for w, t in self.said[-24:])
            prompt = persona.MEETING_MORE.format(user=self.user(), topic=self.topic, talk=talk)
        self._ask(turn, prompt)

    # -- iç işleyiş
    def _next(self) -> int:
        self._turn += 1
        return self._turn

    def _remember(self) -> list:
        """Söylenenleri tutanağa geçirir, yarım kalanla birlikte söylenmemişleri verir."""
        spoken, left = self._lines[:max(self._at, 0)], self._lines[max(self._at, 0):]
        self.said += spoken
        self._lines, self._at = [], -1
        return left

    def _ask(self, turn, prompt):
        def work():
            try:
                data = self.write_json(prompt, persona.MEETING_SCHEMA)
                lines = [(x["kim"], x["soz"]) for x in data["replikler"] if x.get("kim") in persona.ALL and x.get("soz")][:10]
                if not lines:
                    raise BrainError("Toplantıyı kuramadım, tekrar dener misin?")
            except Exception as e:
                if turn == self._turn:
                    self.end()
                    self.fail(e if isinstance(e, BrainError) else BrainError("Toplantıyı kuramadım, tekrar dener misin?"))
                return
            self._play(turn, lines)
        threading.Thread(target=work, daemon=True, name="toplanti").start()

    def _play(self, turn, lines):
        with self._lock:
            if turn != self._turn:
                return
            self._lines, self._at = lines, -1

        def on_line(i):
            if turn == self._turn:
                self._at = i

        def on_done(finished):
            if finished and turn == self._turn:
                self.end()
        self.perform(lines, lambda: turn == self._turn, on_line, on_done)

    def _wait(self, turn, left):
        quiet_since = time.monotonic()
        while turn == self._turn:
            if self.busy():
                quiet_since = time.monotonic()
            elif time.monotonic() - quiet_since >= self.WAIT:
                self._play(turn, left)
                return
            time.sleep(min(0.2, self.WAIT / 4))
