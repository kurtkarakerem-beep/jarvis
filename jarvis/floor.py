"""Söz sırası: aynı anda tek ses. Kullanıcı konuşunca sözü o alır.

Floor bütün sesleri sıraya koyar. Echo, hoparlörden çalınan sesi bildiği için mikrofona geri dönen yankıyı kullanıcının sesinden ayırır.
Canceller çalınan sesi mikrofondan çıkarır; geriye kullanıcının sesi kalır.
Gate buna göre mikrofonu açıp kapatır: video, reklam ve asistanın kendi sesi geçmez, kullanıcının sesi geçer.
"""
from __future__ import annotations

import collections
import threading
import time

import numpy as np

EDGES = (250, 450, 700, 1000, 1400, 1900, 2500, 3200, 4000)


class Floor:
    """Konuşmak isteyen önce sözü alır; başkası konuşuyorsa bekler."""

    def __init__(self):
        self._turn, self.owner = threading.Condition(), None

    def take(self, who, alive=lambda: True) -> bool:
        """Söz boşalana kadar bekler. alive() yanlış olursa vazgeçer."""
        with self._turn:
            while self.owner not in (None, who):
                if not alive():
                    return False
                self._turn.wait(0.1)
            if not alive():
                return False
            self.owner = who
            return True

    def leave(self, who) -> None:
        with self._turn:
            if self.owner == who:
                self.owner = None
                self._turn.notify_all()


def bands(x: np.ndarray, rate: int) -> np.ndarray:
    """Konuşma aralığındaki sekiz bandın düzeyi."""
    power = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    spots = np.searchsorted(np.fft.rfftfreq(len(x), 1 / rate), EDGES)
    return np.sqrt(np.array([power[a:max(b, a + 1)].sum() for a, b in zip(spots, spots[1:])])) / len(x)


class Reference:
    """Bilgisayarın çaldığı ses, 16 kHz'de ve kesintisiz bir zaman çizgisinde; yalnız son dört saniye, yalnız bellekte."""
    RATE, KEEP = 16000, 64000

    def __init__(self):
        self.sound, self.end, self.began = np.zeros(self.KEEP, np.float32), 0, None
        self._rest, self._rate, self._lock = np.zeros(0, np.float32), 0, threading.Lock()

    def place(self, now: float) -> int:
        """Şu anın çizgideki yeri."""
        return 0 if self.began is None else int((now - self.began) * self.RATE)

    def add(self, x: np.ndarray, rate: int, now: float) -> None:
        with self._lock:
            if self.began is None:
                self.began = now
            if rate != self._rate:
                self._rate, self._rest = rate, np.zeros(0, np.float32)
                wide = max(1.0, rate / self.RATE)
                half = int(24 * wide)
                self._kernel = (np.sinc(np.arange(-half, half + 1) / wide) * np.hamming(2 * half + 1) / wide).astype(np.float32)
                self._spot = 0.0
            line = np.concatenate([self._rest, x])
            size = len(self._kernel)
            if len(line) < size + 2:
                self._rest = line
                return
            smooth = np.convolve(line, self._kernel, "valid")
            spots = np.arange(self._spot, len(smooth) - 1, rate / self.RATE)
            fresh = np.interp(spots, np.arange(len(smooth)), smooth).astype(np.float32)
            after = (spots[-1] if len(spots) else self._spot - rate / self.RATE) + rate / self.RATE
            used = min(int(after), len(smooth) - 1)
            self._rest, self._spot = line[used:], after - used
            gap = self.place(now) - self.end - len(fresh)
            if gap > 2400:       # hiçbir şey çalmıyordu: arası sessizlik
                self._push(np.zeros(min(gap, self.KEEP), np.float32))
                self.end = self.place(now) - len(fresh)
            self._push(fresh)

    def _push(self, x):
        x = x[-self.KEEP:]
        self.sound = np.concatenate([self.sound[len(x):], x])
        self.end += len(x)

    def cut(self, start: int, count: int) -> np.ndarray:
        """Çizginin bir parçası; henüz gelmeyen ya da unutulan yer sessizdir."""
        out = np.zeros(count, np.float32)
        with self._lock:
            first = self.end - self.KEEP
            a, b = max(start, first), min(start + count, self.end)
            if b > a:
                out[a - start:b - start] = self.sound[a - first:b - first]
        return out


