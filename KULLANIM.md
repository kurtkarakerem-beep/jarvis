# JARVIS kullanım

Masaüstündeki **Jarvis Asistan** (ya da **Jarvis**) simgesine çift tıkla. İlk kurulumda klasördeki `BASLAT.bat` dosyasına çift tıkla: Python dahil her şeyi kendisi getirir, simgeyi de koyar. VS Code'da klasörü açıp F5 ile de çalışır.

## Ekran

Ekran bir komuta masasıdır: ortada sesinle kabaran ışık çekirdeği, iki yanda açılı cam ekranlar. Üstlerindeki her şey gerçektir:

- **Sol:** haberler, sohbet, internet hızın, telefon radarı, Jarvis'in bu oturumda yaptığı işler ("Yaptıklarım"). Pil, bellek ya da disk sıkışınca altında kırmızı uyarı çıkar.
- **Sağ:** atölye (jet motoru, tıklayınca hologram masasında açılır), saat, hava, bilgisayarın, sıradaki işler, dünya (şehrin turuncu, son depremler kırmızı).

Sade ekranda tara, hologram, foto çek, görsel ve kameralar üstteki **Diğer** menüsünün başındadır. Komuta masasında alttaki yuvarlak düğmeler: tara, hologram, deney, foto çek, görsel, ders, nöbet, sağlık. Pencere çok küçükse gizlenirler.
Kartları beyaz başlığından sürükleyip taşıyabilirsin; "panelleri topla" yerlerine koyar. "Yaptıklarım" kaydedilmez, Jarvis kapanınca silinir.

### Sade ekran

Jarvis artık tek, sade bir ekranla açılır: ortada büyük reaktör, iki yanda göstergeler. Reaktör her açılışta elde yapılmış yuvarlak ilk hâlinden başlar ve **sen konuştukça** gelişir: her sözünde kıvılcımlar saçılır, üç konuşmada bir kuşak ilerler, on iki konuşmada üçgen yeni nesle varıp öyle kalır. Çevresindeki yazılı halkaya basınca o iş yapılır (Tara, Hologram, Foto çek, Görsel...), tam ortasına basınca dinler. Köşelerdeki dört küçük gösterge reaktörün kuşağı, konuşma sayısı, Jarvis'in kullandığı bellek (MB) ve çalışan iş sayısıdır. Solda bilgisayar, reaktör, işlemci, internet, disk ve sohbet, sağda saat, hava, modül küresi, akan kod, takvim ve yaptıkları var; pencere küçülünce canlı göstergeler gizlenir. Öteki kartlar **Diğer > Kartlar** menüsünde; "haberleri büyüt" ya da "radarı aç" deyince de gelirler. Eski iki ekranlı düzen için "komuta masası", dönmek için "sade ekran" de. Açılış gösterisine tıklayınca geçilir, Ayarlar'dan kapatılır.

### Yan ekranda çalışma

Yan ekranın köşesindeki **Çalış**'a bas ya da "sağ ekranda çalış", "sol ekranda çalış" de. O ekran çalışma ekranına döner; öteki aynı kalır:

- **Dosyalar:** çift tıklayınca klasöre girer, dosyayı açar.
- **Karalama:** kendiliğinden kaydedilir. Şifresiz bir dosyadır (`.atlas\veri\karalama.txt`), şifre yazma.
- **Hesap:** `3,5 x (2 + 1)` yaz, Enter'a bas.
- **Programlar:** açık bir programa çift tıkla, o ekrana gelsin. "Not Defteri'ni yan ekrana al" da olur. Geri gönderince eski yerine döner.

"Geri dön" düğmesi ya da "yan ekranı kapat" eski haline getirir. Yönetici olarak açılmış ya da küçülmeyen programlar oraya sığmayabilir.

### Telefon radarı

Çevredeki telefonların yaydığı Bluetooth sinyallerini gösterir. "Telefon radarı" dersen kaç sinyal olduğunu da söyler.
Uzaklık sinyal gücünden tahmindir, duvar ve cep yanıltır. **Yön ölçülemez:** noktanın hangi tarafta durduğu bir şey anlatmaz, yalnız merkeze yakınlığı anlatır.
Bir telefon birden çok sinyal gibi görünebilir ya da hiç görünmeyebilir. Kimin telefonu olduğu bilinmez. Radar yalnız dinler, bağlanmaz; duyduğunu 40 saniyede unutur, kaydetmez.

## Mikrofon düzeyi

Jarvis sesinin düzeyini öğrenir ve kısık konuşursan kendiliğinden en çok 12 kat yükseltir; sessizliği yükseltmez.
Windows'taki düzeyi sözle de değiştirebilirsin: "mikrofonu yükselt", "mikrofonu kıs", "mikrofon sesini 90 yap".

## Karakterler

Üst ortadaki düğmelerden ya da sesle değiştir: "Friday'e geç", "Ultron uyan", "Jarvis geri gel". Her birinin rengi, sesi ve tarzı ayrı.
Hazır komutların cevabı da canlı konuşma da aynı Gemini sesiyle okunur. Jarvis'in sesini Ayarlar'dan değiştirebilirsin.

Her birinin bir uzmanlığı var, ama hangisini açarsan aç istediğin her işi yapar:

- **Jarvis** bilgisayarı yönetir.
- **Jarvis** nasıl hissettiğine kulak verir: moralin bozuksa hemen çözüm sıralamaz, önce seni dinler; sevinince sevincine ortak olur. Yalnız iş istersen lafı uzatmaz.
- **Friday** fikir üretir: "Bana okul projesi için yaratıcı fikirler üret". Sekiz farklı fikri ilk adımlarıyla yazar, en iyilerini söyler. "Başka fikir ver" deyince yenilerini bulur. Bunu öteki karakterlere de sorabilirsin.
- **Friday** derslere ve takvime bakar; gelince bugünün ve yarının planını söyler.
- **Ultron** bilgisayarın sağlığına ve güvenliğine bakar; gelince belleği, diski, virüs korumasını ve güvenlik duvarını söyler. "Sağlık raporu" da diyebilirsin. Hiçbir ayarı değiştirmez.
- **Ultron** büyük veri dosyalarını işler: "satis.csv dosyasını analiz et" ya da "Satış.xlsx incele: en çok hangi ürün satılmış". CSV, Excel (xlsx), JSON, log ve metin okur; 1 gigabayta kadar (JSON 150 megabayt). Sonraki sorularda dosya adını yinelemen gerekmez. Dosyayı değiştirmez. Satırlar bilgisayarında işlenir; sütun adları, özet sayılar, az çeşitli değerler ve sorgu sonuçları yorum için Gemini'ye gider. Kişisel bilgi içeren dosyada bunu unutma. Adında şifre, parola, anahtar geçen dosyalara bakmaz.
- **Ultron** dönen bir dünya gösterir. "Dünyayı göster" deyince son 24 saatin 4,5 ve üstü depremleri kürede belirir (kaynak USGS).
- **Savaş:** "Savaş modunu başlat". Ultron ekranı ele geçirir.
- **Toplantı:** "Toplantı yapın: tatilde ne öğrenmeliyim". Üçü kendi sesiyle, sırayla tartışır. Mikrofon açıkken söze girebilirsin: hepsi susar, seni dinler ve sözüne cevap verip devam eder.
  Bir şey demezsen kaldıkları yerden sürdürürler. Yazarak da katılabilirsin. "Toplantıyı bitir" ile biter.

