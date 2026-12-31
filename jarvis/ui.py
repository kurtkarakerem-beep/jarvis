"""JARVIS arayüzü."""
from __future__ import annotations

import base64
import html
import os
import re
import threading
import time
import urllib.parse
from pathlib import Path

import psutil
from PyQt6.QtCore import QBuffer, QPoint, QRect, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QCursor, QGuiApplication, QImage, QKeySequence, QPixmap, QShortcut
from PyQt6.QtWidgets import (QScrollArea, QApplication, QCheckBox, QComboBox, QDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QMainWindow, QMenu, QPlainTextEdit, QPushButton, QSlider, QSpinBox, QStackedWidget, QTabWidget,
                             QSystemTrayIcon, QTextBrowser, QVBoxLayout, QWidget)

from . import hud, persona, store, tools, windows, world
from .hologram import HoloView
from .scan import ScanView
from .pilot import HandPilot
from .buddy import Buddy
from .hud import CoreView, DockItem, GrabFrame, Hud, Panel, PlanPanel, Skin, Straight, SystemPanel, Tab, TimePanel, TopItem, WeatherPanel
from . import about, ariza, cyber, deck, dil, gosterge, guardian, logo, reaktor, rings, worktop
from .live import VOICES as LIVE_VOICES

STYLE = """
* { font-family: 'Segoe UI Variable Text', 'Segoe UI'; font-size: 14px; color: %(text)s; }
QMainWindow, QDialog, #page { background: %(bg)s; }
QToolTip, QMenu { background: %(card)s; color: %(text)s; border: 1px solid %(line)s; padding: 4px; }
QMenu::item { padding: 9px 26px 9px 14px; } QMenu::item:selected { background: %(line)s; }
#title { font-family: 'Bahnschrift'; font-size: 28px; font-weight: 300; padding-top: 4px; }
#dim { color: %(dim)s; font-size: 13px; }
#warn { color: %(accent)s; font-size: 13px; }
#state { color: %(accent)s; font-size: 13px; }
#brand { font-family: 'Bahnschrift'; font-size: 26px; font-weight: 500; }
#asked { color: %(dim)s; font-size: 14px; }
#caption { font-size: 18px; }
#subtitle { font-size: 18px; }
QLineEdit, QPlainTextEdit, QTextBrowser, QListWidget, QComboBox, QSpinBox {
  background: %(card)s; border: 1px solid %(line)s; border-radius: 2px; padding: 7px 11px; min-height: 20px;
  selection-background-color: %(accent)s; selection-color: #06090b; }
QLineEdit:focus, QPlainTextEdit:focus { border-color: %(accent)s; }
#news { border: none; background: transparent; padding: 0; font-size: 13px; }
#news::item { padding: 5px 6px; } #news::item:hover, #news::item:selected { background: %(line)s; color: %(text)s; }
#command { background: %(card)s; border: 1px solid %(line)s; border-radius: 2px; padding: 0 20px; font-size: 16px; }
#command:focus { border-color: %(accent)s; }
QComboBox QAbstractItemView { background: %(card)s; }
QPushButton { background: transparent; border: 1px solid %(line)s; border-radius: 2px; padding: 9px 18px; }
QPushButton:hover { background: %(line)s; }
QPushButton:focus { border-color: %(accent)s; }
QPushButton:checked { background: %(line)s; border-color: %(accent)s; }
#primary { background: %(accent)s; border-color: %(accent)s; color: #06090b; font-weight: 600; }
#send { font-size: 14px; border: 1px solid %(line)s; border-radius: 2px; background: %(card)s; color: %(accent)s; padding: 0; }
#send:hover { background: %(line)s; }
#card { text-align: left; padding: 20px; font-size: 16px; border-radius: 2px; background: %(card)s; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid %(dim)s; border-radius: 3px; background: %(card)s; }
QCheckBox::indicator:checked { background: %(accent)s; border-color: %(accent)s; }
QTabWidget::pane { border: none; }
QTabBar::tab { padding: 9px 18px; background: transparent; color: %(dim)s; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: %(text)s; border-bottom-color: %(accent)s; }
QScrollBar:vertical { width: 5px; background: transparent; } QScrollBar::handle:vertical { background: %(line)s; border-radius: 2px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; } QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
"""

PRIVATE_MAIN = "#ffcf6b"   # özel mod
STATES = {"hazir": "Hazırım", "dusunuyor": "Düşünüyorum", "konusuyor": "Konuşuyorum", "dinliyor": "Seni dinliyorum", "anliyor": "Anlıyorum",
          "yukleniyor": "Ses tanıma yükleniyor", "baglaniyor": "Gemini'ye bağlanıyorum"}
LIVE_ASK = ("Canlı konuşmada mikrofonun açık kaldığı sürece duyduğu her ses Google'a (Gemini) gider. Ücretsiz anahtarda Google bu sesleri "
            "ürünlerini geliştirmek için kullanabilir ve insanlar dinleyebilir.\n\nMikrofonu kapattığın an gönderim durur. Özel mod şifreni "
            "söyleme, yaz.\n\nHayır dersen sesin bilgisayarında kalır: konuşmanı yerel ses tanıma çözer, cevabı Windows'un sesi okur. "
            "Evet dersen sen konuşurken ekranın da Gemini'ye gösterilir (üstteki “Ekranı izle” ile kapatılır; şifre ve banka pencereleri gönderilmez) ve bütün cevaplar aynı doğal Gemini sesiyle okunur; okunan metin de Google'a gider.")
MODELS = [("Gemini 3.5 Flash-Lite (hızlı, önerilen)", "gemini-3.5-flash-lite"), ("Gemini 3.8 Flash", "gemini-3.8-flash"),
          ("Gemini Helium (ücretsizde günde 20 istek)", "gemini-helium")]
APK = Path(__file__).with_name("telefon.apk")      # telefona kurulacak uygulama
PHOTOS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif")


def label(text="", name="", wrap=False):
    w = QLabel(text)
    w.setObjectName(name)
    w.setWordWrap(wrap)
    w.setTextFormat(Qt.TextFormat.PlainText)
    return w


def button(text, slot, name="", checkable=False):
    b = QPushButton(text)
    b.setObjectName(name)
    b.setCheckable(checkable)
    b.clicked.connect(slot)
    return b


def panel(*widgets, margins=16):
    frame = QFrame()
    frame.setObjectName("panel")
    box = QVBoxLayout(frame)
    box.setContentsMargins(margins, margins, margins, margins)
    for w in widgets:
        box.addWidget(w)
    return frame


class PinDialog(QDialog):
    """Şifre sorar; doğruysa kendiliğinden kapanır."""

    def __init__(self, parent, pins, name, title):
        super().__init__(parent)
        self.pins, self.name = pins, name
        self.setWindowTitle(title)
        self.setFixedWidth(340)
        self.field = QLineEdit()
        self.field.setEchoMode(QLineEdit.EchoMode.Password)
        self.field.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.field.setPlaceholderText("Şifre")
        self.field.setAccessibleName("Şifre")
        self.message = label("", "dim", True)
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box = QVBoxLayout(self)
        box.setContentsMargins(26, 24, 26, 24)
        box.setSpacing(14)
        head = label(title, "title")
        head.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for w in (head, self.field, self.message, button("Aç", self.submit, "primary")):
            box.addWidget(w)
        self.field.returnPressed.connect(self.submit)

    def submit(self):
        if self.result() == QDialog.DialogCode.Accepted:
            return
        if self.pins.check(self.name, self.field.text()):
            self.accept()
            return
        wait = self.pins.wait_seconds(self.name)
        self.message.setText(f"Çok fazla yanlış deneme. {wait} saniye bekle." if wait else "Şifre yanlış, tekrar dene.")
        self.field.clear()
        self.field.setFocus()


class ConfirmDialog(QDialog):
    def __init__(self, parent, question):
        super().__init__(parent)
        self.setWindowTitle("Onay")
        self.setMinimumWidth(460)
        text = QPlainTextEdit(question)
        text.setReadOnly(True)
        text.setMaximumHeight(240)
        if question.count("\n") > 9:  # kod onayı: rahat okunsun
            self.setMinimumSize(760, 560)
            text.setMaximumHeight(16777215)
        no, yes = button("Hayır", self.reject), button("Evet, yap", self.accept, "primary")
        no.setDefault(True)
        yes.setAutoDefault(False)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(no)
        row.addWidget(yes)
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 20, 22, 20)
        box.addWidget(label("Bunu yapmamı onaylıyor musun?", "subtitle"))
        box.addWidget(text)
        box.addLayout(row)
        no.setFocus()


