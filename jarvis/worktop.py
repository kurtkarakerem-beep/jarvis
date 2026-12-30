"""Yan ekranda çalışma: dosyalar, karalama defteri, hesap makinesi ve açık bir programı o ekrana getirme."""
from __future__ import annotations

import ast
import math
import operator
from pathlib import Path

import win32con
import win32gui
from PyQt6.QtCore import QDir, QPoint, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QFileSystemModel, QPainter, QPen
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QTabWidget, QVBoxLayout, QWidget

from . import tools, windows
from .hud import ink, Skin
from .store import HOME

SIGNS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Mod: operator.mod,
         ast.UAdd: operator.pos, ast.USub: operator.neg}


def reckon(words: str) -> str:
    """"3,5 x (2+1)" gibi bir işlemin sonucu. Yalnız sayı ve işaret kabul eder."""
    tidy = words.replace(",", ".").replace("×", "*").replace("x", "*").replace("X", "*").replace("÷", "/").replace(":", "/").replace("^", "**").strip().rstrip("=")

    def value(node):
        if isinstance(node, ast.Expression):
            return value(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.UnaryOp) and type(node.op) in SIGNS:
            return SIGNS[type(node.op)](value(node.operand))
        if isinstance(node, ast.BinOp):
            a, b = value(node.left), value(node.right)
            if isinstance(node.op, ast.Pow):
                return math.pow(a, b)           # dev tam sayı üretip kilitlenmesin
            if type(node.op) in SIGNS:
                return SIGNS[type(node.op)](a, b)
        raise ValueError
    try:
        found = value(ast.parse(tidy, mode="eval"))
        if isinstance(found, complex) or not math.isfinite(found):
            raise ValueError
    except ZeroDivisionError:
        return "Sıfıra bölünmez"
    except (ValueError, SyntaxError, OverflowError, RecursionError, MemoryError, TypeError):
        return "Anlamadım"
    return f"{found:.10g}".replace(".", ",")


class Guest:
    """Yan ekrana getirilen gerçek program. Jarvis öndeyken onun üstünde durur, geri gönderilince eski yerine döner."""

    def __init__(self):
        self.hwnd, self.home = None, None

    def invite(self, hwnd, rect):
        self.leave()
        windows._restore(hwnd)
        self.hwnd, self.home = hwnd, windows._visible(hwnd)
        try:
            self.seat(rect)
        except tools.ToolError:
            self.hwnd = self.home = None
            raise

    def alive(self) -> bool:
        return bool(self.hwnd and win32gui.IsWindow(self.hwnd) and win32gui.IsWindowVisible(self.hwnd))

    def seat(self, rect):
        if self.alive():
            if tuple(windows._visible(self.hwnd)) != tuple(rect):
                windows._put(self.hwnd, rect)
            win32gui.SetWindowPos(self.hwnd, win32con.HWND_TOP, 0, 0, 0, 0, win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE)

    def leave(self):
        if self.alive() and self.home:
            try:
                windows._put(self.hwnd, self.home)
            except tools.ToolError:
                pass
        self.hwnd = self.home = None


