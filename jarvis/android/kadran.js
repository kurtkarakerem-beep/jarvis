// Kadran: bilgisayardaki sahnenin telefon hâli. Ortada reaktör, çevresinde dokunulan bölümler.
'use strict';
const Kadran = (() => {
  const tuval = document.getElementById('kadran'), c = tuval.getContext('2d'), sakin = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let bolum = [], renk = { ana: '#2fa8ff', vurgu: '#4df3ee', yazi: '#e8f8ff', zemin: '#01050b' }, resim = null, eski = null, gecis = 1, etrafta = [];
  let duzey = 0, hedef = 0, guc = .15, enerji = .15, acik = new Set(), basili = -1, son = 0, t = 0, yer = { x: 0, y: 0, r: 1 };
  const TAU = Math.PI * 2;

  function halka(r, en, stil, a = 0, b = TAU) { c.lineWidth = en; c.strokeStyle = stil; c.beginPath(); c.arc(0, 0, r, a, b); c.stroke(); }
  function saydam(k, a) { c.globalAlpha = a; return k; }

  function yaylaYaz(soz, r, orta, boy, parlak) {        // alt yarıda ters dönmez
    c.save(); c.font = `${boy}px Bahnschrift, "Roboto Condensed", Roboto, sans-serif`; c.textAlign = 'center'; c.textBaseline = 'middle';
    const alt = Math.sin(orta) > .25, yon = alt ? -1 : 1, en = [...soz].map(h => c.measureText(h).width + .4), tam = en.reduce((a, b) => a + b, 0);
    let a = orta - yon * tam / 2 / r;
    c.fillStyle = parlak ? '#fff' : renk.yazi;
    [...soz].forEach((h, n) => { a += yon * en[n] / 2 / r; c.save(); c.rotate(a); c.translate(r, 0); c.rotate(alt ? -Math.PI / 2 : Math.PI / 2); c.fillText(h, 0, 0); c.restore(); a += yon * en[n] / 2 / r; });
    c.restore();
  }

  function kucukGosterge(x, y, r, soz, deger, oran) {
    c.save(); c.translate(x, y);
    c.globalAlpha = .85; c.fillStyle = renk.zemin; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.fill();
    c.globalAlpha = .35; halka(r, 1.2, renk.ana); c.globalAlpha = .5;
    for (let n = 0; n < 30; n++) { c.save(); c.rotate(n / 30 * TAU); c.fillStyle = renk.ana; c.fillRect(r - 5, -.5, 3, 1); c.restore(); }
    c.globalAlpha = 1; if (oran > 0) halka(r, 2.4, renk.vurgu, -Math.PI / 2, -Math.PI / 2 + TAU * Math.min(1, oran));
    c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillStyle = renk.yazi; c.font = `600 ${r * .5}px Bahnschrift, "Roboto Condensed", Roboto, sans-serif`; c.fillText(deger, 0, -r * .13);
    c.fillStyle = renk.yazi; c.globalAlpha = .75; c.font = `${Math.max(10, r * .31)}px Bahnschrift, "Roboto Condensed", Roboto, sans-serif`; c.fillText(soz, 0, r * .36); c.restore();
  }

  function ciz(an) {
    requestAnimationFrame(ciz);
    if (document.hidden || an - son < (sakin ? 500 : 33)) return;
    const dt = Math.min(.1, (an - son) / 1000); son = an; t += dt;
    duzey += (hedef - duzey) * .35; hedef *= .9; enerji += (guc - enerji) * .08; gecis = Math.min(1, gecis + dt / 1.6);
    const d = Math.min(2.5, devicePixelRatio || 1), w = tuval.clientWidth, h = tuval.clientHeight;
    if (!w || !h) return;
    if (tuval.width !== Math.round(w * d) || tuval.height !== Math.round(h * d)) { tuval.width = Math.round(w * d); tuval.height = Math.round(h * d); }
    c.setTransform(d, 0, 0, d, 0, 0); c.clearRect(0, 0, w, h);
    const R = Math.min(w * .475, h * .485), x = w / 2, y = h / 2; yer = { x, y, r: R };
    c.save(); c.translate(x, y);
    // devre yolları: kadrandan kenarlara
    c.lineWidth = 1.4; c.strokeStyle = renk.vurgu;
    for (const sx of [-1, 1]) for (const q of [-.72, -.3, .3, .72]) {
      const bx = sx * Math.sqrt(1 - q * q) * R * 1.01, by = q * R; c.globalAlpha = .5; c.beginPath(); c.moveTo(bx, by); c.lineTo(sx * R * 1.06, by + Math.sign(q) * R * .07); c.lineTo(sx * w, by + Math.sign(q) * R * .07); c.stroke();
    }
    c.globalAlpha = 1;
    const isik = c.createRadialGradient(0, 0, R * .3, 0, 0, R * 1.02); isik.addColorStop(0, renk.ana + '66'); isik.addColorStop(1, renk.ana + '00'); c.fillStyle = isik; c.beginPath(); c.arc(0, 0, R * 1.02, 0, TAU); c.fill();
    // dış çizgiler ve dönen yaylar
    for (let n = 0; n < 120; n++) { c.save(); c.rotate(n / 120 * TAU); c.fillStyle = saydam(renk.vurgu, n % 10 ? .45 : .95); c.fillRect(R * (n % 10 ? .975 : .96), -.7, R * (n % 10 ? .018 : .034), 1.4); c.restore(); }
    c.globalAlpha = .9; [[0, .9, .3], [2.1, .5, .3], [4, .7, .3]].forEach(([a, en, v]) => halka(R * .985, 2.4, renk.vurgu, a + t * v * (.4 + enerji), a + en + t * v * (.4 + enerji)));
    // bölümler
    const dis = R * .945, ic = R * .765, pay = TAU / Math.max(1, bolum.length);
    bolum.forEach((b, n) => {
      const orta = -Math.PI / 2 + n * pay, yanik = acik.has(b.ad) || n === basili; c.beginPath(); c.arc(0, 0, dis, orta - pay / 2 + .018, orta + pay / 2 - .018); c.arc(0, 0, ic, orta + pay / 2 - .022, orta - pay / 2 + .022, true); c.closePath();
      const g = c.createRadialGradient(0, 0, ic, 0, 0, dis); g.addColorStop(0, renk.ana + (yanik ? 'dd' : '66')); g.addColorStop(1, renk.ana + (yanik ? 'ff' : '99')); c.globalAlpha = 1; c.fillStyle = renk.zemin; c.fill(); c.fillStyle = g; c.fill();
      c.globalAlpha = .7; c.lineWidth = 1; c.strokeStyle = renk.vurgu; c.stroke(); c.globalAlpha = 1; yaylaYaz(b.soz, (dis + ic) / 2, orta, Math.max(10.5, R * .074), yanik);
    });
    // ses halkası
    const say = 44; c.fillStyle = renk.vurgu;
    for (let n = 0; n < say; n++) { c.save(); c.rotate(n / say * TAU + t * .1); const dalga = duzey * (.4 + .6 * Math.abs(Math.sin(n * 1.7 + t * 9))); c.globalAlpha = .5 + .5 * Math.max(enerji, dalga); c.fillRect(R * .70 - R * .03 * dalga, -R * .021, R * .045 * (1 + dalga), R * .042); c.restore(); }
    c.globalAlpha = .6; halka(R * .685, 1, renk.ana); halka(R * .755, 1, renk.ana); c.globalAlpha = 1;
    // reaktör; kuşak değişince ortadan yayılan ışık eskisini yenisine çevirir
    const r = R * .655, bas = (i) => i && i.complete && i.naturalWidth && c.drawImage(i, -r, -r, 2 * r, 2 * r);
    if (gecis < 1 && eski) {
      bas(eski); c.save(); c.beginPath(); c.arc(0, 0, r * gecis * 1.03, 0, TAU); c.clip(); c.fillStyle = renk.zemin; c.fill(); bas(resim); c.restore();
      c.globalAlpha = Math.sin(Math.PI * gecis); halka(r * gecis, 5, renk.vurgu); halka(r * gecis, 1.5, '#fff'); c.globalAlpha = 1;
    } else bas(resim);
    const p = Math.min(1, .35 + .35 * enerji + .6 * duzey + .05 * Math.sin(t * 2)), g = c.createRadialGradient(0, 0, 0, 0, 0, r * (.55 + .35 * p));
    g.addColorStop(0, '#ffffff'); g.addColorStop(.12, renk.yazi); g.addColorStop(.4, renk.vurgu + '88'); g.addColorStop(1, renk.ana + '00');
    c.globalAlpha = .25 + .6 * p; c.globalCompositeOperation = 'screen'; c.fillStyle = g; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.fill();
    c.globalCompositeOperation = 'source-over'; c.globalAlpha = 1; c.restore();
    const kr = Math.min(R * .17, 32), kose = [[kr + 6, kr + 4], [w - kr - 6, kr + 4], [kr + 6, h - kr - 4], [w - kr - 6, h - kr - 4]];
    if (Math.hypot(w / 2 - kose[0][0], h / 2 - kose[0][1]) > R + kr * .72) etrafta.forEach((e, n) => kucukGosterge(...kose[n], kr, ...e));
  }

  function nerede(e) {
    const b = tuval.getBoundingClientRect(), dx = e.clientX - b.left - yer.x, dy = e.clientY - b.top - yer.y, u = Math.hypot(dx, dy) / yer.r;
    if (u < .7) return 'orta';
    if (u > 1 || !bolum.length) return null;
    return Math.round((Math.atan2(dy, dx) + Math.PI / 2 + TAU) % TAU / (TAU / bolum.length)) % bolum.length;
  }
  let orta = () => {};
  tuval.onpointerdown = e => { const n = nerede(e); basili = typeof n === 'number' ? n : -1; };
  tuval.onpointerup = e => { const n = nerede(e); if (n === 'orta' && basili < 0) orta(); else if (typeof n === 'number' && n === basili) bolum[n].is(); basili = -1; };
  tuval.onpointercancel = () => basili = -1;
  requestAnimationFrame(ciz);
  return {
    kur(liste, ortaya) { bolum = liste; orta = ortaya; },
    giy(r, yol) { const yeni = new Image(); yeni.src = yol; yeni.onload = () => { if (resim && resim.src !== yeni.src) { eski = resim; gecis = 0; } resim = yeni; renk = r; }; },
    ses(x) { hedef = Math.max(hedef, Math.min(1, x)); },
    guc(x) { guc = x; },
    yak(ad, on) { on ? acik.add(ad) : acik.delete(ad); },
    cevre(l) { etrafta = l; }
  };
})();
