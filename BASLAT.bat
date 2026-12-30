@echo off
title Jarvis
cd /d "%~dp0"
set "SYS=%SystemRoot%\System32"
if not exist "main.py" goto zip
set "EV=%USERPROFILE%\.jarvis"
if exist "%USERPROFILE%\.atlas\kurulum-tamam" set "EV=%USERPROFILE%\.atlas"
set "PY=%EV%\venv\Scripts"
set "KENDI=%EV%\python"
if exist "%EV%\kitaplik-guncelle" goto kitaplik
if exist "%EV%\kurulum-tamam" goto basla
if /i "%PROCESSOR_ARCHITECTURE%%PROCESSOR_ARCHITEW6432%"=="x86" goto eski
echo.
echo   JARVIS ILK KURULUM
echo   Her sey kendiliginden iner. Yaklasik 1 GB, internet hizina gore 5-20 dakika.
echo   Bu pencereyi kapatma. Bir daha kurulum yapilmayacak.
echo.
if not exist "%EV%" mkdir "%EV%"
"%PY%\python.exe" -m pip --version >nul 2>nul && goto kitaplar
if exist "%KENDI%\python.exe" goto ortam
echo [1/3] Python indiriliyor...
"%SYS%\curl.exe" -fL --retry 3 --connect-timeout 20 -# -o "%EV%\python.zip" "https://api.nuget.org/v3-flatcontainer/python/3.12.10/python.3.12.10.nupkg" || goto internet
"%SYS%\certutil.exe" -hashfile "%EV%\python.zip" SHA512 | "%SYS%\findstr.exe" /i /c:"bbda4dcf688a94211b62d50968a91b38f305d0b8d1ecd90269f74a86f8a0a4fcebb7ca162a0753a47691eb3df0c964009bd3d8194c6fd19afae8d5fd01e1cc0f" >nul || goto bozuk
if exist "%EV%\python-yeni" rmdir /s /q "%EV%\python-yeni"
mkdir "%EV%\python-yeni"
"%SYS%\tar.exe" -xf "%EV%\python.zip" -C "%EV%\python-yeni" tools || goto hata
move "%EV%\python-yeni\tools" "%KENDI%" >nul || goto hata
rmdir "%EV%\python-yeni"
del "%EV%\python.zip"
:ortam
"%KENDI%\python.exe" -m venv --clear "%EV%\venv" || goto hata
:kitaplar
echo [2/3] Kitapliklar kuruluyor...
"%PY%\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto internet
echo [3/3] Ses ve el tanima modelleri indiriliyor...
"%PY%\python.exe" kurulum.py || goto internet
echo.
echo   Hazir. Jarvis aciliyor. Bundan sonra masaustundeki Jarvis simgesine tikla.
:basla
start "" "%PY%\pythonw.exe" main.py
exit /b 0
:kitaplik
echo Yeni surumun kitapliklari kuruluyor...
"%PY%\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto internet
del "%EV%\kitaplik-guncelle"
goto basla
:zip
echo.
echo   Once zip dosyasini cikar: zip'e sag tikla, "Tumunu ayikla" de.
echo   Sonra cikan klasordeki BASLAT dosyasina cift tikla.
goto bekle
:eski
echo   Jarvis 64 bit Windows 10 ya da 11 ister.
goto bekle
:bozuk
del "%EV%\python.zip"
echo   Inen Python dosyasi dogrulanamadi, kurmadim. BASLAT'i yeniden ac.
goto bekle
:internet
echo.
echo   Indirme yarim kaldi. Internetini ve bos disk alanini (3 GB) denetle,
echo   sonra BASLAT'i yeniden ac. Kaldigi yerden devam eder.
goto bekle
:hata
echo.
echo   Kurulum tamamlanamadi. BASLAT'i yeniden ac. Yine olmazsa bu pencerenin fotografini bize gonder.
:bekle
echo.
pause
exit /b 1
