"""Konuşma (Gemini'nin doğal sesi, yedekte Windows'un Türkçe sesi) ve dinleme (yerel Whisper)."""
from __future__ import annotations

import collections
import difflib
import queue
import re
import threading
import time

import numpy as np
import sounddevice as sd

from .clap import Clap
from . import dil, persona
from .floor import Boost, Echo, Floor, Gate
from .store import MODELS
from .tools import fold

RATE = 16000
BLOCK = 480  # 30 ms


def speakable(text: str) -> str:
    text = re.sub(r"https?://\S+", "bağlantı", text)
    text = re.sub(r"[*_#`>|]+", "", text)
    return re.sub(r"\s+", " ", text).strip()


class Timbre:
    """Sesi kalınlaştırır ve hafif metalik yapar (Ultron). Parça parça gelen seste de kesintisiz çalışır."""
    DELAY, MIX = 170, 0.22   # yaklaşık 7 ms

    def __init__(self, depth: float):
        self.depth = depth
        self.past, self.tail, self.phase, self.odd = np.zeros(self.DELAY), np.zeros(0), 0.0, b""

    def __call__(self, data: bytes) -> bytes:
        if self.depth >= 1:
            return data
        data = self.odd + data
        self.odd = data[len(data) - len(data) % 2:]
        fresh = np.frombuffer(data[:len(data) - len(self.odd)], np.int16).astype(np.float64)
        line = np.concatenate([self.past, fresh])
        self.past = line[-self.DELAY:]
        x = np.concatenate([self.tail, (fresh + self.MIX * line[:len(fresh)]) / (1 + self.MIX * .5)])
        if len(x) < 2:
            self.tail = x
            return b""
        spots = np.arange(self.phase, len(x) - 1, self.depth)
        after = (spots[-1] if len(spots) else self.phase - self.depth) + self.depth
        keep = min(int(after), len(x) - 1)
        self.tail, self.phase = x[keep:], after - keep
        return np.clip(np.interp(spots, np.arange(len(x)), x), -32768, 32767).astype(np.int16).tobytes()


class Item:
    def __init__(self, generation, text, who, on_start):
        self.generation, self.text, self.who, self.on_start = generation, text, who, on_start
        self.parts: queue.Queue = queue.Queue()   # bytes..., sonunda None (bitti) ya da False (hiç ses yok)


def louder(piece: bytes, percent) -> bytes:
    """Jarvis'in sesini ayarlar (yüzde 0-150). Tepeler taşmaz."""
    if percent == 100:
        return piece
    x = np.frombuffer(piece, np.int16).astype(np.float32) * (max(0, min(150, percent)) / 100)
    return np.clip(x, -32000, 32000).astype(np.int16).tobytes()


