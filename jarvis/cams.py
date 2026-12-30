"""Canlı kameralar: yalnız kurumların herkese açtığı resmî trafik, hava ve şehir kameraları.

Korumasız bırakılmış ev ya da iş yeri kameraları aranmaz; onları izlemek suçtur.
Görüntüsü doğrudan alınabilen yerler uygulamada gösterilir. Türkiye'de belediyeler yayını kendi sayfalarında
verir; o sayfa Chrome'da açılır. Resmî sayfası bulunmayan yer için Google araması açılır.
"""
from __future__ import annotations

import random
import time
from urllib.parse import quote_plus
from xml.etree import ElementTree

import requests

from .tools import best_match, fold, open_url, ToolError

AGENT = {"User-Agent": "jarvis-desktop/1.0", "Accept-Encoding": "gzip"}
FEEDS = {"Londra": "https://api.tfl.gov.uk/Place/Type/JamCam", "Finlandiya": "https://tie.digitraffic.fi/api/weathercam/v1/stations",
         "Singapur": "https://api.data.gov.sg/v1/transport/traffic-images",
         "Yeni Zelanda": "https://trafficnz.info/service/traffic/rest/4/cameras/all", "İzlanda": "https://gagnaveita.vegagerdin.is/api/vefmyndavelar2014_1"}
CREDIT = {"Türkiye": "Yayınlar belediyelerin kendi sayfalarında açılır; sayfası olmayan il için arama açılır.",
          "Londra": "Powered by TfL Open Data. Contains OS data © Crown copyright and database rights 2016 and Geomni UK Map data © and database rights [2019].",
          "Finlandiya": "Kaynak: Fintraffic / digitraffic.fi, lisans CC BY 4.0", "Singapur": "Kaynak: Singapur Kara Ulaştırma Kurumu, data.gov.sg",
          "Yeni Zelanda": "Kaynak: NZ Transport Agency Waka Kotahi", "İzlanda": "Kaynak: Vegagerðin, İzlanda Yol İdaresi"}
HOSTS = ("https://s3-eu-west-1.amazonaws.com/jamcams.tfl.gov.uk/", "https://weathercam.digitraffic.fi/", "https://images.data.gov.sg/api/traffic-images/",
         "https://trafficnz.info/camera/", "https://www.vegagerdin.is/vgdata/vefmyndavelar/")
CITIES = """Adana Adıyaman Afyonkarahisar Ağrı Aksaray Amasya Ankara Antalya Ardahan Artvin Aydın Balıkesir Bartın Batman Bayburt Bilecik Bingöl Bitlis Bolu Burdur Bursa
Çanakkale Çankırı Çorum Denizli Diyarbakır Düzce Edirne Elazığ Erzincan Erzurum Eskişehir Gaziantep Giresun Gümüşhane Hakkari Hatay Iğdır Isparta İstanbul İzmir Kahramanmaraş
Karabük Karaman Kars Kastamonu Kayseri Kilis Kırıkkale Kırklareli Kırşehir Kocaeli Konya Kütahya Malatya Manisa Mardin Mersin Muğla Muş Nevşehir Niğde Ordu Osmaniye Rize Sakarya
Samsun Siirt Sinop Sivas Şanlıurfa Şırnak Tekirdağ Tokat Trabzon Tunceli Uşak Van Yalova Yozgat Zonguldak""".split()
OFFICIAL = {"İstanbul": "https://istanbuluseyret.ibb.gov.tr/", "Kocaeli": "https://kocaeliyiseyret.com/", "Samsun": "https://www.samsun.bel.tr/canli-yayinlar",
            "Trabzon": "https://www.trabzon.bel.tr/Web/SehirKameralari"}
_kept: dict = {}


def london(rows) -> list[dict]:
    out = []
    for row in rows:
        more = {p["key"]: p["value"] for p in row.get("additionalProperties", [])}
        if more.get("available") == "true" and str(more.get("imageUrl", "")).startswith(HOSTS[0]):
            out.append({"ad": row["commonName"], "resim": more["imageUrl"], "enlem": row.get("lat"), "boylam": row.get("lon")})
    return out


