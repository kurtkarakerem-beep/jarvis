"""Telefon radarı: çevredeki telefonların kendiliğinden yaydığı Bluetooth sinyallerini dinler.

Yalnız dinler, hiçbir cihaza bağlanmaz ya da mesaj göndermez. Duyulanlar bellekte durur, 40 saniye sonra unutulur;
diske ya da internete gitmez. Sinyal gücünden yaklaşık uzaklık çıkar, yön çıkmaz.
Dinleyen küçük program, Windows'un kendi C# derleyicisiyle bu bilgisayarda ilk açılışta üretilir.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import threading
import time
import zlib
from dataclasses import dataclass
from pathlib import Path

from .store import HOME

SOURCE = r"""
using System; using System.Threading; using Windows.Devices.Bluetooth.Advertisement; using Windows.Storage.Streams;
class Radar {
  static readonly object Gate = new object();
  static void Say(string line) { lock (Gate) { Console.Out.WriteLine(line); Console.Out.Flush(); } }
  static void Main(string[] a) {
    int on = int.Parse(a[0]), off = int.Parse(a[1]);
    var life = new Thread(() => { try { while (Console.In.Read() >= 0) { } } catch { } Environment.Exit(0); });
    life.IsBackground = true; life.Start();
    while (true) {
      try {
        var w = new BluetoothLEAdvertisementWatcher(); w.ScanningMode = BluetoothLEScanningMode.Passive;
        w.Received += (s, e) => {
          try {
            string maker = "", kinds = "";
            foreach (var m in e.Advertisement.ManufacturerData) {
              var b = new byte[Math.Min(2, (int)m.Data.Length)];
              if (b.Length > 0) DataReader.FromBuffer(m.Data).ReadBytes(b);
              maker += m.CompanyId.ToString("x4") + ":" + BitConverter.ToString(b).Replace("-", "").ToLower() + ",";
            }
            foreach (var u in e.Advertisement.ServiceUuids) kinds += u.ToString().Substring(4, 4) + ",";
            foreach (var d in e.Advertisement.DataSections)
              if (d.DataType == 0x16 && d.Data.Length > 1) { var b = new byte[2]; DataReader.FromBuffer(d.Data).ReadBytes(b); kinds += b[1].ToString("x2") + b[0].ToString("x2") + ","; }
            Say("S|" + e.BluetoothAddress.ToString("x") + "|" + e.RawSignalStrengthInDBm + "|" + maker + "|" + kinds + "|" + e.Advertisement.LocalName.Replace("|", " ").Replace("\n", " "));
          } catch { }
        };
        w.Start(); Thread.Sleep(on); Say("D|" + w.Status); w.Stop();
      } catch (Exception e) { Say("H|" + e.Message.Replace("\n", " ").Replace("\r", " ")); }
      Thread.Sleep(off);
    }
  }
}
"""
GOOGLE = ("fef3", "fe2c", "fcf1", "fe9f")            # Android'in yakındaki cihazlara seslenmesi
MAKERS = {"0075": "Samsung", "038f": "Xiaomi", "00e0": "Android", "027d": "Huawei"}
QUIET = 0x08000000                                    # konsol penceresi açma


@dataclass
class Blip:
    key: str
    kind: str
    phone: bool
    power: float
    seen: float
    name: str = ""

    @property
    def meters(self) -> float:
        """Açık alanda yaklaşık uzaklık; duvar ve cep ölçümü uzatır."""
        return max(.2, min(30.0, 10 ** ((-59 - self.power) / 25)))

    @property
    def angle(self) -> float:
        """Yön ölçülemez; aynı cihaz ekranda hep aynı yerde dursun diye adresten çıkan sabit bir açı."""
        return zlib.crc32(self.key.encode()) % 360

    @property
    def label(self) -> str:
        return self.name or self.kind


def kind_of(maker: str, kinds: str) -> tuple[str, bool]:
    """(ne olduğu, telefon olabilir mi)"""
    firms = dict(x.split(":", 1) for x in maker.split(",") if ":" in x)
    if "004c" in firms:
        return ("iPhone/iPad", True) if firms["004c"][:2] in ("0c", "0d", "0f", "10") else ("Apple eşyası", False)
    firm = next((MAKERS[f] for f in firms if f in MAKERS), "")
    if any(k in GOOGLE for k in kinds.split(",")):
        return (firm + " telefon" if firm and firm != "Android" else "Android telefon"), True
    if firm:
        return firm + " cihazı", True
    return ("Bilgisayar" if "0006" in firms else "Bluetooth cihazı"), False


class Radar:
    ON, OFF, KEEP = 4000, 6000, 40.0          # hoparlörü bölmemek için dinleyip susar (ms); unutma süresi (sn)

    def __init__(self, folder: Path | None = None):
        self.folder = folder or HOME / "radar"
        self.blips: dict[str, Blip] = {}
        self.lock, self.process, self.trouble, self.wanted = threading.Lock(), None, "", False

    def start(self):
        if not self.wanted:
            self.wanted = True
            threading.Thread(target=self._run, daemon=True, name="radar").start()

    def stop(self):
        self.wanted = False
        if self.process:
            try:
                self.process.stdin.close()     # yardımcı program kendisi kapanır
            except OSError:
                pass
            self.process = None

    def _build(self) -> Path:
        out = self.folder / f"radar-{hashlib.sha256(SOURCE.encode()).hexdigest()[:10]}.exe"
        if out.exists():
            return out
        win = Path(os.environ["WINDIR"])
        net, meta = win / "Microsoft.NET/Framework64/v4.0.30319", win / "System32/WinMetadata"
        self.folder.mkdir(parents=True, exist_ok=True)
        code = self.folder / "radar.cs"
        code.write_text(SOURCE, "utf-8")
        uses = [meta / f"Windows.{x}.winmd" for x in ("Devices", "Foundation", "Storage")] + [
            net / f"{x}.dll" for x in ("System.Runtime.WindowsRuntime", "System.Runtime", "System.Runtime.InteropServices.WindowsRuntime")]
        done = subprocess.run([str(net / "csc.exe"), "/nologo", "/platform:x64", "/optimize", f"/out:{out}", *(f"/r:{u}" for u in uses), str(code)],
                              capture_output=True, timeout=60, creationflags=QUIET)
        if not out.exists():
            raise OSError(done.stdout.decode("utf-8", "replace").strip()[-200:] or "derlenemedi")
        return out

    def _run(self):
        try:
            tool = self._build()
            if not self.wanted:
                return
            process = self.process = subprocess.Popen([str(tool), str(self.ON), str(self.OFF)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                      stderr=subprocess.DEVNULL, creationflags=QUIET)
            if not self.wanted:                # derlenirken kapatıldı
                process.stdin.close()
                return
            for line in process.stdout:
                self.hear(line.decode("utf-8", "replace").rstrip("\r\n"))
        except (OSError, KeyError, subprocess.SubprocessError) as e:
            self.trouble = "Radar açılamadı"
            print("Radar:", e)
        finally:
            self.wanted = False

    def hear(self, line: str, now: float | None = None):
        now, kind, *rest = time.monotonic() if now is None else now, *line.split("|")
        if kind == "H" or kind == "D" and rest and rest[0] == "Aborted":
            self.trouble = "Bluetooth kapalı"
        elif kind == "D":
            self.trouble = ""
        elif kind == "S" and len(rest) >= 5:
            key, power, maker, kinds, name = rest[:5]
            try:
                power = float(power)
            except ValueError:
                return
            if not -120 < power < 20:
                return
            what, phone = kind_of(maker, kinds)
            with self.lock:
                old = self.blips.get(key)
                if old:
                    old.power, old.seen, old.name = old.power * .7 + power * .3, now, name[:24] or old.name
                    if phone or not old.phone:
                        old.kind, old.phone = what, phone
                else:
                    self.blips[key] = Blip(key, what, phone, power, now, name[:24])

    def near(self, now: float | None = None) -> list[Blip]:
        """Son duyulanlar, yakından uzağa."""
        now = time.monotonic() if now is None else now
        with self.lock:
            self.blips = {k: b for k, b in self.blips.items() if now - b.seen < self.KEEP}
            return sorted(self.blips.values(), key=lambda b: -b.power)

    def describe(self) -> str:
        if self.trouble:
            return self.trouble + "."
        phones = [b for b in self.near() if b.phone]
        if not phones:
            return "Radarda şu an telefon sinyali yok." if self.wanted else "Radar kapalı."
        return f"{len(phones)} telefon sinyali var: " + ", ".join(f"{b.label} yaklaşık {b.meters:.0f} metre" if b.meters >= 1 else f"{b.label} çok yakında" for b in phones[:5]) + \
            ". Uzaklıklar yaklaşık, yön ölçülemiyor; hangisinin kimin olduğu bilinmez."