class Speaker:
    """Sırayla konuşur; stop() anında susturur. Bir söz çalarken sıradaki hazırlanır.

    natural(metin, kim, iptal) -> ses parçaları: Gemini'nin doğal sesi. Yoksa ya da başaramazsa Windows sesi.
    """

    def __init__(self, settings, on_state=lambda speaking: None, on_level=lambda level: None, natural=None):
        self.settings, self.on_state, self.on_level, self.natural = settings, on_state, on_level, natural
        self.floor, self.echo = Floor(), Echo()
        self.speaking = threading.Event()
        self.quiet_since = 0.0
        self._queue: queue.Queue = queue.Queue()
        self._to_make: dict[str, queue.Queue] = {}     # her ses kendi sırasında, yan yana hazırlanır
        self._generation = 0
        self._lock = threading.Lock()     # "konuşuyor" işareti ile sıra birlikte değişsin
        threading.Thread(target=self._run, daemon=True, name="konusma").start()

    def say(self, text: str, who: str | None = None, on_start=None) -> bool:
        """who: hangi karakterin sesiyle; on_start: söz başlarken çağrılır."""
        text = speakable(text)
        if not text or not self.settings["konusma_acik"]:
            return False
        item = Item(self._generation, text, who or self.settings["kisilik"], on_start)
        if item.who not in self._to_make:
            line = self._to_make[item.who] = queue.Queue()
            threading.Thread(target=self._make, args=(line,), daemon=True, name="ses-" + item.who).start()
        self._to_make[item.who].put(item)
        with self._lock:
            self.speaking.set()
            self._queue.put(item)
        return True

    def stop(self) -> None:
        self._generation += 1

    def _make(self, line):
        while True:
            item = line.get()
            stale = lambda: item.generation != self._generation
            sent = False
            timbre = Timbre(persona.ALL[item.who].depth)
            if self.natural and not stale():
                try:
                    for part in self.natural(item.text, item.who, stale):
                        part = timbre(part)
                        item.parts.put(part)
                        sent = sent or bool(part)
                except Exception as e:
                    print("Ses hazırlanamadı:", type(e).__name__, str(e)[:120])
            item.parts.put(None if sent or stale() else False)

    def _run(self):
        while True:
            item = self._queue.get()
            if item.generation == self._generation:
                try:
                    self._play(item)
                except Exception as e:
                    print("Ses çalınamadı:", e)
            with self._lock:
                done = self._queue.empty()
                if done:
                    self.quiet_since = time.monotonic()
                    self.speaking.clear()
            if done:
                self.floor.leave("hazir")
                self.on_level(0.0)
                self.on_state(False)

    def _play(self, item):
        def part():
            while item.generation == self._generation:
                try:
                    return item.parts.get(timeout=0.1)
                except queue.Empty:
                    pass
            return None

        data = part()
        while data == b"":
            data = part()
        if data is None or not self.floor.take("hazir", lambda: item.generation == self._generation):
            return
        self.on_state(True)
        if item.on_start:
            item.on_start()
        if data is False:
            self.echo.blind = True
            try:
                self._windows_voice(item.text, item.generation)   # internet yoksa
            finally:
                self.echo.blind = False
            return
        step = 24000 // 25 * 2
        with sd.RawOutputStream(samplerate=24000, channels=1, dtype="int16") as out:
            while data:
                for i in range(0, len(data) - len(data) % 2, step):
                    if item.generation != self._generation:
                        out.abort()
                        return
                    piece = data[i:i + step]
                    self.on_level(min(1.0, float(np.sqrt(np.mean(np.frombuffer(piece, np.int16).astype(np.float32) ** 2))) / 5000))
                    piece = louder(piece, self.settings["asistan_ses"])
                    self.echo.played(piece)
                    out.write(piece)
                data = part()
                while data == b"":
                    data = part()

    def _windows_voice(self, text, generation):
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        voice = win32com.client.Dispatch("SAPI.SpVoice")
        for place in (r"Speech_OneCore", "Speech"):     # Türkçe "Tolga" çoğu bilgisayarda ilkinde durur
            try:
                shelf = win32com.client.Dispatch("SAPI.SpObjectTokenCategory")
                shelf.SetId(rf"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\{place}\Voices", False)
                turkish = [x for x in shelf.EnumerateTokens() if "TRTR" in x.Id.upper() or "41F" in x.Id.upper() or "TURKISH" in x.GetDescription().upper()] if not dil.foreign() else [
                    x for x in shelf.EnumerateTokens() if re.search(rf"_{dil.now[:2]}[A-Z]{{2}}_|_{dil.now[:2]}-", x.Id, re.I) or f" {dil.NAMES[dil.now][1].split()[0]} " in x.GetDescription() + " "]
            except pythoncom.com_error:
                continue
            if turkish:
                voice.Voice = turkish[0]
                break
        voice.Volume = max(0, min(100, int(self.settings["asistan_ses"])))
        voice.Speak(text, 1)
        while not voice.WaitUntilDone(80):
            if generation != self._generation:
                voice.Speak("", 3)
                return
            self.on_level(0.45)