def finland(data) -> list[dict]:
    out = []
    for row in data.get("features", []):
        about, (lon, lat, *_) = row["properties"], row["geometry"]["coordinates"]
        shot = next((p["id"] for p in about.get("presets", []) if p.get("inCollection")), None)
        if shot and about.get("collectionStatus") == "GATHERING":
            out.append({"ad": about["name"].split("_", 1)[-1].replace("_", " "), "resim": f"{HOSTS[1]}{shot}.jpg", "enlem": lat, "boylam": lon})
    return out


def singapore(data) -> list[dict]:
    return [{"ad": f"Kamera {c['camera_id']}", "kod": str(c["camera_id"]), "resim": c["image"], "enlem": c["location"]["latitude"], "boylam": c["location"]["longitude"]}
            for c in data["items"][0].get("cameras", [])]


def zealand(raw) -> list[dict]:
    return [{"ad": c.findtext("name", "").strip(), "resim": "https://trafficnz.info" + c.findtext("imageUrl", ""), "enlem": float(c.findtext("latitude")), "boylam": float(c.findtext("longitude"))}
            for c in ElementTree.fromstring(raw).iter("camera") if c.findtext("offline") == "false"]


def iceland(rows) -> list[dict]:
    return [{"ad": r.get("Skyring") or r["Myndavel"], "resim": r["Slod"], "enlem": r.get("Breidd"), "boylam": r.get("Lengd")} for r in rows]


def turkey() -> list[dict]:
    return [city(name) for name in CITIES]


READ = {"Londra": london, "Finlandiya": finland, "Singapur": singapore, "Yeni Zelanda": zealand, "İzlanda": iceland}


def cameras(place: str) -> list[dict]:
    """Yerin kameraları; liste bir saat saklanır. Singapur'da resim adresleri her çekimde değişir."""
    if place == "Türkiye":
        return turkey()
    if place in _kept and time.monotonic() - _kept[place][0] < (40 if place == "Singapur" else 3600):
        return _kept[place][1]
    try:
        reply = requests.get(FEEDS[place], headers=AGENT, timeout=20)
        reply.raise_for_status()
        rows = READ[place](reply.content if place == "Yeni Zelanda" else reply.json())
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, ElementTree.ParseError) as e:
        raise ToolError(f"{place} kameralarına ulaşamadım.") from e
    rows = [{"yer": place, "kod": r["resim"], **r} for r in rows if r["ad"] and str(r["resim"]).startswith(HOSTS)]
    _kept[place] = time.monotonic(), rows
    return rows


def picture(camera) -> bytes:
    if camera.get("yer") == "Singapur":
        camera = next((c for c in cameras("Singapur") if c["kod"] == camera["kod"]), camera)
    if not camera["resim"].startswith(HOSTS):
        raise ToolError("Bu kamera listemde yok.")
    try:
        reply = requests.get(camera["resim"], headers=AGENT, timeout=15)
        reply.raise_for_status()
    except requests.RequestException as e:
        raise ToolError("Bu kameranın görüntüsü gelmedi.") from e
    return reply.content


def pick(rows, words="") -> dict:
    """Ada göre en yakın kamera, söylenmediyse rastgele."""
    if not rows:
        raise ToolError("Açık kamera bulamadım.")
    names = {fold(r["ad"]): r for r in rows}
    hit = best_match(fold(words), list(names)) if words else None
    return names[hit] if hit else random.choice(rows)


def city(name: str) -> dict:
    """Yayını kendi sayfasında açılan yer. Resmî sayfası yoksa arama."""
    return {"yer": "Türkiye", "ad": name, "kod": name, "resmi": name in OFFICIAL,
            "sayfa": OFFICIAL.get(name) or f"https://www.google.com/search?q={quote_plus(name + ' canlı şehir kamerası izle')}"}


def about(row) -> str:
    return (f"{row['ad']} canlı yayını belediyenin kendi sayfasında." if row["resmi"]
            else f"{row['ad']} için belediyenin açık bir kamera sayfasını bulamadım.\nİstersen internette arayabilirsin.")


def open_page(row) -> str:
    open_url(row["sayfa"])
    return f"{row['ad']}: belediyenin canlı yayınını açıyorum." if row["resmi"] else f"{row['ad']} için resmî bir kamera sayfası bulamadım, internette arıyorum."


PLACES = {fold(n): n for n in (*CREDIT, *CITIES)}