class Canceller:
    """Hoparlörden çıkıp odada yankılanarak mikrofona dönen sesi öğrenir ve mikrofondan çıkarır (uyarlamalı süzgeç).

    Gerçek hoparlörle ölçüldü: video yaklaşık 20 dB azalır. Kullanıcı konuşurken öğrenme yavaşlar ki onun sesi silinmesin.
    """
    STEP, PARTS, EARLY, WAIT = 160, 14, 80, 480      # örnek; süzgeç 140 ms uzunluğunda; beklenen gecikmeden önceki pay; çalınan ses bazen geç ulaşır, o kadar beklenir
    SPAN, FAR, NEAR = 32000, 9600, 4800   # gecikme son iki saniyeden bulunur; en çok 600 ms geç, 300 ms erken

    def __init__(self, reference: Reference, clock):
        self.reference, self.clock = reference, clock
        self.mic, self.end = np.zeros(self.SPAN, np.float32), 0
        self.lag, self._tried, self._fresh = None, 0.0, 0
        self._reset()

    def _reset(self):
        bins = self.STEP + 1
        self.weights, self.past = np.zeros((self.PARTS, bins), complex), np.zeros((self.PARTS, bins), complex)
        self._old, self._power = np.zeros(self.STEP), np.full(bins, 1e-3)
        self._echo_power, self._rest_power = np.zeros(bins), np.full(bins, 1e-9)
        self.before = self.after = 0.0
        self._worse, self.works = 0, False      # works: çalınan sesin çoğu (en az 6 dB) çıkarılabiliyor

    def _align(self):
        """Çalınan ses mikrofona kaç örnek sonra geliyor?"""
        size, n = self.SPAN + self.FAR + self.NEAR, 1 << 16
        played = self.reference.cut(self.end - self.SPAN - self.FAR, size)
        if np.abs(played).max() < 1e-4:
            return
        cross = np.fft.rfft(self.mic, n) * np.conj(np.fft.rfft(played, n))
        fit = np.abs(np.fft.irfft(cross / (np.abs(cross) + 1e-9), n))
        spots = np.arange(-self.FAR - self.NEAR, 1)      # mikrofondaki yer - çalınandaki yer
        best = int(np.argmax(fit[spots]))
        if fit[spots][best] < 14 * fit[spots].mean():
            return
        lag = int(spots[best]) + self.FAR
        if self.lag is None or abs(lag - self.lag) > 40:
            self.lag = lag
            self._reset()

    def __call__(self, x: np.ndarray, quiet=False) -> np.ndarray:
        """quiet: şu an hiçbir şey çalmıyor; yalnızca zaman çizgisi ilerler, yoksa kısa aralarda kayar."""
        x, now = np.asarray(x, np.float32), self.clock()
        place = self.reference.place(now)
        if abs(place - self.end - len(x)) > 2400:       # mikrofon arada dinlenmedi
            self.end = place - len(x)
            self._fresh = 0
        self.mic, self.end = np.concatenate([self.mic, x])[-self.SPAN:], self.end + len(x)
        if quiet:
            self._old[:], self.past[:] = 0, 0
            return x
        self._fresh += len(x)
        if self.before < 2 * self.after + 1e-9 and self._fresh >= 16000 and now - self._tried > 0.5:
            self._tried = now
            self._align()
        if self.lag is None or len(x) % self.STEP:
            return x
        x = self.mic[-len(x) - self.WAIT:-self.WAIT]
        played = self.reference.cut(self.end - self.WAIT - len(x) - self.lag + self.EARLY, len(x))
        return np.concatenate([self._step(x[i:i + self.STEP], played[i:i + self.STEP]) for i in range(0, len(x), self.STEP)])

    def _step(self, mic, played):
        n = self.STEP
        self.past = np.roll(self.past, 1, 0)
        self.past[0] = np.fft.rfft(np.concatenate([self._old, played]))
        self._old = played
        echo = np.fft.irfft((self.weights * self.past).sum(0))[n:]
        rest = mic - echo
        wrong = np.fft.rfft(np.concatenate([np.zeros(n), rest]))
        self._power = .9 * self._power + .1 * (np.abs(self.past) ** 2).sum(0)
        self._echo_power = .8 * self._echo_power + .2 * np.abs(np.fft.rfft(np.concatenate([np.zeros(n), echo]))) ** 2
        self._rest_power = .8 * self._rest_power + .2 * np.abs(wrong) ** 2
        a, b = float(mic @ mic), float(rest @ rest)
        if float(played @ played) / n > 1e-7:
            self.before, self.after = .99 * self.before + .01 * a, .99 * self.after + .01 * min(b, 4 * a)
            self.works = self.works or self.before > 4 * self.after + 1e-9     # kullanıcı konuşunca oran düşer, bu bozulma değildir
        # kalan ses yankıdan güçlüyse o kullanıcıdır: öğrenmeyi yavaşlat
        pace = .4 * (np.clip(self._echo_power / (self._rest_power + 1e-12), .03, 1) if self.works else 1.0)
        change = np.fft.irfft(pace * np.conj(self.past) * wrong / (self._power + 1e-2), axis=1)
        change[:, n:] = 0
        self.weights += np.fft.rfft(change, axis=1)
        self._worse = self._worse + 1 if b > 1.5 * a else max(0, self._worse - 2)
        if self._worse > 60:        # hoparlör değişti: eski süzgeç işe yaramıyor
            self.lag = None
            self._reset()
        return (rest if b < a else mic).astype(np.float32)