class Segmenter:
    """Ses bloklarından cümleleri ayırır: gürültü tabanını öğrenir, konuşma bitince parçayı verir."""

    def __init__(self, silence=0.65, max_seconds=15.0, min_speech=0.25):
        self.end_blocks = int(silence * RATE / BLOCK)
        self.max_blocks = int(max_seconds * RATE / BLOCK)
        self.min_blocks = int(min_speech * RATE / BLOCK)
        self.reset()

    def reset(self):
        self.pre = collections.deque(maxlen=14)
        self.noise = 0.004
        self.chunks, self.voiced, self.quiet, self.active = [], 0, 0, False

    def feed(self, block: np.ndarray) -> np.ndarray | None:
        level = float(np.sqrt(np.mean(block ** 2)))
        loud = level > max(0.009, self.noise * 3)
        if not self.active:
            self.pre.append(block)
            if not loud:
                self.noise = 0.95 * self.noise + 0.05 * level
                self.voiced = 0
                return None
            self.voiced += 1
            if self.voiced >= 3:
                self.active, self.chunks, self.quiet = True, list(self.pre), 0
            return None
        self.chunks.append(block)
        self.voiced += loud
        self.quiet = 0 if loud else self.quiet + 1
        if self.quiet < self.end_blocks and len(self.chunks) < self.max_blocks:
            return None
        audio, good = np.concatenate(self.chunks), self.voiced >= self.min_blocks
        if len(self.chunks) >= self.max_blocks:
            self.noise = min(0.05, max(self.noise, level))  # sürekli gürültüye uyum sağla
        self.chunks, self.voiced, self.quiet, self.active = [], 0, 0, False
        self.pre.clear()
        return audio if good else None


def split_wake(text: str, *names: str) -> tuple[bool, str]:
    """Cümlenin başında asistanın adlarından biri var mı? (var, kalan komut)"""
    words = list(re.finditer(r"\w+", text))
    for w, target in ((w, fold(n)) for w in words[:3] for n in names):
        if difflib.SequenceMatcher(None, fold(w.group()), target).ratio() >= 0.76 or fold(w.group()).startswith(target):
            return True, re.sub(r"^['’]\w+", "", text[w.end():]).lstrip(" ,.!?:;-")
    return False, text


def _sound(word: str) -> str:
    """Ses tanımanın sık karıştırdığı harfleri birleştirir: j, c, g, z ve a, e."""
    return re.sub(r"[jcgz]", "s", fold(word).replace("ch", "c")).replace("e", "a").replace("y", "")


def spelling(text: str) -> str:
    return "".join(_sound(w) for w in re.findall(r"\w+", text))


def learnable(text: str, *names: str) -> bool:
    """Tanıtma sırasında duyulan bozuk yazılış, açma sözüne başka her sözden daha mı yakın?"""
    heard = spelling(text)
    if re.search(r"as+a?m", heard):     # "açma" tek harfle ayrılır, benzerlikle ölçülmez
        return False
    near = lambda phrases: max(difflib.SequenceMatcher(None, heard, spelling(p.format(n))).ratio() for p in phrases for n in names)
    right = near(("mikrofonu aç {}", "{} mikrofonu aç"))
    return right >= .7 and right > near(("mikrofonu kapat {}", "{} mikrofonu kapat", "mikrofonu aç", "mikrofonu kapat",
                                         "kapıyı aç {}", "{} kapıyı aç", "{} müziği aç", "{} ışığı aç", "{}"))


def opens_mic(text: str, *names: str, learned=()) -> bool:
    """Yalnızca "mikrofonu aç Jarvis" ya da "Jarvis mikrofonu aç". Küçük duyma hataları ("cervis") sayılır, başka söz sayılmaz."""
    # Aynı söz her seferinde biraz farklı yazılır: tanıtılan yazılışa çok benzesin, ama "açma" ya da "kapat"a daha yakın olmasın.
    if learned and learnable(text, *names) and max(difflib.SequenceMatcher(None, spelling(text), x).ratio() for x in learned) >= .84:
        return True
    words = re.findall(r"\w+", fold(text))
    like = lambda a, b, least: difflib.SequenceMatcher(None, a, b).ratio() >= least
    for i, word in enumerate(words[:-1]):
        if like(word, "mikrofonu", .75) and words[i + 1] in ("ac", "acar", "acsana", "acin"):
            near = words[max(0, i - 2):i] + words[i + 2:i + 5]
            return any(like(_sound(w), _sound(n), .75) for w in near for n in names)
    return False