class SettingsDialog(QDialog):
    def __init__(self, parent, core):
        super().__init__(parent)
        self.core, s = core, core.settings
        self.setWindowTitle("Ayarlar")
        self.setMinimumWidth(690)
        self.name, self.user, self.city = QLineEdit(s["asistan_adi"]), QLineEdit(s["kullanici_adi"]), QLineEdit(s["sehir"])
        self.city.setPlaceholderText("Örneğin Ankara")
        self.tongue, self.call = guardian.languages(s["dil"]), guardian.CallBox(s["hitap"])
        self.talk = QCheckBox("Cevapları sesli oku")
        self.talk.setChecked(s["konusma_acik"])
        self.camera = QSpinBox()
        self.camera.setRange(0, 9)
        self.camera.setValue(int(s["kamera_no"]))
        self.direct = QCheckBox("Sormadan yap (riskli işte sorar)")
        self.direct.setChecked(s["sormadan"])
        self.guard = QCheckBox("Pil ya da bellek sıkışınca haber ver")
        self.guard.setChecked(s["bekci"])
        self.wake = QCheckBox("Kapalıyken “Mikrofonu aç Jarvis”i bekle")
        self.wake.setChecked(s["sesle_ac"])
        self.clap = QCheckBox("Kapalıyken iki alkışla uyan")
        self.clap.setChecked(s["alkisla_ac"])
        self.clap.setEnabled(s["sesle_ac"])
        self.wake.toggled.connect(self.clap.setEnabled)
        self.watch = QCheckBox("Konuşurken ekranımı gör")
        self.watch.setChecked(s["izle_ekran"])
        self.barge = QCheckBox("O konuşurken söze girince sussun")
        self.barge.setChecked(s["soz_kes"])
        self.sift = QCheckBox("Video ve müzik sesini dinleme")
        self.sift.setChecked(s["ses_ayikla"])
        self.always = QCheckBox("Ben susarken de ekranımı izle")
        self.always.setToolTip("Gemini'nin ücretsiz sınırı daha hızlı dolar.")
        self.always.setChecked(s["izle_hep"])
        self.live = QCheckBox("Canlı ve doğal konuş (Gemini Live)")
        self.live.setChecked(s["canli_ses"])
        self.live_voice = QComboBox()
        for name in LIVE_VOICES:
            self.live_voice.addItem(name, name)
        self.live_voice.setCurrentIndex(max(0, self.live_voice.findData(s["canli_ses_adi"])))
        self.upper = QComboBox()
        for title, value in (("Kendisi bulsun", 0), ("1. ekran", 1), ("2. ekran", 2)):
            self.upper.addItem(title, value)
        self.upper.setCurrentIndex(max(0, self.upper.findData(int(s["ust_ekran"]))))
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("Kayıtlı. Değiştirmek için yenisini yapıştır" if core.brain.ready else "Buraya yapıştır")
        self.model = QComboBox()
        for title, value in MODELS:
            self.model.addItem(title, value)
        self.model.setCurrentIndex(max(0, self.model.findData(s["gemini_model"])))
        form = QFormLayout()
        form.setSpacing(12)
        for title, w in (("Asistanın adı", self.name), ("Senin adın", self.user), ("Sana ne diyeyim", self.call), ("Dil", self.tongue), ("Şehir", self.city),
                         ("Jarvis'in sesi", self.live_voice),
                         ("Kamera no", self.camera), ("Yukarıdaki ekran", self.upper), ("Gemini anahtarı", self.key),
                         ("Gemini modeli", self.model)):
            form.addRow(title, w)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        box.addWidget(label("Ayarlar", "title"))
        self.body, self.area = QWidget(), QScrollArea()         # orta kısım kayar, düğmeler hep görünür
        self.body.setObjectName("govde")
        self.area.setStyleSheet("QScrollArea, #govde { background: transparent; border: 0; }")
        self.area.setWidgetResizable(True)
        self.area.setWidget(self.body)
        box.addWidget(self.area, 1)
        inner = QVBoxLayout(self.body)
        inner.setContentsMargins(0, 0, 14, 0)
        inner.setSpacing(12)
        checks = QGridLayout()
        checks.setHorizontalSpacing(24)
        checks.setVerticalSpacing(10)
        for i, w in enumerate((self.direct, self.guard, self.live, self.talk, self.watch, self.always, self.wake, self.clap, self.barge, self.sift)):
            checks.addWidget(w, i // 2, i % 2)
        self.loud, self.air = QSlider(Qt.Orientation.Horizontal), QSlider(Qt.Orientation.Horizontal)
        self.loud.setRange(10, 150)
        self.air.setRange(0, 100)
        self.loud.setValue(int(s["asistan_ses"]))
        self.air.setValue(int(s["arka_duzey"]) if s["arka_ses"] else 0)
        for slider, title, tip in ((self.loud, "Asistan sesi", "Yalnız Jarvis'in sesi. Bilgisayarın sesi değişmez."), (self.air, "Arka ses", "En solda kapalı.")):
            slider.setAccessibleName(title)
            slider.setToolTip(tip)
            form.addRow(title, slider)
        self.before = {k: s[k] for k in ("asistan_ses", "arka_duzey", "arka_ses")}
        self.loud.valueChanged.connect(lambda v: s.values.update(asistan_ses=v))       # kaydırırken duyulsun
        self.air.valueChanged.connect(lambda v: s.values.update(arka_duzey=v, arka_ses=v > 0))
        self.duck = QCheckBox("Video açıkken ben konuşunca videoyu kıs")
        self.duck.setChecked(s["video_kis"])
        self.intro = QCheckBox("Açılış gösterisi")
        self.intro.setChecked(s["acilis"])
        checks.addWidget(self.duck, 5, 0)
        checks.addWidget(self.intro, 5, 1)
        self.alarm = QCheckBox("Hata olunca kırmızı alarm")
        self.alarm.setChecked(s["hata_alarmi"])
        checks.addWidget(self.alarm, 6, 0)
        inner.addLayout(form)
        inner.addLayout(checks)
        inner.addWidget(label("Anahtarı aistudio.google.com/apikey adresinden ücretsiz alırsın. Bu bilgisayarda şifreli saklanır. "
                            "Ücretsiz kullanımda Google yazdıklarını inceleyebilir; şifre ve özel bilgi yazma. Konuşurken ekranın "
                            "değiştikçe Google'a gider; şifre, banka ve gizli sekme pencereleri açıkken gönderilmez.\n\nBazı bölümler Alp Ünlü'nün JARVIS V3'ünden "
                            "uyarlandı (LISANS-JARVIS-V3.md).", "dim", True))
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Vazgeç", self.reject))
        row.addWidget(button("Kaydet", self.save, "primary"))
        box.addLayout(row)
        for w in (self.tongue, self.call, self.live_voice, self.camera, self.upper, self.model, self.loud, self.air):
            w.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            w.installEventFilter(self)

    def eventFilter(self, w, e):
        """Pencereyi kaydırırken tekerlek, altından geçen ayarı değiştirmesin."""
        if e.type() == e.Type.Wheel:
            e.ignore()
            return True
        return super().eventFilter(w, e)

    def showEvent(self, e):
        super().showEvent(e)
        self.fit((self.parentWidget() or self).screen().availableGeometry())

    def fit(self, room):
        """Ekranın kullanılabilir yerine sığar, dışına taşmaz."""
        edge = max(32, self.frameGeometry().height() - self.height())        # başlık çubuğu
        bar = self.area.verticalScrollBar().sizeHint().width()
        width = min(max(690, self.body.minimumSizeHint().width() + 52 + bar), room.width() - 20)      # uzun dillerde genişler
        self.setMinimumWidth(min(690, width))
        inside = self.body.layout().totalHeightForWidth(width - 48 - bar)
        rest = self.layout().sizeHint().height() - self.area.sizeHint().height()
        self.resize(width, min(max(inside, self.body.sizeHint().height()) + rest + 4, room.height() - edge - 16))
        x = min(max(self.x(), room.left() + 8), room.right() - self.width() - 8)
        y = min(max(self.y(), room.top() + 8), room.bottom() - self.height() - edge - 6)
        self.move(max(room.left(), x), max(room.top(), y))

    def reject(self):
        self.core.settings.values.update(self.before)
        super().reject()

    def save(self):
        self.core.settings.update(
            asistan_ses=self.loud.value(), arka_ses=self.air.value() > 0, arka_duzey=self.air.value() or self.before["arka_duzey"], video_kis=self.duck.isChecked(), acilis=self.intro.isChecked(), hata_alarmi=self.alarm.isChecked(),
            asistan_adi=self.name.text().strip() or "Jarvis", kullanici_adi=self.user.text().strip() or "Efendim", hitap=self.call.value(), dil=self.tongue.currentData() or "tr", tanisildi=True,
            sehir=self.city.text().strip(), konusma_acik=self.talk.isChecked(),
            kamera_no=self.camera.value(), sormadan=self.direct.isChecked(), bekci=self.guard.isChecked(), izle_ekran=self.watch.isChecked(), izle_hep=self.always.isChecked(), sesle_ac=self.wake.isChecked(), alkisla_ac=self.clap.isChecked(), soz_kes=self.barge.isChecked(), ses_ayikla=self.sift.isChecked(),
            canli_ses=self.live.isChecked(), canli_ses_adi=self.live_voice.currentData(),
            ust_ekran=self.upper.currentData(), gemini_model=self.model.currentData())
        if self.key.text().strip():
            self.core.vault.set("gemini_key", self.key.text().strip())
        self.accept()


class SkillsDialog(QDialog):
    """Eklenmiş özellikler: aç, kapat, sil, yenisini iste."""

    def __init__(self, parent, core):
        super().__init__(parent)
        self.core = core
        self.setWindowTitle("Özellikler")
        self.setMinimumSize(560, 460)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.itemChanged.connect(lambda i: core.skills.set_enabled(i.data(256), i.checkState() == Qt.CheckState.Checked))
        self.wish = QLineEdit()
        self.wish.setPlaceholderText("Örneğin: dolar ve euro kurunu söyle")
        self.wish.returnPressed.connect(self.ask)
        self.note = label("", "dim", True)
        row = QHBoxLayout()
        row.addWidget(self.wish, 1)
        row.addWidget(button("Yaz ve ekle", self.ask, "primary"))
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        for w in (label("Özellikler", "title"), label("Ne istediğini yaz, kodunu ben yazar, dener ve eklerim. Program çalıştıran ya da dosya silen kod olursa önce sana gösteririm.", "dim", True)):
            box.addWidget(w)
        box.addLayout(row)
        box.addWidget(self.note)
        box.addWidget(self.list, 1)
        box.addWidget(button("Seçileni sil", self.remove), alignment=Qt.AlignmentFlag.AlignRight)
        self.fill()

    def fill(self):
        self.list.blockSignals(True)
        self.list.clear()
        for s in self.core.skills.all():
            item = QListWidgetItem(f"{s['ad']}\n{s['aciklama']}\nSöz: {', '.join(s['cagrilar'])}")
            item.setData(256, s["ad"])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if s["acik"] else Qt.CheckState.Unchecked)
            self.list.addItem(item)
        self.list.blockSignals(False)
        if not self.list.count():
            self.note.setText("Henüz eklenmiş özellik yok.")

    def ask(self):
        from .core import NO_BRAIN
        text = self.wish.text().strip()
        if not text:
            return
        if not self.core.brain.ready:
            self.note.setText(NO_BRAIN)
            return
        self.core.reply(self.core.skills.request(text))
        self.accept()

    def remove(self):
        item = self.list.currentItem()
        if item and ConfirmDialog(self, f"{item.data(256)} özelliği ve kodu silinecek.").exec():
            self.core.skills.remove(item.data(256))
            self.fill()


class VoiceDialog(QDialog):
    """Açma sözünü üç kez söyletip kullanıcının sesini tanır."""
    step, taught = pyqtSignal(str, int, str), pyqtSignal(bool, str)     # "done" olamaz: Qt pencereyi onunla kapatır
    SECONDS = 75

    def __init__(self, parent, core):
        super().__init__(parent)
        self.core, self.open, self.running = core, True, False
        self.setWindowTitle("Sesimi tanıt")
        self.setFixedWidth(460)
        self.count, self.status = label("0 / 3", "title"), label("Hazır olunca Başla'ya bas.", "dim", True)
        self.start = button("Başla", self.begin, "primary")
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        for w in (label("Sesimi tanıt", "title"),
                  label(f"Her zamanki sesinle üç kez “Mikrofonu aç {core.settings['asistan_adi'].title()}” de, aralarda bir iki saniye bekle. Sesin bilgisayarında "
                        "çözülür, kaydedilmez ve internete gitmez.", "dim", True), self.count, self.status, self.start):
            box.addWidget(w)
        self.step.connect(self._step)
        self.taught.connect(self._done)

    def begin(self):
        self.running, end = True, time.monotonic() + self.SECONDS
        self.start.setEnabled(False)
        self.count.setText("0 / 3")
        self.status.setText("Ses tanıma yükleniyor, birkaç saniye bekle.")

        def work():
            try:
                good, why = self.core.teach_wake(self.step.emit, lambda: self.open and time.monotonic() < end), ""
            except Exception as e:
                good, why = False, f"Mikrofonu dinleyemedim: {e}"
            if self.open:
                self.taught.emit(good, why)
        threading.Thread(target=work, daemon=True, name="ses-tanitma").start()

    def _step(self, what, count, heard):
        self.count.setText(f"{count} / 3")
        self.status.setText({"dinliyor": "Şimdi söyle.", "oldu": "Oldu. Bir daha söyle." if count < 3 else "Oldu."}.get(
            what, f"“{heard or 'Hiçbir şey'}” duydum. Biraz daha yakından, bir daha söyle."))

    def _done(self, good, why):
        self.running = False
        self.start.setEnabled(True)
        self.start.setText("Yeniden")
        self.status.setText("Sesini tanıdım. Mikrofon kapalıyken aynı sözü söyleyebilirsin." if good else why or "Süre doldu, üç kez duyamadım. Yeniden deneyelim.")

    def reject(self):
        self.open = False
        super().reject()


class AboutDialog(QDialog):
    def __init__(self, parent, name):
        super().__init__(parent)
        self.setWindowTitle("Hakkında")
        self.setMinimumSize(600, 620)
        s, view = Skin.now, QTextBrowser()
        view.setOpenLinks(False)
        view.setHtml("".join(f'<p style="color:{s.main}; font-size:13px; font-weight:600; margin-top:16px">{html.escape(hud.cased(title))}</p>' + "".join(
            f'<p style="margin-top:6px"><b>{html.escape(who)}</b><br><span style="color:{s.dim}">{html.escape(what)}</span></p>' for who, what in rows)
            for title, rows in about.ABOUT))
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        box.addWidget(label(f"{name} hakkında", "title"))
        box.addWidget(view, 1)
        box.addWidget(label(about.NOTICE, "dim", True))
        box.addWidget(button("Kapat", self.accept), alignment=Qt.AlignmentFlag.AlignRight)


class PhoneDialog(QDialog):
    """QR kodla telefon bağlama."""

    def __init__(self, parent, core):
        super().__init__(parent)
        self.core = core
        self.setWindowTitle("Telefonu bağla")
        self.setFixedWidth(430)
        self.code, self.address, self.status = label(""), label("", "dim"), label("", "state")
        for w in (self.code, self.address, self.status):
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.address.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        for w in (label("Telefonu bağla", "title"),
                  label("Telefonun bu bilgisayarla aynı Wi-Fi'da ya da Bluetooth ağında olsun. Jarvis uygulamasında “Bilgisayar”a dokunup kodu okut. Uygulama yoksa telefonun kamerasıyla okut, sayfa tarayıcıda açılır.",
                        "dim", True), self.code, self.address, self.status,
                  label("Windows izin sorarsa yalnızca “Özel ağlar”ı seçip izin ver. Bu kodu kimseye gösterme: gören kişi bilgisayarını "
                        "yönetebilir. Bağlantı şifresizdir, yalnızca kendi ev ağında kullan.", "dim", True)):
            box.addWidget(w)
        row = QHBoxLayout()
        row.addWidget(button("Bağlantıyı kapat", self.off))
        row.addWidget(button("Yeni kod", self.renew))
        row.addWidget(button("Tamam", self.accept, "primary"))
        box.addLayout(row)
        try:
            core.phone.start()
            core.settings.update(telefon_acik=True)
        except OSError:
            self.status.setText("Bağlantı açılamadı. Bilgisayarı yeniden başlatıp dene.")
        from .phone import public_network
        if public_network():
            box.insertWidget(2, label("Wi-Fi'ın Windows'ta “Ortak ağ” olarak kayıtlı, telefon bağlanamayabilir. Kendi ev ağınsa Ayarlar > Ağ ve internet > Wi-Fi > "
                                      "ağın özelliklerinden “Özel ağ”ı seç.", "warn", True))
        self.show_code()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(700)

    def show_code(self):
        if not self.core.phone.running:
            return
        self.code.setPixmap(qr(self.core.phone.link))
        self.address.setText(self.core.phone.address)
        self.refresh()

    def refresh(self):
        if self.core.phone.running:
            self.status.setText("Telefon bağlı" if self.core.phone.connected else "Telefon bekleniyor")

    def renew(self):
        self.core.phone.renew()
        self.show_code()

    def off(self):
        self.core.phone.stop()
        self.core.settings.update(telefon_acik=False)
        self.accept()


