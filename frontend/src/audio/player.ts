// Gapless playback of 24 kHz PCM16 chunks; stopAll() flushes instantly on interruption.

export class PcmPlayer {
  private ctx: AudioContext | null = null;
  private gain: GainNode | null = null;
  private nextTime = 0;
  private sources = new Set<AudioBufferSourceNode>();
  onPlaying?: (playing: boolean) => void;

  /** Must be called from a user gesture (autoplay policy). */
  async unlock(): Promise<void> {
    if (!this.ctx) {
      this.ctx = new AudioContext();
      this.gain = this.ctx.createGain();
      this.gain.connect(this.ctx.destination);
    }
    if (this.ctx.state === "suspended") await this.ctx.resume();
  }

  play(buf: ArrayBuffer): void {
    if (!this.ctx || !this.gain || buf.byteLength < 2) return;
    const i16 = new Int16Array(buf, 0, Math.floor(buf.byteLength / 2));
    const f32 = new Float32Array(i16.length);
    for (let i = 0; i < i16.length; i++) f32[i] = i16[i] / 0x8000;
    const ab = this.ctx.createBuffer(1, f32.length, 24000);
    ab.copyToChannel(f32, 0);
    const s = this.ctx.createBufferSource();
    s.buffer = ab;
    s.connect(this.gain);
    const t = Math.max(this.nextTime, this.ctx.currentTime + 0.03);
    s.start(t);
    this.nextTime = t + ab.duration;
    this.sources.add(s);
    if (this.sources.size === 1) this.onPlaying?.(true);
    s.onended = () => {
      this.sources.delete(s);
      if (this.sources.size === 0) this.onPlaying?.(false);
    };
  }

  stopAll(): void {
    for (const s of this.sources) {
      try {
        s.onended = null;
        s.stop();
      } catch {
        /* already stopped */
      }
    }
    this.sources.clear();
    this.nextTime = 0;
    this.onPlaying?.(false);
  }

  get playing(): boolean {
    return this.sources.size > 0;
  }

  async resume(): Promise<void> {
    if (this.ctx?.state === "suspended") await this.ctx.resume();
  }
}

// "Play factory noise" demo helper: loops a bundled noise file through the speaker.
export class NoisePlayer {
  private el: HTMLAudioElement | null = null;

  start(volume: number): void {
    if (!this.el) {
      this.el = new Audio("/factory-noise.wav");
      this.el.loop = true;
    }
    this.el.volume = volume;
    void this.el.play().catch(() => undefined);
  }

  setVolume(v: number): void {
    if (this.el) this.el.volume = v;
  }

  stop(): void {
    this.el?.pause();
  }
}
