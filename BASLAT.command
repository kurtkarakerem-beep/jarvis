#!/bin/bash
# Jarvis'i Mac'te kurar ve açar. Apple çipli (M1 ve sonrası) Mac, macOS 14 gerekir. Python'u kendisi getirir.
cd "$(dirname "$0")" || exit 1
EV="$HOME/.jarvis"
PY="$EV/venv/bin/python"
dur() { echo "$1"; read -r -p "Kapatmak için Enter'a bas."; exit 1; }
[ "$(uname -m)" = "arm64" ] || dur "Bu sürüm yalnız Apple çipli (M1 ve sonrası) Mac'lerde çalışır."
[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ] || dur "macOS 14 ya da yenisi gerekiyor."
if [ ! -f "$EV/kurulum-tamam" ]; then
  echo "İlk kurulum: her şey kendiliğinden iner, yaklaşık 1 GB. Bu pencereyi kapatma."
  mkdir -p "$EV"
  if ! "$PY" -m pip --version >/dev/null 2>&1; then
    if [ ! -x "$EV/python/bin/python3.12" ]; then
      echo "[1/3] Python indiriliyor..."
      curl -fL --retry 3 --connect-timeout 20 -# -o "$EV/python.tar.gz" "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-aarch64-apple-darwin-install_only_stripped.tar.gz" || dur "Python inmedi. İnternetini denetleyip yeniden aç."
      echo "608715a9847420a9928bdf8d2fb8138b85fdd688880a5f957c25513160597255  $EV/python.tar.gz" | shasum -a 256 -c - >/dev/null || { rm "$EV/python.tar.gz"; dur "İnen Python doğrulanamadı, kurmadım. Yeniden aç."; }
      rm -rf "$EV/python-yeni" && mkdir "$EV/python-yeni" && tar -xzf "$EV/python.tar.gz" -C "$EV/python-yeni" && mv "$EV/python-yeni/python" "$EV/python" || dur "Python açılamadı."
      rmdir "$EV/python-yeni"; rm "$EV/python.tar.gz"
    fi
    "$EV/python/bin/python3.12" -m venv --clear "$EV/venv" || dur "Python ortamı kurulamadı."
  fi
  echo "[2/3] Kitaplıklar kuruluyor..."
  "$PY" -m pip install -r requirements-mac.txt || dur "Kitaplıklar kurulamadı. İnternet bağlantını denetle."
  echo "[3/3] Ses ve el tanıma modelleri indiriliyor..."
  "$PY" kurulum.py || dur "Kurulum tamamlanamadı."
elif [ -f "$EV/kitaplik-guncelle" ]; then
  echo "Yeni sürümün kitaplıkları kuruluyor..."
  "$PY" -m pip install -r requirements-mac.txt || dur "Kitaplıklar kurulamadı."
  rm "$EV/kitaplik-guncelle"
fi
open "$HOME/Applications/Jarvis.app" || dur "Jarvis açılamadı."