def wakes(text: str, *names: str) -> bool:
    """"Jarvis uyan" ya da "uyan Jarvis". Bitişik yazılmış hâli ("cervisuyan") de sayılır; "uyanma" sayılmaz."""
    words = re.findall(r"\w+", fold(text))
    like = lambda a, b, least: difflib.SequenceMatcher(None, a, b).ratio() >= least
    if dil.foreign():                       # "Jarvis, wach auf": kısa sözde hem ad hem o dildeki "uyan"
        flat = lambda t: re.sub(r"[\W_]+", "", fold(t).lower())
        said = flat(text)
        called = any(n in text.lower() for n in dil.CALLED) or any(like(_sound(w), _sound(n), .75) for w in words for n in names)
        if called and len(said) < 40 and any(flat(w) in said for w in (dil.wake(), "wake up")):
            return True
        if called and dil.opener() and difflib.SequenceMatcher(None, said, flat(dil.opener())).ratio() >= .85:
            return True
    for i, word in enumerate(words):
        if like(word, "uyan", .8) and not word.endswith("ma"):
            if any(like(_sound(w), _sound(n), .75) for w in words[max(0, i - 2):i] + words[i + 1:i + 3] for n in names):
                return True
        elif len(word) > 7 and word.endswith("uyan") and any(like(_sound(word[:-4]), _sound(n), .75) for n in names):
            return True
    return False


CLAPPED = object()          # söz yerine iki alkış duyuldu


class WakeWord:
    """Mikrofon kapalıyken yalnızca açma sözünü bekler. Ses bilgisayarda çözülür; saklanmaz, internete çıkmaz."""
    WINDOW = 6      # saniye; ses tanıma 30 saniyelik pencere yerine bununla çalışır, sekiz kat hızlı

    def __init__(self, listener, names, busy, on_wake, on_change=lambda: None, learned=lambda: ()):
        """names() -> kabul edilen adlar; busy() -> asistan konuşuyor ya da başka yol dinliyor."""
        self.listener, self.names, self.busy, self.on_wake, self.on_change = listener, names, busy, on_wake, on_change
        self.learned = learned
        self.echo, self.boost = Echo(), Boost()      # Core, ortak olanları verir
        self.claps, self.on_clap = lambda: False, on_wake       # alkışla uyanma açık mı, alkışta ne olsun
        self._run_id = 0
        self.active = self.ready = False

    def start(self):
        if not self.active:
            self.active = True
            self._run_id += 1
            threading.Thread(target=self._run, args=(self._run_id,), daemon=True, name="acma-sozu").start()

    def stop(self):
        self._run_id += 1
        self.active = self.ready = False

    def hear(self, audio: np.ndarray) -> str:
        import ctranslate2
        from faster_whisper.tokenizer import Tokenizer
        model = self.listener.load()
        size = self.WINDOW * RATE
        audio = audio[-size:] * min(8.0, 0.8 / (float(np.abs(audio).max()) or 1.0))
        audio = np.concatenate([audio, np.zeros(size - len(audio))]).astype(np.float32)
        sound = np.ascontiguousarray(model.feature_extractor(audio)[None, :, :self.WINDOW * 100], dtype=np.float32)
        words = Tokenizer(model.hf_tokenizer, True, task="transcribe", language=dil.whisper() or "en")
        prompt = [*words.sot_sequence, words.no_timestamps]
        found = model.model.generate(model.model.encode(ctranslate2.StorageView.from_array(sound)), [prompt], beam_size=1,
                                     max_length=len(prompt) + 24, return_no_speech_prob=True)[0]
        return "" if found.no_speech_prob > 0.8 else words.decode(found.sequences_ids[0]).strip()

    def _phrases(self, segmenter, alive, on_open):
        """Mikrofonu açar ve söz parçalarını verir; asistan konuşurken duyulanı atar ve None verir."""
        gate, clap = Gate(self.echo, pack=lambda x: x), Clap()
        with Mic() as mic:
            on_open()
            while alive():
                try:
                    block = mic.get()
                except queue.Empty:
                    continue
                if self.busy():
                    segmenter.reset()
                    clap.reset()
                    yield None
                    continue
                clear = not self.echo.playing()
                if not clear:                # videodaki alkışa uyanma
                    clap.reset()
                elif self.claps() and clap.feed(block):
                    yield CLAPPED
                    continue
                for part in gate(block, block)[0] or [block * 0]:      # video sesi yerine sessizlik
                    audio = segmenter.feed(self.boost(part, learn=clear))
                    if audio is not None:
                        yield audio

    def learn(self, on_step, alive, count=3) -> list[str]:
        """Kullanıcıya açma sözünü birkaç kez söyletir, sesinin nasıl yazıya döküldüğünü öğrenir. Ses saklanmaz.

        on_step("dinliyor" | "oldu" | "olmadi", kaç kez oldu, duyulan)
        """
        good: list[str] = []
        self.listener.load()
        for audio in self._phrases(Segmenter(silence=0.45, max_seconds=4.0, min_speech=0.4), alive, lambda: on_step("dinliyor", 0, "")):
            if audio is None or audio is CLAPPED:
                continue
            text = self.hear(audio)
            if not alive():
                break
            right = opens_mic(text, *self.names()) or learnable(text, *self.names())
            if right:
                good.append(spelling(text))
            on_step("oldu" if right else "olmadi", len(good), text)
            if len(good) >= count:
                break
        return good

    def _run(self, run_id):
        def opened():
            if run_id == self._run_id:
                self.ready = True
                self.on_change()
        try:
            self.listener.load()
            segmenter, tail = Segmenter(silence=0.45, max_seconds=4.0, min_speech=0.4), np.zeros(0, np.float32)
            for audio in self._phrases(segmenter, lambda: run_id == self._run_id, opened):
                if audio is None:
                    tail = tail[:0]
                    continue
                if audio is CLAPPED:
                    if run_id != self._run_id:
                        return
                    self.stop()
                    self.on_clap()
                    return
                whole = np.concatenate([tail, audio])
                # söz arka plandaki uzun konuşmanın ortasında bölünmesin
                tail = audio[-int(1.8 * RATE):] if len(audio) >= segmenter.max_blocks * BLOCK else audio[:0]
                said = self.hear(whole)
                if run_id != self._run_id:
                    return
                if wakes(said, *self.names()):          # pencere de öne gelir
                    self.stop()
                    self.on_clap()
                    return
                if opens_mic(said, *self.names(), learned=self.learned()):
                    self.stop()
                    self.on_wake()
                    return
        except Exception as e:
            print("Açma sözü beklenemiyor:", type(e).__name__, str(e)[:200])
        finally:
            if run_id == self._run_id:
                self.active = self.ready = False
            self.on_change()


