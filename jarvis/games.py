"""Küçük oyunlar: bilmece, sayı tahmini, yazı tura, zar, şaka. İnternetsiz çalışır."""
from __future__ import annotations

import random
import re
import time

from .tools import fold

RIDDLES = (("Dal üstünde kilitli sandık.", "ceviz"), ("Çarşıdan aldım bir tane, eve geldim bin tane.", "nar"),
           ("Bir küçücük fıçıcık, içi dolu turşucuk.", "limon"), ("Gökte açık pencere, kalaylı bir tencere.", "ay"),
           ("Elsiz ayaksız kapı açar.", "rüzgar"), ("Sarıdır sarkar, düşerim diye korkar.", "ayva"),
           ("Ateşe girer yanmaz, suya girer ıslanmaz.", "gölge"), ("Dört ayağı var ama yürüyemez.", "masa"),
           ("Ben giderim o gider, içimde tık tık eder.", "kalp"), ("Suda doğar, suyu görünce ölür.", "tuz"),
           ("Senindir ama başkaları senden çok kullanır.", "adın"))
JOKES = ("Bilgisayar neden üşümüş? Pencereleri açık kalmış.", "Matematik kitabı neden üzgünmüş? Çok problemi varmış.",
         "Klavye neden hiç uyumamış? İki tane Shift'i varmış.", "Programcı neden gözlük takar? C'yi göremediği için.")
STARTS = re.compile(r"^(bana )?(bir )?(bilmece|saka|fikra)( daha)?( sor| yap| anlat| soyle)?$|^(hadi )?(sayi tahmin\w*( oyunu)?|tahmin oyunu)( oyna\w*| baslat)?$")
GIVE_UP = re.compile(r"^(pes( ettim)?|bilmiyorum|bilemedim|cevap( ne| nedir)?|cevabi( ne| soyle)?|soyle)$")


class Games:
    PATIENCE = 180      # saniye; bu kadar sonra soru unutulur, kısa sözler yine komut sayılır

    def __init__(self):
        self.riddle = self.secret = self.last = None
        self.tries, self.until = 0, 0.0

    def _wait(self):
        self.until = time.monotonic() + self.PATIENCE

    @property
    def number(self) -> bool:
        return self.secret is not None and time.monotonic() < self.until

    def start(self, text: str) -> str:
        words = fold(text)
        if "tahmin" in words:
            self.riddle, self.secret, self.tries = None, random.randint(1, 100), 0
            self._wait()
            return "1 ile 100 arasında bir sayı tuttum. Tahminin?"
        if "bilmece" in words:
            self.secret = None
            self.riddle = self.last = random.choice([r for r in RIDDLES if r is not self.last])
            self._wait()
            return self.riddle[0] + " Sence nedir? Bulamazsan pes de."
        return random.choice(JOKES)

    def reply(self, text: str) -> str | None:
        """Bekleyen oyuna verilen cevap; oyunla ilgisi yoksa None."""
        words = re.findall(r"\w+", fold(text))
        if time.monotonic() >= self.until or not words or len(words) > 3 or "?" in text:
            return None
        if self.secret is not None:
            if GIVE_UP.match(" ".join(words)):
                secret, self.secret = self.secret, None
                return f"Tuttuğum sayı {secret}."
            if len(words) > 1 or not words[0].isdigit():
                return None
            guess = int(words[0])
            self.tries += 1
            self._wait()
            if guess == self.secret:
                self.secret = None
                return f"Bildin, {self.tries} denemede!"
            return "Daha büyük." if guess < self.secret else "Daha küçük."
        if self.riddle:
            answer = self.riddle[1]
            right = fold(answer)
            if any(w == right or len(right) > 3 and w.startswith(right) for w in words):
                self.riddle = None
                return f"Bildin! Cevap {answer}."
            if GIVE_UP.match(" ".join(words)):
                self.riddle = None
                return f"Cevap: {answer}."
            if len(words) <= 2:
                self._wait()
                return "Değil. Bir daha dene ya da pes de."
        return None


def coin() -> str:
    return random.choice(("Yazı", "Tura")) + " geldi."


def dice(count: int = 1) -> str:
    rolls = [random.randint(1, 6) for _ in range(count)]
    return "Zar: " + (str(rolls[0]) if count == 1 else f"{' ve '.join(map(str, rolls))}, toplam {sum(rolls)}") + "."
