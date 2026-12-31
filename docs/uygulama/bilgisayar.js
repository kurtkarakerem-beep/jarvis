// Evdeki bilgisayarda açık olan Jarvis'e bağlanma: QR kod bir kez okutulur, sonra iş verilir, fare yönetilir.
'use strict';
const PC = (() => {
  let sira = 0, no = null, dinliyor = false, durum = '', akis = null, saat = 0;
  const cevap = new Map(), bekleyen = new Set(), bekle = ms => new Promise(r => setTimeout(r, ms));
  window.pcCevap = (n, kod, b64) => { const f = cevap.get(n); if (!f) return; cevap.delete(n); let v = {}; try { v = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(b64), h => h.charCodeAt(0)))); } catch {} f([kod, v]); };
  async function iste(yol, govde) {
    const n = ++sira, [kod, v] = await new Promise(r => { cevap.set(n, r); T.pcIste(n, yol, govde ? JSON.stringify(govde) : ''); });
    if (kod === 403) { yaz('Kod değişmiş. “Yeni kod okut”a bas.'); throw new Error('Bilgisayarın kodu değişmiş, QR kodu yeniden okutulmalı.'); }
    if (kod !== 200) throw new Error(kod ? v.hata || 'Bilgisayar kabul etmedi.' : 'Bilgisayara ulaşılamadı. Jarvis bilgisayarda açık, telefon aynı Wi-Fi’da olmalı.'); return v;
  }
  function yaz(s) { durum = s; $('#pcdurum').textContent = s; Kadran.yak('bilgisayar', s.startsWith('Bağlı')); }
  function satirPc(kim, m) { const p = document.createElement('p'), b = document.createElement('b'); p.className = kim === 'sen' ? 'sen' : 'o'; b.textContent = kim === 'sen' ? 'Sen' : 'Bilgisayar'; p.append(b, m); const l = $('#pcsoz'); l.append(p); while (l.children.length > 40) l.firstChild.remove(); l.scrollTop = l.scrollHeight; }
  async function dinle() {
    if (dinliyor) return; dinliyor = true;
    while (T.pcVar() && (!document.hidden || bekleyen.size)) {
      try { const v = await iste('/api/olaylar?no=' + (no ?? 'son')), ilk = no === null, l = v.olaylar || []; no = v.no ?? (l.length ? l.at(-1).no : no ?? 0); yaz('Bağlı: ' + (v.ad || 'Jarvis') + ' bilgisayarda açık');
        if (!ilk) for (const o of l) if (o.metin) { satirPc(o.kim, o.metin); if (o.kim !== 'sen') bekleyen.forEach(f => f(o.kim, o.metin)); }
      } catch (h) { if (/kodu/.test(h.message)) break; no = null; yaz('Bilgisayara ulaşılamıyor. Jarvis bilgisayarda açık mı, telefon aynı Wi-Fi’da mı?'); await bekle(4000); }
    }
    dinliyor = false;
  }
  document.addEventListener('visibilitychange', () => { if (!document.hidden) dinle(); });

  async function yaptir(istek) {                          // Gemini'nin aracı: işi verir, bilgisayardaki Jarvis'in cevabını bekler
    if (!T.pcVar()) return 'Olmadı: bilgisayar bağlı değil. Kullanıcı kadrandaki “Bilgisayar”a dokunup bilgisayardaki QR kodu okutmalı.';
    dinle(); for (let i = 0; i < 20 && no === null; i++) await bekle(150);
    let bitir; const soz = new Promise(r => bitir = r), dinleyen = (kim, m) => { if (kim === 'asistan' || /onay|kilitli|Şifre/.test(m)) bitir(m); }; bekleyen.add(dinleyen);
    try { await iste('/api/komut', { metin: istek }); return 'Bilgisayardaki Jarvis’in cevabı: ' + await Promise.race([soz, bekle(30000).then(() => 'iş verildi, sonucu henüz gelmedi.')]); } finally { bekleyen.delete(dinleyen); }
  }

  // -- QR okuyucu
  async function tara(anahtar) {
    if (kamera) kameraKapat(); $('#pc').hidden = true; $('#tara').hidden = false; $('#tarabas').textContent = anahtar === true ? 'Anahtarı al' : 'Bilgisayara bağlan'; $('#taranot').textContent = anahtar === true ? 'Bilgisayardaki Jarvis’te “Telefona kur”a, sonra “Anahtar kodunu göster”e bas. Çıkan kodu çerçeveye al.' : 'Bilgisayardaki Jarvis’te üstteki “Telefon”a bas, çıkan kodu çerçeveye al.';
    try { akis = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } } }); } catch { $('#taranot').textContent = 'Kameraya izin vermeden kodu okuyamam.'; return; }
    if ($('#tara').hidden) return dur(); const v = $('#taragoz'), t = document.createElement('canvas'), c = t.getContext('2d', { willReadFrequently: true }); v.srcObject = akis; t.width = t.height = 560;
    const bak = () => { if (!akis) return; if (v.videoWidth) { const k = Math.min(v.videoWidth, v.videoHeight); c.drawImage(v, (v.videoWidth - k) / 2, (v.videoHeight - k) / 2, k, k, 0, 0, 560, 560); const d = c.getImageData(0, 0, 560, 560).data, g = new Uint8Array(313600); for (let i = 0; i < g.length; i++) g[i] = d[4 * i] * .3 + d[4 * i + 1] * .59 + d[4 * i + 2] * .11;
        const z = karekod(g, 560, 560); if (z && okundu(z)) return; } saat = setTimeout(bak, 140); }; bak();
  }
  function okundu(z) {
    const a = /^jarvis-anahtar:([\w.-]{20,200})$/.exec(z);
    if (a) { const x = T.anahtarYaz(a[1]); T.titre(60); dur(); $('#tara').hidden = true; anahtarGeldi(x); return true; }
    if (!T.pcKaydet(z)) { $('#taranot').textContent = 'Bu, Jarvis’in kodu değil. Bilgisayardaki Jarvis’te “Telefon”a bas ve o kodu okut.'; return false; }
    T.titre(60); dur(); $('#tara').hidden = true; no = null; yaz('Bağlanıyorum…'); $('#pc').hidden = false; dinle(); return true;
  }
  function dur() { clearTimeout(saat); if (akis) akis.getTracks().forEach(t => t.stop()); akis = null; $('#taragoz').srcObject = null; }
  function kapat() { if (!$('#tara').hidden) { dur(); $('#tara').hidden = true; return true; } if (!$('#pc').hidden) { $('#pc').hidden = true; return true; } return false; }
  function ac() { if (!T.pcVar()) return tara(); $('#pc').hidden = false; dinle(); }
  async function komut(m) { satirPc('sen', m); try { await iste('/api/komut', { metin: m }); } catch (h) { satirPc('o', h.message); } }

  $('#taravaz').onclick = $('#pckapat').onclick = kapat; $('#pcyeni').onclick = () => tara(); $('#anahtarqr').onclick = () => tara(true);
  $('#pckes').onclick = () => { T.pcSil(); no = null; yaz(''); $('#pcsoz').textContent = ''; $('#pc').hidden = true; };
  $('#pcyaz').onsubmit = e => { e.preventDefault(); const m = $('#pcyazi').value.trim(); $('#pcyazi').value = ''; if (m) komut(m); };
  document.querySelectorAll('#pc [data-y]').forEach(b => b.onclick = () => komut(b.dataset.y));

  // -- fare: tek parmak taşır, iki parmak kaydırır, dokunma tıklar, basılı tutma sağ tıktır
  const pad = $('#pcpad'), parmak = new Map(); let bx = 0, by = 0, yolda = false, yol = 0, basla = 0, cift = false;
  async function it() { if (yolda) return; yolda = true; while (Math.abs(bx) + Math.abs(by) >= 1) { const v = { eylem: cift ? 'kaydir' : 'oynat', x: bx, y: by }; bx = by = 0; try { await iste('/api/fare', v); } catch { break; } } yolda = false; }
  pad.onpointerdown = e => { pad.setPointerCapture(e.pointerId); if (!parmak.size) { yol = 0; basla = Date.now(); cift = false; } parmak.set(e.pointerId, [e.clientX, e.clientY]); if (parmak.size > 1) cift = true; };
  pad.onpointermove = e => { const p = parmak.get(e.pointerId); if (!p) return; const dx = e.clientX - p[0], dy = e.clientY - p[1]; parmak.set(e.pointerId, [e.clientX, e.clientY]); yol += Math.abs(dx) + Math.abs(dy); if (yol > 6) { bx += dx * (cift ? .5 : 1.8); by += dy * (cift ? .5 : 1.8); it(); } };
  pad.onpointerup = pad.onpointercancel = e => { parmak.delete(e.pointerId); if (!parmak.size && yol <= 6 && !cift && e.type === 'pointerup') iste('/api/fare', { eylem: Date.now() - basla > 500 ? 'sag' : 'tikla' }).catch(h => yaz(h.message)); };
  return { ac, kapat, yaptir, okundu };
})();
if (T.pcVar()) setTimeout(() => PC.kapat() || document.dispatchEvent(new Event('visibilitychange')), 300);
