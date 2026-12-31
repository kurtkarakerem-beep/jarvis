"""İnternetsiz/anahtarsız çalışan Türkçe komut anlayıcı.

`CommandRouter.run(metin)` komutu tanırsa cevabı, tanımazsa None döndürür
(o zaman söz Gemini'ye gider).
"""
from __future__ import annotations

import re
from datetime import timedelta

from . import about, cams, control, games, guard, tools
from .hologram import MODELS, find
from .store import call
from .tools import NotFound, ToolError, fold

_NUMBERS = {"sifir": 0, "bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9,
            "on": 10, "yirmi": 20, "otuz": 30, "kirk": 40, "elli": 50, "altmis": 60, "yetmis": 70, "seksen": 80,
            "doksan": 90, "yuz": 100}
_NUM = r"(?P<n>\d+|(?:(?:%s)\s?)+)" % "|".join(sorted(_NUMBERS, key=len, reverse=True))


def number(text: str) -> int:
    text = text.strip()
    if text.isdigit():
        return int(text)
    total = 0
    for word in text.split():
        total = max(1, total) * 100 if word == "yuz" else total + _NUMBERS[word]      # "iki yüz elli"
    return total


def spoken_digits(text: str) -> str | None:
    """Metin yalnızca rakamlardan oluşuyorsa birleşik halini verir: 'iki dört altı' -> '246'."""
    words = re.findall(r"\w+", fold(text))
    if not words:
        return None
    if all(w.isdigit() for w in words):
        return "".join(words)
    if all(w.isdigit() or _NUMBERS.get(w, 10) < 10 for w in words):
        return "".join(w if w.isdigit() else str(_NUMBERS[w]) for w in words)
    return None


def clean_name(text: str) -> str:
    """"Chrome'u" -> "Chrome"."""
    text = re.sub(r"['’`]\w*", "", text)
    return re.sub(r"\b(lütfen|hemen|bana|şu|uygulamasını|programını|uygulaması)\b", "", text, flags=re.I).strip(" .,!?")


MIC_OFF = r"^(?:(?:hey )?(?:jarvis|friday|ultron)[ ,]+)?(dinlemeyi kapat|(beni )?dinleme|mikrofon(u|unu)? (artik |simdi )?(kapat|kapa|kapatir( misin)?|kapatsana|kapatabilir misin))( (jarvis|friday|ultron|lutfen|artik))?$"


CARDS = {"radar": "radar", "sohbet": "sohbet", "haber": "haber", "dunya": "dunya", "hava": "hava", "saat": "saat", "atolye": "atolye", "internet": "ag", "kamera": "kamera",
         "yaptiklarim": "yapilan", "sirada": "takvim"}
CARD = (r"^(?:telefon )?(?P<k>" + "|".join(CARDS) + r")(?: durumu)?\w{0,6}(?: (?:kart|panel|bolum)\w{0,4})? (?P<w>buyut|kucult|ayir|cikar|yerine (?:koy|oturt|otursun)|geri koy)$")
HOLD = r"^(?:tamam |hadi )?(?:ekran(?:in|i)? )?kontrol(?:u|unu)? (?:artik |tamamen )?sende(?: olsun)?"
LET_GO = r"^(?:(?:hey )?(?:jarvis|friday|ultron) )?(?:tamam )?(?:ekran(?:in|i)? )?kontrol(?:u|unu)? (?:birak|durdur|kapat|bitir|bana ver|geri ver)$|^kontrol(?:u)? (?:artik )?bende$"


