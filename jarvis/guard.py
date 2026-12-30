"""Bekçi: pil ve bellek sıkışınca haber verir, bilgisayarı neyin yavaşlattığını söyler. Hiçbir programı kendisi kapatmaz."""
from __future__ import annotations

import collections
import os
import threading
import time
from pathlib import Path

import psutil

NAMES = {"llama-server": "Ollama'nın yapay zekâ modeli", "ollama": "Ollama", "msedge": "Edge", "chrome": "Chrome", "msedgewebview2": "Edge bileşenleri",
         "memcompression": "", "system idle process": "", "system": "", "registry": "", "explorer": "Windows Gezgini", "msmpeng": "Windows Defender",
         "svchost": "Windows hizmetleri", "code": "VS Code"}


def nice(name: str) -> str:
    name = name[:-4] if name.lower().endswith(".exe") else name
    return NAMES.get(name.lower(), name)


def heavy(wait: float = 1.0) -> tuple[list, list]:
    """(bellek, işlemci) sıralı: [(ad, GB)], [(ad, yüzde)]. Aynı adlı süreçler toplanır."""
    procs, memory, load = [], collections.Counter(), collections.Counter()
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            name = "Jarvis" if p.pid == os.getpid() else nice(p.info["name"] or "")
            if name and p.info["memory_info"]:
                memory[name] += getattr(p.info["memory_info"], "private", p.info["memory_info"].rss)
                p.cpu_percent()
                procs.append((name, p))
        except psutil.Error:
            pass
    time.sleep(wait)
    for name, p in procs:
        try:
            load[name] += p.cpu_percent() / psutil.cpu_count()
        except psutil.Error:
            pass
    return [(n, v / 1024 ** 3) for n, v in memory.most_common(5)], load.most_common(3)


def tr(value: float) -> str:
    return f"{value:.1f}".replace(".", ",").removesuffix(",0")


def why_slow() -> str:
    memory, load = heavy()
    used, cpu = psutil.virtual_memory().percent, sum(v for _, v in load)
    parts = [f"Belleğin yüzde {used:.0f} dolu."]
    if memory:
        parts.append("En çok yer tutanlar: " + ", ".join(f"{n} {tr(v)} gigabayt" for n, v in memory[:3]) + ".")
    if load and load[0][1] >= 15:
        parts.append(f"İşlemciyi en çok {load[0][0]} yoruyor, yüzde {load[0][1]:.0f}.")
    if used >= 85 and memory and memory[0][0] != "Jarvis":
        parts.append(f"Asıl yük {memory[0][0]}. Kullanmıyorsan kapatman rahatlatır.")
    elif used < 85 and cpu < 60:
        parts.append("Şu an zorlanan bir şey görmüyorum.")
    return " ".join(parts)


def protection() -> tuple[list[str], bool | None]:
    """(açık virüs korumaları, güvenlik duvarı açık mı). Yalnızca okur; öğrenemezse None."""
    import winreg
    import win32com.client
    try:
        found = win32com.client.GetObject(r"winmgmts:\\.\root\SecurityCenter2").ExecQuery("select displayName, productState from AntiVirusProduct")
        active = [a.displayName for a in found if int(a.productState) >> 12 & 0xF == 1]
    except Exception as e:
        print("Koruma durumu okunamadı:", type(e).__name__)
        active = None
    try:
        root, on = r"SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy", []
        for name in ("StandardProfile", "PublicProfile"):
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root + "\\" + name) as key:
                on.append(bool(winreg.QueryValueEx(key, "EnableFirewall")[0]))
        wall = all(on)
    except OSError:
        wall = None
    return active, wall


def health() -> str:
    """Kısa sağlık ve güvenlik özeti. Hiçbir ayarı değiştirmez."""
    drive = Path.home().anchor
    memory, disk, days = psutil.virtual_memory().percent, psutil.disk_usage(drive).percent, (time.time() - psutil.boot_time()) / 86400
    active, wall = protection()
    parts = [f"Bellek yüzde {memory:.0f}, disk yüzde {disk:.0f} dolu."]
    parts.append("Virüs korumasını okuyamadım." if active is None else f"Virüs koruması açık: {', '.join(active)}." if active
                 else "Açık bir virüs koruması göremiyorum, Windows Güvenliği'nden bak.")
    parts.append("Güvenlik duvarını okuyamadım." if wall is None else "Güvenlik duvarı açık." if wall else "Güvenlik duvarı kapalı, Windows Güvenliği'nden aç.")
    if disk >= 90:
        parts.append("Diskte yer açman iyi olur.")
    if days >= 7:
        parts.append(f"Bilgisayar {days:.0f} gündür yeniden başlatılmadı, bir kez yeniden başlat.")
    return " ".join(parts)


class Guard:
    EVERY, FULL, CALM = 30, 94, 3 * 3600    # saniye; bellek yüzdesi; aynı uyarı en erken bu kadar sonra

    def __init__(self, settings, tell, run=True):
        self.settings, self.tell = settings, tell
        self._stop = threading.Event()
        self._battery_said, self._full_count, self._memory_at = 101, 0, -self.CALM
        if run:
            threading.Thread(target=self._watch, daemon=True, name="bekci").start()

    def stop(self):
        self._stop.set()

    def _watch(self):
        while not self._stop.wait(self.EVERY):
            if self.settings["bekci"]:
                try:
                    self.check(psutil.sensors_battery(), psutil.virtual_memory().percent, time.monotonic())
                except Exception as e:
                    print("Bekçi:", type(e).__name__, e)

    def check(self, battery, used, now):
        if battery is None or battery.power_plugged:
            self._battery_said = 101
        else:
            for limit in (10, 20):
                if battery.percent <= limit < self._battery_said:
                    self._battery_said = limit
                    self.tell(f"Pil yüzde {battery.percent:.0f}. " + ("Hemen şarja tak." if limit == 10 else "Şarja takma zamanı."))
                    break
        self._full_count = self._full_count + 1 if used >= self.FULL else 0
        if self._full_count >= 3 and now - self._memory_at >= self.CALM:     # anlık dolmalarda konuşma
            self._memory_at = now
            top = heavy(0)[0]
            self.tell(f"Belleğin yüzde {used:.0f} doldu, bilgisayar takılabilir." + (f" En çok yeri {top[0][0]} tutuyor, {tr(top[0][1])} gigabayt." if top else ""))
