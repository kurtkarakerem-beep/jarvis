"""Telefondan kumanda: Bluetooth ağındaki ya da aynı Wi-Fi'daki telefon QR kodla bağlanır, tarayıcıdan yazar ya da söyler.

Kapalıyken hiçbir kapı dinlenmez. Açıkken her istek QR kodundaki gizli anahtarı taşımak zorundadır.
"""
from __future__ import annotations

import base64
import hmac
import json
import secrets
import socket
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import mavi

PORT, TRIES = 8765, 10     # kapı doluysa sonrakiler denenir
PAGE = Path(__file__).with_name("telefon.html")
FIGURES = {p.name: p for p in Path(__file__).with_name("figur").glob("*.png")}     # Jarvis'in telefondaki halleri


def local_ip() -> str:
    """Ev ağındaki adres. Bağlantı kurulmaz, yalnızca hangi ağ kartının kullanılacağına bakılır."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def public_network() -> bool:
    """Bağlı ağ Windows'ta "Ortak ağ" mı? Öyleyse yalnızca özel ağlara verilen izin telefonu içeri almaz."""
    import win32com.client
    try:
        nets = win32com.client.Dispatch("{DCB00C01-570F-4A9B-8D69-199FDBA5723B}").GetNetworks(1)
        return any(n.GetCategory() == 0 for n in nets)
    except Exception as e:
        print("Ağ türü okunamadı:", type(e).__name__)
        return False


class Phone:
    MAX_BAD = 30
    MAX_PHOTO = 6_000_000
    MAX_HOMEWORK, PAGES = 24_000_000, 4

    def __init__(self, vault, on_text, on_mouse, info, port=PORT):
        """on_text(metin), on_mouse(eylem, x, y), info() -> dict (karakter, ad)."""
        self.vault, self.on_text, self.on_mouse, self.info, self.port = vault, on_text, on_mouse, info, port
        self.on_photo = lambda data, text: None
        self.on_homework = lambda mode, text, photos: None      # sonucu show_homework ile döner
        self.tasks, self.on_task = lambda: [], lambda what, value: ""      # Dispatch panosu: satırlar; (ekle, dur, sil) -> söz
        self.server = None
        self.last_seen = 0.0
        self.bad = 0
        self.events: deque = deque(maxlen=60)
        self.count = 0
        self.wake = threading.Condition()

    @property
    def running(self):
        return self.server is not None

    @property
    def connected(self):
        return time.monotonic() - self.last_seen < 30 and self.last_seen > 0

    @property
    def token(self):
        if not self.vault.get("telefon_anahtari"):
            self.renew()
        return self.vault.get("telefon_anahtari")

    def renew(self):
        """Eski telefonların bağlantısını keser."""
        self.vault.set("telefon_anahtari", secrets.token_urlsafe(24))
        self.last_seen, self.bad = 0.0, 0

    @property
    def address(self):
        net = mavi.pan()                    # Bluetooth ağı kuruluysa telefon oradan gelir
        return f"http://{net[0] if net else local_ip()}:{self.port}/"

    @property
    def link(self):
        return f"{self.address}#{self.token}"   # # sonrası sunucuya ve kayıtlara gitmez

    def start(self):
        if self.server:
            return
        self.token  # yoksa oluştur
        for port in [*range(self.port, self.port + TRIES), 0] if self.port else [0]:
            try:
                self.server = Server(("0.0.0.0", port), make_handler(self))
                break
            except OSError:     # başka bir program kullanıyor
                if port == 0:
                    raise
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, args=(0.05,), daemon=True, name="telefon").start()

    def stop(self):
        server, self.server = self.server, None
        if server:
            server.shutdown()
            server.server_close()
            with self.wake:
                self.wake.notify_all()

    def tell(self, who, text):
        if not self.running or not text:
            return
        self._push({"kim": who, "metin": text[:3000]})

    def show_homework(self, found: dict):
        """found: homework.solve sonucu ya da {"hata": ...}."""
        if self.running:
            self._push({"kim": "odev", "odev": found})

    def tasks_changed(self):
        if self.running:
            self._push({"kim": "gorev"})

    def _push(self, event):
        with self.wake:
            self.count += 1
            self.events.append({"no": self.count, **event})
            self.wake.notify_all()

    def since(self, number, wait=20.0):
        with self.wake:
            if number > self.count:  # uygulama yeniden başlamış
                number = 0
            self.wake.wait_for(lambda: self.count > number or not self.running, wait)
            return [e for e in self.events if e["no"] > number]


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False   # başka bir program aynı kapıyı sessizce paylaşamasın

    def handle_error(self, request, client_address):
        pass  # telefon ekranı kapanınca bağlantı kopar; olağan


