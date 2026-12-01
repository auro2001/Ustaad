// AudioWorklet: mono Float32 at the context rate -> PCM16 @ 16 kHz in ~100 ms frames.
// Runs in AudioWorkletGlobalScope, so declare the few globals we use.
declare const sampleRate: number;
declare function registerProcessor(name: string, ctor: unknown): void;
declare class AudioWorkletProcessor {
  readonly port: MessagePort;
}

const TARGET = 16000;
const FRAME = 1600; // 100 ms at 16 kHz

class CaptureProcessor extends AudioWorkletProcessor {
  private ratio = sampleRate / TARGET;
  private pos = 0; // fractional read position into the incoming stream
  private prev = 0; // last sample of the previous block (for interpolation)
  private out = new Int16Array(FRAME);
  private n = 0;
  private sumSq = 0;

  process(inputs: Float32Array[][]): boolean {
    const ch = inputs[0]?.[0];
    if (!ch) return true;
    // linear-interpolation resampler; at 16 kHz input ratio == 1 and it is a straight copy
    while (this.pos < ch.length) {
      const i = Math.floor(this.pos);
      const frac = this.pos - i;
      const a = i === 0 ? this.prev : ch[i - 1];
      const b = ch[i];
      const s = Math.max(-1, Math.min(1, this.ratio === 1 ? b : a + (b - a) * frac));
      this.out[this.n++] = s < 0 ? s * 0x8000 : s * 0x7fff;
      this.sumSq += s * s;
      if (this.n === FRAME) {
        const buf = this.out.buffer.slice(0);
        this.port.postMessage({ pcm: buf, rms: Math.sqrt(this.sumSq / FRAME) }, [buf]);
        this.n = 0;
        this.sumSq = 0;
      }
      this.pos += this.ratio;
    }
    this.pos -= ch.length;
    this.prev = ch[ch.length - 1];
    return true;
  }
}

registerProcessor("ustaad-capture", CaptureProcessor);
