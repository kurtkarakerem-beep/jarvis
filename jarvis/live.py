"""Gemini Live ile kesintisiz, doğal sesli konuşma. Mikrofon sesi bu modda Google'a akar."""
from __future__ import annotations

import asyncio
import collections
import queue
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import sounddevice as sd

from . import dil
from .floor import Boost, Echo, Floor, Gate
from .tools import fold, LEAK
from .voice import louder, Timbre

# Ölçüldü: ilk sıradaki, sürekli akan ekranı görerek yaklaşık 1,4 saniyede cevap veriyor.
# Jarvis'in sesi ilk modelin sesidir (JARVIS V3 ile aynı). Ötekiler aynı ses adını başka tınıda söyler; yalnız o hiç açılmazsa denenir.
MODELS = ("gemini-2.5-flash-native-audio-latest", "gemini-3.1-flash-live-preview", "gemini-live-1", "gemini-4-live")
CAN_SCHEDULE = ("gemini-live-1", "gemini-4-live")
VOICES = ("Charon", "Puck", "Aoede", "Kore", "Fenrir", "Leda", "Orus", "Zephyr", "Sulafat", "Algenib")
ONCE = ("hatirlat", "takvime_ekle", "whatsapp_gonder", "ozellik_ekle", "toplanti_yap", "not_al", "sonra_yap", "masaustu_duzenle")   # Gemini aynı çağrıyı bazen iki kez yollar
RATE_IN, RATE_OUT, BLOCK = 16000, 24000, 800
CONNECT = 7      # saniye; bu sürede bağlanmayan model geçilir


def _com():
    import comtypes
    comtypes.CoInitialize()


class Quick:
    """Bağlantıyı CONNECT saniyeden uzun beklemez."""

    def __init__(self, link):
        self.link = link

    async def __aenter__(self):
        return await asyncio.wait_for(self.link.__aenter__(), CONNECT)

    async def __aexit__(self, *error):
        return await self.link.__aexit__(*error)


class Unheard:
    """Google'a gidip karşılıksız kalan söz. Bağlantı sessizce ölünce söz kaybolur; yenilenince yeniden yollanır ki kullanıcı yinelemesin."""
    NEED, WAIT = 0.6, 3.5       # en az bu kadar konuşma (sn), sonra bu kadar cevapsızlık (ölçülen: ilk yazı bir saniyede gelir)

    def __init__(self):
        self.blocks, self.talk, self.last = collections.deque(maxlen=300), 0.0, 0.0     # son 15 saniye
        self.sent_again, self.rest = -999.0, -999.0

    def add(self, block, loud, now, answered) -> bool:
        """Söz kayboldu mu?"""
        if answered >= self.last and self.talk:
            self.talk = 0.0
            while len(self.blocks) > 10:
                self.blocks.popleft()
        self.blocks.append(block)
        if loud:
            self.talk, self.last = self.talk + BLOCK / RATE_IN, now
        return self.talk >= self.NEED and now - self.last > self.WAIT and now >= self.rest

    def again(self, now) -> list:
        """Yeniden yollanacak ses. Bir kez yollandı ve yine cevap yoksa söz değil gürültüdür: beş dakika uğraşma."""
        lost, self.talk = list(self.blocks), 0.0
        self.blocks.clear()
        if now - self.sent_again < 60:
            self.rest = now + 300
            return []
        self.sent_again = now
        return lost


