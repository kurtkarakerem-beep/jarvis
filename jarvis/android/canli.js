// Gemini Live bağlantısı: mikrofon sesi gider, Jarvis'in sesi gelir. Kopunca aynı konuşmaya geri bağlanır.
'use strict';
class Canli {
  constructor(o) {          // o: anahtar(), ayar() -> {ses, sistem, araclar}, arac(ad, girdi), sen(), jarvis(), hal(), duzey(), hata()
    this.o = o; this.ws = null; this.bagli = false; this.istek = false; this.mikrofon = null; this.sira = []; this.no = 0; this.model = 0; this.dusus = 0;
    this.sap = null; this.calan = new Set(); this.vakit = 0; this.duyulan = ''; this.soylenen = ''; this.sustu = false; this.son = Date.now(); this.birakacak = false; this.isler = 0;
    setInterval(() => { if (this.istek && !this.mikrofon && !this.bekle && Date.now() - this.son > 120000) this.kapat(); }, 5000);
  }
  static MODELLER = ['gemini-2.5-flash-native-audio-latest', 'gemini-3.1-flash-live-preview', 'gemini-live-1'];
  static ADRES = 'wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?key=';
  hal(h) { if (h !== this.simdi) { this.simdi = h; this.o.hal(h); } }
  bos() { return this.calan.size ? 'konusuyor' : this.mikrofon ? 'dinliyor' : 'hazir'; }

  baglan() {
    this.istek = true; if (this.ws) return;
    const k = this.o.anahtar(); if (!k) { this.istek = false; this.o.hata('anahtar'); return; }
    const no = ++this.no, ws = this.ws = new WebSocket(Canli.ADRES + encodeURIComponent(k)), a = this.o.ayar(); let acildi = 0;
    this.hal('baglaniyor'); this.birakacak = false;
    const saat = setTimeout(() => { if (!this.bagli && no === this.no) ws.close(); }, 9000);
    ws.onopen = () => ws.send(JSON.stringify({ setup: {
      model: 'models/' + Canli.MODELLER[this.model % Canli.MODELLER.length],
      generationConfig: { responseModalities: ['AUDIO'], speechConfig: { voiceConfig: { prebuiltVoiceConfig: { voiceName: a.ses } } } },
      systemInstruction: { parts: [{ text: a.sistem }] }, tools: [{ functionDeclarations: a.araclar }, { googleSearch: {} }],
      inputAudioTranscription: {}, outputAudioTranscription: {},
      realtimeInputConfig: { turnCoverage: 'TURN_INCLUDES_AUDIO_ACTIVITY_AND_ALL_VIDEO', automaticActivityDetection: { endOfSpeechSensitivity: 'END_SENSITIVITY_HIGH', silenceDurationMs: 500 } },
      contextWindowCompression: { triggerTokens: 40000, slidingWindow: { targetTokens: 20000 } },
      sessionResumption: this.sap ? { handle: this.sap } : {} } }));
    ws.onmessage = async e => {          // sıra bozulmasın
      const soz = typeof e.data === 'string' ? e.data : e.data;
      this.kuyruk = (this.kuyruk || Promise.resolve()).then(async () => { if (no === this.no) this.geldi(JSON.parse(typeof soz === 'string' ? soz : await soz.text()), () => { acildi = Date.now(); clearTimeout(saat); }); }).catch(h => console.warn('Mesaj okunamadı', h.name));
    };
    ws.onclose = e => {
      clearTimeout(saat); if (no !== this.no) return;
      this.ws = null; this.bagli = false; this.sus();
      if (/api key|API_KEY|permission/i.test(e.reason)) { this.kapat(); this.o.hata('anahtar'); return; }
      if (!this.istek) { this.hal('hazir'); return; }
      if (acildi && Date.now() - acildi > 15000) this.dusus = 0;
      else { this.dusus++; this.sap = null; if (this.dusus > 1) this.model++; }
      if (this.dusus > 5 || /quota|exceeded/i.test(e.reason)) { this.kapat(); this.dusus = 0; this.o.hata(/quota|exceeded/i.test(e.reason) ? 'sinir' : 'baglanti'); return; }
      this.hal('baglaniyor'); setTimeout(() => { if (this.istek && !this.ws) this.baglan(); }, 400 + this.dusus * 500);
    };
  }
  kapat() { this.istek = false; this.no++; this.ws && this.ws.close(); this.ws = null; this.bagli = false; this.sira = []; this.mikrofonKapat(); this.sus(); this.hal('hazir'); }
  yenile() { const vardi = this.istek, mik = this.mikrofon; this.sap = null; this.no++; this.ws && this.ws.close(); this.ws = null; this.bagli = false; this.sus(); if (vardi) this.baglan(); return mik; }
  yolla(v, beklet = true) {
    if (this.bagli && this.ws.readyState === 1) this.ws.send(JSON.stringify(v)); else if (beklet) { this.sira.push(v); if (this.sira.length > 12) this.sira.shift(); this.baglan(); }
  }
  yaz(metin) { this.son = Date.now(); this.sustu = false; this.sus(); this.yolla({ realtimeInput: { text: metin } }); if (this.bagli) this.hal('dusunuyor'); }
  resimli(b64, metin) { this.son = Date.now(); this.sustu = false; this.sus(); this.yolla({ clientContent: { turns: [{ role: 'user', parts: [{ inlineData: { mimeType: 'image/jpeg', data: b64 } }, { text: metin }] }], turnComplete: true } }); if (this.bagli) this.hal('dusunuyor'); }
  resim(b64, beklet = false) { this.yolla({ realtimeInput: { video: { data: b64, mimeType: 'image/jpeg' } } }, beklet); }

