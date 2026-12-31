"""Gelen mesajlar ve e-posta: telefonun bildirimlerinden WhatsApp, SMS ve benzerleri; istenirse e-posta kutusunun kendisi.

Yalnız okur; okundu diye işaretlemez. Doğrulama kodu ve şifre taşıyan yazılar ne söylenir ne de Gemini'ye gider.
"""
from __future__ import annotations

import email
import email.policy
import html
import imaplib
import re
import smtplib
import ssl
import threading
import time
from email.message import EmailMessage
from email.utils import parseaddr

from .tools import ToolError, fold

APPS = {"com.whatsapp": ("WhatsApp", "mesaj"), "com.whatsapp.w4b": ("WhatsApp", "mesaj"), "org.telegram.messenger": ("Telegram", "mesaj"), "org.thoughtcrime.securesms": ("Signal", "mesaj"),
        "com.instagram.android": ("Instagram", "mesaj"), "com.facebook.orca": ("Messenger", "mesaj"), "com.discord": ("Discord", "mesaj"), "com.snapchat.android": ("Snapchat", "mesaj"),
        "com.google.android.apps.messaging": ("SMS", "mesaj"), "com.samsung.android.messaging": ("SMS", "mesaj"), "com.android.mms": ("SMS", "mesaj"),
        "com.google.android.gm": ("Gmail", "posta"), "com.microsoft.office.outlook": ("Outlook", "posta"), "com.yahoo.mobile.client.android.mail": ("Yahoo", "posta"),
        "com.samsung.android.email.provider": ("E-posta", "posta")}
CODE = re.compile(r"\b(?:dogrulama|onay|giris|guvenlik|aktivasyon|sms|tek kullanimlik|gecici|islem)\w* (?:kod|sifre|parola)|\b(?:kod|sifre|parola)(?:n|nuz|niz|unuz|iniz)\b|\b(?:otp|3d secure|passcode|one.?time)\b"
                  r"|\b(?:verification|security|login|confirmation|access) code\b|\b\d{4,8}\b.{0,40}\b(?:kod|code|sifre)|\b(?:kod|code|sifre|pin)\w*\b.{0,25}\b\d{4,8}\b", re.S)
HIDDEN = "İçinde kod ya da şifre var, okumadım."
HOSTS = {"gmail.com": ("imap.gmail.com", "smtp.gmail.com"), "googlemail.com": ("imap.gmail.com", "smtp.gmail.com"), "yahoo.com": ("imap.mail.yahoo.com", "smtp.mail.yahoo.com"),
         "yandex.com": ("imap.yandex.com", "smtp.yandex.com"), "yandex.com.tr": ("imap.yandex.com", "smtp.yandex.com")}
ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def safe_text(text: str, limit=400) -> str:
    """Boşlukları toplar; kod ya da şifre varsa yazının yerine uyarı koyar."""
    text = " ".join(str(text or "").split())
    return HIDDEN if CODE.search(fold(text)) else text[:limit]


# ------------------------------------------------------------------ telefon bildirimleri
def read_notes(dump: str) -> list[dict]:
    """"dumpsys notification --noredact" çıktısı -> [{no, uygulama, tur, kimden, metin}], eskiden yeniye."""
    found = {}
    for block in re.split(r"(?m)^\s*NotificationRecord\(", dump)[1:]:
        package = re.match(r"[^\n]*?\bpkg=([\w.]+)", block)
        if not package or package[1] not in APPS:
            continue
        flags = re.search(r"(?m)^\s*flags=(\S+)", block)
        if flags and ("GROUP_SUMMARY" in flags[1] or re.fullmatch(r"0x[0-9a-f]+", flags[1]) and int(flags[1], 16) & 0x200):
            continue                                # "5 sohbetten 12 mesaj" özeti
        extras = block.partition("extras={")[2]
        values = {m[1]: m[2] for m in re.finditer(r"(?ms)^\s+android\.(\w+)=\w+ \((.*?)\)[ \t]*$(?=\s*^\s*(?:[\w.]+=|\}))", extras)}
        lines = re.search(r"(?ms)^\s+android\.textLines=\w+\[\] \(\d+\)(.*?)(?=^\s*(?:[\w.]+=|\}))", extras)
        lines = [x.strip() for x in re.findall(r"(?m)^\s*\[\d+\] (.*)$", lines[1])] if lines else []
        app, kind = APPS[package[1]]
        who = " ".join((values.get("title") or "").split())
        text = values.get("bigText") or values.get("text") or ""
        if kind == "mesaj":
            text = " / ".join(lines[-4:]) or text
        if not who or who == app or not text.strip():
            continue
        key = re.search(r"\bkey=(\S+?):? ", block[:600])
        at = max((int(x) for x in re.findall(r"m(?:Update|Creation)TimeMs=(\d+)", block)), default=0)
        found[key[1] if key else (package[1], who)] = {"uygulama": app, "tur": kind, "kimden": who[:60], "metin": safe_text(text), "zaman": at}
    notes = sorted(found.values(), key=lambda n: n["zaman"])
    for n in notes:
        n["no"] = f"{n['uygulama']}|{n['kimden']}|{n['metin']}"
    return notes


