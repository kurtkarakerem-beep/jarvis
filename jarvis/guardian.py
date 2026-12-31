"""Yüz kilidi ekranı, izinler, yüz tanıtma ve dünya kameraları pencereleri."""
from __future__ import annotations

import ctypes
import math
import threading
import time
from ctypes import wintypes

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPixmap, QRadialGradient
from PyQt6.QtWidgets import QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QVBoxLayout, QWidget

from . import cams, dil, face
from .hud import DISPLAY, font, ink, Skin, text
from .rings import Rings
from .tools import ToolError

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.OpenInputDesktop.restype = ctypes.c_void_p
user32.CloseDesktop.argtypes = [ctypes.c_void_p]


def windows_locked() -> bool:
    """Windows'un kendi kilit ekranı açık mı?"""
    desk = user32.OpenInputDesktop(0, False, 0x0100)
    if desk:
        user32.CloseDesktop(desk)
    return not desk


class Shield:
    """Kilitliyken klavyeyi ve fareyi yutar; yalnız Enter'ı haber verir. Windows'un kendi şifre ekranında etkisi yoktur.

    Ctrl+Alt+Del'i hiçbir program tutamaz. Jarvis kapanırsa kanca da kalkar; arayüzü donarsa HUNG saniye sonra tuşlar serbest kalır."""
    HUNG, RENEW = 20.0, 2000

    def __init__(self, on_enter):
        self.on_enter, self.beat, self._thread, self._id, self._ready = on_enter, time.monotonic(), None, 0, threading.Event()

    def start(self):
        if self._thread is None and QGuiApplication.platformName() == "windows":
            self.beat = time.monotonic()
            self._ready.clear()
            self._thread = threading.Thread(target=self._run, daemon=True, name="kilit-kalkani")
            self._thread.start()

    def stop(self):
        if self._thread:
            self._ready.wait(2)
            user32.PostThreadMessageW(self._id, 0x12, 0, 0)
            self._thread.join(2)
            self._thread = None

    def swallow(self, mouse: bool, what: int, key: int = 0, extra: int = 0) -> bool:
        """Bu olay yutulsun mu? Bırakma olayları geçer ki kilitten önce basılı tutulan tuş takılı kalmasın."""
        if time.monotonic() - self.beat > self.HUNG:
            return False
        if mouse:
            return what not in (0x202, 0x205, 0x208, 0x20C)
        if what not in (0x100, 0x104):
            return False
        if key == 0x0D:
            self.on_enter()
        return True

    def _run(self):
        user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")

        class Key(ctypes.Structure):
            _fields_ = [("key", wintypes.DWORD), ("scan", wintypes.DWORD), ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

        class Mouse(ctypes.Structure):
            _fields_ = [("pt", wintypes.POINT), ("data", wintypes.DWORD), ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]
        kind = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user.CallNextHookEx.argtypes, user.CallNextHookEx.restype = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM], ctypes.c_ssize_t
        user.SetWindowsHookExW.argtypes, user.SetWindowsHookExW.restype = [ctypes.c_int, kind, ctypes.c_void_p, wintypes.DWORD], ctypes.c_void_p
        user.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
        user.SetTimer.argtypes, user.SetTimer.restype = [ctypes.c_void_p, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p], ctypes.c_size_t
        kernel.GetModuleHandleW.restype, kernel.GetModuleHandleW.argtypes = ctypes.c_void_p, [wintypes.LPCWSTR]

        def catch(mouse):
            def seen(code, what, where):
                if code >= 0:
                    info = ctypes.cast(where, ctypes.POINTER(Mouse if mouse else Key)).contents
                    if self.swallow(mouse, what, 0 if mouse else info.key, info.extra):
                        return 1
                return user.CallNextHookEx(None, code, what, where)
            return kind(seen)
        calls, module = {13: catch(False), 14: catch(True)}, kernel.GetModuleHandleW(None)
        hook = lambda: [h for h in (user.SetWindowsHookExW(n, call, module, 0) for n, call in calls.items()) if h]
        message, self._id = wintypes.MSG(), kernel.GetCurrentThreadId()
        user.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)
        hooks = hook()
        user.SetTimer(None, 0, self.RENEW, None)
        self._ready.set()
        while user.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == 0x113:        # Windows yavaş kancayı sessizce atar: önce yenisini tak, sonra eskisini çöz
                old, hooks = hooks, hook()
                for h in old:
                    user.UnhookWindowsHookEx(h)
        for h in hooks:
            user.UnhookWindowsHookEx(h)


