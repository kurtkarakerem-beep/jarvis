@echo off
cd /d "%~dp0"
set "EV=%USERPROFILE%\.jarvis"
if exist "%USERPROFILE%\.atlas\kurulum-tamam" set "EV=%USERPROFILE%\.atlas"
set "PY=%EV%\venv\Scripts"
if exist "%EV%\kitaplik-guncelle" goto kitaplik
if exist "%EV%\kurulum-tamam" goto basla
echo Ilk kurulum yapiliyor, birkac dakika surebilir...
if not exist "%PY%\python.exe" py -3.12 -m venv "%EV%\venv" || goto hata
"%PY%\python.exe" -m pip install -r requirements.txt || goto hata
"%PY%\python.exe" kurulum.py || goto hata
:basla
start "" "%PY%\pythonw.exe" main.py
exit /b 0
:kitaplik
echo Yeni surumun kitapliklari kuruluyor...
"%PY%\python.exe" -m pip install -r requirements.txt || goto hata
del "%EV%\kitaplik-guncelle"
goto basla
:hata
echo Kurulum tamamlanamadi. Python 3.12 ve internet baglantisini kontrol et.
pause