# ------------------------------------------------------------------ e-posta kutusu
def plain(message) -> str:
    """İletinin okunacak yazısı."""
    part = message.get_body(("plain", "html"))
    if part is None:
        return ""
    try:
        text = part.get_content()
    except (LookupError, UnicodeError):
        text = (part.get_payload(decode=True) or b"").decode("utf-8", "replace")
    if part.get_content_type() == "text/html":
        text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(style|script|head)\b.*?</\1>", " ", text)))
    return re.sub(r"https?://\S+", "(bağlantı)", text)


class Mail:
    """Kullanıcının e-posta kutusu. Adres ve uygulama şifresi şifreli kasada durur; parola yalnız posta sunucusuna gider."""

    def __init__(self, vault):
        self.vault = vault

    @property
    def ready(self) -> bool:
        return bool(self.vault.get("posta").get("sifre"))

    def save(self, address: str, password: str) -> None:
        """Önce gerçekten bağlanıp dener, olursa saklar."""
        address, password = address.strip(), re.sub(r"\s", "", password)
        if not ADDRESS.fullmatch(address):
            raise ToolError("E-posta adresi eksik ya da yanlış.")
        host = address.rsplit("@", 1)[1].lower()
        if host in ("outlook.com", "hotmail.com", "live.com", "outlook.com.tr", "msn.com"):
            raise ToolError("Outlook ve Hotmail, uygulama şifresiyle girişi kapattı. Onları telefonunun bildirimlerinden okuyabilirim.")
        if host not in HOSTS:
            raise ToolError("Şimdilik Gmail, Yahoo ve Yandex adresleri bağlanıyor.")
        if not password:
            raise ToolError("Uygulama şifresini yapıştır.")
        self._open({"adres": address, "sifre": password}).logout()
        self.vault.set("posta", {"adres": address, "sifre": password})

    def forget(self) -> None:
        self.vault.set("posta", {})

    def _open(self, account=None):
        account = account or self.vault.get("posta")
        if not account.get("sifre"):
            raise ToolError("E-posta kutun bağlı değil. “E-postamı bağla” de.")
        try:
            box = imaplib.IMAP4_SSL(HOSTS[account["adres"].rsplit("@", 1)[1].lower()][0], 993, ssl_context=ssl.create_default_context(), timeout=15)
        except OSError:
            raise ToolError("E-posta sunucusuna ulaşamıyorum.") from None
        try:
            box.login(account["adres"], account["sifre"])
            box.select("INBOX", readonly=True)          # hiçbir ileti okundu olmaz
        except imaplib.IMAP4.error:
            raise ToolError("E-posta kutusu girişi kabul etmedi. Hesap şifreni değil, 16 harfli uygulama şifresini yapıştır.") from None
        except OSError:
            raise ToolError("E-posta sunucusuna ulaşamıyorum.") from None
        return box

    def unread(self, count=5, after=0) -> list[dict]:
        """Okunmamış son iletiler, eskiden yeniye. after: bu numaradan sonrakiler."""
        box = self._open()
        try:
            found = [int(n) for n in (box.uid("SEARCH", None, "UNSEEN")[1][0] or b"").split()]
            notes = []
            for number in sorted(n for n in found if n > after)[-max(1, min(15, count)):]:
                raw = next((p[1] for p in box.uid("FETCH", str(number), "(BODY.PEEK[]<0.120000>)")[1] if isinstance(p, tuple)), None)
                if not raw:
                    continue
                message = email.message_from_bytes(raw, policy=email.policy.default)
                name, address = parseaddr(str(message.get("From") or ""))
                title, body = str(message.get("Subject") or "Konusuz"), " ".join(plain(message).split())
                subject, hidden = safe_text(title, 120), CODE.search(fold(f"{title} {body}"))      # konuda kod varsa gövde de gizlenir
                notes.append({"uygulama": "E-posta", "tur": "posta", "kimden": (name or address)[:60], "adres": address, "konu": subject, "metin": HIDDEN if hidden else safe_text(body, 1200), "zaman": number, "no": number})
            return notes
        except (imaplib.IMAP4.error, OSError):
            raise ToolError("E-postaların okunurken bağlantı koptu.") from None
        finally:
            try:
                box.logout()
            except (imaplib.IMAP4.error, OSError):
                pass

    def send(self, to: str, subject: str, body: str) -> str:
        account = self.vault.get("posta")
        if not account.get("sifre"):
            raise ToolError("E-posta kutun bağlı değil. “E-postamı bağla” de.")
        if not ADDRESS.fullmatch(to.strip()):
            raise ToolError("Kime göndereceğim? Tam e-posta adresini söyle.")
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = account["adres"], to.strip(), " ".join(subject.split())[:200] or "Konusuz"
        message.set_content(body[:20000])
        try:
            with smtplib.SMTP_SSL(HOSTS[account["adres"].rsplit("@", 1)[1].lower()][1], 465, timeout=20, context=ssl.create_default_context()) as link:
                link.login(account["adres"], account["sifre"])
                link.send_message(message)
        except (smtplib.SMTPException, OSError):
            raise ToolError("E-postayı gönderemedim.") from None
        return f"E-postan {to.strip()} adresine gitti."