class LockScreen(QWidget):
    """Bir ekranı tümüyle örter. Yalnızca Jarvis kaldırır."""
    password = pyqtSignal()

    def __init__(self, screen, main, hint):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.main, self.hint, self.free, self.rings, self.began = main, hint, False, Rings(), time.monotonic()
        self.setWindowTitle("Kilitli")
        self.setGeometry(screen.geometry())
        self.setCursor(Qt.CursorShape.BlankCursor)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(40 if main else 500)
        self.lifted = 0.0

    def _tick(self):
        now = time.monotonic()
        if now - self.lifted > .5:
            self.lifted = now
            self.raise_()
        if self.main:
            self.update()

    def keyPressEvent(self, e):
        """Kalkanın olmadığı yerde (Mac) de yalnız Enter işe yarar."""
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not e.isAutoRepeat():
            self.password.emit()

    def closeEvent(self, e):
        e.accept() if self.free else e.ignore()

    def lift(self):
        self.free = True
        self.timer.stop()
        self.close()
        self.deleteLater()

    def paintEvent(self, _):
        p, s, w, h = QPainter(self), Skin.now, self.width(), self.height()
        p.fillRect(self.rect(), QColor(s.bg))
        if not self.main:
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t, r = time.monotonic() - self.began, min(w, h) * .25
        glow = QRadialGradient(w / 2, h * .36, r * 2)
        glow.setColorAt(0, ink(s.main, 60))
        glow.setColorAt(1, ink(s.main, 0))
        p.fillRect(self.rect(), glow)
        self.rings.draw(p, w / 2, h * .36, r, t * 2, .25 + .1 * math.sin(t * 2), s, 0, min(1.0, t / 1.2), ink)
        text(p, QRectF(0, h * .66, w, h * .08), "Bu bilgisayar Jarvis tarafından kilitlenmiştir", s.text, font(max(20, round(h * .036)), 400, DISPLAY), Qt.AlignmentFlag.AlignCenter)
        text(p, QRectF(0, h * .745, w, h * .05), self.hint, s.dim, font(max(13, round(h * .018))), Qt.AlignmentFlag.AlignCenter)
        text(p, QRectF(0, h * .86, w, h * .05), "Windows şifrenle açmak için Enter'a bas", s.text, font(max(14, round(h * .021))), Qt.AlignmentFlag.AlignCenter)


class Lock:
    """Bütün ekranların örtüsü. on_password: Windows parolası doğru girildi."""

    def __init__(self, on_password):
        self.on_password, self.covers, self.timer, self.seen = on_password, [], None, False
        self.shield, self.pulse = Shield(self._enter), QTimer()
        self.pulse.timeout.connect(self._beat)

    @property
    def on(self):
        return bool(self.covers)

    def _beat(self):
        self.shield.beat = time.monotonic()

    def _enter(self):
        """Kalkanın iş parçacığından gelir; sinyal arayüze taşır."""
        try:
            for cover in self.covers[:1]:
                cover.password.emit()
        except RuntimeError:                # örtü tam o anda kalktı
            pass

    def show(self, name):
        if self.covers:
            return
        first = QGuiApplication.primaryScreen()
        for screen in QGuiApplication.screens():
            cover = LockScreen(screen, screen is first, f"{name}, kameraya bakınca açılır.")
            cover.password.connect(self.ask)
            self.covers.append(cover)
            cover.show()
        self.covers[0].activateWindow()
        self.pulse.start(1000)
        self.shield.start()

    def ask(self):
        """Windows'u kilitler; parola girilip masaüstü geri gelince örtüyü de kaldırır. Parolayı biz görmeyiz."""
        if self.timer or not user32.LockWorkStation():
            return
        self.seen, self.timer = False, QTimer()
        self.timer.timeout.connect(self._watch)
        self.timer.start(400)
        QTimer.singleShot(8000, self._give_up)

    def _give_up(self):
        if self.timer and not self.seen:
            self._end()

    def _end(self):
        self.timer.stop()
        self.timer = None

    def _watch(self):
        if windows_locked():
            self.seen = True
        elif self.seen:
            self._end()
            self.on_password()

    def hide(self):
        self.shield.stop()
        self.pulse.stop()
        for cover in self.covers:
            cover.lift()
        self.covers = []


