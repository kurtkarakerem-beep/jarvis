// Uygulama kurmadan, tarayıcıda çalışırken telefonun köprüsü. Uygulamada gerçek köprü vardır, bu dosya bir şey yapmaz.
'use strict';
window.Telefon = window.Telefon || (() => {
  // Yapay zekânın istediği sayfayı tarayıcı kendiliğinden açtırmaz: o zaman sohbete düğmesi konur
  const dugme = (soz, is) => { const b = document.createElement('button'); b.textContent = soz; b.className = 'dolu'; b.style.cssText = 'display:block;width:100%;margin-bottom:9px'; b.onclick = is; const l = document.querySelector('#sohbet'); l.append(b); l.scrollTop = l.scrollHeight; return 'dokun'; };
  const ac = a => { const w = window.open(a, '_blank'); if (w) w.opener = null; return !!w; };
  const gonder = m => navigator.share ? navigator.share({ text: m }).catch(() => {}) : ac('https://wa.me/?text=' + encodeURIComponent(m));
  let pil = null; if (navigator.getBattery) navigator.getBattery().then(b => pil = b).catch(() => {});
  const bos = () => {}, hayir = () => false;
  const iphone = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
  // Konuşurken ekran kararırsa tarayıcı mikrofonu keser: açık tut
  let acik = false, kilit = null;
  const uyanik = async () => { try { if (acik && !kilit && navigator.wakeLock) { const k = kilit = await navigator.wakeLock.request('screen'); k.onrelease = () => { if (kilit === k) kilit = null; }; if (!acik) k.release(); } else if (!acik && kilit) { kilit.release(); kilit = null; } } catch { kilit = null; } };
  document.addEventListener('visibilitychange', () => { if (!document.hidden) uyanik(); });
  return {
    tarayici: true, iphone, simgeden: navigator.standalone === true || matchMedia('(display-mode: standalone)').matches,
    anahtar() { try { return localStorage.anahtar || ''; } catch { return ''; } },
    anahtarYaz(k) { try { localStorage.anahtar = k; return true; } catch { return false; } },
    pano: async () => { try { return (await navigator.clipboard.readText()).trim(); } catch { return ''; } },
    adresAc(a) {
      const m = /^geo:0,0\?q=(.*)$/.exec(a), p = /^market:\/\/search\?q=(.*)$/.exec(a); a = m ? 'https://www.google.com/maps/search/?api=1&query=' + m[1] : p ? (iphone ? 'https://www.google.com/search?q=App+Store+' : 'https://play.google.com/store/search?q=') + p[1] : a;
      return /^https?:/.test(a) && (ac(a) || dugme('Aç: ' + new URL(a).hostname, () => ac(a)));
    },
    ara(n) { n = n.replace(/[^0-9+*#]/g, ''); return !!n && dugme('Ara: ' + n, () => { location.href = 'tel:' + encodeURIComponent(n); }); },
    mesaj: m => navigator.userActivation && navigator.userActivation.isActive ? (gonder(m), true) : dugme('Mesajı gönder', () => gonder(m)),
    durum: () => JSON.stringify({ pil: pil ? Math.round(pil.level * 100) : 0, sarj: !!pil && pil.charging, model: 'tarayıcı' }),
    titre: ms => { if (navigator.vibrate) navigator.vibrate(ms); },
    gelenAl: hayir, uygulamalar: () => '[]', uygulamaAc: hayir, alarm: hayir, sayac: hayir, fener: hayir, ses: hayir, muzik: bos, izle: bos, hoparlor(a) { acik = a; uyanik(); },
    pcVar: hayir, pcKaydet: hayir, pcSil: bos, pcIste: bos, guncelBak: bos, guncelle: bos, bildirimIzni: bos
  };
})();
