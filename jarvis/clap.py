"""İki kez el çırpmayı tanır: kısa, tiz, birden başlayıp hemen sönen iki ses. Ses kaydedilmez."""
from __future__ import annotations

import numpy as np

RATE, STEP = 16000, 80                   # 5 milisaniyelik parçalar


class Clap:
    LOUD, RISE, SHARP = .035, 7.0, .15    # en az güç, ortama göre sıçrama, tizlik (konuşmadaki ünlüler 0,1'in altındadır)
    FADE, LEFT = 24, .30                  # 120 ms sonra gücün en çok bu kadarı kalmalı
    GAP = (.16, .80)                      # iki çırpış arası saniye
    HUSH = 60                             # ilk çırpıştan önceki 300 ms sessiz olmalı

    def __init__(self):
        self.reset()

    def reset(self):
        self.floor, self.at, self.rest = .004, 0, np.zeros(0, np.float32)
        self.near = [0.0] * self.HUSH     # son parçaların gücü
        self.peak, self.since, self.first = 0.0, 0, None

    def feed(self, block) -> bool:
        """Ses parçasını alır; ikinci çırpış da sönünce True döner."""
        sound = np.concatenate([self.rest, block])
        count = len(sound) // STEP
        self.rest, done = sound[count * STEP:], False
        for piece in sound[:count * STEP].reshape(-1, STEP):
            self.at += 1
            done = self._step(float(np.sqrt(np.mean(piece ** 2))), piece) or done
        return done

    def _step(self, power, piece) -> bool:
        before, found = self.near[-6:], False
        if self.peak:
            self.since += 1
            if power > self.peak:
                if self.since > 4:                    # 20 ms sonra hâlâ yükseliyorsa çırpma değil
                    self.peak = 0.0
                    self.first = None
                else:
                    self.peak = power
            elif self.since >= self.FADE:
                found = self._heard() if max(before) < self.LEFT * self.peak else self._drop()
                self.peak = 0.0
        elif power > max(self.LOUD, self.RISE * self.floor) and power > 4 * sum(before[:4]) / 4:
            if float(np.mean(np.diff(piece) ** 2)) > self.SHARP * power ** 2:
                quiet = max(self.near[:-2]) < .25 * power
                self.peak, self.since, self.start = power, 0, self.at
                if self.first is None and not quiet:
                    self.peak = 0.0
            else:
                self._drop()
        if not self.peak:
            self.floor += (min(power, 3 * self.floor) - self.floor) * .02
            self.floor = max(.001, self.floor)
        self.near = [*self.near[1:], power]
        return found

    def _drop(self):
        self.first = None
        return False

    def _heard(self) -> bool:
        now, old = (self.start * STEP / RATE, self.peak), self.first
        self.first = now
        if old and self.GAP[0] <= now[0] - old[0] <= self.GAP[1] and 1 / 3.5 < now[1] / old[1] < 3.5:
            self.first = None
            return True
        return False
