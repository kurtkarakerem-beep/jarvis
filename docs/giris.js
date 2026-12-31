// Kurulum sayfası: hangi cihazda açıldıysa onun yolunu gösterir. QR koddan ya da davetten gelen Android telefonda indirme kendiliğinden başlar.
'use strict';
{
  const $ = s => document.querySelector(s), ad = navigator.userAgent;
  const android = /Android/i.test(ad), iphone = /iPhone|iPad|iPod/.test(ad) || (/Macintosh/.test(ad) && navigator.maxTouchPoints > 1);
  if (iphone) { $('#android').hidden = true; $('#kurmadan').hidden = true; $('#iphone').hidden = false; }
  if (!android && !iphone) { $('#kod').hidden = false; $('#kurmadan').textContent = 'Tarayıcıda dene'; $('#indir').classList.add('ikinci'); $('#indir').textContent = 'Dosyayı buraya indir'; }
  const basladi = () => { $('#iniyor').hidden = false; };
  $('#indir').addEventListener('click', basladi);
  let once = false; try { once = !!sessionStorage.indi; } catch {}
  if (android && location.hash === '#telefon' && !once) { try { sessionStorage.indi = 1; } catch {} basladi(); setTimeout(() => { location.href = $('#indir').href; }, 900); }
}