def line(words, name="", wrap=True):
    w = QLabel(words)
    w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


def languages(code) -> QComboBox:
    """Bütün diller; yazarak da aranır."""
    pick = QComboBox()
    pick.setProperty("oldugu_gibi", True)
    pick.setEditable(True)
    pick.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    for key, own, english in dil.LANGS:
        pick.addItem(own if own == english else f"{own}  ·  {english}", key)
    pick.completer().setFilterMode(Qt.MatchFlag.MatchContains)
    pick.completer().setCompletionMode(pick.completer().CompletionMode.PopupCompletion)
    pick.setCurrentIndex(max(0, pick.findData(code)))
    pick.lineEdit().editingFinished.connect(lambda: pick.setEditText(pick.itemText(pick.currentIndex())))      # yarım yazı kalmasın
    return pick


class CallBox(QComboBox):
    """"Sana ne diyeyim?": hazır seçenekler ya da kendi yazdığı."""
    READY = ("Adımla seslen", "Efendim", "Reisim", "Patron", "Hocam", "Kaptan")

    def __init__(self, call=""):
        super().__init__()
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.addItems(self.READY)
        ready = next((i for i, x in enumerate(self.READY) if x.lower() == call.lower()), None)
        if ready is not None:
            self.setCurrentIndex(ready)
        elif call:
            self.setCurrentIndex(-1)            # seçenekler çevrilince yazılan söz silinmesin
            self.setEditText(call)
        else:
            self.setCurrentIndex(0)

    def value(self) -> str:
        said = " ".join(self.currentText().split())[:30]
        if not said or said in (self.READY[0], self.itemText(0)):
            return ""
        return said.lower() if said in self.READY else said


class MeetDialog(QDialog):
    """İlk açılış: dil, ad ve hitap. İzinlerden önce, bir kez sorulur."""

    def __init__(self, parent, core):
        super().__init__(parent)
        self.core, s, new = core, core.settings, not core.settings["izin_soruldu"]
        self.setWindowTitle("Tanışalım")
        self.setMinimumWidth(560)
        box = QVBoxLayout(self)
        box.setContentsMargins(34, 30, 34, 28)
        box.setSpacing(8)
        box.addWidget(line("Tanışalım", "title"))
        box.addWidget(line("Seninle nasıl konuşayım? Hepsini sonra Ayarlar'dan değiştirebilirsin.", "dim"))
        self.start = s["dil"]
        self.tongue = languages(dil.system_code() if new else s["dil"])
        self.name = QLineEdit("" if s["kullanici_adi"] == "Efendim" else s["kullanici_adi"])
        self.name.setPlaceholderText("Adını yaz")
        self.name.setMaxLength(40)
        self.call = CallBox(s["hitap"] or ("" if new else "reisim"))
        for title, w in (("Dil", self.tongue), ("Adın ne?", self.name), ("Sana ne diyeyim?", self.call)):
            box.addSpacing(8)
            box.addWidget(line(title))
            w.setAccessibleName(title)
            box.addWidget(w)
        box.addWidget(line("Listeden seç ya da istediğin sözü yaz.", "dim"))
        box.addSpacing(8)
        self.sample = line("", "title")
        self.sample.setStyleSheet("font-size: 17px")
        box.addWidget(self.sample)
        self.note = line("", "dim")
        box.addWidget(self.note)
        row = QHBoxLayout()
        row.addStretch()
        ok = QPushButton("Devam")
        ok.setObjectName("primary")
        ok.setDefault(True)
        ok.clicked.connect(self.save)
        row.addWidget(ok)
        box.addLayout(row)
        self.name.textChanged.connect(self.show_sample)
        self.call.editTextChanged.connect(self.show_sample)
        self.tongue.currentIndexChanged.connect(self.speak)
        self.speak()
        self.name.setFocus()

    def speak(self, *_):
        code = self.tongue.currentData() or "tr"
        dil.use(code)
        self.note.setText("" if dil.packed(code) or self.core.brain.ready else "Bu dilin ekran yazıları Gemini ile çevrilir. Ayarlar'a anahtarını koyana kadar İngilizce görünür.")
        self.show_sample()

    def show_sample(self, *_):
        called = self.call.value() or self.name.text().strip()
        self.sample.setText(f"“Selam {called}, ne yaptın, iyi misin? Ben hazırım.”" if called else "")

    def save(self):
        self.core.settings.update(dil=self.tongue.currentData() or "tr", kullanici_adi=self.name.text().strip() or "Efendim", hitap=self.call.value(), tanisildi=True)
        self.accept()

    def reject(self):
        """Kapatılırsa seçilenler geçerli olsun; bir daha sorulmasın."""
        self.save()