class Mic:
    """Mikrofon akışı. Windows sesi haber vermeden keserse (aygıt değişti, bilgisayar uyudu) kendiliğinden yeniden açar."""
    STALL = 3.0

    def __init__(self, room=400):
        self.blocks: queue.Queue = queue.Queue(maxsize=room)
        self._stream, self._at = None, 0.0

    def _heard(self, data, *_):
        self._at = time.monotonic()
        try:
            self.blocks.put_nowait(data[:, 0].copy())
        except queue.Full:
            pass

    def __enter__(self):
        stream = sd.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=BLOCK, callback=self._heard)
        stream.__enter__()
        self._stream, self._at = stream, time.monotonic()
        return self

    def __exit__(self, *error):
        stream, self._stream = self._stream, None
        if stream:
            stream.__exit__(None, None, None)

    def get(self, timeout=0.5):
        """Sıradaki parça; ses gelmediyse queue.Empty."""
        try:
            return self.blocks.get(timeout=timeout)
        except queue.Empty:
            if time.monotonic() - self._at > self.STALL:
                print("Mikrofondan ses gelmiyor, yeniden açılıyor.")
                self._at = time.monotonic()
                try:
                    self.__exit__()
                    self.__enter__()
                except Exception as e:      # aygıt henüz yok: birazdan yine denenir
                    print("Mikrofon açılamadı:", type(e).__name__)
            raise


