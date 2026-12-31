"""Bilgisayarın o an çaldığı sesi (video, reklam, müzik) dinler ki mikrofona geri dönen kısmı kullanıcının sesi sanılmasın.

Ses dosyaya yazılmaz; sekiz bandın düzeyi Echo'ya verilir. Yalnız “birlikte izle” açıkken son bir dakikası bellekte tutulur ve yorum için Gemini'ye gider.
"""
from __future__ import annotations

import ctypes
import threading
import time
from ctypes import HRESULT, POINTER, c_uint32, c_uint64
from ctypes.wintypes import BYTE, DWORD

import numpy as np
from comtypes import CLSCTX_ALL, CLSCTX_INPROC_SERVER, COMMETHOD, GUID, IUnknown

LOOPBACK, SILENT = 0x00020000, 2


class IAudioCaptureClient(IUnknown):
    _iid_ = GUID("{C8ADBD64-E71E-48a0-A4DE-185C395CD317}")
    _methods_ = (
        COMMETHOD([], HRESULT, "GetBuffer", (["out"], POINTER(POINTER(BYTE)), "data"), (["out"], POINTER(c_uint32), "frames"),
                  (["out"], POINTER(DWORD), "flags"), (["out"], POINTER(c_uint64), "position"), (["out"], POINTER(c_uint64), "time")),
        COMMETHOD([], HRESULT, "ReleaseBuffer", (["in"], c_uint32, "frames")),
        COMMETHOD([], HRESULT, "GetNextPacketSize", (["out"], POINTER(c_uint32), "frames")),
    )


class Loopback:
    """wanted() doğruyken varsayılan hoparlörü izler. Hoparlör ya da ses düzeyi değişince Echo yeniden öğrenir."""

    def __init__(self, echo, wanted):
        self.echo, self.wanted, self.tap = echo, wanted, lambda x, rate: None      # tap: birlikte izlerken videonun sesi

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="bilgisayar-sesi").start()

    def _run(self):
        import comtypes
        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        told = ""
        while True:
            if self.wanted():
                try:
                    self._listen()
                    told = ""
                except Exception as e:      # hoparlör çıkarıldı ya da değişti; yenisini dene
                    if told != type(e).__name__:
                        told = type(e).__name__
                        print("Bilgisayarın sesi izlenemedi:", told, str(e)[:160])
                finally:
                    self.echo.listening = False
            time.sleep(0.5)

    @staticmethod
    def _device():
        import comtypes
        from pycaw.api.mmdeviceapi import IMMDeviceEnumerator
        from pycaw.constants import CLSID_MMDeviceEnumerator
        return comtypes.CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, CLSCTX_INPROC_SERVER).GetDefaultAudioEndpoint(0, 1)

    def _listen(self):
        from pycaw.api.audioclient import IAudioClient
        from pycaw.api.endpointvolume import IAudioEndpointVolume
        device = self._device()
        name, volume = device.GetId(), device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None).QueryInterface(IAudioEndpointVolume)
        client = device.Activate(IAudioClient._iid_, CLSCTX_ALL, None).QueryInterface(IAudioClient)
        form = client.GetMixFormat()
        rate, channels, bits = form.contents.nSamplesPerSec, form.contents.nChannels, form.contents.wBitsPerSample
        try:
            client.Initialize(0, LOOPBACK, 2_000_000, 0, form, None)
        finally:
            ctypes.windll.ole32.CoTaskMemFree(form)
        if bits not in (16, 32):
            raise OSError(f"{bits} bitlik ses biçimi")
        capture = client.GetService(IAudioCaptureClient._iid_).QueryInterface(IAudioCaptureClient)
        client.Start()
        self.echo.forget()
        self.echo.listening = True
        chunk, have, loud, checked = [], 0, volume.GetMasterVolumeLevelScalar(), time.monotonic()
        try:
            while self.wanted():
                while capture.GetNextPacketSize():
                    data, frames, flags, _, _ = capture.GetBuffer()
                    if frames and not flags & SILENT:
                        raw = ctypes.string_at(data, frames * channels * bits // 8)
                        x = np.frombuffer(raw, np.float32) if bits == 32 else np.frombuffer(raw, np.int16).astype(np.float32) / 32768
                        chunk.append(x.reshape(-1, channels).mean(1))
                        have += frames
                    capture.ReleaseBuffer(frames)
                    if have >= rate // 25:
                        self.echo.computer(np.concatenate(chunk), rate)
                        self.tap(np.concatenate(chunk), rate)
                        chunk, have = [], 0
                if time.monotonic() - checked > 1:
                    checked, now = time.monotonic(), volume.GetMasterVolumeLevelScalar()
                    if self._device().GetId() != name:
                        return
                    if abs(now - loud) > 0.01:
                        loud = now
                        self.echo.forget()
                time.sleep(0.02)
        finally:
            client.Stop()