class PermissionDialog(QDialog):
    """Neye izin verildiği tek yerde. İstenince “izinler” sözüyle yeniden açılır."""
    ROWS = (("canli_izin", "Mikrofonla canlı konuş", "Sesin yanıt için Google Gemini'ye gider."),
            ("izle_ekran", "Konuşurken ekranımı gör", "Ekran görüntüsü Google Gemini'ye gider. Şifre, banka ve gizli sekme pencereleri gönderilmez."),
            ("tepki", "El sallamama ve gülmeme karşılık ver", "Kamera açıkken çalışır, görüntü bilgisayardan çıkmaz."),
            ("yuz_takip", "Yüzümü takip et", "Kamera arka planda açık kalır. Görüntü bilgisayardan çıkmaz."),
            ("yuz_kilit", "Başka bir yüz görünce kilitle", "Önce yüzünü tanıtırsın. İyi bir fotoğraf düz kamerayı kandırabilir; Windows şifrenin yerine geçmez."),
            ("yuz_yok", "Yüzüm kaybolunca da kilitle", "Kameradan 12 saniye çıkarsan kilitler, dönünce kendiliğinden açar."),
            ("telefon_acik", "Telefonumdan bağlanayım", "Yalnızca aynı Wi-Fi'daki, kodu okutan telefon."),
            ("uyandirma", "“Jarvis uyan” deyince kapalıyken de açıl", "Windows açılınca küçük bir dinleyici başlar. Mikrofon simgesi görünür, ses bilgisayardan çıkmaz."),
            ("sormadan", "Sormadan yap", "İstediğin işi hemen yapar. Silme gibi geri dönüşü olmayan işlerde yine sorar."))

    def __init__(self, parent, core):
        super().__init__(parent)
        self.core, s, fresh = core, core.settings, core.fresh
        self.setWindowTitle("İzinler")
        self.setMinimumWidth(780)
        box = QVBoxLayout(self)
        box.setContentsMargins(26, 24, 26, 22)
        box.setSpacing(4)
        box.addWidget(line("Şunlara izin veriyor musun?", "title"))
        box.addWidget(line("Hepsi senin seçimin. Sonra değiştirmek için “izinler” de.", "dim"))
        self.code = QLineEdit()
        if fresh:
            self.code.setPlaceholderText("Özel notların için bir sayı şifresi, en az 4 rakam (istersen)")
            self.code.setEchoMode(QLineEdit.EchoMode.Password)
            box.addWidget(self.code)
        self.boxes = {}
        for key, title, about in self.ROWS:
            check = QCheckBox(title)
            check.setChecked(bool(s[key]) and not fresh)
            box.addWidget(check)
            note = line(about, "dim")
            note.setContentsMargins(26, 0, 0, 5)
            box.addWidget(note)
            self.boxes[key] = check
        self.boxes["yuz_yok"].setChecked(bool(s["yuz_yok"] and s["yuz_kilit"]) and not fresh)
        self.boxes["yuz_yok"].toggled.connect(lambda on: on and self.boxes["yuz_kilit"].setChecked(True))
        self.boxes["yuz_kilit"].toggled.connect(lambda on: on or self.boxes["yuz_yok"].setChecked(False))
        self.boxes["yuz_kilit"].toggled.connect(lambda on: on and self.boxes["yuz_takip"].setChecked(True))
        self.boxes["yuz_takip"].toggled.connect(lambda on: on or self.boxes["yuz_kilit"].setChecked(False))
        self.problem = line("", "warn")
        box.addWidget(self.problem)
        row = QHBoxLayout()
        row.addStretch()
        ok = QPushButton("Tamam")
        ok.setObjectName("primary")
        ok.clicked.connect(self.save)
        row.addWidget(ok)
        box.addLayout(row)

    def save(self):
        code = self.code.text().strip()
        if code and (not code.isdigit() or not 4 <= len(code) <= 12):
            self.problem.setText("Şifre 4 ile 12 arasında rakamdan oluşsun.")
            return
        picked = {key: check.isChecked() for key, check in self.boxes.items()}
        follow, guard, away = picked.pop("yuz_takip"), picked.pop("yuz_kilit"), picked.pop("yuz_yok")
        if code:
            for which in ("ozel", "kerem"):
                self.core.pins.change(which, code)
        self.core.settings.update(izin_soruldu=True, **picked)
        self.core.fresh = False
        self.wants = follow, guard, away
        self.accept()