class Echo:
    """Hoparlörden ses gelirken (asistan, video, müzik) kullanıcı konuşuyor mu?

    Hoparlörün mikrofona ne kadar sızdığını sürekli ölçer (kulaklıkta sıfıra yakındır). Ses bu sızıntıyı birkaç bantta belirgin aşar ve
    üçte bir saniye sürerse kullanıcı konuşuyordur. Tek bir öksürük ya da tıkırtı sözü kesmez.
    """
    # Gerçek hoparlör ve mikrofonla ölçülüp seçildi: videodan hiç sızmadı, normal konuşma yakalandı.
    LEARN, OVER, NEED, WINDOW, REACH = 1.2, 2.6, 0.29, 0.6, 0.7    # saniye; kat; saniye; saniye; yankının gecikebileceği süre
    FADE, DELAY = 0.15, 0.06      # saniye; yankı bu hızla söner, bu kadar gecikme sönmeden sayılır
    FLOOR, MIN_BANDS = 0.0005, 3
    # Canceller çalışırken çok az ses sızar: kısık konuşma da duyulsun diye daha duyarlı (kat, saniye, taban, en son kaç parçadan öğrenilir).
    CLEAN = 1.6, 0.19, 0.0002, 80
    LAGS = np.arange(0, 0.41, 0.05)     # Bluetooth hoparlör sesi geç çalar; gecikme ölçülür
    AUDIBLE = 0.0004     # bundan kısık bilgisayar sesi mikrofona ulaşmaz

    def __init__(self, clock=time.monotonic):
        self.clock, self.blind = clock, False    # blind: çalınan ses bilinmiyor (Windows sesi)
        self._lock = threading.Lock()
        self._played: collections.deque = collections.deque(maxlen=200)
        self._leaks: collections.deque = collections.deque(maxlen=300)
        self._learned = 0.0
        self.lag, self._mics = 0.0, collections.deque(maxlen=260)
        self._hits: collections.deque = collections.deque(maxlen=40)
        self._doubt: collections.deque = collections.deque()
        self.listening = False     # Loopback çalışıyor: çalınan her ses oradan gelir
        self.clean = False         # mikrofondaki çalınan ses çıkarılıyor (Gate söyler)
        self.over = False          # son parçada kullanıcının sesi var mı
        self._measured = 0.0
        self.reference = Reference()
        self.backing = 0.0         # Jarvis'in hafif arka sesinin düzeyi; o çalarken başka ses yoksa oda sessiz sayılır
        self.on_maybe, self.on_sure, self._weak = lambda: None, lambda: None, collections.deque(maxlen=40)

    def forget(self) -> None:
        """Hoparlör ya da ses düzeyi değişti: sızıntıyı baştan ölç."""
        self._leaks.clear()
        self._learned = 0.0

    def _measure(self) -> None:
        """Hoparlörden çıkan ses mikrofona ne kadar geç geliyor? İki sesin düzeyi en çok hangi gecikmede birlikte inip çıkıyorsa o."""
        with self._lock:
            out = [(at, float(b.sum())) for at, b in self._played]
        mics = [m for m in self._mics if m[0] - out[0][0] > self.LAGS[-1]]
        if len(mics) < 40 or len(out) < 20:
            return
        (times, mic), (at, loud) = np.array(mics).T, np.array(out).T
        mic, loud = np.log(mic + 1e-5), np.log(loud + 1e-5)
        if mic.std() < 0.05:
            return
        fits = [np.corrcoef(mic, y)[0, 1] if (y := np.interp(times - lag, at, loud)).std() > 0.05 else 0.0 for lag in self.LAGS]
        best = int(np.argmax(fits))
        if fits[best] > 0.5 and fits[best] > fits[int(round(self.lag / 0.05))] + 0.08:
            self.lag = float(self.LAGS[best])
            self.forget()

    def playing(self) -> bool:
        now = self.clock()
        with self._lock:
            return bool(self._played) and now - self._played[-1][0] <= self.REACH + self.lag

    def computer(self, x: np.ndarray, rate: int) -> None:
        """Bilgisayarın çaldığı ses (Loopback)."""
        self.reference.add(x, rate, self.clock())
        if float(np.sqrt(np.mean(x ** 2))) > max(self.AUDIBLE, self.backing * 1.6):
            with self._lock:
                self._played.append((self.clock(), bands(x, rate)))

    def played(self, data: bytes, rate=24000) -> None:
        if self.listening:
            return
        x = np.frombuffer(data, np.int16).astype(np.float32) / 32768
        if len(x) >= 240:
            with self._lock:
                self._played.append((self.clock(), bands(x, rate)))

    MAYBE = 1.35          # sızıntının bu kadar üstü "belki insan sesi"
    OWN = 1.15, 1.2       # asistanın kendi sözü sürerken kullanıcı sayılmak için kaç kat güçlü, kaç kat uzun

    def heard(self, x: np.ndarray, rate=16000, learn=True, mic_level=None, own=False) -> bool:
        """Mikrofondan gelen parça (-1..1). Kullanıcı söze girdiyse bir kez True döner. learn: bu parça yankıysa ondan öğren."""
        self.over = False
        now, long = self.clock(), len(x) / rate
        with self._lock:
            recent = []
            for at, b in reversed(self._played):
                age = now - self.lag - at
                if age > self.REACH:
                    break
                if age > -0.03:
                    recent.append(b * np.exp(-max(0.0, age - self.DELAY) / self.FADE))
        if (self.blind and not self.listening) or not recent:
            self._hits.clear()
            return False
        over, need, floor, last = self.CLEAN if self.clean else (self.OVER, self.NEED, self.FLOOR, 300)
        if own:
            over, need = over * self.OWN[0], need * self.OWN[1]
        out, mic = np.max(recent, axis=0), bands(x, rate)
        self._mics.append((now, float(mic.sum()) if mic_level is None else mic_level))
        if now - self._measured > 1:
            self._measured = now
            self._measure()
        if self._learned >= self.LEARN:
            leak = np.percentile(np.array(self._leaks)[-last:], 90, axis=0)
            self.over = int((mic > over * leak * out + floor).sum()) >= self.MIN_BANDS
            if not own:         # tam emin olmadan önce: belki kısık bir insan sesi, video kısılırsa duyulur
                self._weak.append((now, long if self.over or int((mic > self.MAYBE * leak * out + floor * .6).sum()) >= self.MIN_BANDS else 0.0))
                if sum(d for at, d in self._weak if now - at <= .5) >= .16:
                    self._weak.clear()
                    self.on_maybe()
        ratio = mic / (out + 3e-4)
        if not self.over:
            self._leaks.append(ratio)
            self._learned += long
        elif learn:         # belki kullanıcının ilk hecesi: söze girdiği anlaşılırsa bundan öğrenilmez
            self._doubt.append((now, ratio))
        while self._doubt and now - self._doubt[0][0] > self.WINDOW:
            self._leaks.append(self._doubt.popleft()[1])
        self._hits.append((now, long if self.over else 0.0))
        if sum(d for at, d in self._hits if now - at <= self.WINDOW) < need:
            return False
        self._hits.clear()
        self._doubt.clear()
        if not own:
            self.on_sure()
        return True


