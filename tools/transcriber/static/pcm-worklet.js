// マイク音声を 16kHz / 16bit PCM に変換して約100msごとにメインスレッドへ送る
class PcmWorklet extends AudioWorkletProcessor {
  constructor() {
    super();
    this.ratio = sampleRate / 16000;
    this.pos = 0;           // 入力上の次の出力位置
    this.acc = 0; this.accN = 0;
    this.out = new Int16Array(1600);
    this.n = 0;
    this.enabled = true;
    this.port.onmessage = (e) => { if (e.data && 'enabled' in e.data) this.enabled = e.data.enabled; };
  }
  process(inputs) {
    const ch = inputs[0];
    if (!ch || !ch.length) return true;
    const len = ch[0].length;
    for (let i = 0; i < len; i++) {
      let v = 0;
      for (let c = 0; c < ch.length; c++) v += ch[c][i];
      v /= ch.length;
      // 区間平均による簡易ローパス+間引き
      this.acc += v; this.accN++;
      this.pos += 1;
      if (this.pos >= this.ratio) {
        this.pos -= this.ratio;
        const s = Math.max(-1, Math.min(1, this.acc / this.accN));
        this.acc = 0; this.accN = 0;
        if (this.enabled) {
          this.out[this.n++] = s < 0 ? s * 0x8000 : s * 0x7fff;
          if (this.n === this.out.length) {
            this.port.postMessage(this.out.buffer.slice(0));
            this.n = 0;
          }
        }
      }
    }
    return true;
  }
}
registerProcessor('pcm-worklet', PcmWorklet);
