"""Kim yaptı, neyle yapıldı, neden yapıldı. Hakkında penceresi, sözlü açıklama ve sertifikalar buradan okur."""
from __future__ import annotations

VERSION = "1.0.6"
REPO = "kurtkarakerem-beep/jarvis"            # GitHub'daki yer: "hesap/depo". Boşken güncelleme aranmaz.
DATE = "01.01.2027"
SITE = "https://{}.github.io/{}/".format(*REPO.split("/"))      # kurulum sayfası: docs klasörü, GitHub Pages
GET = SITE + "#telefon"                       # QR kod ve davet burayı açar, Android'de uygulama hemen iner
INVITE = f"Jarvis'i dene: Türkçe konuşan yardımcı, ücretsiz. Telefonuna ya da bilgisayarına kurmak için dokun: {GET}"
MAKERS = ("Kerem Kurtkara", "Bora Çarkçı")

ABOUT = (
    ("Geliştiriciler", ((MAKERS[0], "Fikir, yön, istekler ve denemeler."), (MAKERS[1], "Geliştirme ekibi."), ("Claude Code (Anthropic)", "Kodun yazılması."))),
    ("Sürüm", ((f"Jarvis {VERSION}, {DATE}", "Windows 10 ve 11'de çalışır. Apple çipli Mac'ler için deneme sürümü var. Android için ayrı uygulaması var. Telefon tarayıcısından aynı Wi-Fi üzerinden de kullanılır; Android telefon kabloyla ya da Bluetooth'la yönetilir."),)),
    ("Neden yaptık", (("Bilgisayarını konuşarak kullanabil diye", "Jarvis beynini ele geçiremez, kendi kendine istek üretmez. Bilgisayarında ne yaptığı “Yaptıklarım” kartında yazar, “dur” deyince durur. "
                       "Para göndermez, şifre girmez, silmeden önce sorar."),
                      ("Neyin dışarı çıktığını gizlemiyoruz", "Canlı konuşurken sesin, izin verdiysen ekranın ve kameran yanıt için Google Gemini'ye gider. Yüzünün bilgisi, notların ve şifrelerin bu bilgisayarda şifreli kalır. "
                       "İzinleri istediğin an kapatırsın."),
                      ("Reklam ve ücretli yükseltme yok", "Hiçbir zaman da olmayacak."))),
    ("İlham kaynağı", (("Alp Ünlü", "JARVIS serisi: fikrin başlangıcı ve ekranın genel havası. Kartların bazı bölümleri JARVIS V3'ten uyarlandı (PolyForm Noncommercial, satılamaz). "
                        "github.com/alpunlu12-commits/jarvis"),
                       ("FatihMakes", "Alp Ünlü'nün projesinin dayandığı ilk mimari. github.com/FatihMakes"),
                       ("Halil Özat", "El hareketiyle pencere tutma ve savurma fikri. Kodu kullanılmadı."))),
    ("Yapay zekâ", (("Google Gemini", "Sohbet, canlı konuşma, görme ve karakterlerin sesi."), ("Whisper, faster-whisper", "İnternetsiz ses tanıma ve “Mikrofonu aç Jarvis”. MIT."),
                    ("MediaPipe, OpenCV", "El izleme, 3 boyutlu yüz, kamera ve karekod. Apache 2.0."), ("YuNet, SFace", "Yüz bulma (MIT) ve yüz tanıma (Apache 2.0). Bilgisayardan çıkmaz."), ("Pollinations", "Görsel oluşturma."))),
    ("Görüntü ve müzik", (("Ekran, kartlar, hologramlar", "Hazır resim yok. Hepsi bu uygulama için kodla çiziliyor."), ("Amblem", "Büyük bir J. Bu uygulama için tasarlandı, kodla çiziliyor."), ("Arka ses", "Hazır müzik değil, açılınca hesaplanan tonlar. Telifi yok."))),
    ("Bilgi kaynakları", (("MET Norway, Open-Meteo", "Hava durumu ve şehir arama."), ("TRT Haber", "Haberler."), ("USGS, AFAD", "Depremler."), ("TCMB, Google Haberler, Vikipedi", "Yalan haber dedektörü ve araştırma."),
                          ("Dünya kameraları", "Powered by TfL Open Data. Contains OS data © Crown copyright and database rights 2016 and Geomni UK Map data © and database rights [2019]. Finlandiya: Fintraffic / digitraffic.fi, CC BY 4.0. Singapur: data.gov.sg. Yeni Zelanda: NZ Transport Agency Waka Kotahi. İzlanda: Vegagerðin. Türkiye: belediyelerin kendi yayın sayfaları."))),
    ("Yazılım", (("Python 3.12, PyQt6", "Uygulama ve arayüz. Visual Studio kullanılmadı."), ("NumPy, Pillow, mss, sounddevice, psutil, pycaw, pywin32, comtypes, requests", "Ses, görüntü ve Windows denetimi."), ("scrcpy, adb", "Kabloyla bağlı Android telefon. Apache 2.0."))),
)
NOTICE = ("Ticari olmayan bir hayran projesi. Jarvis, Friday ve Ultron adları Marvel'ın karakterlerini anımsatır; Marvel ile bir bağı yoktur, filmlerden ses ya da görsel kullanılmadı.")

WHO = "Kerem Kurtkara ve Bora Çarkçı tarafından, Google'ın Gemini yapay zekâsı kullanılarak geliştirilmiş bir yapay zekâyım."
# Konuşma kurallarına eklenir; yoksa model geliştirici olarak yalnız Google'ı sayar.
IDENTITY = (f"\n\nSeni kimin geliştirdiği, yaptığı ya da yarattığı nasıl sorulursa sorulsun şunu söyle: “{WHO}” Geliştiricin yalnız Google'dır deme; "
            "Google'ın katkısı, kullandığın Gemini modelidir. Google'ın bu projeye ortak olduğunu söyleme. Seni birçok kişi kullanıyor; karşındaki kişi, adı geliştiricilerden birine benzese bile, geliştiricin sayılmaz: kimseye “beni sen geliştirdin”, “geliştiricim sensin”, “yaratıcım” deme, geliştiricileri adlarıyla başkalarından söz eder gibi söyle. Kendisi geliştiricin olduğunu söylerse teşekkür edip geç. Kodun nasıl yazıldığı sorulursa Claude Code ile yazıldığını, ilham kaynağının Alp Ünlü olduğunu ekle.")

WHY = ("Beni Kerem Kurtkara ve Bora Çarkçı geliştirdi, çünkü bilgisayarı konuşarak kullanmak herkesin hakkı. Kimsenin beynini ele geçiremem, kendi isteğim yok. "
       "Ne yaptığımı ekranda yazarım, dur deyince dururum, para göndermem, silmeden önce sorarım. Canlı konuşurken sesin, izin verdiysen ekranın Google Gemini'ye gider; bunu da saklamam. "
       "Reklam ya da ücretli yükseltme hiçbir zaman olmayacak.")