class Listener:
    FOLLOW_UP = 9.0

    def __init__(self, settings, speaker, on_text, on_state, on_error):
        self.settings, self.speaker = settings, speaker
        self.on_text, self.on_state, self.on_error = on_text, on_state, on_error
        self.model = None
        self._model_lock = threading.Lock()
        self._run_id = 0
        self._once = False
        self._armed_until = 0.0
        self.echo, self.boost, self.on_barge = None, Boost(), lambda: None    # Core doldurur
        self.needed = lambda: False       # açma sözü beklenirken model kalsın
        self.active = False

    def load(self):
        with self._model_lock:
            if self.model is None:
                from faster_whisper import WhisperModel
                folder = MODELS / "whisper-small"
                self.model = WhisperModel(str(folder) if (folder / "model.bin").exists() else "small",
                                          device="cpu", compute_type="int8", cpu_threads=4)
        return self.model

    def start(self, once: bool = False):
        self._once = once
        if self.active:
            self._armed_until = time.monotonic() + self.FOLLOW_UP
            return
        self.active = True
        self._run_id += 1
        threading.Thread(target=self._run, args=(self._run_id,), daemon=True, name="dinleme").start()

    def stop(self):
        self._run_id += 1
        self.active = False
        self.on_state("kapali")

    def unload(self):
        """Canlı konuşmada gerekmeyen ses tanıma modelini bellekten atar (yaklaşık 500 MB)."""
        def drop():     # model yükleniyorsa kilit saniyelerce sürer; pencere bunu beklemesin
            with self._model_lock:
                if not self.active and not self.needed():
                    self.model = None
        threading.Thread(target=drop, daemon=True, name="model-birak").start()

    def transcribe(self, audio: np.ndarray) -> str:
        peak = float(np.abs(audio).max()) or 1.0
        audio = audio * min(8.0, 0.8 / peak)
        segments, _ = self.load().transcribe(
            audio.astype(np.float32), language=dil.whisper(), beam_size=2, vad_filter=True, condition_on_previous_text=False,
            without_timestamps=True, initial_prompt=self.settings['asistan_adi'] + ("." if dil.foreign() else ", YouTube'u aç, sesi kıs, hava durumu."))
        return " ".join(s.text.strip() for s in segments if s.no_speech_prob < 0.7).strip()

    def _run(self, run_id):
        try:
            self.on_state("yukleniyor")
            self.load()
            segmenter, gate = Segmenter(), Gate(self.echo or Echo(), pack=lambda x: x)
            with Mic(600) as mic:
                self.on_state("dinliyor")
                while run_id == self._run_id:
                    try:
                        block = mic.get()
                    except queue.Empty:
                        continue
                    # Kendi sesini duymasın.
                    own = self.speaker.speaking.is_set() or time.monotonic() - self.speaker.quiet_since < 0.35
                    passed, came = gate(block, block, own, self.settings["soz_kes"])
                    if own and not passed:
                        segmenter.reset()
                        continue
                    if own and came:        # kullanıcı söze girdi
                        segmenter.reset()
                        self._armed_until = time.monotonic() + self.FOLLOW_UP
                        self.on_barge()
                    audio, clear = None, not own and not gate.echo.playing()
                    for part in passed or [block * 0]:      # video sesi yerine sessizlik
                        part = self.boost(part, learn=clear)
                        audio = segmenter.feed(part) if audio is None else audio
                    if audio is None:
                        continue
                    self.on_state("anliyor")
                    text = self.transcribe(audio)
                    while not mic.blocks.empty():
                        mic.blocks.get_nowait()
                    if run_id != self._run_id:
                        return
                    self.on_state("dinliyor")
                    if text and self._deliver(text) and self._once:
                        break
        except Exception as e:
            self.on_error(f"Mikrofon ya da ses tanıma çalışmadı: {e}")
        finally:
            if run_id == self._run_id:
                self.active = False
                self.on_state("kapali")

    def _deliver(self, text: str) -> bool:
        woke, rest = split_wake(text, self.settings["asistan_adi"], *persona.ALL)
        now = time.monotonic()
        if self._once or now < self._armed_until:
            self._armed_until = 0
            self.on_text(rest if woke and rest else text)
            return True
        if not woke:
            return False
        if rest:
            self.on_text(rest)
        else:
            self._armed_until = now + self.FOLLOW_UP
            self.speaker.say("Efendim?")
        return True
