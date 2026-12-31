"""JARVIS'i başlatır:  %USERPROFILE%\\.atlas\\venv\\Scripts\\python.exe main.py"""
import hashlib
import os
import sys
import threading
import time
import traceback

from jarvis.store import DATA

DOOR = "jarvis-" + hashlib.sha256(str(DATA).encode()).hexdigest()[:16]


def already_open() -> bool:
    """Çalışan bir kopya varsa onu öne getirir. İki kopya aynı anda konuşur ve birbirinin kayıtlarını ezerdi."""
    from PyQt6.QtNetwork import QLocalSocket
    door = QLocalSocket()
    door.connectToServer(DOOR)
    return door.waitForConnected(500)


def watch_door(window):
    from PyQt6.QtNetwork import QLocalServer
    QLocalServer.removeServer(DOOR)
    server = QLocalServer(window)
    server.newConnection.connect(lambda: (server.nextPendingConnection().close(), window.come_forward()))
    server.listen(DOOR)


def main() -> int:
    DATA.mkdir(exist_ok=True)
    if sys.executable.lower().endswith("pythonw.exe"):  # konsol yok; hatalar dosyaya yazılsın
        sys.stdout = sys.stderr = open(DATA / "hata.log", "a", encoding="utf-8", buffering=1)
    sys.excepthook = lambda *e: traceback.print_exception(*e)  # bir düğme hatası uygulamayı kapatmasın

    from PyQt6.QtWidgets import QApplication

    from jarvis import control, dil, logo, tools
    from jarvis.about import REPO
    from jarvis.core import Core
    from jarvis.ui import MainWindow

    if sys.platform == "darwin":
        from jarvis import mac
        mac.adapt()
        mac.dress()
        mac.ask_access()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    logo.dress(app)
    if already_open():
        return 0
    from jarvis import uyan
    mine = uyan.claim(uyan.OPEN)          # kapalıyken bekleyen dinleyici mikrofonu bıraksın
    woken = "--uyandi" in sys.argv
    core = Core()
    core.loopback.start()
    core.air.start()
    core.faces.start()
    control.show_hands()
    window = MainWindow(core)
    watcher = dil.dresser(app)              # yazılar seçilen dile döner
    watcher.dressed.connect(window._layout)
    core.brain.warm()
    window.show()
    if core.settings["acilis"]:
        window.boot()
    else:
        window.first_run()
    watch_door(window)
    from jarvis import nabiz
    pulse = nabiz.Beat(window)              # takılma olursa yeri hata.log'a yazılır
    window.start_info()
    threading.Thread(target=tools.installed_apps, daemon=True).start()
    if woken:                             # "Jarvis uyan" ile açıldı: öne gel ve dinle
        core._clapped()
    elif core.settings["surekli_dinle"]:
        core.mic_on()
    else:
        core.wait_wake()
    if core.settings["telefon_acik"]:
        try:
            core.phone.start()
        except OSError as e:
            print("Telefon bağlantısı açılamadı:", e)
    core.droid.start()
    core.inbox.start()
    if core.brain.ready:
        core.board.resume()
    if core.settings["tanisildi"]:        # ilk açılışta önce adı sorulur
        core.greet()
    core.timers.restore()
    if core.settings["uyandirma"]:
        threading.Thread(target=core.set_waking, args=(True,), daemon=True, name="uyandirma").start()

    def news():
        first = True
        while REPO:                           # açık kaldıkça da bakar; sonrakilerde konuşmaz, bildirim gösterir
            try:
                words = core.look_update(ask=False)
                if first and words.startswith("Yeni"):
                    core.reply(words)
            except tools.ToolError as e:
                print(e)
            first = False
            time.sleep(4 * 3600)
    threading.Thread(target=news, daemon=True, name="guncelleme").start()
    from PyQt6.QtCore import QTimer
    QTimer.singleShot(120_000, window.suggest_phone)
    code = app.exec()
    pulse.stop()
    del mine
    # Her şey kaydedildi. Arka plandaki ses işleri silinmiş nesnelere dokunmadan burada bitsin.
    sys.stdout and sys.stdout.flush()
    os._exit(code)


if __name__ == "__main__":
    sys.exit(main())
