// Mikrofon sesini 50 ms'lik 16 bit parçalara böler.
class Mikrofon extends AudioWorkletProcessor {
  constructor() { super(); this.dolu = 0; this.kutu = new Int16Array(800); this.guc = 0; }
  process(giris) {
    const x = giris[0] && giris[0][0];
    if (x) for (let n = 0; n < x.length; n++) {
      const v = Math.max(-1, Math.min(1, x[n])); this.guc += v * v; this.kutu[this.dolu++] = v * 32767;
      if (this.dolu === 800) { this.port.postMessage({ ses: this.kutu.buffer, duzey: Math.sqrt(this.guc / 800) }, [this.kutu.buffer]); this.kutu = new Int16Array(800); this.dolu = 0; this.guc = 0; }
    }
    return true;
  }
}
registerProcessor('mikrofon', Mikrofon);