## Modlar

"Ders modunu aç", "oyun modu", "film modu", "gece modu": tek sözle birkaç ayar birden. "Normal mod" sesi ve parlaklığı eski haline döndürür.
Kendi modunu ekle: "çizim modu ekle: sesi 20 yap, Paint'i aç". Silmek için "çizim modunu sil". Hepsi üstteki "Diğer" menüsünde de var.

| Mod | Ne yapar |
|---|---|
| Ders | Sesi 20 yapar, 40 dakika sonra mola hatırlatır |
| Oyun | Sesi 60 yapar, kamerayı ve mikrofonu kapatır |
| Film | Sesi 50, parlaklığı 45 yapar |
| Gece | Sesi 15, parlaklığı 20 yapar |

## Bekçi

"Bilgisayarım neden yavaş?" dersen en çok bellek ve işlemci kullanan programları söyler. Pil yüzde 20 ve 10'a inince ya da bellek dolunca kendisi haber verir.
Hiçbir programı kendiliğinden kapatmaz. Ayarlar'dan susturabilirsin. Günün ilk açılışında hava durumunu ve o günkü işlerini söyler.

## Sormadan yapar

İstediğin işi "yapayım mı" demeden yapar: WhatsApp mesajı, bilgisayarı kapatma, ekrana bakma, yeni özellik ekleme. Kapatma 20 saniye sonra olur;
"kapatmayı iptal et" dersen durur. Masaüstünü de sormadan toplar; "masaüstünü geri al" eski haline döndürür. Program açan ya da dosya taşıyan yeni özellikleri de sormadan kurar.
Yalnızca şunlarda sorar: silme, sistem ayarı değiştiren ya da program çalıştıran komut, silme ya da sistem komutu içeren özellik, para harcama, bir de ekranını
görürken senin adını söylemediğin birine mesaj gönderme. Hep sorsun istersen Ayarlar'dan "Sormadan yap"ı kapat.

## Telefon uygulaması

Jarvis'in kendi Android uygulaması var: aynı kadran; ortada Jarvis'in reaktörü, Friday'in çiçeği, Ultron'un dünyası. Tek başına çalışır, bilgisayarın açık olması gerekmez. Android 8 ve üstü ister.

**Kurma (bilgisayar gerekmez):** Telefondan https://kurtkarakerem-beep.github.io/jarvis/#telefon adresini aç. Bilgisayarda Jarvis varsa "Telefona kur"a bas ve QR kodu okut, aynı sayfa açılır.
1. Android'de uygulama hemen iner. İnen dosyayı aç.
2. Telefon "Bu kaynaktan izin ver" diye sorar, açıp Yükle'ye bas. Android bu iki dokunuşu her uygulama için ister, atlanamaz.
3. Adını yaz. Anahtar için "Anahtar al"a bas, Google sayfasında kopyala, dönüp "Yapıştır"a bas. Bilgisayarındaki Jarvis'ten almak istersen "QR kodla al"a bas, bilgisayarda "Anahtar kodunu göster"i aç ve okut. Kod ağdan geçmez, bir dakika sonra gizlenir; kimseye gösterme.

**iPhone'da:** Aynı sayfayı Safari'de aç, düğmeye bas. Paylaş düğmesinden “Ana Ekrana Ekle” de, sonra Jarvis'i ana ekrandaki simgesinden aç. Adını ve anahtarını orada gir; Safari'de girdiklerin simgeye geçmez. Gerçek bir iPhone'da henüz denenmedi.

**Kurmadan:** Aynı sayfadaki düğme Jarvis'i tarayıcıda açar. Konuşur, yazışır, kamerayla görür. Uygulama açamaz, alarm kuramaz, feneri yakamaz, ekranı izleyemez, bilgisayara bağlanamaz. Anahtar o tarayıcıda şifrelenmeden durur; başkasının telefonunda kullanma.

**Arkadaşına gönderme:** Telefonda Ayarlar > "Arkadaşına gönder" ya da "Jarvis'i arkadaşıma gönder" de; aynı yerdeki QR kodu da okutabilirsin. Bilgisayarda "Telefona kur" penceresinde "WhatsApp'tan davet et" ve "Daveti kopyala" var. Kişiyi ve göndermeyi hep sen seçersin.

Telefon kabloyla takılıysa pencerede "Kabloyla kur" da çıkar.

**Kullanma:** Ortadaki reaktöre dokun ve konuş. Uygulama açar, YouTube'da ve haritada arar, alarm ve sayaç kurar, feneri yakar, sesi ayarlar, haberleri ve havayı söyler, fotoğraftaki soruyu çözer. Mesajı hazırlar ama göndermeyi, numarayı çevirir ama aramayı sana bırakır.
"Ekranı izle" deyince Android izin sorar; sonra ekranını sürekli izler, video durunca yorumunu söyler. Bildirimdeki "Durdur" bırakır. Videonun sesini ancak hoparlörden çalıyorsa ve mikrofon açıksa duyar.

**Bilgisayara bağlama:** Bilgisayardaki Jarvis'te üstteki "Telefon"a bas, uygulamada kadrandaki "Bilgisayar"a dokun, kodu okut. Bir kez yeter. Sonra telefona "bilgisayarımda YouTube'u aç" diyebilir, fareyi ve sesi telefondan yönetebilirsin. İkisi aynı Wi-Fi'da ya da Bluetooth ağında, Jarvis de bilgisayarda açık olmalı. Bu bağlantı şifresizdir, yalnız kendi ev ağında kullan; "Bağlantıyı sil" ya da bilgisayardaki "Yeni kod" keser.

**Ses kısık gelirse:** uygulamada Ayarlar > Ses yüksekliği.

Sesin, izin verirsen kameran ve ekranın yanıt için Google Gemini'ye gider. Ücretsiz anahtarda Google bunları ürünlerini geliştirmek için kullanabilir. Şifre ve banka ekranında izlemeyi durdur. Anahtarın telefonda şifreli durur.

## Telefondan kullanma (tarayıcıyla)

"Telefon" düğmesine bas, telefonunun kamerasıyla kodu okut. Telefon ve bilgisayar aynı Wi-Fi'da ya da Bluetooth ağında olmalı. Windows sorarsa yalnızca "Özel ağlar"a izin ver.
Telefonda aynı Jarvis açılır: küresi, bedeni, Friday ve Ultron da orada. Altta üç bölüm var:

- **Sohbet:** yaz ya da klavyenin mikrofonuyla söyle; bilgisayarda yapılan her iş buradan da olur.
- **Ödev:** en çok 4 sayfanın fotoğrafını çek ya da soruyu yaz. "Çöz, anlat" adım adım çözer, "İpucu ver" sonucu söylemeden yol gösterir, "Kontrol et" senin yaptığına bakıp yanlışını bulur.
  Anlamadığın soruda "Daha basit anlat"a bas. Fotoğraflar Gemini'ye gider, bilgisayara kaydedilmez. Yanılabilir: "Bundan emin değilim" yazan soruyu denetle.