def make_handler(phone: Phone):
    class Handler(BaseHTTPRequestHandler):
        timeout = 40
        server_version, sys_version = "Asistan", ""

        def log_message(self, *_):
            pass

        def reply(self, code, body, kind="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            for name, value in (("Content-Type", kind), ("Content-Length", str(len(data))), ("Cache-Control", "max-age=86400" if kind == "image/png" else "no-store"),
                                ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer"), ("X-Content-Type-Options", "nosniff")):
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(data)

        def allowed(self):
            given = self.headers.get("X-Anahtar", "")
            if phone.bad < phone.MAX_BAD and hmac.compare_digest(given.encode(), phone.token.encode()):
                phone.last_seen = time.monotonic()
                return True
            phone.bad += 1
            time.sleep(0.4)
            self.reply(403, {"hata": "Kod geçersiz. Bilgisayardaki QR kodu yeniden okut."})
            return False

        def do_GET(self):
            path, _, query = self.path.partition("?")
            if path == "/":
                self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif path.startswith("/figur/") and path[7:] in FIGURES:
                self.reply(200, FIGURES[path[7:]].read_bytes(), "image/png")
            elif path == "/api/olaylar" and self.allowed():
                number = query.removeprefix("no=")
                if number == "son":             # uygulama yeni bağlandı: eskiler gösterilmez, yalnız sıra numarası gider
                    return self.reply(200, {"olaylar": [], "no": phone.count, **phone.info()})
                self.reply(200, {"olaylar": phone.since(int(number) if number.isdigit() else 0), **phone.info()})
            elif path == "/api/gorevler" and self.allowed():
                self.reply(200, {"gorevler": phone.tasks()})
            elif path not in ("/api/olaylar", "/api/gorevler"):
                self.reply(404, {"hata": "Yok"})

        def do_POST(self):
            if not self.allowed():
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
                if self.path in ("/api/foto", "/api/odev"):
                    if not 0 < size <= (phone.MAX_PHOTO if self.path == "/api/foto" else phone.MAX_HOMEWORK):
                        left = min(max(0, size), 80_000_000)        # okumadan kapatılırsa telefon cevabı göremez
                        while left > 0 and (piece := self.rfile.read(min(left, 65536))):
                            left -= len(piece)
                        raise ValueError
                    if self.path == "/api/odev":
                        body = json.loads(self.rfile.read(size))
                        photos = [base64.b64decode(p, validate=True) for p in body["fotolar"][:phone.PAGES]]
                        said = phone.on_homework(str(body["mod"]), str(body["metin"])[:4000], photos)
                        return self.reply(409, {"hata": said}) if said else self.reply(200, {"tamam": True})
                    phone.on_photo(self.rfile.read(size), "")
                    return self.reply(200, {"tamam": True})
                if not 0 < size <= 8000:
                    raise ValueError
                body = json.loads(self.rfile.read(size))
                if self.path == "/api/gorev":
                    what = str(body["ne"])
                    if what not in ("ekle", "dur", "sil"):
                        raise ValueError
                    return self.reply(200, {"soz": phone.on_task(what, str(body["deger"])[:2000] if what == "ekle" else int(body["deger"]))})
                if self.path == "/api/komut":
                    phone.on_text(str(body["metin"])[:2000])
                elif self.path == "/api/fare":
                    phone.on_mouse(str(body["eylem"]), float(body.get("x", 0)), float(body.get("y", 0)))
                else:
                    return self.reply(404, {"hata": "Yok"})
            except (ValueError, KeyError, TypeError, AttributeError):
                return self.reply(400, {"hata": "Anlaşılmadı"})
            self.reply(200, {"tamam": True})
    return Handler