class CommandRouter:
    def __init__(self, settings, timers, confirm, ui_action, place=None, new_skill=None, agenda=None):
        """confirm(soru)->bool ; ui_action(ad) arayüz eylemlerini tetikler ; place(eylem, pencere) pencere taşır."""
        self.settings, self.timers, self.confirm, self.ui = settings, timers, confirm, ui_action
        self.place, self.new_skill, self.agenda = place, new_skill, agenda
        self.modes = None   # Core doldurur
        self.together = self.messages = self.follow = self.verify = self.books = self.shape = self.export = self.job = self.stop_jobs = self.alarm = self.simulate = self.scan = self.sentry = self.emergency = self.word_model = self.archive = self.from_photo = self.photo = self.persona = self.war = self.waking = self.meeting = self.world = self.tutor = self.hold = self.see_always = self.ideas = self.process = self.play = self.sketch = self.draw = self.end_meeting = self.note = self.desk = self.phone_resume = self.phone_use = self.phone_screen = self.take = self.tasks = self.let_go = self.face = self.guest = self.forget_faces = self.face_model = self.own_volume = self.air = self.update = lambda *a, **k: None   # Core doldurur
        self.games = games.Games()
        self.radar, self.done = None, lambda name, detail, good: None     # Core bağlar
        self.smart = lambda: False      # Gemini hazırsa bulunamayan uygulama adları ona sorulur
        way = r"(?P<w>yukaridaki|ustteki|ust|asagidaki|alttaki|alt|sagdaki|soldaki|diger|oteki|obur|birinci|ikinci|1|2)\.?"
        go = r"(?:tasi|al|gotur|gonder|gec|koy|at|cek|gel|cik|in)"
        T = tools
        self.rules = [(re.compile(p), f) for p, f in [
            # kontrol, görevler, video
            (HOLD + "$", lambda m, t: self.hold(True)),
            (HOLD + r"(?:\s*[:,]\s*|\s+(?:ve|simdi)\s+|\s+)(?P<q>.{4,})$", lambda m, t: (self.hold(True), self.take(self._span(m, t, "q")))[1]),
            (r"^(?:bilgisayari(?:n|mi|min)? )?kontrol(?:u|unu)?(?: sen)?(?: eline)? (?:al|devral)(?:\s*[:,]\s*|\s+(?:ve|sonra)\s+|\s+)(?P<q>.{4,})$", lambda m, t: self.take(self._span(m, t, "q"))),
            (r"^(?:bilgisayari(?:n|mi|min)? )?(?:kontrol(?:u|unu)?(?: sen)?(?: eline)? (?:al|devral)|devral)$|^(?:simdi )?ne yapacagimi tahmin et$|^bana (?:bir )?oneri ver$", lambda m, t: self.take("")),
            (r"^dispatch(?:['’]?(?:i|e|in))?(?: (?:ac|goster|gec))?$|^gorev (?:panosu|panosunu|merkezi)(?: ac| goster)?$", lambda m, t: self._ui("dispatch", "Görev panon karşında.")),
            (r"^dispatch(?:['’]?e)?(?: ver)?\s*[:,]?\s+(?P<q>.{4,})$", lambda m, t: self.job(self._span(m, t, "q"))),
            (r"^arka planda\s*[:,]?\s+(?P<q>.{4,})$", lambda m, t: self.job(self._span(m, t, "q"), True)),
            (r"^(?:butun |tum )?gorevleri (?:durdur|iptal et|birak)$|^dispatch(?:['’]?i)? durdur$", lambda m, t: self.stop_jobs()),
            (r"^(?:yeni )?gorev(?: ver| ekle)?\s*[:,]\s*(?P<q>.{4,})$", lambda m, t: self.take(self._span(m, t, "q"))),
            (r"^gorev(?:ler|lerim|lerin)(?: (?:neler|ne|listele|goster))?$", lambda m, t: self.tasks()),
            (LET_GO + r"|^gorev(?:i|leri) (?:durdur|iptal et|birak)$", lambda m, t: self.let_go()),
            (r"^reklam(?:i|lari)? (?:gec|atla|kapat)$", lambda m, t: control.video("reklam")),
            (r"^(?:videoyu |shorts(?:u|'u)? |sonrakine |asagi )?kaydir$|^(?:sonraki|siradaki) (?:video|videoya gec|shorts)$|^videoyu (?:gec|degistir)$", lambda m, t: control.video("sonraki")),
            (r"^(?:geri|yukari) kaydir$|^onceki (?:video|videoya don|shorts)$", lambda m, t: control.video("onceki")),
            (r"^(?P<q>[^:,]{1,40}?)(?:['’]?(?:y?[iae]))? (?:tusuna|dugmesine|butonuna) (?:bas|tikla)$", lambda m, t: self._press(self._span(m, t, "q"))),
            (r"^(?:bu |su |acik )?sekmeyi kapat$", lambda m, t: T.close_tab()),
            (r"^(?:pencereyi kapat|carpiya bas|carpiya tikla)$", lambda m, t: control.press("çarpı")),
            # arayüz
            (r"^(el kontrolunu|el kontrolu)( ac| baslat)?$", lambda m, t: self._ui("el_ac", self.from_photo(True) or "El kontrolünü açıyorum.")),
            (r"^(?:shorts?\w*(?:['’]\w+)? |videolari |tiktok\w*(?:['’]\w+)? )?(?:iki )?(?:parmag\w+|parmakla|elimle|elle) (?:kaydir\w*|gec\w*)$|^shorts modu(?:nu)?(?: ac| baslat)?$",
             lambda m, t: self._ui("el_ac", "Kamerayı açıyorum. Shorts açıkken iki parmağını göster, sıradaki videoya geçerim.")),
            (r"^(?:beni hep (?:gor|izle)|kamera(?:yi|m|n)? hep ac(?:ik)?(?: kalsin| tut)?)$", lambda m, t: self.see_always(True)),
            (r"^(?:beni hep (?:gorme|izleme)|kamera(?:yi)? hep acma)$", lambda m, t: self.see_always(False)),
            (r"^(el kontrolunu|el kontrolu) (kapat|durdur)$", lambda m, t: self._ui("el_kapat", "El kontrolünü kapattım.")),
            (r"^(kamerayi|kamera) (ac|baslat|izle)$|^beni (izle|gor)$", lambda m, t: self._ui("kamera_ac", "Kamerayı açıyorum, seni göreceğim.")),
            (r"^(kamerayi|kamera) (kapat|durdur)$|^beni izleme(yi birak)?$", lambda m, t: self._ui("kamera_kapat", "Kamerayı kapattım.")),
            (r"^(?:benimle|birlikte|beraber) (?:(?:video|film|dizi|bunu|sunu|videoyu|filmi|diziyi|ekrani|ekranimi) )?(?:izle|izleyelim|seyret|seyredelim)$|^(?:hadi )?(?:video|film|dizi) (?:izleyelim|seyredelim)$|^ekran(?:i|imi) (?:surekli|hep|durmadan) (?:izle|gor|takip et)$|^(?:birlikte izlemeyi|birlikte izleme|surekli izlemeyi|surekli izleme) (?:ac|baslat)$", lambda m, t: self.together(True)),
            (r"^(?:birlikte|beraber|surekli) izleme(?:yi)?(?: (?:kapat|birak|durdur))?$|^benimle izleme$", lambda m, t: self.together(False)),
            (r"^(?:(?:jarvis['’]?i|seni|kendini|uygulamayi|uygulamani|telefon uygulamasini|jarvis uygulamasini) )?telefon(?:uma|a)? (?:kur|yukle|indir)$|^telefon (?:uygulamasini|surumunu) (?:kur|yukle|indir|ac)$|^telefon uygulamasi$", lambda m, t: self._ui("uygulama", "Telefonunu tak, uygulamayı ben kurayım.")),
            (r"^ekran(i|imi) (izle|gor|takip et)$|^ekran(i|imi) izlemeye basla$", lambda m, t: self._ui("izle_ac", "Ekranını izliyorum.")),
            (r"^ekran(i|imi) izleme(yi birak|yi kapat|yi durdur)?$|^ekranima bakma$", lambda m, t: self._ui("izle_kapat", "Ekranına bakmayı bıraktım.")),
            (r"^(bir )?(foto|fotograf)(imi|i)? cek$", lambda m, t: self.photo()),
            (r"^(sana )?(bir )?(foto|fotograf) (gonder|yukle|ekle|sec|gonderecegim)$", lambda m, t: self._ui("foto_sec", "Fotoğrafını seç.")),
            (r"^alkis(?:la|i)? (?:(?:acilmayi|uyanmayi|dinlemeyi) )?(?P<a>ac|kapat)$", lambda m, t: (self.settings.update(alkisla_ac=m["a"] == "ac"), "Mikrofon kapalıyken iki kez el çırpman yeter." if m["a"] == "ac" else "Alkışa artık uyanmam.")[1]),
            (r"^(?:telefon(?: |un )?radari(?:ni|n)?|radari|radar)(?: (?:ac|goster|baslat))?$|^(?:etrafta|cevrede|yakinda) (?:kac )?telefon (?:var|var mi)$", lambda m, t: self._ui("radar", self.radar.describe() if self.radar else "Radar ekranda.")),
            (r"^(?:(?P<s>sol|sag) (?:yan )?|yan )ekran(?:i|da)? (?:calis|calisayim|calisma ekrani yap|calismaya ac|bilgisayar yap)$|^calisma ekrani(?:ni)?(?: ac)?$", lambda m, t: self._ui(f"yan:ac:{m['s'] or 'sag'}", "Yan ekran hazır.")),
            (r"^(?:yan ekrani|yan ekranlari|calisma ekranini) (?:kapat|geri al|topla)$|^(?P<s>sol|sag) (?:yan |calisma )?ekrani (?:kapat|geri al)$", lambda m, t: self._ui(f"yan:kapat:{m['s'] or 'hepsi'}", "Yan ekranı eski haline getirdim.")),
            (r"^(?P<q>.{2,40}?)(?:['’]?(?:y?[iu]))? (?:(?P<s>sol|sag) )?yan ekrana (?:al|getir|koy|tasi|ac)$", lambda m, t: self._beside(self._span(m, t, "q"), m["s"] or "sag")),
            (r"^(panelleri (topla|yerine koy|sifirla)|ekrani topla)$", lambda m, t: self._ui("panel_topla", "Panelleri yerine koydum.")),
            (CARD, lambda m, t: self._card(m["k"], m["w"])),
            (r"^tam ekran( yap| ol)?$", lambda m, t: self._ui("tam_ekran", "Tamam.")),
            (r"^telefon(u|umu)? (bagla|bagla(n|ntisini ac))$|^telefon baglantisi( ac)?$", lambda m, t: self._ui("telefon", "Kodu telefonunla okut.")),
            (r"^telefon(?:u|umu|uma)? (?:kablosuz|bluetooth(?:['’]?(?:la|dan|tan))?(?: ile| uzerinden)?) (?:bagla|baglan|kullan)$|^(?:kablosuz|bluetooth) (?:telefon|baglan|telefon bagla)(?: ac)?$|^(?:kablosuz|bluetooth) (?:telefon )?(?:baglantisini|baglantiyi) (?:ac|kapat)$", lambda m, t: self._ui("mavi", "Bluetooth bağlantısını kuralım.")),
            (r"^telefon(?:u|umu|uma)? (?:wi-?fi|vayfay)(?:['’]?(?:la|dan|yla|den))?(?: ile| uzerinden)? (?:bagla|baglan|kullan)$", lambda m, t: self._ui("kablosuz", "Kodu telefonundan okut, kabloya gerek kalmasın.")),
            # mesajlar ve e-posta
            (r"^(?:benim )?(?:yeni )?(?P<k>whatsapp|vatsap|sms|instagram|telegram)(?:['’]?(?:ta|da|tan|dan|taki|daki))? (?:yeni )?(?:mesaj(?:lar|larim|larimi|larini|i|im|imi)?(?: (?:oku|kontrol et|goster|soyle|var mi|ne|neler))?|ne var|kim yazmis|kim yazdi)$", lambda m, t: self.messages(m["k"])),
            (r"^(?:benim )?(?:yeni |gelen )?mesaj(?:lar|larim|larimi|im|imi)? (?:oku|kontrol et|goster|soyle|var mi|neler)$|^(?:bana )?(?:kim|kimler) (?:yazmis|mesaj atmis|yazdi|mesaj atti)$", lambda m, t: self.messages("hepsi")),
            (r"^(?:benim )?(?:yeni |gelen )?(?:mail|e-?posta|e posta|gmail)(?:ler|lar|lerim|larim|lerimi|larimi|im|imi|m|mi)? (?:oku|kontrol et|goster|soyle|var mi|neler)$", lambda m, t: self.messages("posta")),
            (r"^mesaj(?:lar|larimi|larim|imi)? (?:takip et|izle|haber ver)$|^(?:yeni )?mesaj gelince (?:haber ver|soyle)$|^mesaj takibi(?:ni)? (?:ac|baslat)$", lambda m, t: self.follow(True)),
            (r"^mesaj(?:lar|larimi|larim)? (?:takip etme|izleme|haber verme)$|^mesaj takibi(?:ni)? (?:kapat|birak|durdur)$", lambda m, t: self.follow(False)),
            (r"^(?:mail|e-?posta|e posta|gmail)(?:im|imi|m|mi|yi|i)? (?:bagla|ekle|bagla(?:nti)?sini ac|kaldir)$", lambda m, t: self._ui("eposta", "E-posta kutunu bağlayalım.")),
            # yalan haber dedektörü, kitaplık
            (r"^(?:ekrandaki |sence )?(?:bu|su) (?:haber|iddia|paylasim|tweet|gonderi)(?:yi|i)? (?:dogru mu|yalan mi|gercek mi|dogrula|kontrol et)$|^(?:yalan haber (?:dedektoru|mi)(?: ac)?|haberi dogrula)$", lambda m, t: self.verify("")),
            (r"^(?:sunu|haberi|iddiayi) dogrula\s*[:,]?\s+(?P<q>.{6,})$|^(?P<k>.{8,}?) (?:haberi|iddiasi) (?:dogru|yalan|gercek) m[iu]$", lambda m, t: self.verify(self._span(m, t, "q" if m["q"] else "k"))),
            (r"^(?:kitapligimi|kitaplarimi|kitapligi|rafimi|kitap rafimi) (?:tara|tani|kaydet)$", lambda m, t: self.books()),
            # kabloyla ya da kablosuz bağlı telefon
            (r"^telefon(?:u|umu|un|umun)? (?:ekrani(?:ni|mi)? )?(?:yansit|goster)$|^telefon(?:un|umun)? ekrani(?:ni)?(?: ac)?$", lambda m, t: self.phone_screen(True)),
            (r"^telefon(?:un|umun)? ekrani(?:ni)? (?:kapat|gizle)$|^(?:telefonu(?:mu)? )?yansitmayi (?:kapat|durdur)$", lambda m, t: self.phone_screen(False)),
            (r"^telefon(?:u|umu|un|umun)? (?:kontrolunu )?(?:kontrol et|yonet|kullan|eline al|devral)$", lambda m, t: self.phone_use("")),
            (r"^(?:kaldigin yerden )?devam et$", lambda m, t: self.phone_resume() or self._keys("play")),
            (r"^telefon(?:um)?(?:da|dan|daki) (?P<q>.{3,})$", lambda m, t: self._on_phone(self._span(m, t, "q"), t)),
            # ışık masası
            (r"^(?:(?:bunu|onu|bu|su) )?(?:(?:resmi|fotografi|esyayi|resimdekini|fotograftakini) )?(?:(?:3|uc) ?(?:d|boyutlu)|hologram)(?: (?:yap|goster|hale getir))$|^(?:resmi|fotografi|resimdekini|fotograftakini) (?:parcala|parcalarina ayir)$|^icini goster$",
             lambda m, t: self.from_photo(False)),
            (r"^(?:hologrami|hologram|isik masasini|isik masasi)(?: (?:ac|goster|baslat))?$", lambda m, t: self._holo("ac")),
            (r"^(?:hologrami|isik masasini) (?P<w>kapat|buyut|kucult|ayir|birlestir|degistir)$", lambda m, t: self._holo({"degistir": "sonraki"}.get(m["w"], m["w"]))),
            (r"^(?:hologrami |onu |bunu )?parcalar(?:in)?a ayir$|^parcalarini goster$", lambda m, t: self.from_photo(True) or self._holo("ayir")),
            (r"^(?:hologrami |onu |bunu |parcalari )(?:geri )?birlestir$", lambda m, t: self._holo("birlestir")),
            (r"^(?:yeni |bos )tasarim(?: (?:yap|ac|baslat))?$|^tasarimi (?:temizle|sifirla)$", lambda m, t: self.shape("yeni")),
            (r"^(?:bir |bir tane )?(?P<w>kup|kutu|kure|top|silindir|koni|halka|simit|tup|boru) (?:ekle|koy|olustur)$", lambda m, t: self.shape("ekle", m["w"])),
            (r"^(?:son )?parcayi (?P<w>sil|buyut|kucult|uzat|kisalt)$", lambda m, t: self.shape(m["w"])),
            (rf"^(?:bu |su )?(?:modeli|hologrami|tasarimi) (?:{_NUM} (?:cm|santim|santimetre)(?: olarak)? )?(?P<w>yazdir|bas|kaydet|yaziciya gonder|3d yaziciya gonder|3 boyutlu yazdir|stl yap|stl olarak kaydet)$", lambda m, t: self.export(number(m["n"]) if m["n"] else 8, "kaydet" not in m["w"] and "stl" not in m["w"])),
            (r"^(?:hologramlar|modeller)(?:im|imi)?(?: (?:neler|listele|goster))?$|^hangi hologramlar var$", lambda m, t: self._holo_list()),
            (r"^(?P<q>deriyi|kaslari|iskeleti|organlari|ic organlari|damarlari|sinirleri|butun katmanlari) goster$", lambda m, t: self._layer(m["q"])),
            (r"^el(?:im|imle|le)? (?:kontrolu )?(?:fareyi|bilgisayari) (?:yonetsin|yonet|yonetmek istiyorum|kontrol etsin)$", lambda m, t: self._hand("bilgisayar")),
            (r"^el(?:im|imle|le)? (?:kontrolu )?(?:jarvisi|jarvis['’]i|seni) (?:yonetsin|yonet|yonetmek istiyorum|kontrol etsin)$", lambda m, t: self._hand("jarvis")),
            (r"^(?:sade ekran(?:a gec|i ac)?|komuta masasini kapat)$", lambda m, t: self._ui("sade", "Ekranı sadeleştirdim.")),
            (r"^komuta masasi(?:ni ac|na gec)?$", lambda m, t: self._ui("masa", "Komuta masası açık.")),
            (r"^sonraki hologram$", lambda m, t: self._holo("sonraki")),
            (r"^(?P<q>.{2,30}?) hologram(?:i|ini)?(?: (?:ac|goster|yap|ciz|tasarla|olustur))?$", lambda m, t: self._holo("ac", self._span(m, t, "q"))),
            (r"^(?:bana )?(?P<q>gunes sistemi|gezegenler|karbon atomu|atom|dna|gozcu|insan|insan vucudu|insan anatomisi|anatomi)['’]?(?:n?[iyu]{1,2})? goster$", lambda m, t: self._holo("ac", self._span(m, t, "q"))),
            # deney, tarama, nöbet, acil durum
            (r"^(?P<q>.*?)\b(?P<w>egik atis|serbest dusme|sarkac)\w{0,3} (?:simulasyonu|deneyi)(?P<r>.*)$",
             lambda m, t: self.simulate(m["w"], self._span(m, t, "q") + " " + self._span(m, t, "r"))),
            (r"^(?:(?:etrafi|odayi|cevreyi|masayi|nesneleri|kamerayla|kamerayi) tara|kamerayla (?:etrafi|odayi) tara|nesneleri tani|tarama yap)$", lambda m, t: self.scan("kamera")),
            (r"^(?:fotografi|resmi|fotograftakileri) tara$", lambda m, t: self.scan("son")),
            (r"^nobet (?:tut|modu|modunu ac|modu ac|baslat)$|^nobete gec$|^odayi koru$", lambda m, t: self.sentry(True)),
            (r"^nobet(?:i|ten)? (?:bitir|birak|cik|kapat)$|^nobet modu(?:nu)? kapat$", lambda m, t: self.sentry(False)),
            (r"^hata (?:alarmi|ekrani|sahnesi)(?:ni|n)? (?P<a>ac|kapat|dene|goster)$", lambda m, t: self.alarm("dene" if m["a"] == "goster" else m["a"])),
            (r"^acil durum(?: (?:protokolu|protokolunu|modu|modunu))?(?: (?:ac|baslat|calistir|uygula))?$", lambda m, t: self.emergency()),
            # karakterler
            (r"^(?P<w>jarvis|friday|fraydey|ultron)[,'’ ]*\w{0,3} ?(?:geri )?(?:gec|don|gel|uyan|cagir|gozlerini ac|gozunu ac)$",
             lambda m, t: self.persona({"fraydey": "friday"}.get(m["w"], m["w"]))),
            (r"^savas modu(nu)?( ac| baslat)?$|^jarvis(le| ile) ultron\w* (savas|kapis)\w*$", lambda m, t: self.war()),
            (r"^(?P<q>.+?) (?:hakkinda|konusunda|icin) toplanti (?:yapin?|kurun?)$", lambda m, t: self.meeting(self._span(m, t, "q"))),
            (r"^(tamam )?toplanti(yi)? (bitir(in)?|kapat(in)?|sonlandir(in)?)$", lambda m, t: self.end_meeting()),
            (r"^paint(?:['’]?\w{1,3})?(?: ac(?:ip|arak)?)?(?: ve)?(?: fareyle)? (?:bana |bir tane |bir )*(?P<q>.{2,}?)(?: (?:resmi|cizimi))? ciz$|^(?:paint['’]?\w{0,3} )?fareyle (?:bana |bir tane |bir )*(?P<k>.{2,}?)(?: (?:resmi|cizimi))? ciz$",
             lambda m, t: self.sketch(self._scene(self._span(m, t, "q" if m["q"] else "k")))),
            (r"^(?:gorsel|resim) (?:olustur|ciz|yap|uret)\s*[:,]?\s+(?P<q>.{3,})$", lambda m, t: self.draw(self._span(m, t, "q"))),
            (r"^(?P<q>.{3,}?) (?:gorseli|resmi) (?:olustur|ciz|yap|uret)$", lambda m, t: self.draw(self._span(m, t, "q"))),
            (r"^hakkinda$|^(?:peki )?seni (?:kim(?:ler)?|google(?: mi)?) (?:yapti|gelistirdi|yaratti|kodladi|tasarladi|uretti)(?: mi)?$|^(?:peki )?kim(?:ler)? (?:yapti|gelistirdi|yaratti|kodladi) seni$"
             r"|^(?:peki )?(?:senin )?(?:gelistirici|yapimci|yaratici)(?:n|lerin|ler) kim(?:ler|dir|lerdir)?$|^(?:peki )?kim(?:ler)? (?:senin )?(?:gelistirici|yapimci|yaratici)(?:n|lerin)$", lambda m, t: self._ui("hakkinda", about.WHO)),
            (r"^(?:sen )?tehlikeli(?: misin| mi)?$|^(?:seni )?ne(?:den|ye|den dolayi)? (?:yaptilar|yapildin|yaptiniz)$|^(?:benim )?beynimi (?:mi )?(?:ele gecir|ye|kontrol)\w*(?: misin| mi)?$|^bilgisayarima zarar verir misin$|^sana guven(?:ebilir miyim|eyim mi)$|^reklam(?:in)? var mi$|^kendini anlat$",
             lambda m, t: about.WHY),
            (r"^izin(?:ler|leri|lerim|lerimi)(?: (?:ac|goster|degistir|ayarla))?$", lambda m, t: self._ui("izinler", "İzinlerin burada.")),
            (r"^yuz(?:um|umu)? (?:takibi(?:ni)?|takip et)(?: (?P<a>ac|kapat|baslat|durdur))?$|^yuzumu takip et(?P<n>me)?$", lambda m, t: self.face(m["a"] not in ("kapat", "durdur") and not m["n"])),
            (r"^yuz kilidi(?:ni)? (?P<a>ac|kapat|kur)$|^(?:yabanci|baska biri) gorunce kilitle$", lambda m, t: self.face(guard=m["a"] != "kapat")),
            (r"^yuzumu (?:tani|tanit|ogren|kaydet)$", lambda m, t: self._ui("yuz_tanit", "Yüzünü tanıyalım.")),
            (r"^bu (?:kisi|arkadas|arkadasim)(?:y?[ea])? izin ver$|^(?:yanimdaki|arkadasim)(?:n?[ea])? izin ver$", lambda m, t: self.guest()),
            (r"^misafirleri unut$|^misafir(?:in|lerin)? iznini kaldir$", lambda m, t: self.forget_faces(False)),
            (r"^(?:yuzumu|yuzleri|butun yuzleri) (?:unut|sil)$", lambda m, t: self.forget_faces(True)),
            (r"^yuzumun (?:3d |3 boyutlu |uc boyutlu )?modelini (?:cikar|yap|goster|ac)$|^yuzumu (?:3d|3 boyutlu|uc boyutlu) (?:yap|goster)$", lambda m, t: self.face_model()),
            (rf"^(?:kendi sesini|asistan sesi(?:ni)?|jarvis(?:in|'in)? sesi(?:ni)?) (?:yuzde |%)?{_NUM}(?: yap)?$", lambda m, t: self.own_volume(number(m["n"]))),
            (r"^(?:kendi sesini|asistan sesi(?:ni)?|jarvis(?:in|'in)? sesi(?:ni)?) (?:biraz )?(?P<a>ac|yukselt|artir|arttir|kis|azalt|dusur)$|^(?P<b>daha (?:yuksek|sessiz|alcak)) (?:sesle )?konus$",
             lambda m, t: self.own_volume(delta=20 if m["a"] in ("ac", "yukselt", "artir", "arttir") or "yuksek" in (m["b"] or "") else -20)),
            (r"^arka (?:plan )?(?:sesi(?:ni)?|muzigi(?:ni)?|ses|muzik) (?P<a>ac|kapat|kis|azalt|yukselt|artir)$", lambda m, t: self.air(delta=20 if m["a"] in ("yukselt", "artir") else -20) if m["a"] in ("kis", "azalt", "yukselt", "artir") else self.air(m["a"] == "ac")),
            (r"^(?:kendini )?guncelle$|^(?:yeni )?(?:guncelleme|surum) var mi$|^guncellemeleri denetle$", lambda m, t: self.update()),
            (r"^(?:sen )?kapaliyken (?:de |bile )?(?:uyan|acil|dinle)(?P<n>ma)?$|^uyandirma(?:yi|si)? (?P<a>ac|kapat)$", lambda m, t: self.waking(m["a"] == "ac" if m["a"] else not m["n"])),
            (r"^(?:kod (?:akisi|akisini|yagmuru|yagmurunu)|akan kodu|akan kodlari|siber ekrani?) (?P<a>ac|kapat)$", lambda m, t: self._ui("siber:" + m["a"], "Akan kodu " + ("açtım." if m["a"] == "ac" else "kapattım."))),
            (r"^yuzum (?:kaybolunca|gorunmeyince|yok olunca|gidince)(?: da)? (?:kilitle(?P<n>me)?|kapat|kapan)$", lambda m, t: self.face(guard=True, away=not m["n"])),
            (rf"^(?:dunya(?:daki)? )?kameralar(?:i|ini)? (?:ac|goster|bul)$|^dunya kameralari$|^(?P<y>{'|'.join(sorted(cams.PLACES, key=len, reverse=True))})(?:['’ ]?(?:[dt][ae]ki|[ny]?[iu]n))? (?:canli |trafik |sehir )*kamera(?:si|yi|lar|lari|larini|sini)?(?: (?:ac|goster|izle))?$",
             lambda m, t: self._cameras(cams.PLACES[m["y"] or "londra"])),
            (r"^(?!dunya|butun|tum|guvenlik|ev|is|on|arka|telefon|web|bilgisayar|benim|su|bu)(?P<y>[a-z][a-z ]{2,30}?)(?:['’ ]?[dt][ae]ki)? (?:canli |trafik |sehir )*kameralar(?:i|ini) (?:ac|goster|izle)$",
             lambda m, t: cams.open_page(cams.city(self._span(m, t, "y").title()))),
            (r"^toplanti (?:yapin?|kurun?)\s*[:,]?\s*(?P<q>.*)$", lambda m, t: self.meeting(self._span(m, t, "q"))),
            (r"^(dunyayi|depremleri) goster$|^(son )?deprem(ler| oldu mu| var mi)$", lambda m, t: self.world()),
            # ders yardımcısı, ses tanıtma, sağlık
            (r"^ders yardimcisi(ni|na)?( ac| baslat| gec)?$|^(bana )?ders calistir$", lambda m, t: self.tutor(True)),
            (r"^ders yardimcisi(ni)? (kapat|bitir|durdur)$|^ders bitti$", lambda m, t: self.tutor(False)),
            (r"^(benim )?sesimi (tani|tanit|ogren)$", lambda m, t: self._ui("ses_tanit", "Sesini tanıyalım.")),
            (r"^(bilgisayar(in|imin) )?(saglik|guvenlik) (raporu|durumu)( nedir| nasil)?$|^bilgisayar(im)? (guvende|saglikli) mi$|^bilgisayar(in|imin) sagligi nasil$",
             lambda m, t: guard.health()),
            # modlar ve bekçi
            (r"^(?P<w>.{2,30}?) modu (?:ekle|olustur|kaydet)\s*[:,]?\s+(?P<q>.+)$", lambda m, t: self.modes.save(self._span(m, t, "w"), self._span(m, t, "q"))),
            (r"^(?P<w>.{2,30}?) modunu sil$", lambda m, t: self.modes.remove(self._span(m, t, "w"))),
            (r"^normal mod(u ac|a don|a gec)?$|^modu? kapat$|^(ders|oyun|film|gece) modunu kapat$", lambda m, t: self.modes.normal()),
            (r"^modlar(i goster|im)?$|^hangi modlar var$", lambda m, t: self.modes.describe()),
            (r"^(?P<w>.{2,30}?) modu(?:nu ac|nu baslat| ac| baslat|na gec)?$", lambda m, t: self.modes.run(self._span(m, t, "w"))),
            (r"^(bilgisayar(im|i)? |pc )?(neden|niye) (bu kadar |cok )?(yavas(ladi)?|takiliyor|kasiyor|donuyor)$|^bilgisayari(mi)? ne yavaslatiyor$",
             lambda m, t: guard.why_slow()),
            # pencereleri ekranlar arasında ve yana taşıma
            (rf"^(?P<q>.*?)\s*\b{way} (?:ekrana|monitore) {go}$", lambda m, t: self._place(self._span(m, t, "q"), m["w"])),
            (rf"^(?P<q>.*?)\s*\b(?P<w>sola|saga|yukari|yukariya|asagi|asagiya|yana|ortaya) (?:tasi|al|yasla|gotur|gonder|at|koy|cek)$",
             lambda m, t: self._place(self._span(m, t, "q"), m["w"])),
            (r"^(?P<q>pencereyi|bunu|sunu|onu|.+ penceresini|.+['’]\w{1,3}) (?P<w>buyut|kucult|eski haline getir)$",
             lambda m, t: self._place(self._span(m, t, "q"), m["w"])),
            # özellikler
            (r"^(?:kendine |sana )?(?:yeni )?(?:bir )?ozellik ekle\s*[:,]?\s+(?P<q>.{5,})$", lambda m, t: self.new_skill(self._span(m, t, "q"))),
            (r"^(?:kendine |sana )(?P<q>.{5,}?) ozelligi(?:ni)? ekle$", lambda m, t: self.new_skill(self._span(m, t, "q"))),
            (r"^(sus|dur|sessiz ol|tamam sus)$", lambda m, t: self._ui("sus", "")),
            (MIC_OFF, lambda m, t: self._ui("mik_kapat", "Mikrofonu kapattım.")),
            (r"^mikrofonu? (ac|acar misin|acsana)( (jarvis|friday|ultron))?$", lambda m, t: self._ui("mik_ac", "Dinliyorum.")),
            (r"^(kendini kapat|programi kapat|programdan cik|uygulamadan cik|(jarvis|friday|ultron|atlas)['’]?[iyu]{0,2} kapat)$", lambda m, t: self._ui("cik", "Görüşürüz.")),
            # not, oyun, hesap
            (r"^(?:(?:sunu|bunu) )?not (?:al|et|tut)\s*[:,]?\s+(?P<q>.+)$", lambda m, t: self.note(self._span(m, t, "q"))),
            (r"^notlar(im|imi)?( (oku|goster|ac|neler|ne))?$", lambda m, t: "Notların şifreli bölümde duruyor. Özel modu açıp adına tıkla."),
            (r"^yazi tura( at)?$", lambda m, t: games.coin()),
            (r"^(?:bir |(?P<two>iki|2) )?zar at$", lambda m, t: games.dice(2 if m["two"] else 1)),
            (r"^(?:oyna|(?:bu|su|ekrandaki|acik|acik olan) oyunu (?:benim yerime |sen )?oyna|(?:benim yerime|sen|kendin) oyna|oynamaya (?:devam et|basla)|oyuna devam et)$", lambda m, t: self.play("")),
            (r"^(?:bu |su )?(?:bolumu|leveli|seviyeyi) (?:benim yerime |sen )?(?:gec|bitir)$", lambda m, t: self.play("", t)),
            (r"^(?=.*\bpoki\b)(?=.*\b(?:oyna|gec|bitir|kazan|yen)\w*$).+$", lambda m, t: self._poki(t)),
            (r"^oyun(?:u|lari)? (?:oyna|ac)$", lambda m, t: "Hangi oyunu oynayayım? Adını söyle ya da oyunu aç, “bu oyunu oyna” de."),
            (r"^(?!.*\b(?:benimle|bana karsi|birlikte|beraber|kelime|sayi|tahmin|bilmece)\b)(?:benim yerime |sen )?(?P<q>.{2,40}?)(?:['’](?:y?[iu]|da|de|ta|te))?(?: oyununu)?(?: (?:ac(?:ip)?|baslat))?(?: ve)?(?: (?:benim yerime|sen|kendin))? oyna$", lambda m, t: self.play(self._span(m, t, "q"))),
            # fikir ve veri
            (r"^(?:bana )?(?:baska|yeni|biraz daha) (?:bir )?fikir(?:ler)? ?(?:ver|uret|bul|soyle)?$", lambda m, t: self.ideas("", True)),
            (r"^(?:bana )?(?:bir |yaratici |guzel |birkac )*fikir(?:ler)? (?:ver|uret|bul|soyle)(?:\s*[:,]\s*(?P<q>.{3,}))?$", lambda m, t: self.ideas(self._span(m, t, "q") if m["q"] else "")),
            (r"^(?:bana )?(?P<q>.{3,}?) (?:icin|hakkinda|konusunda|ile ilgili) (?:bana )?(?:bir |yaratici |guzel |yeni |birkac )*fikir(?:ler)? (?:ver|uret|bul|soyle)$", lambda m, t: self.ideas(self._span(m, t, "q"))),
            (r"^(?P<q>.{2,80}?\.(?:csv|tsv|xlsx|jsonl?|log|txt))(?:['’]?\w{1,3})?(?: dosyasini)? (?:analiz et|incele|isle)(?:\s*[:,]\s*(?P<s>.+))?$", lambda m, t: self.process(self._span(m, t, "q"), self._span(m, t, "s") if m["s"] else "")),
            (games.STARTS.pattern, lambda m, t: None if re.search("saka|fikra", m[0]) and self.smart() else self.games.start(t)),
            (r"^(?P<a>\d+(?:[.,]\d+)?)\s*(?P<o>\+|-|\*|x|/|arti|eksi|carpi|bolu)\s*(?P<b>\d+(?:[.,]\d+)?)(?: (?:kac(?: eder| yapar)?|eder))?$", lambda m, t: self._sum(m)),
            (r"^(?P<a>\d+(?:[.,]\d+)?)(?:['’ ]?\w{1,3})? yuzde (?P<b>\d+(?:[.,]\d+)?)(?:['’ ]?\w{1,3})?(?: (?:kac(?: eder| yapar)?|nedir))?$", lambda m, t: self._percent(m)),
            # masaüstü
            (r"^masaustu(nu|mu)? (duzenle|topla|toparla)$", lambda m, t: self.desk(False)),
            (r"^masaustu(nu|mu)?( duzenini)? geri al$", lambda m, t: self.desk(True)),
            # ses
            (rf"^mikrofon(?:u|un|um|umu|umun|unu)?(?: (?:ses|sesi|sesini|duzeyi|duzeyini|seviyesi|seviyesini))? (?:yuzde |%)?{_NUM}(?:['’]?\w{{0,3}})?(?: (?:yap|ayarla|olsun|getir|cikar|indir))?$", lambda m, t: T.mic_volume(number(m["n"]))),
            (r"^mikrofon(?:u|un|um|umu|umun|unu)?(?: (?:ses|sesi|sesini|duzeyi|duzeyini|seviyesi|seviyesini))? (biraz |cok )?(yukselt|artir|arttir)$", lambda m, t: T.mic_volume(delta=25 if m[1] == "cok " else 10)),
            (r"^mikrofon(?:u|un|um|umu|umun|unu)?(?: (?:ses|sesi|sesini|duzeyi|duzeyini|seviyesi|seviyesini))? (biraz |cok )?(kis|azalt|dusur|alcalt)$", lambda m, t: T.mic_volume(delta=-25 if m[1] == "cok " else -10)),
            (rf"^sesi? (?:yuzde |%)?{_NUM}(?:['’]?\w{{0,3}})?(?: (?:yap|ayarla|olsun|getir|cikar|indir))?$", lambda m, t: T.set_volume(number(m["n"]))),
            (r"^sesi? (biraz |cok )?(ac|yukselt|artir|arttir)$", lambda m, t: self._louder(m)),
            (r"^sesi? (biraz |cok )?(kis|azalt|dusur|alcalt)$", lambda m, t: T.change_volume(-25 if m[1] == "cok " else -10)),
            (r"^(sesi? kapat|sessize al)$", lambda m, t: T.mute(True)),
            (r"^(sesi geri ac|sessizden cikar)$", lambda m, t: T.mute(False)),
            # parlaklık
            (rf"^(?:ekran )?parlakli\w* (?:yuzde |%)?{_NUM}(?:['’]?\w{{0,3}})?(?: (?:yap|ayarla|olsun|getir))?$", lambda m, t: T.set_brightness(number(m["n"]))),
            (r"^(ekran )?parlakli\w* (ac|artir|arttir|yukselt)$", lambda m, t: T.set_brightness(T.get_brightness() + 20)),
            (r"^(ekran )?parlakli\w* (kis|azalt|dusur)$", lambda m, t: T.set_brightness(T.get_brightness() - 20)),
            # medya
            (r"^(muzigi |sarkiyi |videoyu )?(durdur|duraklat|devam et|devam ettir|oynat)$|^(muzigi|sarkiyi|videoyu) (ac|baslat|kapat)$", lambda m, t: self._keys("play")),
            (r"^(sonraki|siradaki) (sarki|sarkiya gec|parca|video)$|^sarkiyi (gec|degistir)$", lambda m, t: self._keys("next")),
            (r"^(biraz |bir )?(muzik|sarki) (ac|cal|oynat)$", lambda m, t: T.youtube("türkçe pop şarkılar")),
            (r"^onceki (sarki|sarkiya don|parca|video)$", lambda m, t: self._keys("prev")),
            # güç: 20 saniye sonra olur, "kapatmayı iptal et" durdurur
            (r"^kapatmayi iptal et$", lambda m, t: T.power("iptal")),
            (r"^(bilgisayari|pcyi) kapat$", lambda m, t: self._power("kapat", "Bilgisayar kapatılsın mı?")),
            (r"^(bilgisayari )?yeniden baslat$", lambda m, t: self._power("yeniden", "Bilgisayar yeniden başlatılsın mı?")),
            (r"^(bilgisayari )?(uyut|uyku moduna al)$", lambda m, t: self._power("uyku", "Bilgisayar uyku moduna alınsın mı?")),
            (r"^(bilgisayari|ekrani) kilitle$", lambda m, t: T.lock_pc()),
            # bilgi
            (r"^saat kac( oldu)?$|^saati soyle$", lambda m, t: T.time_text()),
            (r"^(bugun )?(gunlerden ne|ayin kaci|tarih( ne)?|hangi gun)$|^bugun ne$", lambda m, t: T.date_text()),
            (r"^(sistem|bilgisayar) (durumu|nasil|raporu)$|^(pil|sarj) (durumu|kac|yuzde kac)$|^sarjim kac$", lambda m, t: T.system_status()),
            (r"^(?P<c>.*?)\s*\b(?:hava durumu|hava nasil)( nedir| ne| bugun)?$", lambda m, t: self._weather(self._span(m, t, "c"))),
            (r"^(son dakika|haberler(e bak)?|haberleri (oku|soyle|kontrol et|goster|ac)|gundem( ne)?|son haberler|haberlerde ne var)$", lambda m, t: self._news()),
            (rf"^{_NUM}\.?(?:inci|nci|uncu|ncu)? haberi (?:ac|oku|goster)$", lambda m, t: T.open_news(number(m["n"]))),
            (r"^(bugun |yarin |bu hafta )?(takvimimde|takvimde|programimda|ajandamda) ne(ler)? var$|^takvimi(mi)? (goster|oku)$",
             lambda m, t: self.agenda.describe({"bugun ": "bugun", "yarin ": "yarin", "bu hafta ": "hafta"}.get(m[1], "hepsi"))),
            (r"^(gunaydin|(sabah |gunluk )?brifing(i)?( ver)?|gunumu ozetle)$", lambda m, t: self.briefing()),
            # ekran, pencere
            (r"^ekran goruntusu( al)?$|^ekrani (kaydet|cek)$", lambda m, t: T.save_screenshot()),
            (r"^(masaustunu goster|masaustune don|her seyi kucult)$", lambda m, t: T.window_action("masaustu")),
            (r"^pencere(yi)? degistir$", lambda m, t: T.window_action("degistir")),
            (r"^asagi kaydir$", lambda m, t: self._scroll(-600)),
            (r"^yukari kaydir$", lambda m, t: self._scroll(600)),
            # zamanlayıcı
            (rf"^(?:{_NUM}|(?P<h>yarim))\s*(?P<b>bucuk )?(?P<u>saniye|dakika|saat)\w* sonra (?P<x>.+?)(?P<say> (?:diye )?hatirlat)?$", lambda m, t: self._remind(m, self._span(m, t, "x"))),
            (rf"^(?:{_NUM}|(?P<h>yarim))\s*(?P<b>bucuk )?(?P<u>saniye|dakika|saat)\w*( (icin )?(zamanlayici|sayac|alarm)( kur| baslat)?| say)$", lambda m, t: self._remind(m, "")),
            (r"^(?:(?P<d>bugun|yarin) )?(?P<s>saat )?(?P<h>\d{1,2})(?:[:.](?P<k>\d{2}))?(?P<e>['’ ]?(?:da|de|ta|te))? (?!dakika|saniye|saat|gun)(?P<x>.+?) (?:diye )?hatirlat$",
             lambda m, t: self._at(m, self._span(m, t, "x"))),
            (r"^(zamanlayiciyi|sayaci|alarmi|hatirlatmalari) (iptal et|kapat|sil)$", lambda m, t: f"{self.timers.cancel_all()} zamanlayıcıyı iptal ettim."),
            # arama
            (r"^youtube['’]?(da|de|dan|den|ta|tan)? (?P<q>.+?) (ac|cal|oynat|izle)$", lambda m, t: T.youtube(self._span(m, t, "q"))),
            (r"^youtube['’]?(da|de|dan|den|ta|tan)? (?P<q>.+?) ara$", lambda m, t: T.youtube(self._span(m, t, "q"), play=False)),
            (r"^(?P<q>.+?) (sarkisini|sarkisi|muzigini|muzigi) (ac|cal|oynat)$", lambda m, t: T.youtube(self._span(m, t, "q") + " şarkı")),
            (r"^(google['’]?(da|de)?|internette) (?P<q>.+?) ara(t|stir)?$", lambda m, t: T.web_search(self._span(m, t, "q"))),
            (r"^(?P<q>\S+\.(com|net|org|tr|io|dev|ai)(/\S*)?)\S*( sitesini)? ac$", lambda m, t: T.open_url(self._span(m, t, "q"))),
            (r"^(?P<q>.+?) (dosyasini|dosyayi) (bul|ac)$", lambda m, t: self._file(self._span(m, t, "q"), m[3] == "ac")),
            # yazı ve tuş
            (r"^(sunu yaz|yaz) ?[:,]? (?!(?:bana )?(?:bir |kisa |guzel |uzun )+\S.*|(?:mevsimi|tatili|ayi|aylari|okulu|saati|gunu|gunleri|gelince|geldi|bitti|sicagi|kis|boyunca)\b)(?P<q>.+)$", lambda m, t: T.type_text(T.dictated(self._span(m, t, "q"), t))),
            (r"^(?:sunu|bunu|buraya|ekrana|oraya) (?P<q>.+) diye yaz(?:ar misin|sana|iver)?$", lambda m, t: T.type_text(self._span(m, t, "q"))),
            (r"^(?P<q>(ctrl|kontrol|control|alt|win|windows|shift)[+\s][\w+\s]+?|enter|esc|tab|f\d{1,2})( tusuna)? bas$", lambda m, t: T.hotkey(self._span(m, t, "q"))),
            (r"^(kopyala)$", lambda m, t: T.hotkey("ctrl+c")),
            (r"^(yapistir)$", lambda m, t: T.hotkey("ctrl+v")),
            (r"^(geri al)$", lambda m, t: T.hotkey("ctrl+z")),
            # uygulamalar (en sonda)
            (r"^(?P<q>.{2,40}?) (ac|baslat|calistir)$", lambda m, t: self._open(self._span(m, t, "q"))),
            (r"^(?P<q>.{2,40}?) kapat$", lambda m, t: T.close_app(clean_name(self._span(m, t, "q")))),
            (r"^(?P<q>.{2,40}?)['’ ]?\w{0,3} (gec|one getir)$", lambda m, t: T.focus_window(clean_name(self._span(m, t, "q")))),
        ]]

        self.loose = {self.rules[i][0].pattern for i in (-1, -2)}   # "x kapat", "x'e geç"
        self.named = self.loose | {self.rules[-3][0].pattern}       # "x aç" da: adın gerçekten bir uygulama olması gerekir

    # -- yardımcılar
    @staticmethod
    def _span(m, text, group):
        return text[m.start(group):m.end(group)].strip()

    def _card(self, word, act):
        name = next(n for start, n in CARDS.items() if word.startswith(start))
        act = "buyut" if act == "buyut" else "ayir" if act in ("ayir", "cikar") else "kucult" if act == "kucult" else "yerine"
        return self._ui(f"kart:{name}:{act}", {"buyut": "Büyüttüm.", "ayir": "Ayırdım.", "kucult": "Küçülttüm.", "yerine": "Yerine koydum."}[act])

    def _cameras(self, place):
        return self._ui(f"kameralar:{place}", "Herkese açık kameraları açıyorum.") if place in cams.CREDIT else cams.open_page(cams.city(place))

    def _ui(self, action, reply):
        self.ui(action)
        return reply

    def _on_phone(self, wish, text):
        """"Telefonda Subway Surfers oyna" oyun, geri kalan her şey telefon görevidir."""
        m = re.match(r"(?:(?P<q>.{2,40}?)(?:['’]\w{1,3})?(?: oyununu)?(?: (?:aç(?:ıp)?|başlat))?(?: ve)? )?oyna$", wish, re.I)
        if m:
            name = m["q"] or ""
            return self.play("" if fold(name) in ("oyun", "oyunu", "bu", "bu oyunu") else name, "", "telefon")
        return self.phone_use(wish, text)

    def _poki(self, text):
        """"Google'dan Poki'yi aç, Level Devil oyununu aç, bütün bölümleri geç" tek seferde."""
        rest = re.split(r"\bpoki\b(?:['’]?\w{1,3}\b)?", fold(text), maxsplit=1)
        rest = text[len(rest[0]):] if len(rest) > 1 else text
        rest = re.sub(r"^poki(?:['’]?\w{1,3}\b)?[\s,]*(?:(?:aç|gir|git)\w*\b)?[\s,.]*(?:(?:ve|sonra|oradan|oradaki|şu|bir)\s+)*", "", rest, flags=re.I)
        m = re.match(r"(?P<q>.{2,40}?)(?:['’]\w{1,3})?(?:\s+(?:diye bir\s+)?(?:oyunu(?:nu)?|oyununa))?\s+(?:aç\w*|gir\w*|başlat\w*|oyna\w*)\b", rest, re.I)
        return self.play(m["q"].strip(" ,") if m else "", text, "Poki")

    @staticmethod
    def _scene(wish):
        return "gün batımında dağlar, göl ve bir ev olan manzara" if fold(wish) in ("resim", "resmi", "bir sey", "sey", "bir seyler", "seyler", "guzel bir sey") else wish

    def _beside(self, name, side):
        if not tools._find_windows(name):
            raise ToolError(f"Açık bir {name} penceresi yok. Önce onu aç.")
        return self._ui(f"yan:al:{side}:{name}", "Yan ekrana getirdim.")

    def _holo_list(self):
        mine = self.archive()
        return "Işık masasında şunlar var: " + ", ".join(m[0] for m in MODELS.values()) + "." + (f" Senin modellerin: {mine}." if mine else "")

    def _hand(self, what):
        self.settings.update(el_hedef=what)
        self.ui("el_ac")
        return "Elin artık Jarvis'i yönetiyor." if what == "jarvis" else "Elin artık fareyi ve pencereleri yönetiyor."

    def _layer(self, name):
        key = {"deriyi": "deri", "kaslari": "kas", "iskeleti": "iskelet", "organlari": "organ", "ic organlari": "organ", "damarlari": "damar", "sinirleri": "sinir"}.get(name, "")
        self.ui(f"holo:katman-{key}:insan" if key else "holo:ac:insan")
        return "İşte."

    def _holo(self, action, name=""):
        model = find(name) if name else ""
        if model is None:
            return self.word_model(clean_name(name)) or self._holo_list()
        self.ui(f"holo:{action}:{model}")
        return {"ac": f"{MODELS[model][0]} karşında." if model else "Işık masası açık.", "kapat": "Işık masasını kapattım.",
                "ayir": "Parçalarına ayırdım.", "birlestir": "Birleştirdim."}.get(action, "Tamam.")

    @staticmethod
    def _keys(combo):
        tools.hotkey(combo)
        return "Tamam."

    @staticmethod
    def _press(name):
        """"Enter tuşuna bas" klavyedir, "çarpı tuşuna bas" ekrandaki düğme."""
        try:
            return tools.hotkey(name) if len(name) > 1 else control.press(name)
        except tools.Taken:
            raise
        except ToolError:
            return control.press(name)

    @staticmethod
    def _scroll(amount):
        tools.mouse.scroll(amount)
        return "Tamam."

    @staticmethod
    def _louder(m):
        return tools.change_volume(25 if m[1] == "cok " else 10)

    _WAYS = {"yukaridaki": "yukari", "ustteki": "yukari", "ust": "yukari", "yukariya": "yukari", "asagidaki": "asagi", "alttaki": "asagi",
             "alt": "asagi", "asagiya": "asagi", "sagdaki": "sag", "soldaki": "sol", "saga": "sag", "sola": "sol", "yana": "sag", "oteki": "diger",
             "obur": "diger", "1": "birinci", "2": "ikinci", "ortaya": "orta", "eski haline getir": "geri"}

    def _place(self, name, way):
        name = re.sub(r"\s*\b(penceresini|pencereyi|ekranını|ekranı)$", "", clean_name(name), flags=re.I)
        return self.place(self._WAYS.get(way, way), name)

    def _news(self):
        self.ui("odak_haber")
        return tools.news()

    def _power(self, action, question):
        return tools.power(action) if self.settings["sormadan"] or self.confirm(question) else "Vazgeçtim."

    def _weather(self, city):
        city = re.sub(r"\b(bugün|yarın|şu an)\b", "", clean_name(city), flags=re.I).strip()
        return tools.weather(city or self.settings["sehir"])

    def _remind(self, m, message):
        amount, unit = (.5 if m["h"] else number(m["n"])) + (.5 if m["b"] else 0), m["u"]
        if amount <= 0:
            raise ToolError("Süre sıfırdan büyük olmalı.")
        seconds = round(amount * {"saniye": 1, "dakika": 60, "saat": 3600}[unit])
        told = "yarım" if amount == .5 else f"{amount:g}".replace(".", ",")
        if message and not m["say"] and self.certain(message):
            self.timers.add(seconds, message, True)
            return f"Tamam, {told} {unit} sonra yapacağım: {message}. Vazgeçersen hatırlatmaları iptal et de."
        self.timers.add(seconds, message or "Süre doldu.")
        return f"Tamam, {told} {unit} sonra haber vereceğim."

    def certain(self, text) -> bool:
        """Söz kesinlikle bir komut mu? "çayı kapat", "fırını aç" bilgisayarın işi değildir."""
        found = self._match(self._tidy(text))
        if not found or found[0].re.pattern.startswith("^(sunu yaz|yaz)"):
            return False
        return found[0].re.pattern not in self.named or tools.can_open(clean_name(self._span(found[0], self._tidy(text), "q")))

    def later(self, seconds, command) -> str:
        """Gemini'nin gecikmeli komutu: yalnızca hazır komutlar."""
        if not self.certain(command):
            return "Bu hazır bir komut değil, gecikmeli yapılamaz. İstersen hatirlat ile hatırlatma kur."
        self.timers.add(seconds, self._tidy(command), True)
        return "Kuruldu, vakti gelince yapılacak."

    def _at(self, m, what):
        """"yarın 19:30'da ilacımı hatırlat", "saat 9'da toplantıyı hatırlat"."""
        hour, minute = int(m["h"]), int(m["k"] or 0)
        if not (m["d"] or m["s"] or m["k"] or m["e"]) or hour > 23 or minute > 59 or not self.agenda:
            return None
        now = self.agenda.clock()
        at = now.replace(hour=hour, minute=minute, second=0, microsecond=0) + timedelta(days=m["d"] == "yarin")
        if at <= now and hour < 12 and not m["h"].startswith("0") and at + timedelta(hours=12) > now:
            at += timedelta(hours=12)       # öğleden sonra söylenen "saat 7'de" akşamdır
        if at <= now and not m["d"]:
            at += timedelta(days=1)
        return self.agenda.add(what, at.isoformat(timespec="minutes"))

    @staticmethod
    def _tell(value):
        return f"Sonuç {value:,.4f}".rstrip("0").rstrip(".").translate(str.maketrans(",.", ".,")) + "."

    def _sum(self, m):
        a, b = (float(m[k].replace(",", ".")) for k in "ab")
        sign = {"arti": "+", "eksi": "-", "carpi": "*", "x": "*", "bolu": "/"}.get(m["o"], m["o"])
        if sign == "/" and not b:
            return "Sıfıra bölünmez."
        return self._tell({"+": a + b, "-": a - b, "*": a * b, "/": a / (b or 1)}[sign])

    def _percent(self, m):
        a, b = (float(m[k].replace(",", ".")) for k in "ab")
        return self._tell(a * b / 100)

    @staticmethod
    def _open(raw):
        name = clean_name(raw)
        try:
            return tools.open_app(name)
        except ToolError:
            # Kesme işareti yoksa ("spotifyı", "chromeu") son eki at, bir daha dene.
            short = re.sub(r"(?:[ynş]?[ıiuüeaİ])$", "", name)
            if short != name and len(short) > 2:
                try:
                    return tools.open_app(short)
                except ToolError:
                    pass
            raise

    @staticmethod
    def _file(query, open_it):
        hits = tools.find_files(clean_name(query))
        if not hits:
            raise ToolError(f"{query} adında bir dosya bulamadım.")
        if open_it:
            return tools.open_path(str(hits[0]))
        return "Buldum: " + ", ".join(h.name for h in hits[:4])

    def briefing(self) -> str:
        parts = [f"Merhaba {call(self.settings)}.", tools.date_text(), tools.time_text()]
        jobs = [tools.system_status, lambda: tools.news(3)]
        if self.settings["sehir"]:
            jobs.insert(0, lambda: tools.weather(self.settings["sehir"]))
        for job in jobs:
            try:
                parts.append(job())
            except ToolError as e:
                parts.append(str(e))
        return " ".join(parts)

    def _match(self, text):
        folded = fold(text)
        for pattern, action in self.rules:
            m = pattern.match(folded)
            if m:
                return m, action
        return None

    @staticmethod
    def _tidy(text):
        text = re.sub(r"\s+", " ", text).strip().rstrip(".!?,")
        return re.sub(r"^(lütfen|hadi|şimdi|bana)\s+|\s+(lütfen|misin|mısın|musun|müsün)$", "", text, flags=re.I).strip()

    def run(self, text: str) -> str | None:
        text = self._tidy(text)
        # "Chrome'u aç ve sesi 30 yap": yalnızca her parça tek başına komutsa böl.
        if not re.match(r"^(sunu yaz|yaz) |telefon(um)?(da|dan|daki) |.*\bpoki\b.* (oyna|gec|bitir|kazan|yen)\w*$|.+ (ac|baslat) ve (benim yerime |sen |kendin )?oyna$|.+ modu (ekle|olustur|kaydet)\b|.*kontrol(u|unu)?( sen)?( eline)? (al|devral)\b|(yeni )?gorev( ver| ekle)?\s*[:,]", fold(text)):
            parts = [self._tidy(p) for p in re.split(r"\s+(?:ve sonra|sonra da|ardından|ve)\s+", text)]
            if len(parts) > 1 and all(p and self._match(p) for p in parts):
                return " ".join(self._run_one(p) or "" for p in parts).strip()
        if not self._match(text):
            return self.games.reply(text)
        try:
            return self._run_one(text)
        except NotFound:
            if self.smart():        # "ışığı aç", "maçı aç": uygulama değilmiş, Gemini düşünsün
                return None
            raise

    def knows(self, text: str) -> bool:
        """Söz hazır bir komut mu? Uygulama adı gibi emin olunmayanlar Gemini'ye kalır."""
        found = self._match(self._tidy(text))
        if not found:
            return self.games.number and self._tidy(text).isdigit()
        return found[0].re.pattern not in self.loose

    def playful(self, text: str) -> bool:
        """Oyun ve şaka: canlı konuşma açıksa Gemini kendisi oynar, cevabı da o duyar."""
        return bool(games.STARTS.match(fold(self._tidy(text))))

    def _run_one(self, text):
        found = self._match(text)
        if not found:
            return None
        good = False
        try:
            answer = found[1](found[0], text)
            good = True
            return answer
        finally:
            if not re.search(r"sifre|parola|\d{4,}", fold(text)):       # özel sözler ekrana yazılmaz
                self.done(text, "", good)
