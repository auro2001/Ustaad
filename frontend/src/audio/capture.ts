// Microphone capture: getUserMedia -> AudioWorklet -> PCM16 16 kHz frames.
import workletUrl from "./capture.worklet.ts?worker&url";

export interface CaptureOptions {
  noiseSuppression: boolean;
  onFrame: (pcm: ArrayBuffer) => void;
  onLevel?: (rms: number) => void;
}

export class MicCapture {
  private ctx: AudioContext | null = null;
  private stream: MediaStream | null = null;
  private node: AudioWorkletNode | null = null;
  /** When false (push-to-talk released) frames are dropped, not sent. */
  enabled = true;

  async start(o: CaptureOptions): Promise<void> {
    await this.stop();
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error("Microphone needs a secure context (HTTPS or localhost).");
    }
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: o.noiseSuppression, autoGainControl: true },
    });
    // Prefer a 16 kHz context; some browsers refuse to connect a mic to it, so fall back to the
    // device rate and let the worklet resample.
    try {
      this.ctx = new AudioContext({ sampleRate: 16000 });
      await this.ctx.audioWorklet.addModule(workletUrl);
      this.connect(o);
    } catch {
      await this.ctx?.close().catch(() => undefined);
      this.ctx = new AudioContext();
      await this.ctx.audioWorklet.addModule(workletUrl);
      this.connect(o);
    }
  }

  private connect(o: CaptureOptions): void {
    const ctx = this.ctx!;
    const src = ctx.createMediaStreamSource(this.stream!);
    this.node = new AudioWorkletNode(ctx, "ustaad-capture");
    this.node.port.onmessage = (e: MessageEvent<{ pcm: ArrayBuffer; rms: number }>) => {
      o.onLevel?.(e.data.rms);
      if (this.enabled) o.onFrame(e.data.pcm);
    };
    src.connect(this.node);
    // keep the graph pulling audio without playing the mic back
    const mute = ctx.createGain();
    mute.gain.value = 0;
    this.node.connect(mute).connect(ctx.destination);
  }

  async resume(): Promise<void> {
    if (this.ctx?.state === "suspended") await this.ctx.resume();
  }

  get running(): boolean {
    return !!this.stream;
  }

  async stop(): Promise<void> {
    this.node?.port.close();
    this.node?.disconnect();
    this.stream?.getTracks().forEach((t) => t.stop());
    await this.ctx?.close().catch(() => undefined);
    this.node = null;
    this.stream = null;
    this.ctx = null;
  }
}
