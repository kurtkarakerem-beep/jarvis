"""Bluetooth ağı: telefon "Bluetooth ile internet paylaşımı"nı açınca bilgisayarla arasında kurulan küçük ağın adresleri."""
from __future__ import annotations

import ctypes
import ipaddress


class _Address(ctypes.Structure):
    pass


_Address._fields_ = [("next", ctypes.POINTER(_Address)), ("ip", ctypes.c_char * 16), ("mask", ctypes.c_char * 16), ("context", ctypes.c_uint32)]


class _Card(ctypes.Structure):
    pass


_Card._fields_ = [("next", ctypes.POINTER(_Card)), ("combo", ctypes.c_uint32), ("name", ctypes.c_char * 260), ("about", ctypes.c_char * 132), ("length", ctypes.c_uint32), ("mac", ctypes.c_ubyte * 8),
                  ("index", ctypes.c_uint32), ("type", ctypes.c_uint32), ("dhcp_on", ctypes.c_uint32), ("current", ctypes.c_void_p), ("ips", _Address), ("gateways", _Address), ("dhcp", _Address)]


def cards() -> list[tuple[str, str, str, str]]:
    """Ağ kartları: (tanım, bilgisayarın adresi, ağ geçidi, adresi dağıtan). Windows dışında boş."""
    try:
        ask, size = ctypes.WinDLL("iphlpapi").GetAdaptersInfo, ctypes.c_ulong(0)
    except (AttributeError, OSError):
        return []
    ask(None, ctypes.byref(size))
    if not size.value:
        return []
    room = ctypes.create_string_buffer(size.value + 4096)
    size.value += 4096
    if ask(room, ctypes.byref(size)):
        return []
    out, card = [], ctypes.cast(room, ctypes.POINTER(_Card))
    while card:
        c = card.contents
        out.append((c.about.decode("mbcs", "replace"), *(a.ip.decode("ascii", "replace") for a in (c.ips, c.gateways, c.dhcp))))
        card = c.next
    return out


def _usable(ip: str) -> bool:
    try:
        a = ipaddress.IPv4Address(ip)
    except ValueError:
        return False
    return a.is_private and not a.is_link_local and not a.is_unspecified and not a.is_loopback


def pan() -> tuple[str, str] | None:
    """Kurulu Bluetooth ağı: (bilgisayarın adresi, telefonun adresi); yoksa None."""
    for about, mine, gateway, dhcp in cards():
        if ("Personal Area Network" in about or "Bluetooth" in about) and _usable(mine):
            phone = next((ip for ip in (gateway, dhcp) if _usable(ip) and ip != mine), "")
            if phone:
                return mine, phone
    return None