  geldi(m, acildi) {
    if (m.setupComplete) { acildi(); this.bagli = true; this.hal(this.bos()); const s = this.sira; this.sira = []; s.forEach(v => this.yolla(v)); if (s.length) this.hal('dusunuyor'); return; }
    this.son = Date.now();
    if (m.sessionResumptionUpdate && m.sessionResumptionUpdate.resumable) this.sap = m.sessionResumptionUpdate.newHandle;
    if (m.goAway) { this.birakacak = true; setTimeout(() => this.degis(), Math.max(500, (parseFloat(m.goAway.timeLeft) || 5) * 1000 - 2000)); }
    if (m.toolCall) { this.senBitti(); this.hal('dusunuyor'); m.toolCall.functionCalls.forEach(f => this.arac(f)); }
    const s = m.serverContent; if (!s) return;
    if (s.inputTranscription && s.inputTranscription.text) { if (!this.duyulan) this.sustu = false; this.duyulan += s.inputTranscription.text; }
    if (s.outputTranscription && s.outputTranscription.text) {
      this.senBitti(); this.soylenen += s.outputTranscription.text;
      if (/\b(?:default_api|tool_code|call:\w+|print\(|functionCall)/.test(this.soylenen)) { this.sustu = true; this.sus(); this.soylenen = ''; this.o.hata('kod'); }
      else if (!this.sustu) this.o.jarvis(this.soylenen, false);
    }
    if (s.modelTurn) for (const p of s.modelTurn.parts || []) if (p.inlineData && !this.sustu) this.cal(p.inlineData.data);
    if (s.interrupted) this.sus();
    if (s.interrupted || s.turnComplete) { this.senBitti(); if (this.soylenen.trim() && !this.sustu) this.o.jarvis(this.soylenen.trim(), true); this.soylenen = ''; this.sustu = false; if (!this.isler) this.hal(this.bos()); if (this.birakacak) this.degis(); }
  }
  senBitti() { const d = this.duyulan.trim(); this.duyulan = ''; if (d) this.o.sen(d); }
  degis() { if (this.birakacak && this.ws) { this.birakacak = false; this.no++; this.ws.close(); this.ws = null; this.bagli = false; if (this.istek) this.baglan(); } }
  async arac(f) {
    const no = this.no; this.isler++; let c;
    try { c = await this.o.arac(f.name, f.args || {}); } catch (h) { c = 'Olmadı: ' + h.message; }
    this.isler--; if (no === this.no) this.yolla({ toolResponse: { functionResponses: [{ id: f.id, name: f.name, response: { result: String(c).slice(0, 6000) } }] } }, false);
  }

  // hoparlör; tarayıcı sesi ancak bir dokunuştan sonra açtırır
  uyan() { if (!this.mikrofon) this.oturum('playback'); this.cikis = this.cikis || new AudioContext({ sampleRate: 24000 }); for (const x of [this.cikis, this.mikrofon && this.mikrofon.x]) if (x && x.state !== 'running' && x.state !== 'closed') x.resume().catch(() => {}); }
  oturum(tur) { if (navigator.audioSession && navigator.audioSession.type !== tur) navigator.audioSession.type = tur; }      // yalnız iPhone'da var: sessiz tuşu Jarvis'i susturmasın, mikrofon da çalışsın
  cal(b64) {
    this.uyan(); const x = this.cikis;
    const h = atob(b64), n = h.length >> 1, kutu = x.createBuffer(1, n, 24000), v = kutu.getChannelData(0); let g = 0;
    for (let i = 0; i < n; i++) { let q = h.charCodeAt(2 * i) | h.charCodeAt(2 * i + 1) << 8; if (q > 32767) q -= 65536; v[i] = q / 32768; g += v[i] * v[i]; }
    const k = x.createBufferSource(); k.buffer = kutu; k.connect(this.yukselt(x)); this.vakit = Math.max(this.vakit, x.currentTime + .06); k.start(this.vakit);
    setTimeout(() => this.calan.has(k) && this.o.duzey(Math.sqrt(g / n) * 4), (this.vakit - x.currentTime) * 1000);
    this.vakit += kutu.duration; this.calan.add(k); this.hal('konusuyor'); k.onended = () => { this.calan.delete(k); if (!this.calan.size && !this.isler) this.hal(this.bos()); };
  }
  // telefon, mikrofon açıkken sesi arama sesi gibi kısar: burada yükseltilir, sınırlayıcı çatlamayı önler
  yukselt(x) {
    if (!this.kazanc) { this.kazanc = x.createGain(); const s = x.createDynamicsCompressor(); s.threshold.value = -10; s.knee.value = 6; s.ratio.value = 14; s.attack.value = .003; s.release.value = .15; this.kazanc.connect(s); s.connect(x.destination); }
    this.kazanc.gain.value = this.o.ses(); return this.kazanc;
  }
  sus() { this.calan.forEach(k => { k.onended = null; try { k.stop(); } catch {} }); this.calan.clear(); this.vakit = 0; }
  kes() { this.sustu = true; this.sus(); this.soylenen = ''; this.hal(this.bos()); }

  // mikrofon
  async mikrofonAc() {
    if (this.mikrofon) return true;
    this.oturum('play-and-record'); let akis; try { akis = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } }); } catch { this.oturum('playback'); this.o.hata('mikrofon'); return false; }
    const x = new AudioContext({ sampleRate: 16000 }); x.resume().catch(() => {}); await x.audioWorklet.addModule('mikrofon.js');
    const web = Telefon.tarayici, d = new AudioWorkletNode(x, 'mikrofon', { numberOfOutputs: web ? 1 : 0 }); x.createMediaStreamSource(akis).connect(d); if (web) d.connect(x.destination);      // çıkışı sessizdir; Safari bağlı olmayan düğümü çalıştırmayabilir
    d.port.onmessage = e => { if (!this.mikrofon) return; if (!this.calan.size) this.o.duzey(e.data.duzey * 7); if (this.bagli) { const b = new Uint8Array(e.data.ses); let s = ''; for (let i = 0; i < b.length; i++) s += String.fromCharCode(b[i]); this.yolla({ realtimeInput: { audio: { data: btoa(s), mimeType: 'audio/pcm;rate=16000' } } }, false); } };
    this.mikrofon = { akis, x }; this.o.hoparlor(true); akis.getTracks()[0].onended = () => { this.mikrofonKapat(); if (this.istek) this.mikrofonAc(); };      // başka uygulama aldıysa yeniden dene
    this.baglan(); this.hal(this.bagli ? this.bos() : 'baglaniyor'); return true;
  }
  mikrofonKapat() { const m = this.mikrofon; this.mikrofon = null; if (m) { m.akis.getTracks().forEach(t => { t.onended = null; t.stop(); }); m.x.close(); this.oturum('playback'); this.o.hoparlor(false); if (this.bagli) this.yolla({ realtimeInput: { audioStreamEnd: true } }, false); } }
}