class FaceDialog(QDialog):
    """Modelleri bir kez indirir ve sahibinin yüzünü tanır."""
    step, ended = pyqtSignal(str), pyqtSignal(str)

    def __init__(self, parent, core):
        super().__init__(parent)
        self.core, self.busy = core, False
        self.setWindowTitle("Yüzümü tanıt")
        self.setFixedWidth(470)
        size = sum(s for name, (_, s, _) in face.FILES.items() if not (face.MODELS / name).exists()) / 1e6
        self.status = line("Işık yüzüne vursun, kamerada yalnız sen ol." + (f" Önce yüz modelleri iner: {size:.0f} MB, Hugging Face ve Google'dan, bir kez." if size > .1 else ""), "dim")
        self.start = QPushButton("İndir ve başla" if size > .1 else "Başla")
        self.start.setObjectName("primary")
        self.start.clicked.connect(self.begin)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(14)
        box.addWidget(line("Yüzümü tanıt", "title"))
        box.addWidget(line("Fotoğrafın saklanmaz. Yüzünün sayılara çevrilmiş özeti bu bilgisayarda şifreli durur, internete gitmez. “Yüzümü unut” deyince silinir.", "dim"))
        box.addWidget(self.status)
        box.addWidget(self.start, alignment=Qt.AlignmentFlag.AlignRight)
        self.step.connect(self.status.setText)
        self.ended.connect(self._ended)

    def begin(self):
        if self.busy:
            return
        self.busy = True
        self.start.setEnabled(False)

        def work():
            try:
                problem = self.core.learn_face(self.step.emit)
            except (ToolError, RuntimeError, OSError) as e:
                problem = str(e) if isinstance(e, (ToolError, RuntimeError)) else "Yüz modelleri inmedi, internetine bak."
            except Exception as e:
                print("Yüz tanınamadı:", type(e).__name__, str(e)[:120])
                problem = "Bir sorun çıktı, yeniden dener misin?"
            self.ended.emit(problem)
        threading.Thread(target=work, daemon=True, name="yuz-tanit").start()

    def _ended(self, problem):
        self.busy = False
        self.start.setEnabled(True)
        if problem:
            self.status.setText(problem)
            self.start.setText("Yeniden dene")
        else:
            self.accept()

    def reject(self):
        if not self.busy:
            super().reject()