def qr_picture(words: str, side=300) -> QPixmap:
    import cv2
    image = cv2.copyMakeBorder(cv2.QRCodeEncoder.create().encode(words), 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=255)
    h, w = image.shape
    return QPixmap.fromImage(QImage(image.tobytes(), w, h, w, QImage.Format.Format_Grayscale8)).scaled(w * (side // w), h * (side // h))


class WirelessDialog(QDialog):
    """Android telefonu kablosuz hata ayıklamayla eşler: telefon ekrandaki kodu okutur, kablo gerekmez."""
    done_ = pyqtSignal(str, str)         # telefonun adı, sorun

    def __init__(self, parent, core):
        super().__init__(parent)
        self.core, self.turn = core, 0
        self.setWindowTitle("Telefonu Wi-Fi ile bağla")
        self.setFixedWidth(470)
        self.code, self.status = label(""), label("", "state", True)
        for w in (self.code, self.status):
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.follow = QCheckBox("Yeni mesaj gelince kimden geldiğini söyle")
        self.follow.setChecked(core.settings["mesaj_haber"])
        self.follow.toggled.connect(lambda on: core.settings.update(mesaj_haber=on))
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        for w in (label("Telefonu Wi-Fi ile bağla", "title"),
                  label("Android 11 ve üstü, bilgisayarla aynı Wi-Fi'da. Telefonda: Ayarlar > Geliştirici seçenekleri > Kablosuz hata ayıklama'yı aç > “Cihazı QR koduyla eşle” > bu kodu okut. "
                        "Kamera uygulamasıyla değil, oradaki okuyucuyla.", "dim", True), self.code, self.status, self.follow,
                  label("Eşlenen bilgisayar telefonunu görebilir ve kullanabilir; yalnız kendi ev ağında aç, bu kodu kimseye gösterme. Mesajların bu bilgisayarda okunur; "
                        "Jarvis'ten özetlemesini ya da sesli okumasını istersen metin Gemini'ye gider. Doğrulama kodları okunmaz.", "dim", True)):
            box.addWidget(w)
        row = QHBoxLayout()
        row.addWidget(button("Kablosuzu kapat", self.off))
        row.addWidget(button("Yeni kod", self.renew))
        ok = button("Tamam", self.accept, "primary")
        ok.setDefault(True)                 # Enter bağlantıyı kapatmasın
        row.addWidget(ok)
        box.addLayout(row)
        self.done_.connect(self._done)
        self.finished.connect(lambda _: setattr(self, "turn", -1))
        if core.settings["kablosuz_ad"]:
            self.status.setText("Telefonun kablosuz bağlı." if core.droid.state == "device" and core.droid.wireless else "Bir telefon eşlenmiş. Aynı Wi-Fi'da olunca kendiliğinden bağlanır.")
        else:
            self.renew()

    def renew(self):
        if not self.core.droid.folder:
            self.status.setText("Önce scrcpy gerekiyor: github.com/Genymobile/scrcpy sayfasından Windows sürümünü indir, klasörü masaüstüne çıkar.")
            return
        self.turn += 1
        turn, (name, word, words) = self.turn, self.core.droid.invite()
        self.code.setPixmap(qr_picture(words))
        self.status.setText("Kodu okutmanı bekliyorum…")

        def work():
            try:
                found, wrong = self.core.droid.pair(name, word, lambda: self.turn == turn), ""
                wrong = "" if found else "Kod okutulmadı. “Yeni kod”a bas, bir daha deneyelim."
            except tools.ToolError as e:
                found, wrong = "", str(e)
            if self.turn == turn:
                self.done_.emit(found, wrong)
        threading.Thread(target=work, daemon=True, name="kablosuz-esle").start()

    def _done(self, name, wrong):
        if wrong:
            self.status.setText(wrong)
            return
        self.core.settings.update(kablosuz_ad=name)
        self.core.droid.start()
        self.code.clear()
        self.status.setText("Eşlendi. Birkaç saniye içinde bağlanır, kabloya gerek yok.")

    def off(self):
        self.turn += 1
        self.core.settings.update(kablosuz_ad="")
        threading.Thread(target=self.core.droid.unpair, daemon=True, name="kablosuz-kapat").start()
        self.accept()


class UpdateDialog(QDialog):
    """Yeni sürüm haberi. Çalışmayı bölmez: kendiliğinden öne geçmez, klavyeyi almaz."""
    failed = pyqtSignal(str)

    def __init__(self, parent, core, found):
        super().__init__(parent)
        self.core, self.found = core, found
        self.setWindowTitle("Güncelleme geldi")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedWidth(460)
        self.status = label(f"{found['boyut'] / 1e6:.1f} MB inecek. Ayarların, notların ve sohbetin yerinde kalır, eski sürüm yedeklenir.", "dim", True)
        self.go, self.later = button("Güncelle", self.put, "primary"), button("Sonra", self.reject)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        notes = re.sub(r"[#*`_]", "", found["not"]).strip()
        for w in (label(f"Jarvis {found['surum']} geldi", "title"), *([label(notes[:400], "", True)] if notes else []), self.status):
            box.addWidget(w)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.later)
        row.addWidget(self.go)
        box.addLayout(row)
        self.failed.connect(self._failed)

    def put(self):
        self.go.setEnabled(False)
        self.later.setEnabled(False)
        self.status.setText("İndiriyorum ve kuruyorum. Bitince kendimi yeniden açacağım.")

        def work():
            try:
                self.core.renew(self.found)
            except tools.ToolError as e:
                self.failed.emit(str(e))
            except Exception as e:
                self.failed.emit(f"Güncelleyemedim: {type(e).__name__}")
        threading.Thread(target=work, daemon=True, name="guncelle").start()

    def _failed(self, words):
        self.status.setText(words)
        self.go.setEnabled(True)
        self.later.setEnabled(True)


def qr(text: str, most: int = 300) -> QPixmap:
    """Telefonun kamerasının okuyacağı kod."""
    import cv2
    image = cv2.QRCodeEncoder.create().encode(text)
    image = cv2.copyMakeBorder(image, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=255)
    h, w = image.shape
    pic = QPixmap.fromImage(QImage(image.tobytes(), w, h, w, QImage.Format.Format_Grayscale8))
    return pic.scaled(w * (most // w), h * (most // h))


class AppDialog(QDialog):
    """Jarvis'in telefon uygulamasını QR kodla telefona verir; kablo yalnız yedek yoldur."""
    done_ = pyqtSignal(str)
    LINK = about.GET                     # kurulum sayfası: Android'de uygulama hemen iner, iPhone'da tarayıcıda açılır
    SHOWN = 60_000                       # anahtar kodu ekranda en çok bu kadar kalır

    def __init__(self, parent, core):
        super().__init__(parent)
        self.core, self.busy, self.last = core, False, ""
        self.setWindowTitle("Jarvis'i telefonuna kur")
        self.setFixedWidth(690)
        self.code, self.under, self.status = label(""), label("", "state", True), label("", "state", True)
        self.code.setFixedSize(270, 270)
        self.code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.under.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.go, self.key = button("Kabloyla kur", self.put), button("Anahtar kodunu göster", self.show_key)
        left, right, both, row = QVBoxLayout(), QVBoxLayout(), QHBoxLayout(), QHBoxLayout()
        left.addWidget(self.code)
        left.addWidget(self.under)
        left.addStretch()
        right.setSpacing(10)
        for w in (label("1. Telefonun kamerasını bu koda tut, çıkan bağlantıya dokun. Android'de uygulama iner.", "", True),
                  label("2. İnen dosyayı aç. Telefon sorarsa “Bu kaynaktan izin ver”i açıp Yükle'ye bas.", "", True),
                  label("3. Uygulamada adını yaz, “QR kodla al”a bas. Sonra buradan anahtar kodunu gösterip okut:", "", True)):
            right.addWidget(w)
        right.addWidget(self.key, alignment=Qt.AlignmentFlag.AlignLeft)
        right.addWidget(label("4. Bilgisayarını telefondan yönetmek istersen uygulamada “Bilgisayar”a dokun ve bu kodu okut:", "", True))
        right.addWidget(button("Bilgisayara bağlama kodunu göster", lambda: PhoneDialog(self, self.core).exec()), alignment=Qt.AlignmentFlag.AlignLeft)
        right.addStretch()
        both.setSpacing(24)
        both.addLayout(left)
        both.addLayout(right, 1)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        box.addWidget(label("Jarvis'i telefonuna kur", "title"))
        box.addLayout(both)
        box.addWidget(label("Android 8 ve üstü; iPhone'da tarayıcıda açılır. Arkadaşların da bu kodla, bilgisayarsız kurabilir.", "dim", True))
        box.addWidget(self.status)
        ok = button("Tamam", self.accept, "primary")
        ok.setDefault(True)
        row.addWidget(self.go)
        row.addWidget(button("WhatsApp'tan davet et", self.invite))
        row.addWidget(button("Daveti kopyala", self.copy))
        row.addStretch()
        row.addWidget(ok)
        box.addLayout(row)
        self.done_.connect(self._done)
        self.hide_key = QTimer(self, singleShot=True, interval=self.SHOWN)
        self.hide_key.timeout.connect(self.show_app)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.show_app()
        self.refresh()

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh()

    def show_app(self):
        self.hide_key.stop()
        self.code.setPixmap(qr(self.LINK, 270))
        self.under.setText("Kurulum kodu")
        self.key.setText("Anahtar kodunu göster")

    def invite(self):
        """WhatsApp'ı hazır metinle açar; kişiyi ve göndermeyi kullanıcı seçer."""
        tools.open_url("https://wa.me/?" + urllib.parse.urlencode({"text": about.INVITE}))
        self.last = "WhatsApp açıldı. Kişiyi seçip gönder."
        self.refresh()

    def copy(self):
        QApplication.clipboard().setText(about.INVITE)
        self.last = "Davet kopyalandı, istediğin yere yapıştır."
        self.refresh()

    def show_key(self):
        """Gemini anahtarı yalnız ekrandan telefona geçer; ağa çıkmaz, bir dakika sonra gizlenir."""
        if self.hide_key.isActive():
            self.show_app()
            return
        key = self.core.vault.get("gemini_key") or ""
        if not re.fullmatch(r"[\w.-]{20,200}", key):
            self.under.setText("Bilgisayarda kayıtlı Gemini anahtarı yok.")
            return
        self.code.setPixmap(qr("jarvis-anahtar:" + key, 270))
        self.under.setText("Gemini anahtarın. Kimseye gösterme, bir dakika sonra gizlenir.")
        self.key.setText("Kodu gizle")
        self.hide_key.start()

    def refresh(self):
        if not self.busy:
            self.go.setVisible(self.core.droid.state == "device")      # kablo takılı değilse söz edilmez
            self.status.setText(self.last)
            self.status.setVisible(bool(self.last))
        self.setMinimumHeight(self.layout().totalHeightForWidth(self.width()))

    def _run(self, words, job):
        if self.busy:
            return
        self.busy, self.last = True, ""
        self.go.setEnabled(False)
        self.status.setText(words)
        self.status.show()

        def work():
            try:
                said = job()
            except tools.ToolError as e:
                said = str(e)
            except Exception as e:
                said = f"Olmadı: {type(e).__name__}"
            self.done_.emit(said)
        threading.Thread(target=work, daemon=True, name="uygulama-kur").start()

    def put(self):
        self._run("Kuruyorum, telefonun ekranında soru çıkarsa onayla…", lambda: self.core.droid.install(APK))

    def _done(self, said):
        self.busy, self.last = False, said
        self.go.setEnabled(True)
        self.refresh()


class BlueDialog(QDialog):
    """Telefonu Bluetooth ağı üzerinden bağlar; Wi-Fi gerekmez."""
    done_ = pyqtSignal(str, str)         # hazırlanan telefonun seri numarası, sorun

    def __init__(self, parent, core):
        super().__init__(parent)
        self.core, self.busy, self.wrong = core, False, ""
        self.setWindowTitle("Telefonu Bluetooth'la bağla")
        self.setFixedWidth(520)
        self.status = label("", "state", True)
        self.go = button("Hazırla", self.ready, "primary")
        self.follow = QCheckBox("Yeni mesaj gelince kimden geldiğini söyle")
        self.follow.setChecked(core.settings["mesaj_haber"])
        self.follow.toggled.connect(lambda on: core.settings.update(mesaj_haber=on))
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(10)
        box.addWidget(label("Telefonu Bluetooth'la bağla", "title"))
        box.addWidget(label("1. Android telefonu bir kez kabloyla tak (USB hata ayıklama açık), Hazırla'ya bas, kabloyu çıkar. Telefon yeniden başlarsa bunu yinele.", "", True))
        box.addWidget(self.go, alignment=Qt.AlignmentFlag.AlignLeft)
        box.addWidget(label("2. Telefonu bu bilgisayarla Bluetooth'tan eşle. Telefonda Ayarlar > Ağ > Hotspot ve internet paylaşımı > “Bluetooth ile internet paylaşımı”nı aç.", "", True))
        box.addWidget(button("Bluetooth ayarlarını aç", lambda: os.startfile("ms-settings:bluetooth")), alignment=Qt.AlignmentFlag.AlignLeft)
        box.addWidget(label("3. O ayarlarda telefonunun yanındaki üç noktaya bas, “Kişisel Alan Ağı'na (PAN) katıl”ı seç, telefon üzerinden bağlan.", "", True))
        box.addWidget(self.status)
        box.addWidget(self.follow)
        box.addWidget(label("Bluetooth yavaştır: mesajlar ve komutlar rahat çalışır, ekran görüntüsü bulanık ve gecikmeli gelir. Bilgisayar başka ağa bağlı değilse internete telefonunun kotasından girer. "
                            "Hazırla, telefonda bir hata ayıklama kapısı açar; kapı telefon yeniden başlayana ya da burada kapatana kadar açık kalır, izin vermediğin bilgisayar giremez.", "dim", True))
        row = QHBoxLayout()
        row.addWidget(button("Kapat ve unut", self.off))
        row.addWidget(button("Wi-Fi ile bağla", self.wifi))
        row.addStretch()
        ok = button("Tamam", self.accept, "primary")
        ok.setDefault(True)
        row.addWidget(ok)
        box.addLayout(row)
        self.done_.connect(self._done)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.refresh()

    def refresh(self):
        d = self.core.droid
        if self.busy:
            return
        if not d.folder:
            text = "Önce scrcpy gerekiyor: github.com/Genymobile/scrcpy sayfasından Windows sürümünü indir, klasörü masaüstüne çıkar."
        elif self.wrong:
            text = self.wrong
        elif not self.core.settings["bluetooth_seri"]:
            text = "Kablolu telefon görünüyor, Hazırla'ya basabilirsin." if d.state == "device" else "Telefonu kabloyla takmanı bekliyorum."
        elif d.state == "device" and d.blue:
            text = "Telefonun Bluetooth'la bağlı."
        elif d.state == "device":
            text = "Hazır. Kabloyu çıkarabilirsin." if not d.wireless else "Hazır. Şu an Wi-Fi ile bağlı."
        else:
            text = d.hint()
        self.status.setText(text)
        self.setMinimumHeight(self.layout().totalHeightForWidth(self.width()))      # uzun açıklama kesilmesin

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh()

    def ready(self):
        if self.busy:
            return
        self.busy, self.wrong = True, ""
        self.go.setEnabled(False)
        self.status.setText("Telefonu hazırlıyorum…")

        def work():
            try:
                found, wrong = self.core.droid.ready_blue(), ""
            except tools.ToolError as e:
                found, wrong = "", str(e)
            except Exception as e:
                found, wrong = "", f"Hazırlayamadım: {type(e).__name__}"
            self.done_.emit(found, wrong)
        threading.Thread(target=work, daemon=True, name="bluetooth-hazirla").start()

    def _done(self, number, wrong):
        self.busy, self.wrong = False, wrong
        self.go.setEnabled(True)
        if number:
            self.core.settings.update(bluetooth_seri=number)
            self.core.droid.start()
        self.refresh()

    def off(self):
        def work():
            shut = self.core.droid.drop_blue()
            known = self.core.settings["bluetooth_seri"]
            self.core.settings.update(bluetooth_seri="")
            if known:
                self.core.said.emit("bilgi", "Bluetooth bağlantısını kapattım." + ("" if shut else " Telefona ulaşamadım; açtığım kapı telefonu yeniden başlatınca kapanır."))
        threading.Thread(target=work, daemon=True, name="bluetooth-kapat").start()
        self.accept()

    def wifi(self):
        self.accept()
        QTimer.singleShot(0, self.parent().open_wireless)


class MailDialog(QDialog):
    """E-posta kutusunu uygulama şifresiyle bağlar. Şifreyi kullanıcı kendisi yapıştırır."""
    done_ = pyqtSignal(str)

    def __init__(self, parent, core):
        super().__init__(parent)
        self.core = core
        self.setWindowTitle("E-posta bağla")
        self.setFixedWidth(480)
        self.address, self.word = QLineEdit(core.vault.get("posta").get("adres", "")), QLineEdit()
        self.address.setPlaceholderText("Gmail, Yahoo ya da Yandex adresin")
        self.word.setPlaceholderText("Bağlı. Değiştirmek için yenisini yapıştır" if core.mail.ready else "16 harfli uygulama şifresi")
        self.word.setEchoMode(QLineEdit.EchoMode.Password)
        self.status, self.go = label("", "state", True), button("Dene ve bağla", self.save, "primary")
        self.go.setDefault(True)
        form = QFormLayout()
        form.setSpacing(12)
        form.addRow("Adresin", self.address)
        form.addRow("Uygulama şifresi", self.word)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        box.addWidget(label("E-posta bağla", "title"))
        box.addWidget(label("Hesap şifreni yazma. Google hesabında iki adımlı doğrulama açıkken “Uygulama şifreleri” sayfasından Jarvis için ayrı bir şifre al ve buraya yapıştır; istediğin an oradan iptal edersin.", "dim", True))
        box.addWidget(button("Uygulama şifreleri sayfasını aç", lambda: tools.open_url("https://myaccount.google.com/apppasswords")), alignment=Qt.AlignmentFlag.AlignLeft)
        box.addLayout(form)
        box.addWidget(self.status)
        box.addWidget(label("Şifre bu bilgisayarda şifreli saklanır, yalnız posta sunucusuna gider. İletiler okundu olmaz. Okutur ya da özetletirsen metin Gemini'ye gider. Jarvis e-postayı hep sana gösterip onayını alarak gönderir.", "dim", True))
        row = QHBoxLayout()
        row.addWidget(button("Bağlantıyı kaldır", self.off))
        row.addStretch()
        row.addWidget(button("Kapat", self.reject))
        row.addWidget(self.go)
        box.addLayout(row)
        self.done_.connect(self._done)

    def save(self):
        address, word = self.address.text(), self.word.text()
        self.go.setEnabled(False)
        self.status.setText("Deniyorum…")

        def work():
            try:
                self.core.mail.save(address, word)
                wrong = ""
            except tools.ToolError as e:
                wrong = str(e)
            except Exception as e:
                wrong = f"Bağlanamadım: {type(e).__name__}"
            self.done_.emit(wrong)
        threading.Thread(target=work, daemon=True, name="eposta-dene").start()

    def _done(self, wrong):
        self.go.setEnabled(True)
        self.word.clear()
        self.status.setText(wrong or "Bağlandı. “Maillerimi oku” de.")

    def off(self):
        self.core.mail.forget()
        self.accept()


class DispatchDialog(QDialog):
    """Görev panosu: iş ver, sürenleri gör, sonucu oku, durdur. Açıkken ana pencere kullanılabilir."""

    def __init__(self, parent, core):
        super().__init__(parent)
        self.core, self.shown = core, None
        self.setWindowTitle("Dispatch")
        self.setMinimumSize(720, 560)
        self.wish, self.note = QLineEdit(), label("Birkaç işi noktalı virgülle ayır. Araştırma ve yazı arka planda yürür, ekran işleri sırayla yapılır.", "dim", True)
        self.wish.setPlaceholderText("Örneğin: güneş enerjisini araştır, bir sayfa özetle")
        self.wish.returnPressed.connect(self.give)
        self.list, self.detail = QListWidget(), QPlainTextEdit()
        self.list.setWordWrap(True)
        self.detail.setReadOnly(True)
        self.detail.setPlaceholderText("Bir işi seç, sonucu burada görünür.")
        self.list.currentItemChanged.connect(lambda *_: self.read())
        row, low = QHBoxLayout(), QHBoxLayout()
        row.addWidget(self.wish, 1)
        row.addWidget(button("Ver", self.give, "primary"))
        self.stop_button, self.drop_button = button("Durdur", self.halt), button("Panodan kaldır", self.drop)
        for w in (self.stop_button, self.drop_button):
            low.addWidget(w)
            w.setAutoDefault(False)
        low.addStretch()
        low.addWidget(button("Kapat", self.close))
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        box.addWidget(label("Dispatch", "title"))
        box.addLayout(row)
        box.addWidget(self.note)
        box.addWidget(self.list, 3)
        box.addWidget(self.detail, 4)
        box.addLayout(low)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.fill)
        self.timer.start(600)
        self.fill()

    def _job(self):
        item = self.list.currentItem()
        return next((j for j in self.shown or [] if item and j["no"] == item.data(256)), None)

    def fill(self):
        from .gorevler import STATES
        rows = self.core.board.rows()
        if rows == self.shown:
            return
        kept, self.shown = self.list.currentItem() and self.list.currentItem().data(256), rows
        self.list.blockSignals(True)
        self.list.clear()
        for j in rows:
            item = QListWidgetItem(f"{j['is']}\n{STATES[j['durum']]} · {j['zaman']} · {'arka planda' if j['yer'] == 'arka' else 'ekranda'}")
            item.setData(256, j["no"])
            self.list.addItem(item)
            if j["no"] == kept:
                self.list.setCurrentItem(item)
        if self.list.currentItem() is None and rows:
            self.list.setCurrentRow(0)
        self.list.blockSignals(False)
        self.read()

    def read(self):
        job = self._job()
        text = (job["sonuc"] or "Henüz sonuç yok.") + (f"\n\nDosya: {job['dosya']}" if job.get("dosya") else "") if job else ""
        if text != self.detail.toPlainText():
            self.detail.setPlainText(text)
        busy = bool(job) and job["durum"] in ("bekliyor", "suruyor")
        self.stop_button.setEnabled(busy)
        self.drop_button.setEnabled(bool(job) and not busy)

    def give(self):
        text = self.wish.text().strip()
        if text:
            self.wish.clear()
            self.note.setText(self.core.give_job(text))
            self.fill()

    def halt(self):
        job = self._job()
        if job:
            self.note.setText(self.core.stop_job(job["no"]))
            self.fill()

    def drop(self):
        job = self._job()
        if job:
            self.core.board.remove(job["no"])
            self.fill()


class ChatPanel(Panel):
    def __init__(self, parent):
        super().__init__(parent, "sohbet", "Sohbet")
        self.chat = QTextBrowser()
        self.chat.setObjectName("news")
        self.chat.setOpenLinks(False)
        self.chat.document().setMaximumBlockCount(400)
        box = QVBoxLayout(self)
        box.setContentsMargins(*self.PAD)
        box.addWidget(self.chat)
        Straight(self, self.chat.viewport())


class NewsPanel(Panel):
    def __init__(self, parent):
        super().__init__(parent, "haber", "Haberler")
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list.setObjectName("news")
        self.list.itemClicked.connect(lambda i: i.data(256) and tools.open_url(i.data(256)))
        self.fill([("Haberler yükleniyor…", "")])
        box = QVBoxLayout(self)
        box.setContentsMargins(*self.PAD)
        box.addWidget(self.list)
        Straight(self, self.list.viewport())

    def fill(self, items):
        self.list.clear()
        for n, (title, link) in enumerate(items, 1):
            item = QListWidgetItem(f"{n}. {title}" if link else title)
            item.setData(256, link)
            self.list.addItem(item)


class CameraPanel(Panel):
    def __init__(self, parent):
        super().__init__(parent, "kamera", "Kamera")
        self.view, self.gesture = label(""), label("Kamera açılıyor…", "dim")
        for w in (self.view, self.gesture):
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.view.setMinimumSize(1, 1)
        self.gesture.setFixedHeight(20)
        box = QVBoxLayout(self)
        box.setContentsMargins(8, 38, 8, 6)
        box.setSpacing(2)
        box.addWidget(self.view, 1)
        box.addWidget(self.gesture)


HAND_JARVIS = ("El Jarvis'i yönetiyor. Avucunu göster, ışıklı imleç gelir. Kıstır bırak: basar. Kıstırıp sürükle ya da iki parmağını kaldırıp oynat: haberler kayar. "
               "Avucunu hızla yukarı savur: liste akar. Yumruk: kartı tutar, taşır, savurur. İki yumruk: boyut. Hologramda yumruk çevirir, kıstırma parça çeker, "
               "iki elle kıstırıp açmak katmanları ayırır. Fareyi yönetmek istersen: el fareyi yönetsin.")
HAND_HELP = ("El kontrolü açık. Avucunu göster, sonra: işaret parmağı imleci gezdirir. Yumruk yap: pencereyi ya da paneli tutar, taşı, "
             "elini açınca bırakır. Tutarken yana savur: yaslar. Yukarı ya da aşağı savur: diğer ekrana atar. İki yumruk: boyut. "
             "Başparmak ve işaret: tıkla. İki parmak: kaydır. Işık masası açıkken yumruk hologramı döndürür; bir parçayı kıstırıp çekersen yerinden çıkar, iki elinle kıstırıp açarsan katman katman ayrılır.")


class MainWindow(QMainWindow):
    HOME, PRIVATE, VAULT = 0, 1, 2
    fetched = pyqtSignal(str, object)

    def __init__(self, core):
        super().__init__()
        self.core = core
        room = QGuiApplication.primaryScreen().availableGeometry()       # görev çubuğunun altına taşmasın
        wide, tall = min(1540, room.width()), min(900, room.height() - 34)
        self.setGeometry(room.x() + (room.width() - wide) // 2, room.y() + 32 + (room.height() - 34 - tall) // 2, wide, tall)
        self.setMinimumSize(1060, 700)
        self.private = False
        self.mic_state = "kapali"
        self.work_state = "hazir"
        self.aside = False
        self.fault_scene, self.fault_at = None, -999.0
        self.grabber, self.frame_glow, self.held = windows.Grabber(), GrabFrame(), None
        self.pages = QStackedWidget()
        for page in (self._home(), self._private(), self._vault()):
            page.setObjectName("page")
            self.pages.addWidget(page)
        self.setCentralWidget(self.pages)
        self._connect()
        self.core_view.become(core.settings["kisilik"], instant=True)
        self._dress(core.settings["kisilik"])
        self.process = psutil.Process()
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._clock)
        self.clock_timer.start(1000)
        self._clock()
        self.notes_timer = QTimer(self, singleShot=True, interval=700)
        self.notes_timer.timeout.connect(self._save_notes)
        for key, slot in (("F4", self.toggle_mic), ("F5", self.core.stop_all), ("F6", self.toggle_hands), ("F7", self.toggle_camera), ("F11", self.full_screen),
                          ("Esc", lambda: self.isFullScreen() and self.showNormal())):
            QShortcut(QKeySequence(key), self, activated=slot)
        self.input.setFocus()

    # ---------------------------------------------------------- ana ekran
    def _home(self):
        self.hud = Hud()
        self.core_view = CoreView(self.hud)
        self.time_card = TimePanel(self.hud, "saat", "Zaman")
        self.weather_card = WeatherPanel(self.hud, "hava", "")
        self.system_card = SystemPanel(self.hud, "sistem", "Bilgisayar")
        self.plan_card = PlanPanel(self.hud, "takvim", "Sırada")
        self.chat_card = ChatPanel(self.hud)
        self.news_card = NewsPanel(self.hud)
        self.camera_card = CameraPanel(self.hud)
        self.heads = [deck.Head(self.hud, "bas_sol", "Sol ekran"), deck.Head(self.hud, "bas_sag", "Sağ ekran")]
        self.net_card, self.log_card = deck.NetPanel(self.hud, "ag", "İnternet"), deck.LogPanel(self.hud, "yapilan", "Yaptıklarım")
        self.radar_card = deck.RadarPanel(self.hud, "radar", "Telefon radarı")
        self.radar_card.source, self.radar_card.linked = self.core.radar, lambda: self.core.phone.connected
        self.shop_card, self.globe_card = deck.ShopPanel(self.hud, "atolye", "Atölye"), deck.GlobePanel(self.hud, "dunya", "Dünya")
        self.shop_card.chosen.connect(lambda: self.show_holo(True, "turbin"))
        self.desks = [worktop.Worktop(self.hud), worktop.Worktop(self.hud)]
        for n, (head, desk) in enumerate(zip(self.heads, self.desks)):
            head.pressed.connect(lambda n=n: self.work_on(n, True))
            desk.closed.connect(lambda n=n: self.work_on(n, False))
            desk.trouble.connect(lambda words: self.show_message("bilgi", words))
            desk.title.setText(("Sol" if n == 0 else "Sağ") + " çalışma ekranı")
        self.holo = HoloView(self.hud)
        self.holo.closed.connect(lambda: self.show_holo(False))
        self.scan = ScanView(self.hud)
        self.scan.closed.connect(self._end_scan)
        self.core.over_holo = lambda: self.holo.isVisible() and (self.core.settings["el_hedef"] == "jarvis" or self.holo.underMouse())
        self.camera_card.hide()
        self.chat = self.chat_card.chat
        self.panels = [self.time_card, self.weather_card, self.system_card, self.plan_card, self.chat_card, self.news_card, self.camera_card,
                       self.net_card, self.radar_card, self.log_card, self.shop_card, self.globe_card, *self.heads]
        self.live_cards = [self.radar_card, self.shop_card, self.globe_card]     # sürekli kımıldayanlar
        self.deck_timer = QTimer(self)
        self.deck_timer.timeout.connect(self._stir)
        self.deck_timer.start(130)
        for panel_ in self.panels:
            panel_.drag.connect(self._panel_drag)
        self.tabs = [Tab(self.hud, who, lambda _, i=who.id: self.core.submit(f"{i} gel")) for who in persona.ALL.values()]
        self.brand, self.state_label, self.asked, self.caption = label("", "brand"), label("", "state"), label("", "asked"), label("", "caption", True)
        for w in (self.brand, self.state_label, self.asked, self.caption):
            w.setParent(self.hud)
            w.setAlignment(Qt.AlignmentFlag.AlignVCenter if w in (self.brand, self.state_label) else
                           Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.input = QLineEdit(self.hud)
        self.input.setObjectName("command")
        self.input.setPlaceholderText("Ne yapayım?")
        self.input.setAccessibleName("Komut")
        self.input.returnPressed.connect(self.send)
        self.input.textChanged.connect(self._code_typed)
        self.photo_button = button("Fotoğraf", self.pick_photo, "send")
        self.photo_button.setToolTip("Fotoğraf gönder. Sürükleyip bırakabilir ya da Ctrl+V ile yapıştırabilirsin.")
        self.photo_button.setParent(self.hud)
        self.setAcceptDrops(True)
        self.input.setAcceptDrops(False)     # dosya, yazı kutusuna değil pencereye düşsün
        self.input.installEventFilter(self)
        self.app_button = button("Telefona kur", self.open_app, "send")
        self.app_button.setToolTip("Jarvis'in telefon uygulamasını QR kodla telefonuna kurar.")
        self.app_button.setParent(self.hud)
        self.send_button = button("Gönder", self.send, "send")
        self.send_button.setParent(self.hud)
        self.more = QMenu(self)
        self.mode_menu = self.more.addMenu("Modlar")
        self.mode_menu.aboutToShow.connect(self._fill_modes)
        self.card_menu = self.more.addMenu("Kartlar")
        self.card_menu.aboutToShow.connect(self._fill_cards)
        for row in (("Dispatch", self.open_dispatch), ("Jarvis'i telefona kur", self.open_app), ("Birlikte izle, bırak", lambda: self.core.reply(self.core.watch_together(not self.core.together.on))), ("Telefonu Bluetooth'la bağla", self.open_blue), ("E-posta bağla", self.open_mail), None, ("Etrafı tara", lambda: self.core.submit("etrafı tara")), ("Hologram", lambda: self.show_holo(self.holo.isHidden())), ("Fotoğraf çek", lambda: self.core.submit("fotoğraf çek")),
                            ("Görsel oluştur", self.open_draw), ("Dünya kameraları", self.open_cameras), None, ("Sustur\tF5", self.core.stop_all), ("Fotoğraf gönder", self.pick_photo),
                            ("Kendine özellik ekle", self.open_skills), ("Fizik deneyi", lambda: self.core.submit("eğik atış deneyi")), ("Sağlık raporu", lambda: self.core.submit("sağlık raporu")),
                            ("Çalışma ekranı", lambda: self.work_on(1, self.desks[1].isHidden())), ("Sade ekran, komuta masası", lambda: self.set_plain(not self.hud.plain)), ("Nöbet tut, bitir", lambda: self.core.submit("nöbeti bitir" if self.core.motion else "nöbet tut")), ("Ders yardımcısı aç, kapat", lambda: self.core.submit("ders yardımcısını " + ("kapat" if self.core.tutoring else "aç"))),
                            ("Sesimi tanıt", self.open_teach), ("Yüzümü tanıt", self.open_face), ("İzinler", self.open_permissions), ("Güncellemeye bak", lambda: self.core.submit("güncelleme var mı")), ("Kartları topla", self.gather),
                            ("Tam ekran\tF11", self.full_screen), ("Hakkında", self.open_about)):
            self.more.addAction(*row) if row else self.more.addSeparator()
        top = (("mic", "Mikrofon", self.toggle_mic, True), ("look", "Ekranı izle", self.toggle_watch, True),
               ("camera", "Kamera", self.toggle_camera, True), ("hand", "El", self.toggle_hands, True), ("phone", "Telefon", self.open_phone, True),
               ("meet", "Toplantı", self.open_meeting, False),
               ("war", "Savaş", lambda: self.core.submit("savaş modunu başlat"), False), ("more", "Diğer", self._open_more, False),
               ("settings", "Ayarlar", self.open_settings, False))
        self.top = {key: TopItem(self.hud, words, slot, lamp) for key, words, slot, lamp in top}
        dock = (("tara", "Tara", "etrafı tara"), ("masa", "Hologram", "hologramı aç"), ("cek", "Foto çek", "fotoğraf çek"),
                ("gorsel", "Görsel", None), ("kameralar", "Kameralar", None)) if self.core.settings["sade"] else (("tara", "Tara", "etrafı tara"), ("masa", "Hologram", "hologramı aç"), ("deney", "Deney", "eğik atış deneyi"), ("cek", "Foto çek", "fotoğraf çek"),
                ("gorsel", "Görsel", None), ("ders", "Ders", None), ("nobet", "Nöbet", None), ("saglik", "Sağlık", "sağlık raporu"))
        own = {"gorsel": self.open_draw, "ders": lambda: self.core.submit("ders yardımcısını " + ("kapat" if self.core.tutoring else "aç")),
               "kameralar": self.open_cameras, "nobet": lambda: self.core.submit("nöbeti bitir" if self.core.motion else "nöbet tut")}
        self.buddy = Buddy(self.hud)
        self.buddy.poked.connect(lambda: self.buddy.feel("salla"))
        self.badge = logo.Badge(self.hud)
        self.stream, self.pulse = cyber.Stream(self.hud, self.core_view), cyber.Pulse(self.hud, self.core_view)
        self.web, self.strip = gosterge.Web(self.hud, self.core_view), gosterge.Strip(self.hud, self.core_view)
        for part in (self.stream, self.pulse, self.web, self.strip):
            part.lower()
        self.dock = [DockItem(self.hud, icon, words, (lambda _=False, c=say: self.core.submit(c)) if say else (lambda _=False, f=own[icon]: f())) for icon, words, say in dock]
        self.hud.plain = self.core_view.plain = bool(self.core.settings["sade"])
        self.core_view.vitals = lambda: self.system_card.values
        self.ring = [("Tara", lambda: self.core.submit("etrafı tara")), ("Hologram", lambda: self.show_holo(self.holo.isHidden())), ("Foto çek", lambda: self.core.submit("fotoğraf çek")),
                     ("Görsel", self.open_draw), ("Kameralar", self.open_cameras), ("Deney", lambda: self.core.submit("eğik atış deneyi")), ("Ders", own["ders"]), ("Nöbet", own["nobet"]),
                     ("Sağlık", lambda: self.core.submit("sağlık raporu")), ("Kartlar", lambda: self.card_menu.popup(QCursor.pos())), ("Modlar", lambda: self.mode_menu.popup(QCursor.pos())), ("Hakkında", self.open_about)]
        self.core_view.items = [words for words, _ in self.ring]
        self.core_view.picked.connect(lambda n: self.ring[n][1]())
        self.hud.resized.connect(self._layout)
        self.core_view.clicked.connect(self._orb)
        self.core_view.turned.connect(self._dress)
        return self.hud

    def _layout(self):
        h, w = self.hud.height(), self.hud.width()
        gap, top, edge = hud.GAP, hud.TOP + 4, hud.EDGE
        # üst çubuk
        size = 12 if w >= 1300 else 11
        x = w - edge + 10
        for item in reversed(self.top.values()):
            item.letter = size
            wide = item.need(size)
            x -= wide
            item.setGeometry(x, hud.STRIP + 6, wide, 40)
        self.hud.slim = self.hud.camera or not self.holo.isHidden() or not self.scan.isHidden()
        self.brand.adjustSize()
        self.badge.setGeometry(edge - 2, hud.STRIP + 6, 40, 40)
        self.brand.setGeometry(edge + 48, hud.STRIP + 6, self.brand.width(), 40)
        self.state_label.setGeometry(edge + self.brand.width() + 60, hud.STRIP + 7, max(0, x - edge - self.brand.width() - 68), 40)
        # orta: karakterler, sahne, yazı kutusu
        stage = self.hud.stage
        sx, sw = stage.x(), stage.width()
        each = min(118, (sw - 16) // 3)
        for n, tab in enumerate(self.tabs):
            tab.setGeometry(sx + (sw - 3 * each - 16) // 2 + n * (each + 8), top, each, 34)
        bar, docked = self.hud.bar, self.hud.docked
        each = min(DockItem.W + 14, (w - 2 * edge) // len(self.dock))
        for n, item in enumerate(self.dock):
            item.setVisible(docked)
            item.setGeometry((w - each * len(self.dock)) // 2 + n * each, h - 14 - DockItem.H, each, DockItem.H)
        left, line = (w - bar) // 2, self.hud.line
        self.input.setGeometry(left, line, bar - 344, 46)
        self.app_button.setGeometry(left + bar - 336, line, 128, 46)
        self.photo_button.setGeometry(left + bar - 202, line, 98, 46)
        self.send_button.setGeometry(left + bar - 96, line, 96, 46)
        words = max(200, min(bar, sw - 12))
        self.caption.setGeometry((w - words) // 2, line - 84, words, 78)
        self.asked.setGeometry((w - words) // 2, line - 110, words, 22)
        top += 40
        room = max(40, line - 114 - top)
        if self.hud.camera:
            cam_w = int(sw * .46)
            cam_h = min(room, int(cam_w * .75) + 66)
            camera = (sx, top + (room - cam_h) // 2, cam_w, cam_h)
            core = QRect(sx + cam_w + gap, top, sw - cam_w - gap, room)
        else:
            camera = (sx, top, min(300, sw), 290)
            core = QRect(sx, top, sw, room)
        if not self.scan.isHidden():        # taranan görüntü de sahneyi alır
            self.scan.setGeometry(core)
            core = QRect(core.x(), core.y(), 1, 1)
        elif not self.holo.isHidden():        # hologram sahneyi alır, çekirdek köşede küçülür
            self.holo.setGeometry(core)
            core = QRect(core.x(), core.y(), min(130, core.width() // 4), min(130, core.height() // 4))
            self.core_view.raise_()
        side = min(core.width(), core.height())
        plain = self.scan.isHidden() and self.holo.isHidden()
        self.buddy.setVisible(plain and not self.hud.plain and self.core.settings["kisilik"] == "jarvis" and sw >= 330 and room >= 260)
        if self.buddy.isVisible() or plain:
            tall = min(200, int(room * .42))
            wide = int(tall * Buddy.W / Buddy.H)
            self.buddy.setGeometry(sx + sw - wide + 8, top - 2, wide, tall)
            self.buddy.raise_()
        self.hud.cyber = self.core.settings["siber"]
        dense = self.hud.dense
        wings = plain and self.hud.plain and not self.hud.camera and self.hud.cyber and not dense and sw >= 680
        low = 0
        if wings:                             # çekirdek biraz küçülür, iki yanına akan kod ve nabız sığar
            side = min(side, int(sw * .61))
        gap_ = (sw - side) // 2 - 22
        wings = wings and gap_ >= 110 and room >= 300
        if wings and room >= 500 and sw >= 560:           # altta gösterge şeridi
            low = min(136, int(room * .21))
            side = min(side, room - low - 44)
        globe = min(int(gap_ * 1.12), int((room - low) * .46)) if low else 0
        self.stream.setVisible(wings), self.pulse.setVisible(wings), self.web.setVisible(bool(low)), self.strip.setVisible(bool(low))
        if wings:
            tall = room - 34 - (low and low + 10)
            self.web.setGeometry(sx + 18, top + 20, gap_, globe)
            self.stream.setGeometry(sx + 18, top + 20 + (globe and globe + 10), gap_, tall - (globe and globe + 10))
            self.pulse.setGeometry(sx + sw - 18 - gap_, top + 20, gap_, tall)
            self.strip.setGeometry(sx + 18, top + room - 14 - low, sw - 36, low)
        if dense:                             # göstergeler yan sütunlarda, orta bütünüyle reaktörün
            for name, (n, *box) in deck.LIVE.items():
                part = getattr(self, name)
                part.setGeometry(self.hud.spot(n, *box, deck.SLIM_WIDE, deck.TALL).boundingRect().toRect())
                part.setVisible(self.desks[n].isHidden())
        self.core_view.setGeometry(core.center().x() - side // 2, (top + 14 + (room - low - 24 - side) // 2) if low else core.center().y() - side // 2, side, side)
        spots, wide = (deck.DENSE if dense else deck.PLAIN, deck.SLIM_WIDE) if self.hud.plain else (deck.SLIM, deck.SLIM_WIDE) if self.hud.slim else (deck.FULL, deck.WIDE)
        for card in self.panels:
            if card is self.camera_card:
                here = True
            else:
                here = card.name in spots and self.desks[spots[card.name][0]].isHidden()
                if not card.floating and not card.moved:
                    card.setVisible(here)
            if card.floating:
                continue
            if card.moved:
                card.move(max(0, min(w - card.width(), card.x())), max(0, min(h - 60, card.y())))
            elif card is self.camera_card:
                card.setGeometry(*camera)
            elif here:
                n, *box = spots[card.name]
                card.lay(self.hud.spot(n, *box, wide, deck.TALL))
        for n, desk in enumerate(self.desks):
            if not desk.isHidden():
                box = self.hud.screen(n).boundingRect().toAlignedRect()
                desk.setGeometry(box.x(), box.y(), box.width(), min(box.height(), line - 10 - box.y()))
                desk.raise_()
        for card in self.panels:
            if card.moved and not card.floating:
                card.raise_()
        self.hud.update()

    def work_on(self, n, on):
        """Yan ekranı çalışma ekranına çevirir ya da geri döndürür."""
        desk = self.desks[n]
        if on:
            if self.pages.currentIndex() != self.HOME and not self.private:
                self.pages.setCurrentIndex(self.HOME)
            if not self.holo.isHidden() or not self.scan.isHidden():      # dar ekrana sığmaz, önce sahne boşalsın
                self.holo.hide()
                self.scan.hide()
            desk.show()
        else:
            desk.shut()
        self._layout()

    def _side_action(self, what, side="sag", name=""):
        n = 0 if side == "sol" else 1
        if what == "kapat":
            for k in ((n,) if side in ("sol", "sag") else (0, 1)):
                self.work_on(k, False)
            return
        self.work_on(n, True)
        if what == "al":
            self.showNormal() if self.isMinimized() else None
            QApplication.processEvents()          # yer hesabı için ekran bir kez yerleşsin
            try:
                self.desks[n].bring_named(name)
                self.activateWindow()
            except tools.ToolError as e:
                self.show_message("bilgi", str(e))

    def _stir(self):
        """Kımıldayan kartları çizer; pencere görünmüyorsa hiçbir şey yapmaz."""
        if self.isMinimized() or not self.isVisible():
            return
        for card in self.live_cards:
            if card.isVisible():
                card.update()

    # -- sade ekran, kartlar
    def set_plain(self, on):
        """Sade ekranla iki yan ekranlı komuta masası arasında geçer."""
        self.core.settings.update(sade=on)
        self.hud.plain = self.core_view.plain = on
        self.gather()
        self.hud.repaint_all()

    EXTRA = {"haber": (430, 380), "radar": (400, 400), "dunya": (400, 400), "ag": (420, 210), "atolye": (460, 320)}

    def show_card(self, name, on=True):
        """Sade ekranda yeri olmayan kartı sahnede açar; kapatınca kaldırır."""
        card = next(c for c in self.panels if c.name == name)
        if name not in self.EXTRA or not self.hud.plain:
            return card
        if on and card.isHidden():
            wide, tall = self.EXTRA[name]
            area, taken = self.hud.stage, sum(c.isVisible() and c.moved for c in self.panels)
            if card.flat.isEmpty() or not card.moved:
                card.tilt.setEnabled(False)
                card.flat = QRect(0, 0, wide, tall).size()
            card.resize(wide, tall)
            card.moved = True
            card.move(area.center().x() - wide // 2 + 34 * (taken % 5), hud.TOP + 60 + 34 * (taken % 5))
            card.show()
            card.raise_()
        elif not on:
            card.dock()
            card.hide()
            self._layout()
        return card

    def _fill_cards(self):
        self.card_menu.clear()
        names = {"haber": "Haberler", "radar": "Telefon radarı", "dunya": "Dünya", "ag": "İnternet", "atolye": "Atölye"}
        for name, words in names.items():
            card = next(c for c in self.panels if c.name == name)
            act = self.card_menu.addAction(words, lambda n=name, c=card: self.show_card(n, c.isHidden()))
            act.setCheckable(True)
            act.setChecked(card.isVisible())

    def first_run(self):
        """Dil, ad ve hitap, sonra izinler bir kez sorulur. Gemini anahtarı istenmez; yoksa hazır komutlar yine çalışır."""
        if not self.core.settings["tanisildi"]:
            return self.open_meet()
        if not self.core.settings["izin_soruldu"]:
            self.open_permissions()

    def open_meet(self):
        self.sheet = dialog = guardian.MeetDialog(self, self.core)

        def met():
            self._refresh_names()
            self.first_run()
            self.core.greet()
        dialog.accepted.connect(met)
        dialog.open()

    def open_permissions(self):
        waking = self.core.settings["uyandirma"]
        self.sheet = dialog = guardian.PermissionDialog(self, self.core)

        def saved():
            s = self.core.settings
            self._refresh_names()
            self.core.watch_screen(s["izle_ekran"])
            if s["uyandirma"] != waking:
                self.core.set_waking(s["uyandirma"])
            if s["telefon_acik"] and not self.core.phone.running:
                try:
                    self.core.phone.start()
                except OSError as e:
                    print("Telefon bağlantısı açılamadı:", e)
            elif not s["telefon_acik"]:
                self.core.phone.stop()
            if dialog.wants != (s["yuz_takip"], s["yuz_kilit"], s["yuz_yok"]) and any((*dialog.wants[:2], s["yuz_takip"], s["yuz_kilit"])):
                self.core.set_face(*dialog.wants)
        dialog.accepted.connect(saved)
        dialog.open()

    def open_face(self):
        self.sheet = dialog = guardian.FaceDialog(self, self.core)
        dialog.accepted.connect(lambda: self.core.reply("Yüzünü tanıdım. " + ("Kilit açık." if self.core.settings["yuz_kilit"] else "Seni takip ediyorum.")))
        dialog.open()

    def open_cameras(self, place="Londra"):
        self.wall = guardian.CameraWall(self, place if isinstance(place, str) else "Londra")
        self.wall.show()

    def _bar(self, on):
        """Yüz kilidi: bütün ekranları örter ya da açar."""
        if on:
            for w in QApplication.topLevelWidgets():       # açık pencere örtünün önünde kalmasın
                if isinstance(w, QDialog) and w.isVisible() and w.isModal():
                    w.reject()
            self.lock_cover.show(self.core.settings["kullanici_adi"])
        else:
            self.lock_cover.hide()

    def boot(self):
        """Açılış gösterisi; gerçek durumu yazar."""
        c = self.core
        self.intro = rings.Boot(self.centralWidget(), Skin.now, hud.ink, c.name, lambda: [
            ("Ses", c.settings["konusma_acik"]), ("Mikrofon", c.listening), ("Zekâ", c.brain.ready), ("Kamera tepkileri", c.settings["tepki"]), ("Telefon", c.settings["telefon_acik"])])
        self.intro.setGeometry(self.centralWidget().rect())
        self.intro.done.connect(self.input.setFocus)
        self.intro.done.connect(self.first_run)
        self.intro.show()
        self.intro.raise_()

    def _fault(self, info):
        """Hata sahnesi. Art arda gelen hatada siren yinelenmez; pencere önde değilse neden sesle de söylenir."""
        scene, self.fault_scene = self.fault_scene, None
        if scene is not None:
            scene.finish()
        if info is None:
            return
        busy = getattr(self, "intro", None) is not None and self.intro.isVisible()
        if not self.isVisible() or self.isMinimized() or busy:
            return self.core.reply(info["soz"])
        now = time.monotonic()
        brief, self.fault_at = now - self.fault_at < 20, now
        shown = ariza.Scene(self.centralWidget(), {**info, "soz": dil.tr(info["soz"])}, self.core.name, brief, self._fault_over)
        self.fault_scene = shown
        self.core.alarm.ring(brief)
        if self.isActiveWindow():
            self.core.reply(info["soz"], aloud=False)
        else:
            QTimer.singleShot(int(1000 * (shown.back + shown.FADE)), lambda: self.core.reply(info["soz"]))

    def _fault_over(self, early):
        self.fault_scene = None
        if early:
            self.core.alarm.stop()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if getattr(self, "intro", None):
            self.intro.setGeometry(self.centralWidget().rect())

    def _did(self, name, detail, good):
        self.log_card.add(name, detail, good)

    def _fill_modes(self):
        self.mode_menu.clear()
        for name in [*self.core.modes.all(), "normal"]:
            self.mode_menu.addAction(name.capitalize(), lambda n=name: self.core.submit(f"{n} modunu aç" if n != "normal" else "normal mod"))
        self.mode_menu.addSeparator()
        self.mode_menu.addAction("Yeni mod ekle", lambda: (self.input.setText("çizim modu ekle: sesi 20 yap, Paint'i aç"), self.input.setFocus()))

    def _open_more(self):
        item = self.top["more"]
        self.more.popup(item.mapToGlobal(QPoint(0, item.height())))

    def _dress(self, who):
        """Renkleri karaktere (özel modda yeşile) çevirir."""
        Skin.use(who, PRIVATE_MAIN if self.private else None)
        s = Skin.now
        QApplication.instance().setStyleSheet(STYLE % {"accent": s.main, **{k: getattr(s, k) for k in ("bg", "card", "line", "text", "dim")}})
        for tab in self.tabs:
            tab.active = tab.who.id == who
        self._refresh_names()
        self.hud.repaint_all()

    def _marks(self, rows):
        self.globe_card.marks = self.core_view.marks = [(q["buyukluk"], q["enlem"], q["boylam"]) for q in rows[:25]]
        if rows:
            self.core_view.look_at(rows[0]["enlem"], rows[0]["boylam"])

    def open_phone(self):
        PhoneDialog(self, self.core).exec()
        self.top["phone"].set("Telefon", self.core.phone.running)

    def open_app(self):
        AppDialog(self, self.core).exec()

    def open_blue(self):
        BlueDialog(self, self.core).exec()

    def open_wireless(self):
        WirelessDialog(self, self.core).exec()

    def open_mail(self):
        MailDialog(self, self.core).exec()

    def open_dispatch(self):
        if getattr(self, "pano", None) is None:
            self.pano = DispatchDialog(self, self.core)
        self.pano.show()
        self.pano.raise_()
        self.pano.activateWindow()

    def open_meeting(self):
        self.input.setText("Toplantı yapın: ")
        self.input.setFocus()

    def gather(self):
        self._seat(*self.panels)

    def _seat(self, *cards):
        """Kartları kendi yerlerine oturtur."""
        for card in cards:
            shown = card.isVisible()
            card.dock()
            card.setVisible(shown and (card is not self.camera_card or self.core.hands.running))
        self.hud.camera = self.core.hands.running and self.camera_card.isVisible()
        self._layout()

    def full_screen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def _orb(self):
        """Küreye dokun: konuşuyorsa sustur, mikrofon kapalıysa bir kez dinle."""
        if self.work_state != "hazir" or self.core.listening:
            self.core.stop_all()
        else:
            self.core.listener.start(once=True)

    # -- sürekli görme ve fotoğraf
    def toggle_watch(self):
        self.set_watch(not (self.core.settings["izle_ekran"] and self.core.live.active))

    def set_watch(self, on):
        self.core.watch_screen(on)
        if on and not self.core.live.active:
            if not self.core.can_live:
                self.show_message("bilgi", "Ekranını sürekli görmem için canlı konuşma gerekiyor. Ayarlar'dan aç.")
            else:
                if self.core.listening:
                    self.core.mic_off()
                self.toggle_mic()
        self._show_state()

    def pick_photo(self):
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self, "Fotoğraf seç", str(tools.special_folder("resimler") or ""),
                                              "Fotoğraflar (" + " ".join("*" + x for x in PHOTOS) + ")")
        if path:
            self._send_photo(path)

    def _send_photo(self, source):
        """Yazı kutusunda bir şey varsa fotoğrafla birlikte sorulur."""
        text = self.input.text()
        self.input.clear()
        self.core.send_photo(source, text)

    def eventFilter(self, target, event):
        if target is self.input and event.type() == event.Type.KeyPress and event.matches(QKeySequence.StandardKey.Paste):
            clip = QApplication.clipboard()
            files = [u.toLocalFile() for u in clip.mimeData().urls() if u.toLocalFile().lower().endswith(PHOTOS)]
            if files:
                self._send_photo(files[0])
                return True
            if clip.mimeData().hasImage() and not clip.mimeData().hasText():
                store = QBuffer()
                store.open(QBuffer.OpenModeFlag.WriteOnly)
                clip.image().save(store, "PNG")
                self._send_photo(bytes(store.data()))
                return True
        return super().eventFilter(target, event)

    def dragEnterEvent(self, event):
        if any(u.toLocalFile().lower().endswith(PHOTOS) for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        files = [u.toLocalFile() for u in event.mimeData().urls() if u.toLocalFile().lower().endswith(PHOTOS)]
        if files:
            event.acceptProposedAction()
            QTimer.singleShot(0, lambda: self._send_photo(files[0]))

    def _show_picture(self, data):
        self.chat.append(f'<p><img src="data:image/jpeg;base64,{base64.b64encode(data).decode()}" width="200"></p>')

    # -- hava, haber, takvim: arka planda yenilenir
    def start_info(self):
        if self.core.settings["kamera_hep"] and not self.core.camera_watch:
            self.toggle_camera()
        self.info_timer = QTimer(self)
        self.info_timer.timeout.connect(self.refresh_info)
        self.info_timer.start(600_000)
        self.core.radar.start()
        self.refresh_info()

    def refresh_info(self):
        city = self.core.settings["sehir"]

        def work():
            jobs = [("deprem", world.quakes), ("haber", lambda: tools.news_items(20))] + ([("hava", lambda: tools.weather(city))] if city else [])
            for name, job in jobs:
                try:
                    self.fetched.emit(name, job())
                except tools.ToolError as e:
                    self.fetched.emit(name + "_yok", str(e))
        threading.Thread(target=work, daemon=True, name="bilgi").start()

    def _fetched(self, name, data):
        if name == "haber":
            self.news_card.fill(data)
        elif name == "deprem":
            self._marks(data)
        elif name == "deprem_yok":
            pass
        elif name == "haber_yok":
            self.news_card.fill([(data, "")])
        elif name == "hava":
            card = self.weather_card
            found = re.match(r"(.+?) şu an (-?\d+) derece, (.+?)\.\s*(.*)", data)
            if found:
                card.city, card.primary = found[1], f"{found[2]}°"
                felt, span = re.search(r"Hissedilen (-?\d+)", found[4]), re.search(r"en düşük (-?\d+), en yüksek (-?\d+)", found[4])
                card.details = [found[3].capitalize()] + ([f"hissedilen {felt[1]}°"] if felt else [])
                card.span = span and (int(found[2]), int(span[1]), int(span[2]))
            card.update()
            asked = self.core.settings["sehir"]
            self.globe_card.spot, self.globe_card.city = tools.city_spot.get(asked), card.city or asked.capitalize()
        else:
            self.weather_card.details = [data]
            self.weather_card.update()

    def _private(self):
        """Özel sohbet: özel şifreyle doğrudan buraya girilir. Konuşulanlar geçmişe yazılmaz."""
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(60, 40, 60, 36)
        box.setSpacing(12)
        self.welcome = label("", "title")
        head = QHBoxLayout()
        head.addWidget(self.welcome)
        head.addStretch()
        self.kerem_card = button("Notlarım ve geçmiş", self.open_vault)
        for b in (self.kerem_card, button("Günlük brifing", self.briefing), button("Ana ekrana geç", lambda: self.pages.setCurrentIndex(self.HOME)), button("Kilitle ve çık", self.lock)):
            head.addWidget(b)
        box.addLayout(head)
        self.talk = QTextBrowser()
        self.talk.setOpenLinks(False)
        self.talk.document().setMaximumBlockCount(400)
        self.talk.setAccessibleName("Özel sohbet")
        box.addWidget(self.talk, 1)
        row = QHBoxLayout()
        self.whisper = QLineEdit()
        self.whisper.setObjectName("command")
        self.whisper.setFixedHeight(48)
        self.whisper.setPlaceholderText("Buraya yaz, aramızda kalsın")
        self.whisper.returnPressed.connect(self.send_private)
        row.addWidget(self.whisper, 1)
        send = button("Gönder", self.send_private, "send")
        send.setFixedSize(110, 48)
        row.addWidget(send)
        box.addLayout(row)
        self.secret = button("", self.toggle_secret, checkable=True)
        foot = QHBoxLayout()
        foot.addWidget(label("Yazdıkların yanıt için Gemini'ye gider. Çıkınca bu sohbet silinir.", "dim"))
        foot.addStretch()
        foot.addWidget(self.secret)
        box.addLayout(foot)
        self.toggle_secret()
        return page

    def send_private(self):
        text = self.whisper.text()
        self.whisper.clear()
        self.core.submit(text)

    def _vault(self):
        page = QWidget()
        self.history = QTextBrowser()
        self.history.setOpenLinks(False)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Geçmişte ara")
        self.filter.textChanged.connect(self._show_history)
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("Buraya yazdıkların kendiliğinden ve şifreli kaydedilir.")
        self.notes.textChanged.connect(lambda: self.notes_timer.start())
        self.memories = QListWidget()
        tabs = QTabWidget()

        def tab(title, *widgets):
            w = QWidget()
            inner = QVBoxLayout(w)
            inner.setContentsMargins(0, 14, 0, 0)
            for x in widgets:
                inner.addWidget(x)
            tabs.addTab(w, title)

        tab("Yaptıklarımız", self.filter, self.history, button("Geçmişi temizle", self.clear_history))
        tab("Notlarım", self.notes)
        tab("Benim hakkımda bildiklerin", self.memories, button("Seçileni unut", self.forget))
        box = QVBoxLayout(page)
        box.setContentsMargins(60, 40, 60, 40)
        head = QHBoxLayout()
        self.vault_title = label("", "title")
        head.addWidget(self.vault_title)
        head.addStretch()
        head.addWidget(button("Geri", self.leave_vault))
        head.addWidget(button("Kilitle ve çık", self.lock))
        box.addLayout(head)
        box.addWidget(tabs, 1)
        return page

    # ---------------------------------------------------------- bağlantılar
    def _connect(self):
        c = self.core
        c.said.connect(self.show_message)
        c.state.connect(self._work_state)
        c.level.connect(lambda v: setattr(self.core_view, "level", v))
        c.voice.connect(lambda v: setattr(self.core_view, "voice", max(v, self.core_view.voice)))
        c.mic.connect(self._mic_state)
        c.frame.connect(self._frame)
        c.camera.connect(self._camera_state)
        c.grab.connect(self._grab)
        c.own_window.connect(self._own_window)
        c.step_aside.connect(self._step_aside)
        c.ui.connect(self._ui_action)
        c.ask_confirm.connect(self._confirm)
        c.update_in.connect(self.show_update)
        c.unlock.connect(self.unlock)
        c.stage.connect(self.core_view.become)
        c.fault.connect(self._fault)
        c.marks.connect(self._marks)
        c.picture_in.connect(self._show_picture)
        c.model_in.connect(self._show_model)
        c.on_table = lambda: (self.holo.photo[0], dict(self.holo.shifts)) if self.holo.model == "foto" and self.holo.photo else ("", {}) if self.holo.isHidden() else (self.holo.model, {})
        self.lock_cover = guardian.Lock(c.open_lock)
        c.barred.connect(self._bar)
        c.gaze.connect(self.core_view.face_at)
        c.trial.connect(self._show_trial)
        c.scanned.connect(self._show_scan)
        self.pilot = HandPilot(self)
        c.pilot.connect(self.pilot.act)
        c.mood.connect(self.buddy.feel)
        c.level.connect(lambda v: setattr(self.buddy, "level", v))
        c.did.connect(self._did)
        c.noted.connect(lambda line: self.vault_open and self.notes.appendPlainText(line))
        self.fetched.connect(self._fetched)
        self._show_state()

    def _refresh_names(self):
        user, name = self.core.settings["kullanici_adi"], self.core.name
        if dil.now != self.core.settings["dil"]:
            dil.use(self.core.settings["dil"])
            if self.core.live.active:            # açık konuşma eski dilde kalmasın
                self.core.live.stop()
                self.core.mic_on()
        self.setWindowTitle(name)
        self.brand.setText(hud.cased(name))
        self._layout()
        self.welcome.setText(f"Hoş geldin {store.call(self.core.settings)}")
        self.vault_title.setText(user)

    def _facts(self):
        """Kadranın köşe göstergeleri: reaktörün kuşağı, konuşma sayısı, Jarvis'in belleği ve çalışan iş sayısı."""
        view, used, jobs = self.core_view, self.process.memory_info().rss, threading.active_count()
        done, need = view.charge() or (1, 1)
        return [("Kuşak", f"{int(view.gen()) + 1}/{reaktor.LAST + 1}", (int(view.gen()) + 1) / (reaktor.LAST + 1)), ("Konuşma", str(view.talks), done / need),
                ("Bellek", f"{used / 1e6:.0f}" if used < 1e9 else f"{used / 1e9:.1f}G", used / max(1, psutil.virtual_memory().total) * 4), ("İşler", str(jobs), jobs / 40)]

    def _clock(self):
        self.core_view.facts = self._facts()
        self.system_card.refresh()
        self.net_card.refresh()
        self.log_card.watch(self.system_card.values)
        from .agenda import when_text
        now = self.core.agenda.clock()
        self.plan_card.events = [(when_text(at, now), name) for at, name in self.core.agenda.upcoming()[:6]]
        self.plan_card.timer = self.core.timers.next()
        for card in (self.time_card, self.system_card, self.plan_card):  # ötekiler kendi verisi değişince çizilir
            card.update()
        self.top["phone"].set("Telefon", self.core.phone.running, hud.GOOD if self.core.phone.connected else None)

    # ---------------------------------------------------------- konuşma
    def send(self):
        text = self.input.text()
        self.input.clear()
        self.core.submit(text)

    def _code_typed(self, text):
        # Özel şifre yazıldığı anda, Enter'a basmadan açılır.
        if text.isdigit() and not self.core.pins.wait_seconds("ozel") and self.core.pins.matches("ozel", text):
            self.input.clear()
            self.unlock()

    def show_message(self, who, text):
        if who == "bilgi":
            text = dil.tr(text)
        if who == "asistan":
            who = self.core.settings["kisilik"]
        dim = Skin.now.dim
        if who in persona.ALL:
            self.buddy.hear(text)
            title, color = persona.ALL[who].name if who != "jarvis" else self.core.settings["asistan_adi"], persona.ALL[who].main
            self.caption.setText(text if len(text) < 150 else text[:147].rsplit(" ", 1)[0] + "…")
        else:
            title, color = self.core.settings["kullanici_adi"], Skin.now.dim
            if who == "sen":
                self.core_view.fed()
                self.asked.setText(text if len(text) < 80 else text[:77] + "…")
                self.caption.clear()
        elsewhere = self.core.private_chat and self.private
        log = self.talk if elsewhere else self.chat           # özel sohbet ana ekrandaki sohbete karışmaz
        body = html.escape(text).replace("\n", "<br>")
        if who == "bilgi":
            log.append(f'<p style="color:{dim}">{body}</p>')
        else:
            log.append(f'<p><span style="color:{color}; font-size:12px; font-weight:600">{html.escape(hud.cased(title))}</span><br>{body}</p>')
        bar = log.verticalScrollBar()
        QTimer.singleShot(0, lambda: bar.setValue(bar.maximum()))   # yeni satır yerleştikten sonra

    def _work_state(self, state):
        self.work_state = state
        if state == "hazir" and self.aside:  # ekrana bakmak için çekilmişti
            self.aside = False
            self.showNormal()
        self._show_state()

    def _mic_state(self, state):
        if state in ("bekliyor", "bitti"):      # açma sözü beklemesi: mikrofon yine kapalı görünür
            self._show_state()
            return
        self.mic_state = state
        if state == "kapali":
            self.core.wait_wake()
        if state == "kapali" and self.core.settings["surekli_dinle"] and not self.core.listening:
            self.core.settings.update(surekli_dinle=False)
        self._show_state()

    def _show_state(self):
        state = self.work_state if self.work_state != "hazir" or self.mic_state == "kapali" else self.mic_state
        self.core_view.state = self.buddy.state = state
        words = STATES[state]
        if state == "dinliyor" and not self.core.live.active and not self.core.listener._once:
            words = f"“{self.core.name}” de, seni dinliyorum"
        if state == "hazir" and self.core.wake.ready:
            words = "Mikrofon kapalı"
        self.state_label.setText(hud.cased(words))
        on = self.mic_state != "kapali"
        self.top["mic"].set("Mikrofon", on)
        self.top["look"].set("Ekranı izle", self.core.live.active and self.core.settings["izle_ekran"])

    def toggle_mic(self):
        if self.core.listening:
            self.core.settings.update(surekli_dinle=False)
            self.core.mic_off()
            return
        if self.core.can_live and not self.core.settings["canli_izin"]:
            yes = ConfirmDialog(self, LIVE_ASK).exec()
            self.core.settings.update(**({"canli_izin": True} if yes else {"canli_ses": False}))
        self.core.settings.update(surekli_dinle=True)
        self.core.mic_on()

    # ---------------------------------------------------------- ışık masası
    def show_holo(self, on, model=None):
        if on:
            self.scan.hide()
        self.holo.open(model) if on else self.holo.hide()
        self._layout()

    def _show_model(self, found):
        """Fotoğraftan çıkan model: masaya gelir, el kontrolü de açılır."""
        if self.pages.currentIndex() != self.HOME and not self.private:
            self.pages.setCurrentIndex(self.HOME)
        self.scan.hide()
        self.holo.open_photo(*found)
        self._layout()
        if not (self.core.hands.running and self.core.hands.tracking):
            self.toggle_hands()

    def _show_trial(self, found):
        """Fizik deneyi: el kontrolünü açmadan masaya gelir."""
        if self.pages.currentIndex() != self.HOME and not self.private:
            self.pages.setCurrentIndex(self.HOME)
        self.scan.hide()
        self.holo.open_photo(*found)
        self.holo.yaw, self.holo.pitch = .25, .18
        self._layout()

    def _show_scan(self, found):
        if self.pages.currentIndex() != self.HOME and not self.private:
            self.pages.setCurrentIndex(self.HOME)
        self.holo.hide()
        self.scan.open(*found)
        self._layout()

    def _end_scan(self):
        self.scan.hide()
        self._layout()

    def _holo_action(self, action, model):
        if action == "kapat":
            self.show_holo(False)
            return
        if self.pages.currentIndex() != self.HOME and not self.private:
            self.pages.setCurrentIndex(self.HOME)
        self.show_holo(True, model or None)
        if action in ("ayir", "birlestir"):
            self.holo.split(action == "ayir")
        elif action in ("buyut", "kucult"):
            self.holo.scale(1.35 if action == "buyut" else 1 / 1.35)
        elif action == "sonraki":
            self.holo.step(1)
        elif action.startswith("katman-"):
            self.holo.show_layer(action[7:])

    # ---------------------------------------------------------- kamera
    def _camera_on(self, tracking):
        if not self.core.hands.running:
            self.camera_card.gesture.setText("Kamera açılıyor…")
            self.camera_card.view.clear()
        self.core.hands.start(tracking)
        self._camera_state(True)

    def toggle_camera(self):
        """Jarvis'in seni görmesi."""
        self.core.camera_watch = not self.core.camera_watch
        if self.core.camera_watch:
            self._camera_on(False)
            if not self.core.live.active:
                self.show_message("bilgi", "Kamera açık. Mikrofonu da açarsan seni sürekli görürüm.")
        elif self.core.hands.tracking:
            self._camera_state(self.core.hands.running)
        else:
            self.core.hands.stop()

    def toggle_hands(self):
        """El hareketleriyle kumanda."""
        hands = self.core.hands
        if hands.running and hands.tracking:
            hands.tracking = False
            if self.core.camera_watch:
                self._camera_state(True)
            else:
                hands.stop()
        else:
            mine = self.core.settings["el_hedef"] == "jarvis"
            self.show_message("bilgi", HAND_JARVIS if mine else HAND_HELP)
            if mine and self.isMinimized():
                self.showNormal()
            self.core.hand_screen = None
            self._camera_on(True)

    def _camera_state(self, on):
        if not on:
            self.core.camera_watch = False
        self.top["hand"].set("El", on and self.core.hands.tracking)
        self.top["camera"].set("Kamera", on and self.core.camera_watch)
        self.camera_card.setVisible(on)
        self.hud.camera = on and not self.camera_card.floating and not self.camera_card.moved
        if not on or not self.core.hands.tracking:
            self.pilot.off()
        if not on:
            self._grab(("dusur", 0, 0))
        self._layout()

    def _frame(self, image, text):
        if not self.camera_card.isVisible():
            return
        h, w, _ = image.shape
        view = self.camera_card.view
        view.setPixmap(QPixmap.fromImage(QImage(image.data, w, h, w * 3, QImage.Format.Format_RGB888)).scaled(
            view.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        self.camera_card.gesture.setText(text)

    # ---------------------------------------------------------- pencere ve panel taşıma
    @staticmethod
    def _logical(x, y) -> QPoint:
        """Fiziksel pikselden Qt koordinatına."""
        for s in QGuiApplication.screens():
            g, k = s.geometry(), s.devicePixelRatio()
            dx, dy = x - g.x(), y - g.y()
            if 0 <= dx < g.width() * k and 0 <= dy < g.height() * k:
                return QPoint(round(g.x() + dx / k), round(g.y() + dy / k))
        return QCursor.pos()

    def _target(self, x, y):
        """Noktadaki pencere: (hwnd, boyutu koru, panel). Kendi panellerimiz tutulunca pencereden ayrılır."""
        widget = QApplication.widgetAt(self._logical(x, y))
        if widget is None:
            return windows.root_at(x, y), False, None
        card = widget
        while card is not None and not isinstance(card, Panel):
            card = card.parentWidget()
        if card is not None:
            card.float_out()
            return int(card.winId()), True, card
        if widget.window() is self and self.isFullScreen():
            self.showNormal()
        return int(widget.window().winId()), widget.window() is not self, None

    def _grab(self, event):
        name, *args = event
        upper = int(self.core.settings["ust_ekran"])
        try:
            if name in ("tut", "savur") and self._over_holo(*args[-2:]):
                if name == "tut":
                    self.holo.take(*args)
                else:
                    self.holo.step(args[0])
            elif name == "katman":
                self.holo.peel(args[0] * 2.4)
            elif self.holo.held and name in ("tasi", "boyut", "dusur"):
                {"tasi": self.holo.drag, "boyut": self.holo.spread, "dusur": self.holo.drop}[name](*args)
            elif name == "tut":
                hwnd, keep, self.held = self._target(*args)
                if hwnd:
                    self.grabber.grab(hwnd, *args, keep)
            elif name == "tasi":
                self.grabber.move(*args)
            elif name == "boyut":
                self.grabber.size(*args)
            elif name == "dusur":
                thrown = windows.fling(*args)
                screen = self.grabber.drop(*args, upper)
                if screen:
                    self.core.hand_screen = screen
                if self.held and not thrown:
                    self._settle(self.held)
                self.held = None
            elif name == "savur":
                hwnd, keep, _ = self._target(*args[1:])
                if hwnd:
                    self.core.hand_screen = windows.place(hwnd, "sag" if args[0] > 0 else "sol", upper, keep)
        except tools.ToolError as e:
            self.show_message("bilgi", str(e))
        self.frame_glow.follow(self.grabber.rect())

    def _over_holo(self, x, y) -> bool:
        return self.holo.isVisible() and QApplication.widgetAt(self._logical(x, y)) is self.holo

    def _settle(self, card):
        """Bırakılan panel Jarvis penceresinin üstündeyse oraya yerleşir."""
        inside = self.hud.rect().contains(self.hud.mapFromGlobal(card.geometry().center()))
        if inside and self.isVisible() and not self.isMinimized() and self.pages.currentIndex() == self.HOME:
            card.dock(self.hud.mapFromGlobal(card.pos()))

    def _panel_drag(self, card, step):
        """Fareyle başlıktan taşıma."""
        if step == "eve":
            self._seat(card)
        elif step == "tut":
            card.raise_()
            self.drag_from, self.drag_start, self.dragged = QCursor.pos() - card.pos(), QCursor.pos(), False
        elif step == "tasi":
            if not self.dragged and (QCursor.pos() - self.drag_start).manhattanLength() < QApplication.startDragDistance():
                return               # tıklarken elin titremesi taşıma sayılmaz
            self.dragged = True
            card.move(QCursor.pos() - self.drag_from)
            card.moved = True
        elif not self.dragged:
            pass
        elif card.floating:
            self._settle(card)
        elif card.moved:
            if self.hud.rect().contains(card.geometry().center()):
                card.dock(card.pos())
            else:
                card.float_out()

    def _own_window(self, action):
        try:
            if action == "kucult":
                self.showMinimized()
                return
            if self.isFullScreen():
                self.showNormal()
            windows.place(int(self.winId()), action, int(self.core.settings["ust_ekran"]))
        except tools.ToolError as e:
            self.show_message("bilgi", str(e))

    def _step_aside(self, request):
        """Bakılacak ekranda Jarvis varsa diğer ekrana geçer; tek ekranda iş bitene kadar küçülür."""
        screen, done = request
        try:
            me = int(self.winId())
            if self.isVisible() and not self.isMinimized() and windows.screen_of(me).no == screen.no:
                if len(windows.screens()) > 1:
                    if self.isFullScreen():
                        self.showNormal()
                    windows.place(me, "diger")
                else:
                    self.aside = True
                    self.showMinimized()
        except tools.ToolError as e:
            print("Kenara çekilemedi:", e)
        finally:
            done.set()

    def open_about(self):
        AboutDialog(self, self.core.name.title()).exec()

    def open_draw(self):
        self.input.setText("Görsel oluştur: ")
        self.input.setFocus()

    def open_teach(self):
        VoiceDialog(self, self.core).exec()
        self._show_state()

    def open_skills(self):
        SkillsDialog(self, self.core).exec()

    def _ui_action(self, action):
        hands = self.core.hands
        if action.startswith("holo:"):
            self._holo_action(*action.split(":")[1:])
        elif action == "kamera_ac":
            if not self.core.camera_watch:
                self.toggle_camera()
        elif action == "kamera_kapat":
            hands.stop()
        elif action == "nobet_ac":
            self._camera_on(False)
        elif action == "nobet_kapat":
            if not self.core.camera_watch and not hands.tracking:
                hands.stop()
        elif action == "acil":
            hands.stop()
            self.core.settings.update(surekli_dinle=False)
            self.core.mic_off()
            self._end_scan()
            if self.private:
                self.lock()
        elif action in ("el_ac", "el_kapat"):
            if (hands.running and hands.tracking) != (action == "el_ac"):
                self.toggle_hands()
        elif action in ("izle_ac", "izle_kapat"):
            self.set_watch(action == "izle_ac")
        elif action == "foto_sec":
            QTimer.singleShot(0, self.pick_photo)
        elif action == "hakkinda":
            QTimer.singleShot(0, self.open_about)
        elif action == "ses_tanit":
            QTimer.singleShot(0, self.open_teach)
        elif action == "mik_ac":
            if not self.core.listening:
                self.toggle_mic()
        elif action == "mik_kapat":
            self.core.settings.update(surekli_dinle=False)
            self.core.mic_off()
        elif action == "sus":
            self.core.stop_all()
        elif action == "yenile":
            from . import yeniden
            yeniden.after(os.getpid(), self.core.renewed)
            QTimer.singleShot(1800, self.close)
        elif action == "cik":
            QTimer.singleShot(1800, self.close)     # "Görüşürüz" duyulsun
        elif action.startswith("yan:"):
            self._side_action(*action.split(":", 3)[1:])
        elif action == "one_gel":
            self.come_forward()
        elif action == "radar":
            self.core.radar.start()
            self.show_card("radar").highlight()
        elif action.startswith("kart:"):
            _, name, act = action.split(":")
            if act == "kapat" and self.hud.plain:
                self.show_card(name, False)
                return
            card = self.show_card(name) if act != "yerine" else next(c for c in self.panels if c.name == name)
            if act == "yerine":
                self._seat(card)
            elif card.isVisible():
                card.float_out() if act == "ayir" else card.enlarge(act == "buyut")
        elif action == "panel_topla":
            self.gather()
        elif action == "izinler":
            QTimer.singleShot(0, self.open_permissions)
        elif action == "yuz_tanit":
            QTimer.singleShot(0, self.open_face)
        elif action.startswith("kameralar:"):
            QTimer.singleShot(0, lambda: self.open_cameras(action.split(":")[1]))
        elif action.startswith("siber:"):
            self.core.settings.update(siber=action.endswith("ac"))
            self.hud.repaint_all()
            self._layout()
        elif action in ("sade", "masa"):
            self.set_plain(action == "sade")
        elif action == "tam_ekran":
            self.full_screen()
        elif action == "telefon":
            QTimer.singleShot(0, self.open_phone)
        elif action in ("uygulama", "mavi", "kablosuz", "eposta", "dispatch"):
            QTimer.singleShot(0, {"uygulama": self.open_app, "mavi": self.open_blue, "kablosuz": self.open_wireless, "eposta": self.open_mail, "dispatch": self.open_dispatch}[action])
        elif action == "odak_haber":
            self.show_card("haber").highlight()
            self.refresh_info()

    def _confirm(self, question, box):
        dialog = ConfirmDialog(self, question)
        timer = QTimer(dialog)
        timer.timeout.connect(lambda: box.get("expired") and dialog.reject())
        timer.start(500)
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        box["answer"] = dialog.exec() == QDialog.DialogCode.Accepted
        box["event"].set()

    def open_settings(self):
        s = self.core.settings
        before = (s["sehir"], s["canli_ses"], s["canli_ses_adi"])
        if SettingsDialog(self, self.core).exec():
            self.core.watch_screen(s["izle_ekran"])
            self.core.wait_wake() if s["sesle_ac"] else self.core.wake.stop()
            self._refresh_names()
            if s["sehir"] != before[0]:
                self.refresh_info()
            if self.core.listening and (s["canli_ses"], s["canli_ses_adi"]) != before[1:]:
                self.core.mic_off()
                self.toggle_mic()
            self._show_state()

    # ---------------------------------------------------------- özel mod
    def unlock(self):
        """Özel sohbeti açar: iz bırakmaz, konuşulanlar geçmişe yazılmaz."""
        again, self.private = self.private, True
        self._dress(self.core.settings["kisilik"])
        self.secret.setChecked(True)
        self.toggle_secret()
        self.pages.setCurrentIndex(self.PRIVATE)
        self.whisper.setFocus()
        if not again:
            hello = f"Hoş geldin {store.call(self.core.settings)}. Özel sohbetindesin, burada konuştuklarımızı saklamıyorum."
            self.core.reply(hello)

    def lock(self):
        self._save_notes()
        self._clear_vault()
        self.secret.setChecked(False)
        self.toggle_secret()
        self.private = False
        self._dress(self.core.settings["kisilik"])
        self.pages.setCurrentIndex(self.HOME)
        self.input.setFocus()

    def open_vault(self):
        if PinDialog(self, self.core.pins, "kerem", self.core.settings["kullanici_adi"]).exec():
            self.notes.blockSignals(True)
            self.notes.setPlainText(self.core.vault.get("notlar"))
            self.notes.blockSignals(False)
            self.vault_open = True
            self._show_history()
            self.memories.clear()
            self.memories.addItems(self.core.vault.get("hatiralar"))
            self.pages.setCurrentIndex(self.VAULT)

    vault_open = False

    def leave_vault(self):
        self._save_notes()
        self._clear_vault()
        self.pages.setCurrentIndex(self.PRIVATE)

    def _clear_vault(self):
        self.vault_open = False
        self.notes_timer.stop()
        self.notes.blockSignals(True)
        self.notes.clear()
        self.notes.blockSignals(False)
        self.filter.clear()
        self.history.clear()
        self.memories.clear()

    def _save_notes(self):
        if self.vault_open and self.notes.toPlainText() != self.core.vault.get("notlar"):
            self.core.vault.set("notlar", self.notes.toPlainText())

    def _show_history(self):
        if not self.vault_open:
            return
        from .tools import fold
        want = fold(self.filter.text())
        rows = [h for h in reversed(self.core.vault.get("gecmis")) if want in fold(h["komut"] + " " + h["sonuc"])]
        self.history.setHtml("".join(
            f'<p><span style="color:{Skin.now.dim}">{h["zaman"]}</span><br><b>{html.escape(h["komut"])}</b><br>'
            f'{html.escape(h["sonuc"])}</p>' for h in rows) or "<p>Henüz bir şey yok. Birlikte yaptıkların burada görünecek.</p>")

    def clear_history(self):
        if ConfirmDialog(self, "Bütün geçmiş silinecek. Bu geri alınamaz.").exec():
            self.core.vault.set("gecmis", [])
            self._show_history()

    def forget(self):
        row = self.memories.currentRow()
        if row >= 0:
            self.memories.takeItem(row)
            self.core.vault.set("hatiralar", [self.memories.item(i).text() for i in range(self.memories.count())])

    def toggle_secret(self):
        on = self.secret.isChecked()
        self.secret.setText("İz bırakmama: açık" if on else "İz bırakmama: kapalı")
        self.secret.setToolTip("Açıkken konuştuklarımız geçmişe yazılmaz.")
        if self.core.private_chat and not on:
            self.talk.clear()
            self.asked.clear()
            self.caption.clear()
        self.core.set_private_chat(on)

    def briefing(self):
        self.pages.setCurrentIndex(self.HOME)
        self.core.submit("brifing ver")

    def show_update(self, found):
        """Yeni sürüm: pencere ve Windows bildirimi. Güncelle'ye basılmadan hiçbir şey inmez."""
        self.update_box = UpdateDialog(self, self.core, found)
        self.update_box.show()
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(self.windowIcon() if not self.windowIcon().isNull() else QGuiApplication.windowIcon(), self)
            self.tray.messageClicked.connect(lambda: (self.come_forward(), self.update_box.show(), self.update_box.raise_()))
            self.tray.show()
            self.tray.showMessage("Jarvis güncellemesi geldi", f"{found['surum']} sürümü hazır. Güncellemek için dokun.", self.tray.icon(), 15000)
            QTimer.singleShot(60000, self.tray.hide)

    def suggest_phone(self):
        """Telefon uygulaması bir kez, bildirimle önerilir; tanışma bitmeden ve güncelleme haberi varken çıkmaz."""
        s = self.core.settings
        if s["telefon_onerildi"] or not s["tanisildi"] or getattr(self, "update_box", None) or not QSystemTrayIcon.isSystemTrayAvailable():
            return
        s.update(telefon_onerildi=True)
        self.phone_tray = QSystemTrayIcon(self.windowIcon() if not self.windowIcon().isNull() else QGuiApplication.windowIcon(), self)
        self.phone_tray.messageClicked.connect(lambda: (self.come_forward(), self.open_app()))
        self.phone_tray.show()
        self.phone_tray.showMessage("Jarvis telefonuna da gelir", "QR kodu okut, kablosuz kurulsun. Kodu görmek için dokun.", self.phone_tray.icon(), 15000)
        QTimer.singleShot(60000, self.phone_tray.hide)

    def come_forward(self):
        """Uygulama ikinci kez açılmak istendi: yenisi yerine bu pencere öne gelir."""
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        self._save_notes()
        self.deck_timer.stop()
        for desk in self.desks:
            desk.shut()
        for card in self.panels:
            if card.floating:
                card.close()
        self.frame_glow.close()
        self.lock_cover.hide()
        self.core.shutdown()
        event.accept()