class Worktop(QFrame):
    """Bir yan ekranın düz, çalışılabilir hali."""
    closed = pyqtSignal()
    trouble = pyqtSignal(str)

    def __init__(self, parent, pad: Path | None = None):
        super().__init__(parent)
        self.pad, self.guest = pad or HOME / "veri" / "karalama.txt", Guest()
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 10, 12, 12)
        head = QHBoxLayout()
        self.title = QLabel("Çalışma ekranı")
        shut = QPushButton("Geri dön")
        shut.clicked.connect(self.closed.emit)
        head.addWidget(self.title, 1)
        head.addWidget(shut)
        box.addLayout(head)
        self.tabs = QTabWidget()
        self.tabs.setUsesScrollButtons(False)
        self.tabs.setStyleSheet("QTabBar::tab { padding: 7px 10px; }")
        box.addWidget(self.tabs, 1)
        self._files()
        self._pad()
        self._sums()
        self._programs()
        self.tabs.currentChanged.connect(self._turned)
        self.keeper = QTimer(self, interval=350)
        self.keeper.timeout.connect(self.keep)
        self.hide()

    def _page(self, name, *rows):
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 8, 0, 0)
        for row, stretch in rows:
            box.addLayout(row) if isinstance(row, QHBoxLayout) else box.addWidget(row, stretch)
        self.tabs.addTab(page, name)

    # -- dosyalar
    def _files(self):
        self.model = QFileSystemModel(self)
        self.model.setFilter(QDir.Filter.AllEntries | QDir.Filter.NoDotAndDotDot)
        self.files, self.where, bar = QListView(), QLabel(), QHBoxLayout()
        self.files.setObjectName("news")
        self.files.setModel(self.model)
        self.files.doubleClicked.connect(self._open)
        for words, spot in (("Yukarı", None), ("Masaüstü", "masaüstü"), ("İndirilenler", "indirilenler"), ("Belgeler", "belgeler")):
            b = QPushButton(words)
            b.setStyleSheet("padding: 6px 8px;")
            b.clicked.connect(lambda _=False, s=spot: self.go(Path(self.model.rootPath()).parent if s is None else tools.special_folder(s) or Path.home()))
            bar.addWidget(b)
        self._page("Dosyalar", (bar, 0), (self.where, 0), (self.files, 1))

    def go(self, folder):
        self.files.setRootIndex(self.model.setRootPath(str(folder)))
        self.where.setText(Path(folder).name or str(folder))

    def _open(self, index):
        path = self.model.filePath(index)
        if self.model.isDir(index):
            self.go(path)
            return
        try:
            tools.open_path(path)
        except tools.ToolError as e:
            self.trouble.emit(str(e))

    # -- karalama
    def _pad(self):
        self.paper = QPlainTextEdit()
        self.paper.setPlaceholderText("Aklına geleni yaz, kendiliğinden kaydedilir. Şifre yazma: bu defter şifresizdir.")
        try:
            self.paper.setPlainText(self.pad.read_text("utf-8"))
        except (OSError, UnicodeDecodeError):
            pass
        self.saver = QTimer(self, singleShot=True, interval=600)
        self.saver.timeout.connect(self.save)
        self.paper.textChanged.connect(self.saver.start)
        self._page("Karalama", (self.paper, 1))

    def save(self):
        self.saver.stop()
        try:
            self.pad.parent.mkdir(parents=True, exist_ok=True)
            self.pad.write_text(self.paper.toPlainText(), "utf-8")
        except OSError as e:
            self.trouble.emit(f"Karalama kaydedilemedi: {e.strerror}")

    # -- hesap
    def _sums(self):
        self.sum, self.sums = QLineEdit(), QListWidget()
        self.sum.setPlaceholderText("3,5 x (2 + 1)")
        self.sums.setObjectName("news")
        self.sum.returnPressed.connect(self.count)
        self._page("Hesap", (self.sum, 0), (self.sums, 1))

    def count(self):
        words = self.sum.text().strip()
        if words:
            found = reckon(words)
            self.sums.insertItem(0, f"{words} = {found}")
            if found[-1].isdigit():
                self.sum.setText(found)

    # -- programlar
    def _programs(self):
        self.list, self.back = QListWidget(), QPushButton("Programı eski yerine gönder")
        self.list.setObjectName("news")
        self.list.itemActivated.connect(lambda i: self.bring(i.data(256)))
        self.back.clicked.connect(self.send_back)
        self.hint = QLabel("Bir programa çift tıkla, bu ekrana gelsin.")
        self.hint.setWordWrap(True)
        self._page("Programlar", (self.hint, 0), (self.list, 1), (self.back, 0))

    def fill(self):
        self.list.clear()
        own = int(self.window().winId())
        for hwnd, name, *_ in tools.windows():
            if hwnd != own and name.strip():
                item = QListWidgetItem(name)
                item.setData(256, hwnd)
                self.list.addItem(item)

    def _turned(self, n):
        if self.tabs.widget(n) is self.list.parentWidget():
            self.fill()

    def spot(self) -> tuple:
        """Programın oturacağı yer, fiziksel piksel: başlık ve düğmeler açıkta kalır."""
        area = self.list.parentWidget()
        a, screen = area.mapToGlobal(QPoint(0, self.hint.geometry().bottom() + 6)), self.window().screen()
        b = area.mapToGlobal(QPoint(area.width(), self.back.y() - 6))
        g, k = screen.geometry(), screen.devicePixelRatio()
        return tuple(round(o + (v - o) * k) for v, o in ((a.x(), g.x()), (a.y(), g.y()), (b.x(), g.x()), (b.y(), g.y())))

    def bring(self, hwnd):
        self.tabs.setCurrentWidget(self.list.parentWidget())
        try:
            self.guest.invite(hwnd, self.spot())
            self.hint.setText("Program burada. Bitince geri gönder.")
        except tools.ToolError as e:
            self.trouble.emit(str(e))

    def bring_named(self, name) -> str:
        found = tools._find_windows(name)
        if not found:
            raise tools.ToolError(f"Açık bir {name} penceresi yok.")
        self.bring(found[0][0])

    def send_back(self):
        self.guest.leave()
        self.hint.setText("Bir programa çift tıkla, bu ekrana gelsin.")
        self.fill()

    def keep(self):
        """Jarvis öndeyken misafir program onun üstünde ve yerinde durur."""
        if self.guest.hwnd and not self.guest.alive():
            self.send_back()
        if not self.guest.hwnd or self.window().isMinimized() or not self.isVisible():
            return
        shown = self.tabs.currentWidget() is self.list.parentWidget()
        if shown and win32gui.GetForegroundWindow() == int(self.window().winId()):
            try:
                self.guest.seat(self.spot())
            except (tools.ToolError, win32gui.error):
                self.send_back()

    def showEvent(self, _):
        if not self.model.rootPath() or self.model.rootPath() == ".":
            self.go(tools.special_folder("masaüstü") or Path.home())
        self.keeper.start()

    def hideEvent(self, _):
        self.keeper.stop()
        if self.saver.isActive():
            self.save()

    def shut(self):
        self.guest.leave()
        self.hide()

    def paintEvent(self, _):
        p, s = QPainter(self), Skin.now
        p.fillRect(self.rect(), ink(s.bg, 246))
        p.setPen(QPen(ink(s.accent, 170), 1.5))
        p.drawRect(self.rect().adjusted(1, 1, -2, -2))
        p.fillRect(0, 0, self.width(), 3, ink(s.text, 170))