class Boost:
    """Kısık sesi kendiliğinden yükseltir: kullanıcının ses düzeyini öğrenir, sesi hep aynı güce getirir. Sessizliği ve gürültüyü büyütmez."""
    GOAL, MOST, LEARN, HISS, MIXED = 0.08, 12.0, 0.2, 0.004, 4.0     # istenen düzey; en çok kaç kat; öğrenme süresi (saniye); yükselince gürültü bundan güçlü olmasın; hoparlörden ses gelirken en çok kaç kat

    def __init__(self):
        self.gain, self.noise, self.loud, self._heard = 1.0, 0.0005, 0.0, 0.0

    def __call__(self, x: np.ndarray, learn=True, rate=16000) -> np.ndarray:
        """learn: bu parça kullanıcının kendi sesi (hoparlörden ses gelmiyor). Değilse yankı da büyümesin diye az yükseltilir."""
        if not learn:
            return self._soft(x * min(self.gain, self.MIXED)) if self.gain >= 1.02 else x
        level, long = float(np.sqrt(np.mean(x ** 2))), len(x) / rate
        if level > 0:
            if level < 3 * self.noise:
                self.noise = max(1e-5, self.noise + (level - self.noise) * min(1, long * (4 if level < self.noise else .4)))
            else:
                self.noise *= 1 + .04 * long
            if level > max(.0008, 4 * self.noise):
                self.loud += (level - self.loud) * min(1, long * (12 if level > self.loud else 1.2))
                self._heard += long
        want = 1.0
        if self._heard >= self.LEARN:
            want = max(1.0, min(self.MOST, self.GOAL / max(self.loud, 1e-5), self.HISS / self.noise))
        before = self.gain
        self.gain += (want - before) * min(1, long * (20 if want < before else 5))
        if self.gain < 1.02:
            return x
        return self._soft(x * np.linspace(before, self.gain, len(x), dtype=np.float32))

    @staticmethod
    def _soft(y):
        high = np.abs(y) > .6            # tepeler kırpılmadan yumuşakça basılır
        if high.any():
            y[high] = np.sign(y[high]) * (.6 + .38 * np.tanh((np.abs(y[high]) - .6) / .38))
        return y


