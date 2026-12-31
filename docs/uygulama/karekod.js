// QR okuyucu. Görüntü telefondan çıkmaz: kod burada çözülür. karekod(gri, en, boy) -> söz ya da null
'use strict';
const karekod = (() => {
  const TOPLAM = [26, 44, 70, 100, 134, 172, 196, 242, 292, 346];
  const DUZELT = { L: [7, 10, 15, 20, 26, 18, 20, 24, 30, 18], M: [10, 16, 26, 18, 24, 16, 18, 22, 22, 26], Q: [13, 22, 18, 26, 18, 24, 18, 22, 20, 24], H: [17, 28, 22, 16, 22, 28, 26, 26, 24, 28] };
  const BLOK = { L: [1, 1, 1, 1, 1, 2, 2, 2, 2, 4], M: [1, 1, 1, 2, 2, 4, 4, 4, 5, 5], Q: [1, 1, 2, 2, 4, 4, 6, 6, 8, 8], H: [1, 1, 2, 4, 4, 4, 5, 6, 8, 8] };
  const HIZA = [[], [6, 18], [6, 22], [6, 26], [6, 30], [6, 34], [6, 22, 38], [6, 24, 42], [6, 26, 46], [6, 28, 50]];
  const MASKE = [(r, c) => (r + c) % 2, r => r % 2, (r, c) => c % 3, (r, c) => (r + c) % 3, (r, c) => ((r >> 1) + (c / 3 | 0)) % 2, (r, c) => r * c % 2 + r * c % 3, (r, c) => (r * c % 2 + r * c % 3) % 2, (r, c) => ((r + c) % 2 + r * c % 3) % 2];

  // GF(256)
  const us = new Uint8Array(512), lg = new Uint8Array(256); for (let i = 0, x = 1; i < 255; i++) { us[i] = us[i + 255] = x; lg[x] = i; x = x << 1 ^ (x > 127 ? 0x11d : 0); }
  const carp = (a, b) => a && b ? us[lg[a] + lg[b]] : 0, ters = a => us[255 - lg[a]];
  const deger = (p, x) => p.reduceRight((t, k) => carp(t, x) ^ k, 0);        // p[0] sabit terim
  function onar(b, e) {                                                   // Reed-Solomon; olmazsa null
    const n = b.length, s = []; let hata = 0; for (let i = 0; i < e; i++) { let t = 0; for (const k of b) t = carp(t, us[i]) ^ k; s.push(t); hata |= t; }
    if (!hata) return b;
    let C = [1], B = [1], L = 0, m = 1, d0 = 1;
    for (let i = 0; i < e; i++) {
      let d = s[i]; for (let j = 1; j <= L; j++) d ^= carp(C[j] || 0, s[i - j]);
      if (!d) { m++; continue; }
      const eski = C.slice(), k = carp(d, ters(d0)); while (C.length < B.length + m) C.push(0); B.forEach((v, j) => C[j + m] ^= carp(k, v));
      if (2 * L <= i) { L = i + 1 - L; B = eski; d0 = d; m = 1; } else m++;
    }
    if (2 * L > e) return null;
    const om = Array.from({ length: e }, (_, i) => { let t = 0; for (let j = 0; j <= Math.min(i, L); j++) t ^= carp(C[j] || 0, s[i - j]); return t; }), out = b.slice(); let bulunan = 0;
    for (let i = 0; i < n; i++) {
      const X = us[i % 255], Xi = us[(255 - i % 255) % 255]; if (deger(C, Xi)) continue;
      let alt = 0; for (let j = 1; j < C.length; j += 2) alt ^= carp(C[j], us[lg[Xi] * (j - 1) % 255]);
      if (!alt) return null; out[n - 1 - i] ^= carp(X, carp(deger(om, Xi), ters(alt))); bulunan++;
    }
    return bulunan === L ? out : null;
  }

  function siyahBeyaz(g, w, h) {                                          // çevresinin ortalamasından koyu olan siyahtır
    const t = new Float64Array((w + 1) * (h + 1)), s = new Uint8Array(w * h), R = Math.max(8, Math.min(w, h) >> 4);
    for (let y = 0; y < h; y++) { let sat = 0; for (let x = 0; x < w; x++) { sat += g[y * w + x]; t[(y + 1) * (w + 1) + x + 1] = t[y * (w + 1) + x + 1] + sat; } }
    for (let y = 0; y < h; y++) { const a = Math.max(0, y - R), b = Math.min(h, y + R + 1); for (let x = 0; x < w; x++) { const c = Math.max(0, x - R), d = Math.min(w, x + R + 1);
      const ort = (t[b * (w + 1) + d] - t[a * (w + 1) + d] - t[b * (w + 1) + c] + t[a * (w + 1) + c]) / ((b - a) * (d - c)); s[y * w + x] = g[y * w + x] < ort - 5 ? 1 : 0; } }
    return s;
  }

  const oran = (r, pay) => { const m = (r[0] + r[1] + r[2] + r[3] + r[4]) / 7; return m >= 1 && Math.abs(r[0] - m) < m * pay && Math.abs(r[1] - m) < m * pay && Math.abs(r[3] - m) < m * pay && Math.abs(r[4] - m) < m * pay && Math.abs(r[2] - 3 * m) < 3 * m * pay; };
  function capraz(s, w, h, x, y, dx, dy, en) {                                // noktadan iki yana sayar -> [merkez kayması, modül]
    const r = [0, 0, 0, 0, 0], al = (a, b) => a >= 0 && b >= 0 && a < w && b < h ? s[b * w + a] : -1; if (al(x, y) !== 1) return null;
    let i = 0; const git = (yon, renk, k) => { while (al(x + dx * i, y + dy * i) === renk && r[k] <= en) { r[k]++; i += yon; } };
    git(-1, 1, 2); git(-1, 0, 1); git(-1, 1, 0); const geri = r[2]; i = 1; git(1, 1, 2); git(1, 0, 3); git(1, 1, 4);
    return oran(r, .6) ? [(r[2] - 1) / 2 - (geri - 1), (r[0] + r[1] + r[2] + r[3] + r[4]) / 7] : null;
  }
  function gozler(s, w, h) {
    const l = [];
    for (let y = 1; y < h; y += 2) {
      let r = [0, 0, 0, 0, 0], renk = 0, x0 = 0;
      const bak = x => { if (renk || !oran(r, .5)) return;
        const mx = Math.round(x - r[4] - r[3] - r[2] / 2 - .5), sinir = r[2] * 2, d = capraz(s, w, h, mx, y, 0, 1, sinir); if (!d) return;
        const cy = y + d[0], ya = capraz(s, w, h, mx, Math.round(cy), 1, 0, sinir); if (!ya) return;
        const cx = mx + ya[0], m = (d[1] + ya[1]) / 2, e = l.find(e => Math.hypot(e.x - cx, e.y - cy) < e.m * 3); if (e) { e.x = (e.x * e.n + cx) / (e.n + 1); e.y = (e.y * e.n + cy) / (e.n + 1); e.m = (e.m * e.n + m) / (e.n + 1); e.n++; } else l.push({ x: cx, y: cy, m, n: 1 }); };
      for (let x = 0; x < w; x++) { const k = s[y * w + x]; if (k !== renk) { renk = k; if (!k) bak(x); r = [r[1], r[2], r[3], r[4], 0]; } r[4]++; }
      renk = 0; bak(w);
    }
    return l.filter(e => e.n > 1).sort((a, b) => b.n - a.n).slice(0, 8);
  }

  function donusum(k, h) {                                                  // dört nokta -> perspektif
    const A = []; k.forEach(([u, v], i) => { const [x, y] = h[i]; A.push([u, v, 1, 0, 0, 0, -u * x, -v * x, x], [0, 0, 0, u, v, 1, -u * y, -v * y, y]); });
    for (let i = 0; i < 8; i++) { let p = i; for (let j = i; j < 8; j++) if (Math.abs(A[j][i]) > Math.abs(A[p][i])) p = j; [A[i], A[p]] = [A[p], A[i]]; if (Math.abs(A[i][i]) < 1e-9) return null;
      for (let j = 0; j < 8; j++) if (j !== i) { const f = A[j][i] / A[i][i]; for (let c = i; c < 9; c++) A[j][c] -= f * A[i][c]; } }
    const q = A.map((r, i) => r[8] / r[i]); return (u, v) => { const z = q[6] * u + q[7] * v + 1; return [(q[0] * u + q[1] * v + q[2]) / z, (q[3] * u + q[4] * v + q[5]) / z]; };
  }

  function soz(veri, surum) {
    let yer = 0, out = []; const son = veri.length * 8, al = n => { let t = 0; while (n--) { if (yer >= son) throw 0; t = t << 1 | veri[yer >> 3] >> 7 - (yer & 7) & 1; yer++; } return t; }, AN = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:', ekle = s => { for (const h of s) out.push(h.charCodeAt(0)); };
    while (yer + 4 <= son) { const kip = al(4); if (!kip) break;
      if (kip === 7) { if (!al(1)) al(7); else al(al(1) ? 22 : 14); }                 // karakter kümesi bildirimi
      else if (kip === 4) { let n = al(surum < 10 ? 8 : 16); while (n--) out.push(al(8)); }
      else if (kip === 2) { let n = al(surum < 10 ? 9 : 11); for (; n > 1; n -= 2) { const v = al(11); ekle(AN[v / 45 | 0] + AN[v % 45]); } if (n) ekle(AN[al(6)]); }
      else if (kip === 1) { let n = al(surum < 10 ? 10 : 12); for (; n > 2; n -= 3) ekle(String(al(10)).padStart(3, '0')); if (n) ekle(String(al(n === 2 ? 7 : 4)).padStart(n, '0')); }
      else throw 0; }
    return new TextDecoder().decode(new Uint8Array(out));
  }

  function oku(d, N) {                                                       // d(r, c) -> 0/1
    const surum = (N - 17) / 4, a = []; for (const [r, c] of [[8, 0], [8, 1], [8, 2], [8, 3], [8, 4], [8, 5], [8, 7], [8, 8], [7, 8], [5, 8], [4, 8], [3, 8], [2, 8], [1, 8], [0, 8]]) a.push(d(r, c));
    const b = []; for (let i = 1; i < 8; i++) b.push(d(N - i, 8)); for (let i = 8; i; i--) b.push(d(8, N - i));
    let iyi = null, az = 4; for (let f = 0; f < 32; f++) { let k = f << 10; for (let i = 14; i > 9; i--) if (k >> i & 1) k ^= 0x537 << i - 10; const tam = (f << 10 | k) ^ 0x5412; for (const l of [a, b]) { const fark = l.reduce((t, v, i) => t + (v !== (tam >> 14 - i & 1)), 0); if (fark < az) { az = fark; iyi = f; } } }
    if (iyi === null) return null;
    const sev = 'MLHQ'[iyi >> 3], maske = MASKE[iyi & 7], h = HIZA[surum - 1];
    const bos = (r, c) => r < 9 && c < 9 || r < 9 && c >= N - 8 || r >= N - 8 && c < 9 || r === 6 || c === 6 || surum > 6 && (r < 6 && c >= N - 11 || c < 6 && r >= N - 11) || h.some((p, i) => h.some((q, j) => Math.abs(r - p) < 3 && Math.abs(c - q) < 3 && !(i === 0 && j === 0 || i === 0 && j === h.length - 1 || j === 0 && i === h.length - 1)));
    const kod = []; let bit = 0, n = 0, yukari = true;
    for (let c = N - 1; c > 0; c -= 2) { if (c === 6) c--; for (let i = 0; i < N; i++) { const r = yukari ? N - 1 - i : i; for (const k of [c, c - 1]) if (!bos(r, k)) { bit = bit << 1 | d(r, k) ^ (maske(r, k) ? 0 : 1); if (++n === 8) { kod.push(bit); bit = n = 0; } } } yukari = !yukari; }
    const e = DUZELT[sev][surum - 1], B = BLOK[sev][surum - 1], top = TOPLAM[surum - 1], kisa = Math.floor(top / B) - e, uzun = top % B, bl = Array.from({ length: B }, () => []); let y = 0;
    for (let i = 0; i <= kisa; i++) for (let j = 0; j < B; j++) if (i < kisa || j >= B - uzun) bl[j].push(kod[y++]);
    for (let i = 0; i < e; i++) for (let j = 0; j < B; j++) bl[j].push(kod[y++]);
    const veri = []; for (const k of bl) { const t = onar(k, e); if (!t) return null; veri.push(...t.slice(0, t.length - e)); }
    try { return soz(veri, surum); } catch { return null; }
  }

  function dene(s, w, h, A, B, C) {                                             // A köşedeki göz, B sağında, C altında
    if ((B.x - A.x) * (C.y - A.y) - (B.y - A.y) * (C.x - A.x) < 0) [B, C] = [C, B];
    const al = (x, y) => { x = Math.round(x); y = Math.round(y); return x >= 0 && y >= 0 && x < w && y < h ? s[y * w + x] : 0; };
    const ab = Math.hypot(B.x - A.x, B.y - A.y), ac = Math.hypot(C.x - A.x, C.y - A.y); if (ab > ac * 2 || ac > ab * 2) return null;
    // eğik kodda göz genişliği şişer: modülü köşegenden bağımsız, yön boyunca ölç
    const olc = (P, Q) => { const u = Math.hypot(Q.x - P.x, Q.y - P.y), dx = (Q.x - P.x) / u, dy = (Q.y - P.y) / u; let t = 0; for (const yon of [1, -1]) { let i = 0, k = 1, gecis = 0; for (; i < P.m * 9; i += .5) { const v = al(P.x + dx * i * yon, P.y + dy * i * yon); if (v !== k) { k = v; if (++gecis === 3) break; } } t += i; } return t / 7; };
    const m = (olc(A, B) + olc(B, A) + olc(A, C) + olc(C, A)) / 4, tahmin = ((ab + ac) / 2 / m + 7 - 17) / 4;
    for (const surum of [0, 1, -1, 2, -2].map(k => Math.round(tahmin) + k).filter(v => v > 0 && v < 11)) {
      const N = surum * 4 + 17, K = N - 7, ux = (B.x - A.x) / K, uy = (B.y - A.y) / K, vx = (C.x - A.x) / K, vy = (C.y - A.y) / K, goz = [[3.5, 3.5], [N - 3.5, 3.5], [3.5, N - 3.5]], yer = [[A.x, A.y], [B.x, B.y], [C.x, C.y]], aday = [];
      if (surum > 1) {                                                             // sağ alttaki hizalama karesi perspektifi verir
        const kx = A.x + (ux + vx) * (N - 10), ky = A.y + (uy + vy) * (N - 10), l = [], G = Math.min(8, 3 + surum);
        for (let p = -G; p <= G; p += .5) for (let q = -G; q <= G; q += .5) { const x = kx + ux * p + vx * q, y = ky + uy * p + vy * q; let puan = 0; for (let r = -2; r < 3; r++) for (let c = -2; c < 3; c++) puan += al(x + ux * c + vx * r, y + uy * c + vy * r) === (Math.max(Math.abs(r), Math.abs(c)) === 1 ? 0 : 1); if (puan > 21) l.push([puan - Math.hypot(p, q) * .15, x, y]); }
        l.sort((a, b) => b[0] - a[0]); for (const [p, x, y] of l) if (aday.length < 5 && !aday.some(a => Math.hypot(a[0] - x, a[1] - y) < m * 1.5)) { const es = l.filter(e => Math.hypot(e[1] - x, e[2] - y) < m && e[0] > p - 1.2); aday.push([es.reduce((t, e) => t + e[1], 0) / es.length, es.reduce((t, e) => t + e[2], 0) / es.length, N - 6.5]); }
      }
      aday.push([B.x + C.x - A.x, B.y + C.y - A.y, N - 3.5]);
      for (const [x, y, k] of aday) { const f = donusum([...goz, [k, k]], [...yer, [x, y]]); if (!f) continue;
        const t = new Uint8Array(N * N); for (let r = 0; r < N; r++) for (let c = 0; c < N; c++) { let o = 0; for (const [i, j] of [[0, 0], [.22, 0], [-.22, 0], [0, .22], [0, -.22]]) o += al(...f(c + .5 + i, r + .5 + j)); t[r * N + c] = o > 2 ? 1 : 0; }
        const z = oku((r, c) => t[r * N + c], N); if (z) return z; }
    }
    return null;
  }

  return (g, w, h) => {
    const s = siyahBeyaz(g, w, h), l = gozler(s, w, h);
    for (let i = 0; i < l.length; i++) for (let j = i + 1; j < l.length; j++) for (let k = j + 1; k < l.length; k++) {
      const u = [l[i], l[j], l[k]], ms = u.map(e => e.m); if (Math.max(...ms) > Math.min(...ms) * 1.9) continue;
      const uz = (a, b) => Math.hypot(a.x - b.x, a.y - b.y), kose = [0, 1, 2].sort((a, b) => uz(u[(b + 1) % 3], u[(b + 2) % 3]) - uz(u[(a + 1) % 3], u[(a + 2) % 3]))[0], z = dene(s, w, h, u[kose], u[(kose + 1) % 3], u[(kose + 2) % 3]); if (z) return z;
    }
    return null;
  };
})();
if (typeof module !== 'undefined') module.exports = karekod;