class CameraWall(QDialog):
    """Herkese açık resmî kameralar. Seçilen kamera 15 saniyede bir yenilenir."""
    listed, arrived, failed = pyqtSignal(str, object), pyqtSignal(str, bytes), pyqtSignal(str)

    def __init__(self, parent, place="Londra", words=""):
        super().__init__(parent)
        self.setWindowTitle("Dünya kameraları")
        self.resize(940, 600)
        self.rows, self.now, self.words, self.picture = [], None, words, None
        self.place, self.search, self.list, self.view = QComboBox(), QLineEdit(), QListWidget(), QLabel()
        self.place.addItems(list(cams.CREDIT))
        self.place.setCurrentText(place)
        self.place.setAccessibleName("Yer")
        self.search.setPlaceholderText("Cadde ya da yer ara")
        self.search.textChanged.connect(self._fill)
        self.list.currentItemChanged.connect(lambda item, _: item and self.watch(item.data(256)))
        self.page = QPushButton("Canlı yayını Chrome'da aç")
        self.page.setObjectName("primary")
        self.page.clicked.connect(lambda: self.now and self._later(lambda row=self.now: cams.open_page(row)))
        self.page.hide()
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.view.setMinimumSize(560, 420)
        self.title, self.credit = line("Kameralar geliyor", "state"), line("", "dim")
        left, right = QVBoxLayout(), QVBoxLayout()
        for w in (self.place, self.search, self.list):
            w.setFixedWidth(270)
            left.addWidget(w)
        for w, k in ((self.title, 0), (self.view, 1), (self.page, 0), (self.credit, 0)):
            right.addWidget(w, k)
        box = QHBoxLayout(self)
        box.setContentsMargins(20, 20, 20, 20)
        box.setSpacing(16)
        box.addLayout(left)
        box.addLayout(right, 1)
        self.listed.connect(self._listed)
        self.arrived.connect(self._arrived)
        self.failed.connect(self.title.setText)
        self.place.currentTextChanged.connect(self.load)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(15_000)
        self.load(place)

    def _later(self, job):
        def work():
            try:
                job()
            except ToolError as e:
                self.failed.emit(str(e))
        threading.Thread(target=work, daemon=True, name="kameralar").start()

    def load(self, place):
        self.credit.setText(cams.CREDIT[place])
        self._later(lambda: self.listed.emit(place, cams.cameras(place)))

    def _listed(self, place, rows):
        if place != self.place.currentText():
            return
        self.rows = sorted(rows, key=lambda r: cams.fold(r["ad"]))
        self._fill()
        try:
            self.watch(self.rows[0] if self.rows and "sayfa" in self.rows[0] and not self.words else cams.pick(self.rows, self.words))
        except ToolError as e:
            self.title.setText(str(e))
        self.words = ""

    def _fill(self):
        from PyQt6.QtWidgets import QListWidgetItem
        want = cams.fold(self.search.text())
        self.list.blockSignals(True)
        self.list.clear()
        for row in self.rows:
            if want in cams.fold(row["ad"]):
                item = QListWidgetItem(row["ad"])
                item.setData(256, row)
                self.list.addItem(item)
        self.list.blockSignals(False)

    def watch(self, row):
        self.now = row
        self.title.setText(f"{row['ad']}, {row['yer']}")
        self.page.setVisible("sayfa" in row)
        self.page.setText("Canlı yayını Chrome'da aç" if row.get("resmi") else "Chrome'da ara")
        if "sayfa" in row:
            self.picture = None
            self.view.setText(cams.about(row))
        self.refresh()

    def refresh(self):
        row = self.now
        if row and "sayfa" not in row and self.isVisible():
            self._later(lambda: self.arrived.emit(row["kod"], cams.picture(row)))

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh()

    def _arrived(self, name, data):
        if self.now and name == self.now["kod"]:
            image = QImage.fromData(data)
            if not image.isNull():
                self.picture = QPixmap.fromImage(image)
                self._show()

    def _show(self):
        if self.picture:
            self.view.setPixmap(self.picture.scaled(self.view.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._show()
