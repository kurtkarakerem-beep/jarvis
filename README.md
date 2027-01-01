# Jarvis

Türkçe konuşan yardımcın. Ücretsiz, reklamsız ve kodu açık.

## Telefon için Jarvis

[<img src="docs/dugme-telefon.png" alt="Telefon için Jarvis" width="380">](https://kurtkarakerem-beep.github.io/jarvis/#telefon)

Düğmeye telefonundan dokun: Android'de uygulama hemen iner, sayfa kurulumu adım adım gösterir. iPhone'da Safari'de açılır, ana ekrana simgesi eklenir. **Bilgisayar ve kablo gerekmez.** Bilgisayardan bakıyorsan telefonunun kamerasını bu koda tut:

<img src="docs/kod.png" alt="Telefon için kurulum QR kodu" width="170">

## Bilgisayar için Jarvis

[<img src="docs/dugme-bilgisayar.png" alt="Bilgisayar için Jarvis" width="380">](https://github.com/kurtkarakerem-beep/jarvis/releases/latest/download/jarvis-bilgisayar.zip)

Windows 10 ve 11. Zip'i ayıkla, `BASLAT` dosyasına çift tıkla. Ayrıntısı [Kurulum](#kurulum) bölümünde.

---

**Geliştiriciler:** Kerem Kurtkara ve Bora Çarkçı. Kod Claude Code ile yazıldı.
**Sürüm:** 1.0.6, 01.01.2027

## Neler yapar

- Konuşarak ya da yazarak uygulama, pencere, ses, dosya ve internet işlerini yapar.
- İzin verirsen ekranını görür, fareyi ve klavyeyi kullanıp işi bitirir.
- Elini kamerayla izler: pencere taşırsın, hologram parçalarına ayırırsın.
- Kendi Android uygulaması var, bilgisayarsız ve tek başına çalışır. iPhone'da aynı Jarvis tarayıcıda açılır.
- Türkçe başlar; bilgisayarda ilk açılışta 110'dan çok dilden birini seçersin.
- Seninle video izler, bitince yorumunu söyler.
- Kabloyla bağlı Android telefonu yönetir. Telefonun tarayıcısından da konuşabilirsin.
- Yüzünü takip eder, istersen sen kalkınca ya da tanımadığı bir yüz görünce ekranı kilitler, dönünce açar.
- Londra, Finlandiya, Singapur, Yeni Zelanda ve İzlanda'nın herkese açık kameralarını gösterir; Türkiye'de il adını söyleyince belediyenin canlı yayınını, yoksa aramayı tarayıcıda açar.

## Kurulum

Bilgisayar için:

Windows 10 ya da 11 (64 bit) yeter. Python ya da başka bir şey kurman gerekmez, `BASLAT` hepsini kendisi getirir.

1. Yukarıdaki **Bilgisayar için Jarvis** düğmesiyle zip'i indir. Zip'e sağ tıkla, **Tümünü ayıkla** de.
2. `BASLAT.bat` dosyasına çift tıkla. Windows "bilinmeyen yayımcı" diye sorarsa **Ek bilgi > Yine de çalıştır** de. İlk açılışta yaklaşık 1 GB iner, internet hızına göre 5-20 dakika sürer; diskte 3 GB boş yer olsun. Kurulum masaüstüne Jarvis simgesini koyar, sonra onunla açarsın.
3. Jarvis dilini, adını ve sana ne demesini istediğini sorar. Sonra izinler ekranında istediklerini seç.

Hazır komutlar anahtarsız çalışır. Sohbet ve canlı konuşma için herkes kendi ücretsiz Gemini anahtarını [Google AI Studio](https://aistudio.google.com/apikey)'dan alıp **Ayarlar**'a yapıştırır. Türkçe dışındaki dillerde komutları da Gemini anlar, bu yüzden anahtar gerekir. Anahtar o bilgisayarda şifreli saklanır.

## Mac (deneme sürümü)

Apple çipli (M1 ve sonrası) Mac ve macOS 14 yeter, Python'u kendisi getirir. Gerçek bir Mac'te henüz denenmedi.

1. Klasörü aç, `BASLAT.command` dosyasına çift tıkla. Mac engellerse Sistem Ayarları, Gizlilik ve Güvenlik bölümünde "Yine de Aç"a bas.
2. Kurulum bitince Jarvis, Uygulamalar klasörüne ve masaüstüne gelir.
3. İzinleri sorunca ver: Mikrofon, Kamera, Ekran Kaydı, Erişilebilirlik. Ekran Kaydı'ndan sonra Jarvis'i yeniden aç.

Mac'te henüz olmayanlar: pencere taşıma ve düğmeye adıyla basma, oyun oynama ve Paint'te çizim, USB ile telefon, Bluetooth radarı, yüz kilidi, parlaklık.

## Bilgisayarıma ne yapar, ne yapmaz

- Kendi kendine istek üretmez. Yaptığı işi ekranda yazar, "dur" deyince durur.
- Para göndermez, şifre girmez, silmeden önce sorar.
- Canlı konuşurken sesin, izin verdiysen ekranın ve kameran yanıt için Google Gemini'ye gider. Ücretsiz Gemini kullanımında Google bu içeriği inceleyebilir.
- Yüz bilgin, notların ve anahtarın bilgisayarından çıkmaz.
- Yüz kilidi bir kolaylıktır, Windows şifrenin yerine geçmez: düz bir kamerayı iyi bir fotoğraf kandırabilir.
- Reklam ve ücretli yükseltme yoktur, olmayacak.

## Lisans ve kaynaklar

[PolyForm Noncommercial 1.0.0](LICENSE.md): ticari olmayan her amaçla kullanabilir, değiştirebilir ve paylaşabilirsin; satamazsın. Bazı bölümler Alp Ünlü'nün [JARVIS V3](https://github.com/alpunlu12-commits/jarvis) projesinden aynı lisansla uyarlandı ([bildirim](LISANS-JARVIS-V3.md)).

Kullanılan her şeyin listesi uygulamada **Diğer > Hakkında** bölümündedir. Ekran ve hologramlar kodla çizilir, arka ses kodla üretilir; hazır resim ya da müzik yoktur.

Bu bir hayran projesidir, Marvel ile bağı yoktur. Filmlerden ses ya da görsel kullanılmadı.