class Gate:
    """Mikrofon parçalarını süzer. Hoparlörden ses geliyorsa yalnızca kullanıcı konuşurken açılır."""
    PAUSE = 0.25         # asistan konuşurken kullanıcının sözcükleri arasındaki bu kadar boşluk geçirilir
    HOLD, EARLY, CLEAN = 1.2, 0.7, (1.5, 1.2)      # saniye; son sesten sonra açık kalma; kullanıcının ilk hecesi için geriye dönük pay; ses temizlenmişken ikisi de daha uzun

    def __init__(self, echo, clock=time.monotonic, pack=None):
        """pack: temizlenmiş sesi (-1..1) geçirilecek biçime çevirir; yoksa parça olduğu gibi geçer."""
        self.echo, self.clock, self.pack = echo, clock, pack
        self.cancel, self._worked = Canceller(echo.reference, clock), False
        self._open_until = self._spoke_at = self._over_at = -99.0
        self._early: collections.deque = collections.deque()
        self._was = False

    def __call__(self, x: np.ndarray, raw, own=False, cut_in=True) -> tuple[list, bool]:
        """x: ses (-1..1), raw: geçirilecek parça, own: asistan konuşuyor, cut_in: konuşurken sözü kesilebilir mi.

        (geçen parçalar, kullanıcı şimdi mi söze girdi) döner.
        """
        now = self.clock()
        dirty = x
        if self.echo.listening:
            playing = self.echo.playing()
            x = self.cancel(x, quiet=not playing)
            if self.pack and playing:
                raw = self.pack(x)
        if self.cancel.works != self._worked:       # artık çok daha az ses sızıyor (ya da yeniden çok): baştan ölç
            self._worked = self.cancel.works
            self.echo.forget()
        self.echo.clean = self._worked
        hold, early = self.CLEAN if self._worked else (self.HOLD, self.EARLY)
        if not own and not self.echo.playing():
            self._early.clear()
            self._was, self._open_until = False, -99.0
            if float(np.sqrt(np.mean(x ** 2))) > 0.005:
                self._spoke_at = now
            return [raw], False
        if not self._was:
            self._was = True
            if not own and now - self._spoke_at < 0.5:     # kullanıcı konuşurken video başladı: sözü yarım kalmasın
                self._open_until = now + hold
        is_open = now <= self._open_until
        came = self.echo.heard(x, learn=not is_open, mic_level=float(bands(dirty, 16000).sum()), own=own)
        if self.echo.over:
            self._over_at = now
        if is_open:
            if self.echo.over:
                self._open_until = now + hold
            elif own and now - self._over_at > self.PAUSE:      # kullanıcı sustu, kalan ses asistanın yankısı
                return [], False
            return [raw], False
        self._early.append((now, raw))
        while now - self._early[0][0] > early:
            self._early.popleft()
        if not came or (own and not cut_in):
            return [], False
        self._open_until = now + hold
        passed = [r for _, r in self._early]
        self._early.clear()
        return passed, True
