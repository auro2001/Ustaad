import { useEffect, useRef, useState } from "react";
import type { ChatMessage } from "../types";
import type { ConnState } from "../ws/client";
import { langLabel } from "../lang";
import { Icon, PanelTitle } from "./Icon";

interface Props {
  messages: ChatMessage[];
  onSendText: (t: string) => void;
  canSend: boolean;
  micError: string | null;
  micMode: "open" | "ptt";
  pttActive: boolean;
  onPttDown: () => void;
  onPttUp: () => void;
  running: boolean;
  conn: ConnState;
  level: number;
  agentSpeaking: boolean;
  onStart: () => void;
  onStop: () => void;
  lastLatency: number | null;
  medianLatency: number | null;
  latencyBasis: string | null;
}

function seconds(ms: number) {
  return ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(1)} s`;
}

export function Conversation(p: Props) {
  const [text, setText] = useState("");
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // block body on purpose: newer browsers return a Promise from scrollIntoView, and React
    // would treat a returned value as the effect's cleanup function.
    endRef.current?.scrollIntoView({ block: "end" });
  }, [p.messages]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const t = text.trim();
    if (!t || !p.canSend) return;
    p.onSendText(t);
    setText("");
  };

  let label = "Start talking";
  let sub = "Ustaad listens in Hindi, Tamil, English or a mix";
  if (p.running) {
    if (p.conn === "connecting" || p.conn === "reconnecting") {
      label = "Connecting";
      sub = "One moment";
    } else if (p.agentSpeaking) {
      label = "Ustaad is speaking";
      sub = p.micMode === "ptt" ? "Hold the button to interrupt" : "Just talk to interrupt";
    } else if (p.micMode === "ptt") {
      label = p.pttActive ? "Listening" : "Hold to talk";
      sub = p.pttActive ? "Release when you are done" : "Press and hold, or hold the space bar";
    } else {
      label = p.micError ? "Type your question" : "Listening";
      sub = p.micError ? "The microphone is off" : "Ask about a machine, or say what you fixed";
    }
  }
  const ring = Math.min(1, p.level * 7);
  const ptt = p.running && p.micMode === "ptt";
  const state = !p.running ? "idle" : p.agentSpeaking ? "speaking" : p.pttActive || p.micMode === "open" ? "listening" : "ready";

  return (
    <section className="panel conversation tone-line-blue" aria-labelledby="conv-h">
      <PanelTitle
        id="conv-h"
        icon="chat"
        tone="blue"
        extra={
          p.running ? (
            <button className="btn btn-danger btn-sm push-right" onClick={p.onStop}>
              <Icon name="stop" size={16} /> End session
            </button>
          ) : undefined
        }
      >
        Conversation
      </PanelTitle>
      {p.micError && (
        <p className="notice" role="alert">
          <Icon name="help" /> {p.micError} You can type your question below instead.
        </p>
      )}
      <div className="chat" aria-live="polite">
        {p.messages.length === 0 && (
          <div className="empty">
            <p>Press the yellow button and describe what is wrong with the machine.</p>
            <p className="muted">For example: "Printer LP-50 ka label blank aa raha hai."</p>
          </div>
        )}
        {p.messages.map((m) => (
          <div key={m.id} className={`msg msg-${m.role}`}>
            {m.role !== "system" && (
              <span className="who">
                {m.role === "user" ? "You" : "Ustaad"}
                {m.lang && m.role === "user" && m.lang !== "unknown" ? `, ${langLabel(m.lang)}` : ""}
              </span>
            )}
            <span className="txt">{m.text || "…"}</span>
            {m.interrupted && <span className="cut">Stopped when you interrupted</span>}
          </div>
        ))}
        <div ref={endRef} />
      </div>

      <div className={`dock dock-${state}`}>
        <button
          className={`talk ${p.running ? "on" : ""} ${p.agentSpeaking ? "speaking" : ""} ${p.pttActive ? "held" : ""}`}
          style={{ ["--ring" as string]: String(ring) }}
          aria-pressed={ptt ? p.pttActive : undefined}
          aria-label={`${label}. ${sub}`}
          onClick={() => {
            if (!p.running) p.onStart();
          }}
          onPointerDown={(e) => {
            if (!ptt) return;
            (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
            p.onPttDown();
          }}
          onPointerUp={() => ptt && p.onPttUp()}
          onPointerCancel={() => ptt && p.onPttUp()}
          onKeyDown={(e) => {
            if (ptt && (e.key === " " || e.key === "Enter") && !e.repeat) {
              e.preventDefault();
              p.onPttDown();
            }
          }}
          onKeyUp={(e) => {
            if (ptt && (e.key === " " || e.key === "Enter")) p.onPttUp();
          }}
        >
          <span className="core" aria-hidden="true">
            <Icon name={p.agentSpeaking ? "wave" : "mic"} size={34} />
          </span>
        </button>
        <div className="dock-text">
          <strong>{label}</strong>
          <span className="muted">{sub}</span>
          {p.lastLatency != null && (
            <span
              className="answered"
              title={`Measured on the server from ${p.latencyBasis ?? "the end of your turn"} to Ustaad's first audio. Includes Gemini's end-of-speech wait.`}
            >
              <span className="pill pill-good">Answered in {seconds(p.lastLatency)}</span>
              {p.medianLatency != null && <span className="muted">median {seconds(p.medianLatency)}</span>}
            </span>
          )}
        </div>
      </div>

      <form className="composer" onSubmit={submit}>
        <label htmlFor="typed-input" className="sr-only">
          Type a message to Ustaad
        </label>
        <input
          id="typed-input"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={p.canSend ? "Type instead of speaking" : "Start a session to type"}
          maxLength={2000}
          disabled={!p.canSend}
          autoComplete="off"
        />
        <button type="submit" className="btn btn-primary" disabled={!p.canSend || !text.trim()}>
          <Icon name="send" /> Send
        </button>
      </form>
    </section>
  );
}
