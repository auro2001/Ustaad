// WebSocket client with automatic reconnect and exponential backoff.
import type { ServerEvent } from "../types";

export type ConnState = "idle" | "connecting" | "open" | "reconnecting" | "closed" | "failed";

export interface SocketHandlers {
  onEvent: (e: ServerEvent) => void;
  onAudio: (buf: ArrayBuffer) => void;
  onState: (s: ConnState, detail?: string) => void;
}

// Errors after which reconnecting would not help.
const FATAL = new Set(["live_connect_failed", "live_unavailable", "reconnect_failed", "session_limit"]);

export class UstaadSocket {
  private ws: WebSocket | null = null;
  private attempts = 0;
  private wantOpen = false;
  private timer: number | undefined;
  private fatal = false;

  constructor(private url: () => string, private h: SocketHandlers) {}

  connect(): void {
    this.wantOpen = true;
    this.fatal = false;
    this.attempts = 0;
    this.open();
  }

  private open(): void {
    window.clearTimeout(this.timer);
    this.h.onState(this.attempts ? "reconnecting" : "connecting");
    const ws = new WebSocket(this.url());
    ws.binaryType = "arraybuffer";
    this.ws = ws;
    ws.onopen = () => {
      this.attempts = 0;
      this.h.onState("open");
    };
    ws.onmessage = (m) => {
      if (m.data instanceof ArrayBuffer) return this.h.onAudio(m.data);
      let ev: ServerEvent;
      try {
        ev = JSON.parse(m.data as string) as ServerEvent;
      } catch {
        return;
      }
      if (ev.type === "error" && FATAL.has(ev.code)) this.fatal = true;
      this.h.onEvent(ev);
    };
    ws.onclose = (ev) => {
      if (this.ws !== ws) return;
      this.ws = null;
      if (!this.wantOpen) return this.h.onState("closed");
      if (this.fatal || ev.code === 1008) return this.h.onState("failed", ev.reason || "closed by server");
      this.attempts += 1;
      if (this.attempts > 6) return this.h.onState("failed", "could not reconnect");
      const delay = Math.min(500 * 2 ** (this.attempts - 1), 8000);
      this.h.onState("reconnecting", `retry in ${Math.round(delay / 1000)} s`);
      this.timer = window.setTimeout(() => this.open(), delay);
    };
  }

  get isOpen(): boolean {
    return this.ws?.readyState === WebSocket.OPEN;
  }

  sendAudio(frame: ArrayBuffer): void {
    if (this.isOpen && this.ws!.bufferedAmount < 256_000) this.ws!.send(frame);
  }

  sendJson(obj: unknown): void {
    if (this.isOpen) this.ws!.send(JSON.stringify(obj));
  }

  close(): void {
    this.wantOpen = false;
    window.clearTimeout(this.timer);
    if (this.ws) {
      try {
        this.sendJson({ type: "end_session" });
        this.ws.close(1000);
      } catch {
        /* ignore */
      }
    }
    this.ws = null;
    this.h.onState("closed");
  }
}