class LiveVoice:
    """Geri çağrılar başka iş parçacıklarından gelir.

    on_user(metin), on_reply(metin), on_state("baglaniyor"|"dinliyor"|"dusunuyor"|"konusuyor"|"kapali"),
    on_level(0..1), on_voice(mikrofon düzeyi), on_error(metin), on_fail() -> yerel dinlemeye dön.
    """

    def __init__(self, settings, get_key, get_system, tools, quiet, **callbacks):
        self.settings, self.get_key, self.get_system, self.quiet = settings, get_key, get_system, quiet
        self.tools = {t.name: t for t in tools}
        self.on = callbacks
        self.speaking = False
        self.connected = False
        self._run_id = 0
        self._active = False
        self._session = self._loop = None
        self._audio: queue.Queue = queue.Queue()
        self._skip_turn = False
        self._handle = None
        self._model = 0
        self._pool = ThreadPoolExecutor(3, thread_name_prefix="canli-arac", initializer=_com)  # uzun bir iş ötekileri bekletmesin
        self._greeting = ""
        self._recent: dict = {}
        self._turn: dict = {}           # bu turda kullanıcının sözü ve kesin komutun sonucu
        self._turn_lock = threading.Lock()
        self._unheard, self._resend = Unheard(), []
        self.get_voice = lambda: self.settings["canli_ses_adi"]
        self.get_depth = lambda: 1.0
        self.get_frames = lambda fresh=False: []   # yeni görüntüler (JPEG); yoksa boş
        self._hold_until = 0.0
        self._heard_at = -99.0
        self.boost = Boost()
        self._mine: collections.deque = collections.deque(maxlen=160)     # Jarvis'in son söylediği sözcükler (zaman, sözcük)
        self._own_at = -99.0
        self.floor, self.echo = Floor(), Echo()    # Core, hazır cevaplarla ortak olanı verir
        self.get_hush = lambda: False     # toplantı sürüyor: canlı ses susar
        self._open, self._cut = False, 0     # cevap hâlâ geliyor mu; kaç kez susturuldu
        self._away = asyncio.Event()      # Google oturumu birazdan kapatacak
        self.mic_source = self._microphone  # sınamada ses dosyasıyla değiştirilebilir

    @property
    def active(self):
        return self._active

    def start(self):
        if not self._active:
            self._active = True
            self._model = 0         # her açılışta asıl sese dön
            self._run_id += 1
            threading.Thread(target=self._thread, args=(self._run_id,), daemon=True, name="canli-ses").start()

    def stop(self):
        was, self._active = self._active, False
        self._run_id += 1
        self.connected = False
        self._clear()
        loop, wake = self._loop, getattr(self, "_wake", None)
        if loop and wake:
            try:
                loop.call_soon_threadsafe(wake.set)
            except RuntimeError:
                pass
        if was:
            self.on["on_state"]("kapali")

    def forget(self, greeting=""):
        """Konuşma hafızasını siler; sıradaki bağlantı boş başlar. greeting: bağlanınca yaptırılacak ilk söz."""
        self._handle, self._greeting = None, greeting
        if self._active:
            self.stop()
            self.start()

    def interrupt(self):
        """Şu anki cevabı susturur, bağlantı açık kalır."""
        self._skip_turn = self._skip_turn or self._open
        self._cut += 1
        self._clear()

    def send_text(self, text) -> bool:
        session, loop = self._session, self._loop
        if not (self.connected and session and loop):
            return False
        self._skip_turn = False
        self._clear()
        self.on["on_state"]("dusunuyor")

        async def send():
            await self._show(session)      # önce ekranın şu anki hali
            await session.send_realtime_input(text=text)
        asyncio.run_coroutine_threadsafe(send(), loop)
        return True

    def send_photo(self, data: bytes, text: str) -> bool:
        """Fotoğrafı gösterir ve sorar; cevap boyunca araya ekran görüntüsü karışmaz."""
        from google.genai import types
        session, loop = self._session, self._loop
        if not (self.connected and session and loop):
            return False
        self._skip_turn, self._hold_until = False, time.monotonic() + 15
        self._clear()
        self.on["on_state"]("dusunuyor")

        async def send():
            # tek mesajda gider: ayrı gidince Gemini resmi çoğu zaman görmüyor (ölçüldü)
            await session.send_client_content(turns=types.Content(role="user", parts=[types.Part.from_bytes(data=data, mime_type="image/jpeg"), types.Part(text=text)]), turn_complete=True)
        asyncio.run_coroutine_threadsafe(send(), loop)
        return True

    async def _show(self, session, fresh=False):
        from google.genai import types
        if time.monotonic() < self._hold_until:
            return
        try:
            frames = await asyncio.to_thread(self.get_frames, fresh)
        except Exception as e:      # ekran kilitliyken görüntü alınamaz
            print("Görüntü alınamadı:", type(e).__name__, str(e)[:120])
            return
        for data in frames:
            await session.send_realtime_input(video=types.Blob(data=data, mime_type="image/jpeg"))

    async def _send_eyes(self, session, run):
        """Kullanıcı konuşmaya başlayınca bakar, konuştukça saniyede bir değişeni yollar. "izle_hep" açıksa susarken de bakar."""
        fresh = True
        while run == self._run_id:
            self._look.clear()
            if not self.settings["izle_hep"] and time.monotonic() - self._heard_at > 1.2:
                await self._look.wait()
                self._look.clear()
            await self._show(session, fresh)
            fresh = False
            try:
                await asyncio.wait_for(self._look.wait(), 1.0)
            except TimeoutError:
                pass

    # ------------------------------------------------------------ iç işleyiş
    def _clear(self):
        while True:
            try:
                self._audio.get_nowait()
            except queue.Empty:
                return

    def _thread(self, run):
        threading.Thread(target=self._player, args=(run,), daemon=True, name="canli-hoparlor").start()
        try:
            asyncio.run(self._main(run))
        except Exception as e:
            print("Canlı ses durdu:", type(e).__name__, str(e)[:300])
            if run == self._run_id:
                self._fail(str(e))

    def _fail(self, why):
        self._active = self.connected = False
        self._run_id += 1
        self.on["on_error"]("Canlı konuşma bağlanamadı, bilgisayardaki ses tanımayla devam ediyorum.")
        self.on["on_fail"]()

    def _config(self):
        voice = self.get_voice()
        return {
            "response_modalities": ["AUDIO"],
            "system_instruction": self.get_system(),
            "input_audio_transcription": {}, "output_audio_transcription": {},
            "speech_config": {"voice_config": {"prebuilt_voice_config": {"voice_name": voice if voice in VOICES else VOICES[0]}},
                              **dil.speech()},
            # görüntüler konuşma aralarında da sayılsın; söz bitince daha az beklesin
            "realtime_input_config": {"turn_coverage": "TURN_INCLUDES_AUDIO_ACTIVITY_AND_ALL_VIDEO", "automatic_activity_detection": {
                "end_of_speech_sensitivity": "END_SENSITIVITY_HIGH", "silence_duration_ms": 400}},
            # yedek modelin sınırı 65 bin; erken sıkışmazsa uzun konuşmada bağlantı kopar
            "context_window_compression": {"trigger_tokens": 40000, "sliding_window": {"target_tokens": 20000}},
            "session_resumption": {"handle": self._handle},
            "tools": [{"function_declarations": [{k: v for k, v in t.declaration.items() if k != "type"} for t in self.tools.values()]}],
        }

    async def _main(self, run):
        from google import genai
        self._loop, self._wake, self._look = asyncio.get_running_loop(), asyncio.Event(), asyncio.Event()
        self._away = asyncio.Event()
        client = genai.Client(api_key=self.get_key(), http_options={"api_version": "v1beta"})
        failures = 0
        while run == self._run_id:
            model = MODELS[self._model % len(MODELS)]
            self.on["on_state"]("baglaniyor")
            began, was_open = time.monotonic(), False
            try:
                async with Quick(client.aio.live.connect(model=model, config=self._config())) as session:
                    if run != self._run_id:
                        return
                    self._session, self.connected, was_open = session, True, True
                    self._open = self._skip_turn = False       # yarım kalan eski cevap yenisini yutmasın
                    self._away.clear()
                    self.on["on_state"]("dinliyor")
                    if self._greeting:
                        greeting, self._greeting = self._greeting, ""
                        await session.send_realtime_input(text=greeting)
                    jobs = [asyncio.create_task(c) for c in (self._send_mic(session, run), self._receive(session, run), self._send_eyes(session, run),
                                                          self._wake.wait(), self._away.wait())]
                    try:
                        done, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
                        for job in done:
                            job.result()
                    finally:
                        for job in jobs:
                            job.cancel()
                        await asyncio.gather(*jobs, return_exceptions=True)
            except Exception as e:
                print(f"Canlı ses {model}:", type(e).__name__, str(e)[:300].replace(self.get_key(), "***"))
                if isinstance(e, sd.PortAudioError):
                    raise
                if "token count" in str(e):
                    self._handle = None         # taşmış konuşmaya geri bağlanmak yeniden taşar
                if was_open and time.monotonic() - began > 20:
                    failures = 0  # uzun süren oturum doğal olarak kapandı; aynı konuşmaya geri bağlan
                else:
                    failures += 1
                    self._handle = None
                    if failures != 1:       # bir kez aynı sesle yeniden dene
                        self._model += 1
                if failures > len(MODELS):
                    raise
                await asyncio.sleep(0.4)
            finally:
                if run == self._run_id:  # eski bağlantı kapanırken yenisini bozmasın
                    self.connected, self._session = False, None

    STALL = 3.0           # bu kadar saniye ses gelmezse mikrofon yeniden açılır
    DEAF = 8.0            # bu kadar saniye konuşma gidip Google'dan hiçbir şey gelmezse yeniden bağlanılır

    async def _microphone(self, put):
        """Windows sesi haber vermeden kesebilir (aygıt değişti, bilgisayar uyudu); o zaman yeniden açılır."""
        loop, last, opened = asyncio.get_running_loop(), [0.0], False

        def callback(data, *_):
            last[0] = time.monotonic()
            loop.call_soon_threadsafe(put, bytes(data))
        while True:
            try:
                with sd.RawInputStream(samplerate=RATE_IN, channels=1, dtype="int16", blocksize=BLOCK, callback=callback):
                    opened, last[0] = True, time.monotonic()
                    while time.monotonic() - last[0] < self.STALL:
                        await asyncio.sleep(self.STALL / 6)
                print("Mikrofondan ses gelmiyor, yeniden açılıyor.")
            except sd.PortAudioError as e:
                if not opened:
                    raise
                print("Mikrofon açılamadı:", str(e)[:120])
                await asyncio.sleep(self.STALL / 2)

    async def _send_mic(self, session, run):
        from google.genai import types
        blocks: asyncio.Queue = asyncio.Queue()
        gate = Gate(self.echo, pack=lambda x: (np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
        source = asyncio.create_task(self.mic_source(blocks.put_nowait))
        self._answer_at, talked = time.monotonic(), 0.0
        lost, self._resend, getter = self._resend, [], None
        try:
            for block in lost:
                await session.send_realtime_input(audio=types.Blob(data=block, mime_type=f"audio/pcm;rate={RATE_IN}"))
            if lost:            # buna da cevap gelmezse Unheard vazgeçer
                self._unheard.talk, self._unheard.last = Unheard.NEED, time.monotonic()
            while run == self._run_id:
                getter = asyncio.create_task(blocks.get())
                await asyncio.wait({getter, source}, return_when=asyncio.FIRST_COMPLETED)
                if not getter.done():
                    getter.cancel()
                    source.result()
                    return
                block = getter.result()
                sound = np.frombuffer(block, np.int16).astype(np.float32) / 32768
                own, loud = self.speaking or self.quiet(), False
                if own:
                    self._own_at = time.monotonic()
                passed, came = gate(sound, block, own, self.settings["soz_kes"])
                if not passed:      # asistanın, videonun ya da müziğin sesi: Gemini sessizlik duyar
                    self.on["on_voice"](0.0)
                    block = bytes(len(block))
                else:
                    block, clear = b"".join(passed), not own and not self.echo.playing()
                    louder = self.boost(np.frombuffer(block, np.int16).astype(np.float32) / 32768, learn=clear)
                    if self.boost.gain >= 1.02:
                        block = (np.clip(louder, -1, 1) * 32767).astype(np.int16).tobytes()
                    level = float(np.sqrt(np.mean(louder ** 2)))
                    self.on["on_voice"](level)
                    self.on.get("on_sound", lambda x: None)(louder)
                    loud = clear and level > 0.03
                    if loud:
                        talked = talked + len(louder) / RATE_IN if self._answer_at < time.monotonic() - 1 else 0.0
                    if talked > self.DEAF and time.monotonic() - self._answer_at > 2 * self.DEAF:
                        print("Google sesi almıyor, yeniden bağlanılıyor.")
                        self._resend = self._unheard.again(time.monotonic())
                        return
                    if came or level > 0.012:
                        quiet_for, self._heard_at = time.monotonic() - self._heard_at, time.monotonic()
                        if came or quiet_for > 0.8:
                            self._look.set()
                    if came and own:
                        self.on["on_barge"]()
                if self._unheard.add(block, loud, time.monotonic(), self._answer_at):
                    self._resend = self._unheard.again(time.monotonic())
                    if self._resend:
                        print("Son söz karşılıksız kaldı, yeniden bağlanıp yeniden yollanıyor.")
                        return
                await session.send_realtime_input(audio=types.Blob(data=block, mime_type=f"audio/pcm;rate={RATE_IN}"))
        finally:
            source.cancel()
            if getter:
                getter.cancel()

    def is_own(self, heard: str, began: float) -> bool:
        """Duyulan söz Jarvis'in kendi sesi mi: o konuşurken başlamış ve sözcüklerin çoğu az önce söyledikleri."""
        words = re.findall(r"\w+", fold(heard))
        if len(words) < 4 or began - self._own_at > 1.0:
            return False
        mine = {w for at, w in self._mine if time.monotonic() - at < 25}
        return sum(w in mine for w in words) >= .8 * len(words)

    async def _receive(self, session, run):
        from google.genai import types
        heard, said, tasks, leaving, began, used = "", "", set(), False, 0.0, []

        def user():
            """Duyulan sözü bildirir; Jarvis'in kendi yankısıysa hiç olmamış sayar."""
            nonlocal heard
            words, heard = heard.strip(), ""
            if words and self.is_own(words, began):
                print("Kendi sesini duydu, sayılmadı.")
                self._skip_turn = True
                return False
            if words:
                self._turn = {"soz": words}
                self.on["on_user"](words)
            return True
        while run == self._run_id:
            async for message in session.receive():
                if run != self._run_id:
                    return
                self._answer_at = time.monotonic()
                update = message.session_resumption_update
                if update and update.resumable and update.new_handle:
                    self._handle = update.new_handle
                away = getattr(message, "go_away", None)
                if away and not leaving:        # boş an gelmezse bile Google kapatmadan önce çık
                    leaving, left = True, re.match(r"[\d.]+", str(away.time_left or ""))
                    asyncio.get_running_loop().call_later(max(0.5, float(left.group() if left else 5) - 2), self._away.set)
                if leaving and not (self._open or heard or tasks or message.tool_call or message.server_content):
                    return      # Google oturumu kapatacak: kopmayı beklemeden, boştayken aynı konuşmaya yeniden bağlan
                if message.tool_call:
                    if not user():
                        await session.send_tool_response(function_responses=[types.FunctionResponse(
                            id=c.id, name=c.name, response={"result": "Duyduğun kendi sesindi. Hiçbir şey yapma, hiçbir şey söyleme."}) for c in message.tool_call.function_calls])
                        continue
                    for call in message.tool_call.function_calls:
                        used.append(call.name)
                        task = asyncio.create_task(self._use_tool(session, call))
                        tasks.add(task)
                        task.add_done_callback(tasks.discard)
                content = message.server_content
                if not content:
                    continue
                if content.input_transcription and content.input_transcription.text:
                    if not heard and not self._open:
                        self._skip_turn = False
                    if not heard:
                        began = time.monotonic()
                    heard += content.input_transcription.text
                parts = (content.model_turn.parts if content.model_turn else None) or []
                spoken = content.output_transcription.text if content.output_transcription else ""
                if heard.strip() and (parts or spoken):
                    if user():
                        self.on["on_state"]("dusunuyor")
                self._open = self._open or bool(parts or spoken)
                if spoken and not self._skip_turn:
                    said += spoken
                    if LEAK.search(said):       # yazı sesten önce gelir: kod okunmadan kesilir, işi başkası bitirir
                        print("Gemini araç çağrısını söze döktü, susturuldu.")
                        self.interrupt()
                        said = ""
                        if not self.get_hush():
                            self.on.get("on_leak", lambda used: None)(used)
                    self._mine.extend((time.monotonic(), w) for w in re.findall(r"\w+", fold(spoken)))
                for part in parts:
                    if part.inline_data and part.inline_data.data and not self._skip_turn and not self.get_hush():
                        self._audio.put(part.inline_data.data)
                if content.interrupted:
                    self._clear()
                if content.interrupted or content.turn_complete:
                    user()
                    if self._turn and content.turn_complete and not used and not self._skip_turn and not self.get_hush():
                        self._pool.submit(self._missed, self._turn, bool(said.strip()))     # açık komut verildi ama Gemini hiçbir şey yapmadı
                    self._turn = {}
                    if said.strip() and not self.get_hush():
                        self.on["on_reply"](" ".join(said.split()))
                    heard, said, used, self._skip_turn, self._open = "", "", [], False, False
                    if not self.speaking and self._audio.empty() and not tasks:
                        self.on["on_state"]("dinliyor")
                    if leaving and not tasks:
                        return

    def _sure(self, turn):
        """Kullanıcının sözü açık bir hazır komutsa ("Chrome'u kapat") onu yapar; Gemini'nin seçtiği araç yanlış olabilir. Turda bir kez."""
        with self._turn_lock:
            if "sonuc" not in turn:
                turn["sonuc"] = self.on.get("on_sure", lambda words: None)(turn["soz"])
            return turn["sonuc"]

    def _missed(self, turn, spoke):
        found = self._sure(turn)
        if found:
            self.on.get("on_missed", lambda *a: None)(*found, spoke)

    async def _use_tool(self, session, call):
        from google.genai import types
        began = time.monotonic()
        self.on["on_state"]("dusunuyor")
        self.on["on_tool"](call.name)

        key = f"{call.name} {sorted((call.args or {}).items())}"
        again = call.name in ONCE and began - self._recent.get(key, -99) < 10
        self._recent = {k: v for k, v in self._recent.items() if began - v < 10} | {key: began}

        hushed, turn = self.get_hush(), self._turn

        def work():
            if hushed:
                return "Toplantı sürüyor, bu söz toplantıya iletildi. Hiçbir şey söyleme."
            if again:
                return "Bu az önce yapıldı, ikinci kez yapılmadı."
            try:
                found = turn and self._sure(turn)
                if found:
                    return found[0] or "Tamam, yapıldı."
                return str(self.tools[call.name].call(call.args))
            except KeyError:
                return "Böyle bir araç yok."
            except Exception as e:  # araç hatası konuşmayı koparmasın
                return f"Araç hatası: {e}"
        result = await asyncio.get_running_loop().run_in_executor(self._pool, work)
        # Uzun işte Gemini araya "bakıyorum" der; sonuç o söz bitince ayrıca söylensin.
        if self._session is not session:
            return  # bu arada karakter değişti, eski bağlantı kapandı
        slow = time.monotonic() - began > 2 and MODELS[self._model % len(MODELS)] in CAN_SCHEDULE
        try:
            await session.send_tool_response(function_responses=[
                types.FunctionResponse(id=call.id, name=call.name, response={"result": result[:12000]},
                                       **({"scheduling": "WHEN_IDLE"} if slow else {}))])
        except Exception as e:  # sonuç hazır olduğunda bağlantı kapanmış olabilir
            print("Araç sonucu iletilemedi:", type(e).__name__)

    def _player(self, run):
        """Hoparlör değişir ya da Bluetooth koparsa ses yeniden açılır; konuşma sessiz kalmaz."""
        told = False
        while run == self._run_id:
            if self._play_stream(run):
                return
            if not told:
                told = True
                self.on["on_error"]("Hoparlöre ulaşamıyorum, yeniden deniyorum.")
            self._clear()
            time.sleep(1.5)

    def _play_stream(self, run) -> bool:
        """Hata olursa False."""
        step, timbre, me = RATE_OUT // 25 * 2, Timbre(self.get_depth()), f"canli-{run}"
        try:
            with sd.RawOutputStream(samplerate=RATE_OUT, channels=1, dtype="int16") as out:
                while run == self._run_id:
                    try:
                        data = self._audio.get(timeout=0.35)
                    except queue.Empty:
                        if self.speaking:
                            self.speaking = False
                            self.floor.leave(me)
                            self.on["on_level"](0.0)
                            if run == self._run_id:
                                self.on["on_state"]("dinliyor")
                        continue
                    cut = self._cut
                    if not self.speaking:
                        if not self.floor.take(me, lambda: run == self._run_id and cut == self._cut and not self.get_hush()):
                            continue
                        self.speaking = True
                        self.on["on_state"]("konusuyor")
                    data = timbre(data)
                    for i in range(0, len(data) - len(data) % 2, step):
                        if run != self._run_id or cut != self._cut or self.get_hush():
                            break
                        part = data[i:i + step]
                        self.on["on_level"](min(1.0, float(np.sqrt(np.mean(np.frombuffer(part, np.int16).astype(np.float32) ** 2))) / 5000))
                        part = louder(part, self.settings["asistan_ses"])
                        self.echo.played(part)
                        out.write(part)
            return True
        except Exception as e:
            print("Canlı ses çalınamadı:", e)
            return False
        finally:
            self.speaking = False
            self.floor.leave(me)