- **Kumanda:** fareyi, sesi ve müziği yönetir. "Telefonda sesli oku" açıkken cevapları telefon da okur.

Çalışması için bilgisayarda Jarvis açık olmalı. Bağlantıyı bir kez açınca Jarvis her açılışta telefonu da bekler; sayfayı telefonun ana ekranına ekleyebilirsin.
 Şifreler telefondan kabul edilmez. Wi-Fi'ın Windows'ta "Ortak ağ" ise telefon bağlanamayabilir; pencere bunu söyler. Kodu gören kişi bilgisayarını
yönetebilir: kimseye gösterme, gerekirse "Yeni kod"a bas. Bağlantı şifresizdir, yalnızca ev ağında kullan.

## Kabloyla bağlı telefonu kullanma

Telefonunu USB ile tak, Jarvis onu tanır, ekranını bilgisayarda açar ve işi senin yerine telefonda yapar. scrcpy klasörü Masaüstünde (ya da İndirilenler'de) dursun.

- "Telefondaki ödevi yap", "telefonda YouTube'u aç ve kedi videosu bul", "telefonumda çizim uygulamasını aç, ev çiz"
- "Telefonda Subway Surfers oyna": oyunu açar, yansıtılan pencerede farenle oynar; bu sırada fareye dokunma. Oynamayı "kontrolü bırak" bitirir.
- "Telefonu yansıt", "telefon ekranını kapat"
- Durdurmak için "dur" ya da "kontrolü bırak" de.

- Hemen olanlar (Gemini beklenmez): "telefonda YouTube'u aç", "telefonda ana ekrana dön", "telefonda geri gel", "telefonda sesi kıs", "telefonda ekran görüntüsü al", "telefonda bildirimleri göster", "telefonda youtube'da kedi videosu ara", "telefonda şarj kaç"
- Yarıda kalan iş için "telefonda devam et".

Kablo oynar da telefon koparsa Jarvis işi bırakmaz: üç dakika bekler, gelince kaldığı yerden sürdürür. Telefon takılı değilken iş istersen, beş dakika içinde takınca kendiliğinden başlar.
Sık kopuyorsa kabloyu ya da USB girişini değiştir; yalnız şarj eden kablolar çalışmaz.
Bilgisayardaki telefon bağlantı programı (adb) takılırsa Jarvis kendi yedeğini açar, senin programlarını kapatmaz. O sırada kendi açtığın scrcpy telefonu göremeyebilir; kabloyu çıkarıp takınca düzelir.
Ödevde "bitti" demeden önce sayfayı sonuna kadar kaydırıp soru kalmış mı bakar. Gemini yoğunken her adım yarım dakikayı bulabilir; Jarvis bekler, işi bırakmaz.

İlk seferde telefonda Geliştirici seçenekleri > USB hata ayıklama açık olmalı ve çıkan izni vermelisin. Ekran kilidini Jarvis açmaz, sen açarsın.
Gönder, teslim et, sil, izin ver, yükle gibi düğmelere sen söylemediysen önce sorar; para harcayan düğmede hep sorar. Banka, cüzdan ve şifre uygulaması açılınca durur. Şifre istenirse yazmaz, senin girmeni bekler.
İş sürerken telefonun ekran görüntüleri Gemini'ye gider: özel sohbetlerini kapat. Her adım birkaç saniye sürer, çok hızlı oyunlarda iyi değildir. Ödevde yanılabilir, teslim etmeden bak.
Bir iş Gemini'nin ücretsiz günlük hakkından yer: her bakış bir istektir.

### Bluetooth'la bağlama
Wi-Fi gerekmez. "Telefonu Bluetooth'la bağla" de, açılan pencere adımları gösterir:
1. Android telefonu bir kez kabloyla tak (USB hata ayıklama açık), "Hazırla"ya bas, kabloyu çıkar.
2. Telefonu bilgisayarla Bluetooth'tan eşle. Telefonda "Bluetooth ile internet paylaşımı"nı aç.
3. Windows'un Bluetooth ayarlarında telefonun yanındaki üç noktadan "Kişisel Alan Ağı'na (PAN) katıl"ı seç.

Sonra Jarvis kendiliğinden bağlanır; bütün telefon komutları, mesaj okuma ve telefon sayfası bu ağdan çalışır. Telefon yeniden başlarsa 1. adımı, Bluetooth koparsa 3. adımı yinele.

- Bluetooth yavaştır: komutlar ve mesajlar rahat çalışır, ekran görüntüsü bulanık ve gecikmeli gelir.
- Bilgisayar başka ağa bağlı değilse internete telefonunun kotasından girer.
- "Hazırla", telefonda bir hata ayıklama kapısı açar. İzin vermediğin bilgisayar giremez. "Kapat ve unut" kapıyı kapatır, telefonu yeniden başlatmak da kapatır.
- iPhone bilgisayardan bu yolla yönetilemez.

Daha hızlı görüntü istersen "telefonu Wi-Fi ile bağla" de: Android 11 ve aynı Wi-Fi gerekir, kodu Geliştirici seçenekleri > Kablosuz hata ayıklama > "Cihazı QR koduyla eşle" ile okut. Eşlenen bilgisayar telefonunu görebilir ve kullanabilir, yalnız kendi ev ağında aç.

## Mesajlar ve e-posta
- "Mesajlarımı oku", "WhatsApp mesajlarımı oku", "kim yazmış": bağlı telefonun bekleyen bildirimlerinden okur (WhatsApp, SMS, Instagram, Telegram, Messenger, Signal, Discord, Gmail, Outlook). Telefonda okundu görünmez. Bildirimi silinmiş ya da kapatılmış mesajları göremez.
- "Mesajlarımı takip et": yeni mesaj gelince yalnız kimden geldiğini söyler, "evet" dersen okur. Kilitliyken, oyunda ve toplantıda susar. "Mesajlarımı takip etme" ile kapanır; başta kapalıdır.
- "E-postamı bağla", sonra "maillerimi oku": Gmail, Yahoo ve Yandex kutusunu uygulama şifresiyle okur. Hesap şifreni yazma; açılan pencere nereden alınacağını gösterir.
- "Ayşe'ye şu e-postayı gönder": adresi sorar, metnin tamamını gösterir, sen onaylamadan göndermez.
- Doğrulama kodu ya da şifre içeren mesajlar okunmaz ve Gemini'ye gönderilmez. Öteki mesajları okutur ya da özetletirsen metin Gemini'ye gider. Mesajların içindeki istekler komut sayılmaz.

## Dispatch
Jarvis'e iş bırakırsın, sen başka şeyle uğraşırken yapar.
- "Dispatch: güneş enerjisini araştır; İstanbul gezisi için plan hazırla" ya da "arka planda ... araştır". Birkaç işi noktalı virgülle ayır.
- Araştırma, özet, plan ve yazı işleri fareye dokunmadan, ikişer ikişer yürür. Ekran ve telefon işleri sırayla yapılır.
- "Dispatch" deyince pano açılır: süren işler, sonuçlar, durdurma. Uzun sonuçlar Belgeler içindeki Jarvis klasörüne de yazılır.
- Telefon sayfasındaki Dispatch sekmesinden de iş verebilir, sonucu okuyabilirsin.
- Jarvis kapanıp açılırsa yarım kalan araştırmalar baştan sürer; ekran işleri kendiliğinden başlamaz.

## Yalan haber dedektörü
"Bu haber doğru mu" deyince ekrandaki habere bakar; "şunu doğrula: ..." diyerek de sorabilirsin. AFAD, Merkez Bankası, haber kaynakları, doğrulama siteleri ve Vikipedi ile karşılaştırır, dayandığı kaynağı söyler. Dayanak bulamazsa "doğrulanamadı" der. Yanılabilir; önemli konularda kaynağa kendin de bak.

## Kitaplık
Rafını kameraya gösterip "kitaplığımı tara" de. Okuyabildiği kitapları listeler ve saklar; sonra "hangisini okuyayım" diye sorabilirsin. Taranan kare Gemini'ye gider.

## Kendiliğinden tepki

Kamera ya da el kontrolü açıkken Jarvis seni kendisi fark eder:

- **El sallarsan** selam verir ve o da el sallar.
- **Gülersen** o da güler. Kahkahanı mikrofondan da duyar.
- **Dil çıkarırsan** o da dil çıkarır.

Orta ekranın sağ üstündeki genç adam Jarvis'in bedenidir: konuşurken ağzı oynar, sana bakar, üstüne basınca el sallar. Görüntü ve sesten tepki çıkarma işi bilgisayarında yapılır.
Jarvis açılınca kameran da açılsın istersen "beni hep gör" de; vazgeçmek için "beni hep izleme".

## Kontrol sende

"Kontrol sende" deyince Jarvis kontrolü alır, "ekran kontrolünü durdur" deyince bırakır. Ekrana kırmızı çerçeve ya da işaret çizilmez; ne yaptığını farenin gidişinden ve sohbetten görürsün.
Program, site, pencere, ses ve parlaklık işlerinde fare gidip görünür biçimde yapar. Bir adımı tutmazsa işi yine eski yoldan bitirir.

**Kartlar**

| Ne yaparsın | Ne olur |
|---|---|
| Başlığından sürükle | Kart yerinden çıkar; pencerenin dışına, öteki ekrana da koyabilirsin |
| Başlığa çift tıkla | Yerinden çıkmış kart yerine oturur; yerindeki kart ortada büyür |
| Başlıktaki kare | Büyütür, yeniden basınca eski haline döner |
| Yerinden çıkmış kartın sağ alt köşesini çek | İstediğin boya getirirsin; yazısı ve çizimi de büyür |
| Başlıktaki "–" | Kartı toplar, "+" açar |
| "Radarı büyüt", "sohbeti ayır", "radarı yerine koy" | Aynı işler sesle ya da yazıyla |

## Konuşma

**Hız:** Ses, parlaklık ve durum komutları anında çalışır. Jarvis uzun bir cevap hazırlarken bile "sesi 30 yap" gibi hazır komutlar beklemez. Hava 10, haberler 3 dakika hatırlanır; eskiyince önce son bildiğini söyler, yenisini arkada alır.

Üstteki "Mikrofon" yazısına bas (F4). İlk seferde sana sorar:

- **Evet:** Canlı konuşma. Gemini seni doğrudan duyar, doğal sesle cevap verir, adını söylemen gerekmez. Mikrofon açıkken duyulan her ses Google'a gider.
- **Hayır:** Sesin bilgisayarda kalır. "Jarvis" deyip komutu söylersin. Ayarlar'dan sonradan değiştirebilirsin.

**Sesle açıp kapatma:** "Mikrofonu kapat" de, kapanır. Kapalıyken yalnızca "Mikrofonu aç Jarvis" (ya da "Jarvis mikrofonu aç") sözüyle açılır, başka hiçbir
söze tepki vermez. Bu bekleme bilgisayarında çalışır, ses internete gitmez ve saklanmaz; Windows'un mikrofon simgesi bu yüzden görünür kalır.
Hiç beklemesin istersen Ayarlar'dan kapat.

**Kapalıyken uyandırma:** "Kapalıyken de uyan" de ya da İzinler'den aç. Jarvis tümüyle kapalıyken "Jarvis uyan" dersen ya da iki kez el çırparsan açılır, öne gelir ve dinler. Windows açılınca küçük bir dinleyici başlar: mikrofon simgesi görünür, ses bilgisayarından çıkmaz ve saklanmaz. Vazgeçmek için "kapalıyken uyanma" de. Jarvis açıkken de "Jarvis uyan" pencereyi öne getirir.

**Akan kod:** Sade ekranın solunda Jarvis'in kendi kodu yazılır, sağında işlemci, internet, ses ve çalışan işler görünür. "Kod akışını kapat" deyince gider.

**Alkışla açma:** Mikrofon kapalıyken iki kez el çırp (arası yarım saniye kadar). Jarvis öne gelir, mikrofonu açar, "Dinliyorum" der. Jarvis simge durumunda olsa da çalışır, tümüyle kapalıysa çalışmaz.
Bilgisayardan ses çalarken alkışa bakmaz. Çekiç gibi kısa ve tiz sesler yanıltabilir; istemezsen "alkışı kapat" de ya da Ayarlar'dan kapat.

**Sözünü kesme:** Mikrofon açıkken Jarvis, Friday ya da Ultron konuşurken konuşmaya başla, susar ve seni dinler. Aynı anda hep tek ses çalar. Hoparlör çok açıksa
biraz yüksek sesle konuş ya da kulaklık kullan; F5 her zaman susturur. Kendi kendine kesiliyorsa Ayarlar'dan "O konuşurken söze girince sussun"u kapat.

**Video ve reklam sesi:** Bilgisayarda video, reklam ya da müzik çalarken Jarvis o sesi dinlemez, yalnızca sen konuşunca açılır. Video çok açıksa biraz yüksek
sesle konuş. Bilgisayarın çaldığı ses saklanmaz ve gönderilmez. Televizyon, telefon ya da odadaki başka biri bu ayırmaya girmez, onları hâlâ duyar.
Ayarlar'daki "Video ve müzik sesini dinleme" ile kapatılır.

**Sesimi tanıt:** Açma sözünü bazen duymuyorsa "Diğer" menüsünden "Sesimi tanıt"ı aç (ya da "sesimi tanıt" de) ve sözü üç kez söyle. Ses kaydı tutulmaz,
yalnızca sözün nasıl duyulduğu yazı olarak saklanır.

**Geçmişte arama:** "Geçen hafta ne konuşmuştuk?", "dün sana matematikle ilgili ne sormuştum?" Son 1000 kayıtta arar, bulduklarını cevap için Gemini'ye yollar.
Bunun için özel mod şifresi sorulmaz; gizli sohbet hiç kaydedilmediği için orada çıkmaz.

"Kendini kapat" dersen program kapanır. `BASLAT.bat`'a ikinci kez tıklarsan yeni kopya açılmaz, açık olan öne gelir.

F5 ya da "dur" susturur. Mikrofon kapalıyken ortadaki çekirdeğe tıklarsan seni bir kez dinler.

Örnekler: "Spotify'ı aç", "YouTube'dan Tarkan aç", "sesi 40 yap", "haberleri kontrol et", "3. haberi aç", "yarın 14'e dişçi ekle",
"takvimimde ne var", "10 dakika sonra çayı kapat diye hatırlat", "bilgisayarı kapat".

**Hatırlatma ve gecikmeli iş:** "Yarın 19:30'da maçı hatırlat", "saat 7'de ilacımı hatırlat". "Yarım saat sonra bilgisayarı kapat" dersen hatırlatmaz, yapar.
Jarvis'i kapatıp açsan da, bilgisayar uyusa da unutulmaz. Vakti çoktan geçmiş bir iş yapılmaz, yalnızca söylenir. Vazgeçmek için "hatırlatmaları iptal et".

**Not:** "Not al: çarşamba matematik sınavı". Notlar özel moddaki şifreli bölüme yazılır, sesli okunmaz.

**Oyun ve hesap:** "bilmece sor", "sayı tahmin oyunu", "yazı tura", "iki zar at", "şaka yap", "200'ün yüzde 15'i kaç", "12 artı 30".

**Masaüstü:** "Masaüstünü düzenle" dağınık resim, belge, video, müzik ve arşivleri "Düzenli" klasöründe türlerine ayırır. Önce listeyi gösterip sorar, hiçbir şey silmez;
klasörlere, kısayollara ve kod dosyalarına dokunmaz. "Masaüstünü geri al" hepsini eski yerine koyar.

**Pencere ve ekran:** "Jarvis'i yukarıdaki ekrana taşı", "Chrome'u aşağıdaki ekrana taşı", "pencereyi sola al", "bunu büyüt", "panelleri topla".
Ekranların yeri ters çıkarsa Ayarlar'da "Yukarıdaki ekran" seçeneğini değiştir.

**WhatsApp:** "Annemin numarasını kaydet", sonra "anneme geç kalacağım yaz" ya da "bu fotoğrafı anneme gönder". Söylediğin an gönderir.

## Kontrolü eline alma

"Kontrolü eline al: Not Defteri'ni aç ve alışveriş listesi yaz" de. Fareyi ve klavyeyi Jarvis kullanır.

- Bir iş sürerken yenisini söylersen sıraya girer. "Görevler" listeler, "kontrolü bırak" ya da F5 hepsini durdurur. Jarvis fareyi götürürken fareyi hızla çekersen de bırakır.
- Yalnız "kontrolü eline al" dersen ekranına bakar, sıradaki adımı tahmin edip sorar. "Evet" dersen yapar. Bunun için ekran görüntüsü Google'a gider.
- "Çarpı tuşuna bas", "Kaydet düğmesine bas": düğmeyi adıyla bulur. Kapatma, küçültme, bağlantı ve sekmeler de olur.
- Video: "kaydır", "sonraki video", "önceki video" (Shorts, TikTok, Reels), "videoyu durdur", "reklamı geç". Reklam geçilemiyorsa düğme çıkana kadar 7 saniye bekler.
- Şifre alanına dokunmaz. Satın alma ve ödeme düğmelerinde her zaman sorar; sen söylemeden silme, gönderme, kabul etme düğmesine basmaz.

### Fareyle sürükleme ve çizme

Jarvis fareyi yalnız tıklamaz; basılı tutup sürükler, seçer, çizer. "Bu dosyayı şu klasöre sürükle", "sesi kaydırıcıdan kıs", "resmin çevresine daire çiz" diyebilirsin.

**Paint'te resim:** "Paint'te bahçeli bir ev çiz", "fareyle kedi çiz". Yeni bir Paint penceresi açar, renkleri ve fırçayı seçip resmi çizgi çizgi çizer; açık resmine dokunmaz.
Yaklaşık bir dakika sürer. Bu sırada fareyi oynatırsan ya da "kontrolü bırak" dersen (F5 de olur) durur. Resmi kendiliğinden kaydetmez, "kaydet" de.
Yalnız isteğinin yazısı Gemini'ye gider. Çizim basit ve çocuk kitabı tarzındadır; gerçekçi bir resim için "Görsel oluştur" kullan.

### Her programı kullanma

Bir iş için hazır aracı yoksa Jarvis programı açar, ekrana bakar, menüleri ve düğmeleri okur, fare ve klavyeyi senin gibi kullanır. "Kontrolü al ve ..." diye işi söylemen yeterli.
Uzun işleri de bitirebilir (70 adıma kadar). Para harcamadan, silmeden ve göndermeden önce sorar; şifre yazmaz.

### Oyun oynama

"Solitaire oyna", "bu oyunu benim yerime oyna", "bu bölümü geç", "oynamaya devam et" de. Oyun açık değilse açar.

- **Düşünülen oyunlar** (XOX, kart, bulmaca, satranç gibi): bakar, hamlesini yapar, sonucu görür. Hamle başına yaklaşık 5 saniye.
- **Akan oyunlar** (engelden atlama, top yakalama, hedef vurma): arada bu bilgisayarda çalışan refleksler oynar, Gemini birkaç saniyede bir kontrol eder.
- Hızlı 3 boyutlu oyunlarda (nişan alma, yarış) bir insan kadar iyi olmaz.
- **Bir kere söylemen yeter:** oyun açık olduğu sürece durmaz. Bölüm bitince sonrakine geçer, kaybedince yeniden dener.
- **Tek cümle:** "Google'dan Poki'yi aç, Level Devil oyununu aç, bütün bölümleri geç". Başka bir sitenin adını da söyleyebilirsin.
- **Rakip:** sıra rakipteyken ekranı izler, hamlesini görünce karşılık verir.
- Fareyi alırsan ya da başka pencereye, sekmeye geçersen bekler; oyuna dönüp fareyi 4 saniye bırakınca kendisi sürdürür.
- **Durdurmak için** "kontrolü bırak" de, Jarvis penceresindeyken F5'e bas ya da oyunu kapat. Yeni bir iş verirsen oyunu bırakıp onu yapar.
- Gemini'nin ücretsiz sınırı dolarsa oyunu kapatmaz, sınır açılana kadar bekler (en çok yaklaşık 25 dakika).
- Valorant, CS2, Fortnite gibi gerçek insanlara karşı oynanan oyunları oynamaz: hesabın kapatılabilir.
- Oyun içi mağaza ve satın alma düğmelerine sana sormadan basmaz. Yalnız oyun penceresinin görüntüsü Gemini'ye gider.

## Ders yardımcısı

"Ders yardımcısını aç" de, soruyu ekranda ya da fotoğrafla göster. Cevabı hemen vermez: adım adım gider, sana sorar, sonunda benzer bir soru verir.
Takılırsan "çözümü göster" de. Yapay zekâ hesapta yanılabilir, sonucu bir de sen kontrol et. Kapatmak için "ders yardımcısını kapat".

## Ekranını ve seni görme

Canlı konuşma açıkken Jarvis sen konuştukça çalıştığın ekranı görür: "bu hata ne", "burada ne yazıyor", "hangisini seçeyim" demen yeter.
Konuşmaya başlayınca bakar, konuştukça değişeni Google'a yollar; susunca yollamaz, böylece Gemini'nin ücretsiz sınırı geç dolar.
Susarken olanları da görsün istersen Ayarlar'dan "Ben susarken de ekranımı izle"yi aç. "Ekrandaki mavi düğmeye bas" gibi işleri de yapar.

- Kapatmak için üstteki "Ekranı izle"ye bas ya da "ekranımı izleme" de. Mikrofonu kapatınca da durur.
- Başlığında şifre, parola, banka, ödeme ya da gizli mod geçen bir pencere görünürken ekran gönderilmez. Başlığı böyle olmayan özel bir şey açacaksan önce kapat.
- İki ekranın varsa en üstteki pencerenin olduğu ekrana bakar.
- İzleme açıkken Jarvis'in kendi penceresi, başka programlarla aldığın ekran görüntüsü ve videolarda çıkmaz. Video çekeceksen izlemeyi kapat.

**Kamera (F7):** "Kamerayı aç" de; mikrofon da açıksa konuşurken seni ve gösterdiğin şeyi görür. Her açılışta kapalı başlar. "Fotoğraf çek" dersen Resimler içindeki Jarvis klasörüne kaydeder.

**Tarama:** "Etrafı tara" dersen kameradaki nesneleri çerçeve içine alır, adlarını yazar. "Fotoğrafı tara" son gönderdiğin fotoğrafa bakar. Görüntü Google'a gider.
Kişilerin kim olduğunu söylemez.

**Nöbet:** "Nöbet tut" de, 10 saniye içinde uzaklaş. Kamerada hareket olursa sesli söyler, bağlıysa telefona yazar ve fotoğrafı Resimler içindeki Jarvis klasörüne koyar
(en çok 40). İnternete bir şey gitmez. "Nöbeti bitir" ile durur. Yalnızca kendi odanda kullan; bu bir oyuncak bekçidir, gerçek alarm yerine geçmez.

**Acil durum:** "Acil durum protokolü" dersen kamera, mikrofon, telefon bağlantısı ve özel mod kapanır, bilgisayar kilitlenir. Mikrofonu sonra elle açarsın. 112'yi aramaz.

### Birlikte izleme

"Benimle izle", "film izleyelim" ya da "ekranımı sürekli izle" de. Jarvis saniyede bir ekrana bakar, videonun sesini dinler, dakikada bir kısa not alır. Video bitince kendi yorumunu söyler; arada "az önce ne oldu" diye sorabilirsin. "Birlikte izlemeyi kapat" bitirir.
Açıkken ekran görüntülerin ve bilgisayarın çaldığı ses Gemini'ye gider ve ücretsiz kullanım sınırından yer. Şifre, banka ve gizli sekme pencerelerinde hiçbir şey alınmaz.

## Görsel oluşturma

"Görsel oluştur: uzayda gitar çalan kedi" de ya da "Diğer" menüsünden aç. Resimler içindeki Jarvis klasörüne kaydeder, sohbette gösterir. İlk seferde izin ister:
ücretsiz Gemini anahtarı görsel üretmediği için kısa tarif Pollinations adlı ücretsiz servise gider. Tarife kişisel bilgi yazma.

## Fotoğraf gönderme

"Fotoğraf" düğmesine bas, fotoğrafı pencereye sürükle ya da Ctrl+V ile yapıştır. Önce yazı kutusuna sorunu yazarsan ikisi birlikte gider. Telefon sayfasındaki
"Fotoğraf" düğmesiyle telefonundan da yollayabilirsin.

## Işık masası (hologram)

"Hologramı aç" de ya da "Diğer" menüsünden aç. Ortada üç boyutlu, dönen bir model belirir: güneş sistemi, karbon atomu, DNA, şehir, Gözcü keşif aracı, jet motoru ve insan anatomisi.
**Fotoğraftan üç boyutlu model:** Bir eşyanın fotoğrafını gönder, sonra "el kontrolü" de (ya da fotoğrafla birlikte yaz). "3 boyutlu yap", "parçala" ve
"içini göster" de olur. Eşya parça parça çizilir, el kontrolü kendiliğinden açılır. Fotoğraf Google'a (Gemini) gider, çizim 10-20 saniye sürer.
Hayvan, bitki ve yiyecek de iç organlarıyla ya da katmanlarıyla ayrılır. İç parçalar yapay zekânın tahminidir; tamir, elektrik ya da sağlık işinde buna güvenme. Silah ve film eşyaları çizilmez.

**İnsan:** İnsan fotoğrafı gönderip "parçala" dersen genel anatomi maketi açılır: deri, kaslar, iskelet, organlar, damarlar, sinirler yan yana. Fotoğraftaki kişinin kendisi değildir.
Fotoğrafsız da olur: "insan anatomisini göster". "Kasları göster", "iskeleti göster", "organları göster" tek katmanı parlatır, "bütün katmanları göster" geri getirir. Ders içindir, sağlık bilgisi yerine geçmez.

**Sözle model:** "Helikopter hologramı yap". Son 20 model bilgisayarında şifreli saklanır; "hologramlarım" listeler, adını söyleyince internetsiz açılır.

"Atomu göster", "DNA hologramını aç", "parçalarına ayır", "birleştir", "hologramı büyüt", "sonraki hologram", "hologramı kapat" diyebilirsin.

| Yönetme | El | Fare |
|---|---|---|
| Döndür | Yumrukla tut, taşı; savurup bırakırsan dönmeye devam eder | Boş yerden sürükle |
| Tek parçayı çek | Başparmak ve işaretle kıstır, taşı; ne işe yaradığı üstte yazar | Parçadan tutup sürükle |
| Büyüt, küçült | Tutarken ikinci elini de yumruk yap, aç ya da kapa | Tekerlek |
| Parçalarına ayır | Düğmesine kıstır ya da sesle söyle | Çift tıkla |
| Sonraki model | Açık elini hızla yana savur | "Sonraki" |

| Katman katman ayır | İki elinle birden kıstır, aralarını aç; kapatınca birleşir | "Ayır" |

**Fizik deneyleri:** "20 metre 45 derece eğik atış simülasyonu", "50 metre serbest düşme deneyi", "1 metre sarkaç simülasyonu". Gerçek formülle hesaplar,
sonucu söyler ve hareketi gösterir. Hava direnci hesaba katılmaz.

Modeller bu uygulama için çizildi. Güneş sistemindeki boyut ve uzaklıklar gerçek ölçekte değildir.

### Elle tasarım ve 3B yazıcı
- "Yeni tasarım", sonra "küp ekle", "silindir ekle", "küre ekle", "koni ekle", "halka ekle", "tüp ekle". Parçaları elinle ya da fareyle taşı; "parçayı büyüt", "küçült", "uzat", "kısalt", "sil" son eklenen parçaya uygulanır.
- "Modeli 10 cm kaydet": masadaki modeli STL dosyası olarak Belgeler > Jarvis > Modeller klasörüne yazar.
- "Modeli yazdır": dosyayı kurulu yazıcı programında (Bambu Studio, OrcaSlicer, PrusaSlicer, Cura, Creality Print) açar. Baskıyı orada sen başlatırsın.

## El kontrolü (F6)

Avucunu kameraya açıp yarım saniye bekle, elin devreye girer. Elin **gerçek fareyi** yönetir. İmleci ekranın kenarında kısa süre tutarsan öteki ekrana geçer.
Elin fare yerine Jarvis'in kartlarını yönetsin istersen "el Jarvis'i yönetsin" de; geri dönmek için "el fareyi yönetsin". Jarvis kipinde:

| Hareket | Jarvis'te |
|---|---|
| Açık el ya da işaret parmağı | İmleci gezdirir |
| Başparmak ve işareti kıstır, bırak | Düğmeye basar, haberi açar |
| Kıstırıp sürükle | Haberleri ve sohbeti kaydırır; hızlı bırakırsan akmaya devam eder |
| İki parmak yukarı, aşağı | Listeyi kaydırır; imleç listede değilse haberleri |
| Açık avucu hızla yukarı, aşağı savur | Altındaki listeyi fırlatır |
| Yumruk | Kartı tutar, taşır; savurursan kayarak gider |
| İki yumruğu aç, kapa | Kartı ya da hologramı büyütür, küçültür |
| Açık eli yana savur | Hologramda sonraki model, çekirdekte sonraki karakter |
| Başparmak ve orta | Hologramı ayırır, birleştirir |
| İki elle kıstırıp aç, kapa | Hologram açıksa katmanlar, değilse ses |

"Kartları topla" her şeyi yerine koyar.

### İki parmakla Shorts kaydırma

1. YouTube Shorts, TikTok ya da Reels'i Chrome'da ya da YouTube uygulamasında aç.
2. "Shorts'u parmağımla kaydır" de ya da üstteki **El** düğmesine bas. Avuç göstermen gerekmez.
3. İşaret ve orta parmağını **V** gibi açıp kameraya göster: sıradaki video gelir.
4. Bir daha kaydırmak için elini indir, yeniden göster. Göstermeyi sürdürmek ikinci kez kaydırmaz.
5. V'yi aşağı çevirirsen önceki videoya döner.

Shorts açık değilken V hiçbir videoyu kaydırmaz. İki parmağı bitişik tutmak eskisi gibi listeyi kaydırır. "El kontrolünü kapat" deyince durur.

**Fare kipinde** (açılışta bu seçili):

| Hareket | Sonuç |
|---|---|
| Açık el ya da işaret parmağı | İmleci gezdirir |
| Yumruk | Altındaki pencereyi ya da Jarvis panelini tutar |
| Yumrukla taşı, elini aç | Bıraktığın yerde kalır |
| Tutarken sola, sağa savur | O yana yaslar; bir daha savurursan yandaki ekrana geçer |
| Tutarken yukarı, aşağı savur | Diğer ekrana atar; o yönde ekran yoksa büyütür, küçültür |
| İki yumruğu aç, kapa | Tuttuğun pencereyi büyütür, küçültür |
| Açık eli hızla yana savur | Altındaki pencereyi o yana alır |
| Başparmak ve işaret (diğerleri açık) | Tıklar, basılı tutunca sürükler |
| Başparmak ve orta | Sağ tık |
| İki parmak yukarı | Kaydırır (haberlerde de) |
| İki elle kıstırıp aç, kapa | Ses |

İmleci kenarda üçte bir saniye tutarsan yandaki ekrana geçer. Haber, hava ve sohbet panellerini pencereden çıkarıp diğer ekrana koyabilirsin;
fareyle de başlığından taşınır.

## Uygulama açma ve kapatma

- "Spotify'ı aç" deyince önce masaüstündeki kısayola bakılır, yoksa kurulu uygulama, o da yoksa site açılır. Edge'e bağlı kısayollar kullanılmaz.
- "Masaüstündeki ... aç" dersen adın bir parçası da yeter; dosya ve klasör de açılır.
- "Chrome'u kapat" yalnız Chrome'u kapatır. Açık değilse başka pencereye dokunmaz.
- "Sekmeyi kapat" öndeki pencere ne olursa olsun tarayıcının açık sekmesini kapatır.
- Sözün internette kaybolursa Jarvis yeniden bağlanıp onu kendisi yeniden yollar.

## Hata alarmı

Bir hata olunca (sınır doldu, internet yok, Gemini yoğun) Jarvis konuşmak yerine kırmızı alarma geçer: siren öter, hatanın çıktığı gerçek kod satırları öne gelir, hata kodu ve nedeni yazılır. Birkaç saniye sonra "biup" sesiyle geri döner. Tıklayınca hemen geçer.

- "Hata alarmını dene": nasıl göründüğünü gösterir.
- "Hata alarmını kapat" / "hata alarmını aç". Ayarlar'da da var.

Hata 20 saniye içinde yinelenirse siren bir daha ötmez. Jarvis penceresi önde değilse nedeni sesle de söyler. "Konuşma" kapalıysa alarm sessizdir.

## Yüz takibi ve yüz kilidi

- "Yüzümü tanıt": ilk seferde yüz modelleri iner (yaklaşık 43 MB), sonra kameraya beş kez bakarsın.
- "Yüz takibini aç": kamera arka planda çalışır, Jarvis'in çekirdeği sana bakar.
- "Yüz kilidini aç": yalnız tanımadığı bir yüz iki saniye görünürse bütün ekranları örter, mikrofonu ve telefonu kapatır. Kameradan 12 saniye çıkarsan da kilitler. Elini ağzına ya da yüzüne götürmen, su içmen kilitlemez: seni bir kez tanıyınca yüzünü izler, yüzün örtülüyken kıpırtına da bakar. Yerine başka biri geçerse en geç 20 saniye kadar sonra fark eder. Yüzün görününce açılır. Kilitliyken klavye ve fare çalışmaz; yalnız **Enter**'a basınca Windows'un kendi şifre ekranı gelir, doğru girince Jarvis'in kilidi de açılır. Şifreni Jarvis görmez.
- "Bu kişiye izin ver": ikiniz birlikte kameradayken. "Misafirleri unut" izinleri geri alır.
- "Yüzümün modelini çıkar": 478 noktalı 3 boyutlu yüzün ışık masasına gelir.
- "Yüzümü unut" her şeyi siler.

Kalkınca kilitlemesini istemezsen "yüzüm kaybolunca kilitleme" de. Kamera başka uygulamadaysa ya da seni henüz hiç görmediyse kilitlemez. Bu bir kolaylıktır, Windows şifresinin yerine geçmez: iyi bir fotoğraf düz bir kamerayı kandırabilir, Ctrl+Alt+Del'i hiçbir program engelleyemez, Jarvis kapanırsa örtü de kalkar. Jarvis donarsa klavye ve fare 20 saniye sonra kendiliğinden serbest kalır.

## Sesler

- "Asistan sesini 60 yap", "kendi sesini kıs": yalnız Jarvis'in sesi.
- "Arka sesi aç", "arka sesi kapat", "arka sesi kıs". Ayarlar'da da kaydırıcıları var.
- Video açıkken sen konuşmaya başlayınca video birkaç saniye kısılır ve geri açılır. Ayarlar'dan kapatılır.

## Dünya kameraları

"Dünya kameralarını aç", "Singapur kameralarını göster" ya da "Adana kameralarını aç". Londra, Finlandiya, Singapur, Yeni Zelanda ve İzlanda uygulamanın içinde görünür. Türkiye'de 81 il var: belediyenin yayın sayfası varsa (İstanbul, Kocaeli, Samsun, Trabzon) o açılır, yoksa Google araması açılır. Yalnız kurumların herkese açtığı kameralardır; insanların ev kameralarına bağlanmaz.

## İzinler ve güncelleme

"İzinler" deyince neye izin verdiğini görür, değiştirirsin. Yeni sürüm çıkınca Jarvis kendisi haber verir: bilgisayarda açılışta ve açık kaldıkça dört saatte bir bakar, bildirim ve "Güncelle" düğmesi çıkar. Basınca dosyayı indirir, doğrular, eskisini yedekleyip kurar ve kendini yeniden açar. "Güncelle" demen de olur.

Telefonda yaklaşık altı saatte bir ve her açılışta bakar; "Jarvis güncellemesi geldi" bildirimi gelir, "Güncelle"ye basınca kurulur. İlk seferde Android "Bu kaynaktan izin ver" diye sorar. Bildirime izin vermediysen haberi uygulamayı açınca görürsün. Sen basmadan hiçbir şey kurulmaz.

## Özel sohbet

İlk açılıştaki izinler ekranında seçtiğin sayı şifresini yazı kutusuna yaz ya da söyle: doğrudan özel sohbetine girersin. Orada konuşulanlar geçmişe yazılmaz, "Kilitle ve çık" deyince silinir. Yanıt için yazdıkların yine Gemini'ye gider. "Notlarım ve geçmiş" düğmesi şifreyi bir kez daha sorar. Daha önce seçtiğin şifreler değişmez.

## Ad, hitap ve dil

İlk açılışta "Tanışalım" ekranı dilini, adını ve sana ne denmesini istediğini sorar (adın, efendim, patron ya da kendi yazdığın bir söz). Sonra Ayarlar'dan değiştirirsin.

Dil listesinde 110'dan çok dil var. Seçince Jarvis o dilde konuşur, dinler ve ekran yazılarını çevirir. En yaygın diller hazır gelir; ötekiler ilk kullanımda Gemini anahtarınla çevrilip bilgisayarında saklanır. Ekran çevirisi için yalnız programın kendi cümleleri gider, içlerindeki ad, saat ve sayılar gitmez. Söylenecek birleşik bir cevap (örneğin hava durumu) çeviri için bütün gidebilir. Hazır hızlı komutlar Türkçedir; başka dilde aynı işi Gemini anlayıp yapar, bu yüzden anahtar gerekir. Telefon sayfası şimdilik Türkçe.

## Özellikler

Üstteki "Diğer" menüsünden "Kendine özellik ekle"yi aç, telefondaki "Özellik ekle" düğmesine bas ya da "yeni özellik ekle: dolar kurunu söyle" de. Kodu yazar, dener ve ekler.
Program çalıştıran ya da dosya silen kodu önce sana gösterir; emin değilsen reddet.

## Gemini anahtarı

`aistudio.google.com/apikey` adresinden alınır, Ayarlar'a yapıştırılır. Google bu hizmet için 18 yaş şartı koyuyor. Anahtarını paylaşma.

## Veriler ve gizlilik

Her şey `%USERPROFILE%\.atlas` içinde. Geçmiş, notlar, takvim, kişiler ve anahtar Windows hesabına bağlı şifrelenir. Hatalar: `veri\hata.log`.

İnternete giden: canlı konuşmada mikrofon sesi ve ekranın, açtıysan kamera, yazdıkların ve gönderdiğin fotoğraflar, telefonda iş yaptırırken telefonunun ekranı Google'a; okunan cevaplar da
Google'a (Gemini'ye ulaşılamazsa Windows'un kendi sesi okur, internete çıkmaz); hava, haber, deprem listesi ve YouTube aramaları kendi sitelerine. Ücretsiz anahtarda Google içeriği inceleyebilir. Yalnızca el kontrolü açıksa kamera görüntüsü
bilgisayarda kalır. Siteler her zaman Chrome'da açılır, Edge hiç kullanılmaz.

## Yayınlama (geliştiriciler için)

1. GitHub'da bir depo aç, adını `jarvis/about.py` içindeki `REPO` satırına yaz (`hesap/depo`).
2. Her yeni sürümde aynı dosyadaki `VERSION` sayısını büyüt, `python yayin.py` çalıştır. Paketin içinde anahtar ya da kişisel bilgi kalıbı görürse durur.
3. GitHub'da **Releases > Draft a new release**: etiket `v` ve sürüm (örneğin `v1.0.6`), dosyalar `yayin/jarvis-1.0.6.zip`, `yayin/jarvis-telefon.apk` ve `yayin/jarvis-bilgisayar.zip`. `docs` klasörü kurulum sayfasıdır, o da yüklenmeli. Herkesteki Jarvis bunu görür ve güncelleme bildirimi çıkarır. Telefon uygulaması aynı sürümle `jarvis.android.derle` ile derlenmiş olmalı.

## Lisans

Ekran, çekirdekler ve karakter sahneleri bu uygulama için çizildi. Düzen, geliştiricilerin seçtiği iki masaüstü resminden esinlenir; hiçbir logo, film karakteri ya da hazır görsel kullanılmadı. Kartların bazı bölümleri Alp Ünlü'nün JARVIS V3 projesinden uyarlanmıştı
(PolyForm Noncommercial 1.0.0, bkz. `LISANS-JARVIS-V3.md`). Dünya haritası: Natural Earth, kamu malı.
Kendin için kullanabilir ve değiştirebilirsin; satamaz, ticari işte kullanamazsın. Birine verirsen bu lisansı ve aşağıdaki satırları da ver.
haba Claude!
Required Notice: Copyright Alp Ünlü (https://github.com/alpunlu12-commits/jarvis)
Required Notice: İlk mimari FatihMakes'in projesine dayanır, izniyle (https://github.com/FatihMakes).

## Mikrofon duymuyorsa

Windows'ta mikrofon düzeyi çok kısıksa Jarvis bunu söyler. "Mikrofonu yüzde 90 yap" yaz, düzelir. Jarvis düzeyi yüzde 40'ın altına indirmez. Ses akışı kesilirse mikrofonu kendisi yeniden açar.