# ------------------------------------------------------------------ anlatma ve takip
def tell(notes, most=6) -> str:
    """Sesli okunacak hali; en yeniler söylenir."""
    if not notes:
        return "Yeni mesajın yok."
    shown = notes[-most:]
    head = "Bir yeni mesajın var." if len(notes) == 1 else f"{len(notes)} yeni mesajın var." + (f" Son {most} tanesi:" if len(notes) > most else "")
    return head + " " + " ".join(f"{n['uygulama']}, {n['kimden']}: {n['konu'] + '. ' if n.get('konu') else ''}{n['metin'][:240].rstrip('.')}." for n in shown)


class Watch:
    """Yeni mesaj gelince yalnız kimden geldiğini söyler; içeriği sorulunca okunur."""
    PACE, MAIL_PACE = 15, 120

    def __init__(self, on, phone, mail, say):
        """on() -> takip açık mı; phone() -> telefondaki bildirimler, telefon yoksa None; say(söz)."""
        self.on, self.phone, self.mail, self.say = on, phone, mail, say
        self.seen, self.last, self.mail_at = None, None, -999.0
        self._stop, self._thread = threading.Event(), None

    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name="mesaj-takibi")
            self._thread.start()

    def stop(self):
        self._stop.set()

    def _run(self):
        while not self._stop.wait(self.PACE):
            try:
                self.look()
            except Exception as e:                  # içerik yazılmaz
                print("Mesaj takibi:", type(e).__name__)

    def look(self):
        if not self.on():
            self.seen = self.last = None            # yeniden açılınca eskiler yeni sayılmasın
            return
        fresh, notes = [], self.phone()
        if notes is not None:
            now = {n["no"] for n in notes}
            if self.seen is not None:
                fresh += [n for n in notes if n["no"] not in self.seen]
            self.seen = now | (self.seen or set())
            if len(self.seen) > 600:
                self.seen = now
        if self.mail.ready and time.monotonic() - self.mail_at > self.MAIL_PACE:
            self.mail_at = time.monotonic()
            found = self.mail.unread(5, self.last or 0)
            if self.last is not None:
                fresh += found
            self.last = max([self.last or 0, *(n["no"] for n in found)])
        if fresh:
            people = list(dict.fromkeys(f"{n['kimden']} ({n['uygulama']})" for n in fresh))
            self.say(("Yeni mesaj: " if len(fresh) == 1 else f"{len(fresh)} yeni mesaj: ") + ", ".join(people[:4]) + (" ve başkaları" if len(people) > 4 else "") + ". Okuyayım mı?")
