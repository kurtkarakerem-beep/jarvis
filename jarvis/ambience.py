"""Hafif arka ses. Hazır müzik değil: birkaç saf tonun ağır ağır karışması, burada hesaplanır; telifi yoktur."""
from __future__ import annotations

import math
import threading
import time

import numpy as np
import sounddevice as sd

RATE, LONG = 24000, 32       # saniyelik döngü


def compose(seed=7) -> np.ndarray:
    """Döngüye tam oturan (başı sonuna eklenen) sakin ses, -1..1, iki kanal."""
    n = RATE * LONG
    t, rng = np.arange(n) / RATE, np.random.default_rng(seed)
    out = np.zeros((n, 2))
    whole = lambda f: round(f * LONG) / LONG              # döngüde tam sayıda titreşsin: ekleme yeri duyulmaz
    for base, power in ((55.0, .30), (82.41, .22), (110.0, .20), (164.81, .11), (220.0, .07), (329.63, .035), (493.88, .018)):
        for side in (0, 1):
            slow, phase = rng.integers(1, 4) / LONG, rng.uniform(0, math.tau, 3)
            swell = .55 + .45 * np.sin(math.tau * slow * t + phase[0])
            out[:, side] += power * swell * (np.sin(math.tau * whole(base * (1 + .0016 * (side * 2 - 1))) * t + phase[1]) + .25 * np.sin(math.tau * whole(base * 2) * t + phase[2]))
    hush = np.fft.rfft(rng.normal(size=(n, 2)), axis=0)     # çok hafif rüzgâr
    f = np.fft.rfftfreq(n, 1 / RATE)[:, None]
    wind = np.fft.irfft(hush * np.exp(-((np.log(f + 1) - np.log(420)) / .55) ** 2), n, axis=0)
    out += .10 * wind / np.abs(wind).max() * (.6 + .4 * np.sin(math.tau * 2 / LONG * t))[:, None]
    return (out / np.abs(out).max() * .9).astype(np.float32)


class Ambience:
    """wanted() -> 0-1 ses gücü. Jarvis konuşurken ve kullanıcı konuşurken geri çekilir."""

    def __init__(self, wanted, quiet=lambda: False, on_level=lambda level: None):
        self.wanted, self.quiet, self.on_level = wanted, quiet, on_level
        self._stop, self._thread, self.gain, self.at, self.loop = threading.Event(), None, 0.0, 0, None

    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name="arka-ses")
            self._thread.start()

    def stop(self):
        self._stop.set()

    def block(self, n) -> np.ndarray:
        """Sıradaki n örnek; güç yumuşak değişir, çıt sesi olmaz."""
        goal = max(0.0, min(1.0, self.wanted())) * .10 * (.25 if self.quiet() else 1)
        after = self.gain + (goal - self.gain) * .06
        spots = (self.at + np.arange(n)) % len(self.loop)
        out = self.loop[spots] * np.linspace(self.gain, after, n, dtype=np.float32)[:, None]
        self.at, self.gain = (self.at + n) % len(self.loop), after
        return out

    def _run(self):
        while not self._stop.is_set():
            if self.wanted() <= 0:
                self.on_level(0.0)
                self._stop.wait(.5)
                continue
            try:
                self.loop = compose() if self.loop is None else self.loop
                with sd.OutputStream(samplerate=RATE, channels=2, dtype="float32", latency="high") as out:
                    while not self._stop.is_set() and (self.wanted() > 0 or self.gain > .0004):
                        part = self.block(RATE // 10)
                        self.on_level(float(np.sqrt(np.mean(part ** 2))))
                        out.write(np.ascontiguousarray(part))
            except Exception as e:
                print("Arka ses çalınamadı:", type(e).__name__, str(e)[:100])
                self._stop.wait(8)
            self.gain = 0.0


class Ducker:
    """Video çalarken kullanıcı konuşmaya başlıyor gibiyse öteki programları birkaç saniye kısar; böylece Jarvis duyar.

    Yanlış kuşkuda (kimse söze girmediyse) bir süre denemez, video durduk yere kısılıp durmaz.
    """
    SHARE, HOLD, REST = .25, 3.5, (12, 40, 120)

    def __init__(self, sessions=None, clock=time.monotonic):
        self.sessions, self.clock = sessions or self._others, clock
        self.until, self.wait_until, self.misses, self.before, self.good = 0.0, 0.0, 0, [], False
        self._lock, self._wake = threading.Lock(), threading.Event()
        self._thread = None

    @staticmethod
    def _others():
        import os

        import comtypes
        from pycaw.pycaw import AudioUtilities
        comtypes.CoInitialize()
        return [s.SimpleAudioVolume for s in AudioUtilities.GetAllSessions() if s.ProcessId and s.ProcessId != os.getpid() and s.State == 1]

    def maybe(self):
        """Echo: bu ses videonun üstüne binmiş bir insan sesi olabilir."""
        if self.clock() >= self.wait_until:
            self.until = self.clock() + self.HOLD
            self._start()

    def sure(self):
        """Kullanıcı gerçekten söze girdi."""
        self.good, self.misses = True, 0
        self.until = self.clock() + self.HOLD
        self._start()

    def _start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name="video-kis")
            self._thread.start()
        self._wake.set()

    def _run(self):
        while True:
            self._wake.wait()
            self._wake.clear()
            try:
                self.down()
                while self.clock() < self.until:
                    time.sleep(.1)
            except Exception as e:
                print("Video kısılamadı:", type(e).__name__, str(e)[:100])
            finally:
                self.up()

    def down(self):
        with self._lock:
            if not self.before:
                for volume in self.sessions():
                    level = volume.GetMasterVolume()
                    if level > .02:
                        self.before.append((volume, level))
                        volume.SetMasterVolume(level * self.SHARE, None)

    def up(self):
        with self._lock:
            for volume, level in self.before:
                try:
                    if abs(volume.GetMasterVolume() - level * self.SHARE) < .02:       # arada kullanıcı kendisi değiştirdiyse dokunma
                        volume.SetMasterVolume(level, None)
                except Exception as e:
                    print("Ses geri açılamadı:", type(e).__name__)
            self.before = []
        if not self.good:
            self.wait_until = self.clock() + self.REST[min(self.misses, len(self.REST) - 1)]
            self.misses += 1
        self.good = False
