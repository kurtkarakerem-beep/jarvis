#!/bin/bash
# Jarvis'i Mac'te kurar ve açar. Apple çipli (M1 ve sonrası) Mac, macOS 14 ve Python 3.12 gerekir.
cd "$(dirname "$0")" || exit 1
EV="$HOME/.jarvis"
PY="$EV/venv/bin/python"
dur() { echo "$1"; read -r -p "Kapatmak için Enter'a bas."; exit 1; }
[ "$(uname -m)" = "arm64" ] || dur "Bu sürüm yalnız Apple çipli (M1 ve sonrası) Mac'lerde çalışır."
[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ] || dur "macOS 14 ya da yenisi gerekiyor."
if [ ! -f "$EV/kurulum-tamam" ]; then
  command -v python3.12 >/dev/null || dur "Önce python.org adresinden Python 3.12 kur, sonra bunu yeniden aç."
  echo "İlk kurulum yapılıyor, birkaç dakika sürebilir..."
  [ -x "$PY" ] || python3.12 -m venv "$EV/venv" || dur "Python ortamı kurulamadı."
  "$PY" -m pip install -r requirements-mac.txt || dur "Kitaplıklar kurulamadı. İnternet bağlantını denetle."
  "$PY" kurulum.py || dur "Kurulum tamamlanamadı."
elif [ -f "$EV/kitaplik-guncelle" ]; then
  echo "Yeni sürümün kitaplıkları kuruluyor..."
  "$PY" -m pip install -r requirements-mac.txt || dur "Kitaplıklar kurulamadı."
  rm "$EV/kitaplik-guncelle"
fi
open "$HOME/Applications/Jarvis.app" || dur "Jarvis açılamadı."
