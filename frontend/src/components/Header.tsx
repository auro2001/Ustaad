import { useState } from "react";
import type { AppConfig } from "../types";
import type { ConnState } from "../ws/client";
import { langLabel } from "../lang";
import { Icon } from "./Icon";
import type { PwaState } from "../pwa";

interface Props {
  config: AppConfig | null;
  technician: string;
  client: string;
  setTechnician: (v: string) => void;
  setClient: (v: string) => void;
  conn: ConnState;
  connDetail?: string;
  mode: string;
  lang: string | null;
  micMode: "open" | "ptt";
  setMicMode: (m: "open" | "ptt") => void;
  noiseSuppression: boolean;
  setNoiseSuppression: (v: boolean) => void;
  noiseOn: boolean;
  toggleNoise: () => void;
  noiseVolume: number;
  setNoiseVolume: (v: number) => void;
  openDemo: () => void;
  pwa: PwaState;
}

const STATE_TEXT: Record<ConnState, string> = {
  idle: "Not connected",
  connecting: "Connecting",
  open: "Connected",
  reconnecting: "Reconnecting",
  closed: "Session ended",
  failed: "Connection failed",
};

export function Header(p: Props) {
  const [open, setOpen] = useState(false);
  const mock = p.mode === "mock";

  return (
    <header className="topbar">
      <div className="topbar-row">
        <div className="brand">
          <span className="mark" aria-hidden="true">
            <Icon name="mic" size={20} />
          </span>
          <span className="wordmark">Ustaad</span>
          {mock && (
            <span className="pill pill-warn" title="LIVE_MODE=mock: an offline rule-based stand-in for Gemini. It only understands typed English.">
              Mock model
            </span>
          )}
        </div>

        <div className="jobtag" aria-label="Current job">
          <span className="hole" aria-hidden="true" />
          <label className="jobfield">
            <span className="jobkey">Technician</span>
            <select value={p.technician} onChange={(e) => p.setTechnician(e.target.value)}>
              {p.config?.technicians.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} ({t.person})
                </option>
              ))}
            </select>
          </label>
          <span className="jobsep" aria-hidden="true" />
          <label className="jobfield">
            <span className="jobkey">Client site</span>
            <select value={p.client} onChange={(e) => p.setClient(e.target.value)}>
              {p.config?.clients.map((c, i) => (
                <option key={c.id} value={c.id}>
                  {c.name} (Client {i + 1})
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="status" role="status" aria-live="polite">
          <span className={`pill conn conn-${p.conn}`}>
            <span className="lamp" aria-hidden="true" />
            {STATE_TEXT[p.conn]}
            {p.connDetail ? `, ${p.connDetail}` : ""}
          </span>
          <span className="pill" title="Detected from what you said (best effort)">
            <Icon name="wave" size={16} />
            {p.lang ? langLabel(p.lang) : "Language: listening"}
          </span>
        </div>

        <div className="topbar-actions">
          {p.pwa.updateReady && (
            <button className="btn btn-primary" onClick={p.pwa.applyUpdate} title="A new version of Ustaad is downloaded and ready">
              <Icon name="arrowUp" /> Update now
            </button>
          )}
          {p.pwa.canInstall && (
            <button className="btn btn-secondary" onClick={() => void p.pwa.install()}>
              <Icon name="download" /> Install app
            </button>
          )}
          <button className="btn btn-ghost" onClick={p.openDemo}>
            <Icon name="book" /> Demo script
          </button>
          <button className="btn btn-secondary" aria-expanded={open} aria-controls="site-controls" onClick={() => setOpen(!open)}>
            <Icon name="sliders" /> Site controls
          </button>
        </div>
      </div>

      {open && (
        <div id="site-controls" className="controls-body" role="region" aria-label="Site controls">
          <div className="control">
            <span className="control-label">Microphone</span>
            <div className="segmented" role="group" aria-label="Microphone mode">
              <button className={p.micMode === "open" ? "on" : ""} aria-pressed={p.micMode === "open"} onClick={() => p.setMicMode("open")}>
                <Icon name="mic" size={16} /> Always listening
              </button>
              <button className={p.micMode === "ptt" ? "on" : ""} aria-pressed={p.micMode === "ptt"} onClick={() => p.setMicMode("ptt")}>
                <Icon name="hand" size={16} /> Hold to talk
              </button>
            </div>
          </div>
          <div className="control">
            <span className="control-label">Noise</span>
            <label className="switch">
              <input type="checkbox" role="switch" checked={p.noiseSuppression} onChange={(e) => p.setNoiseSuppression(e.target.checked)} />
              <span className="track" aria-hidden="true" />
              Browser noise suppression
            </label>
          </div>
          <div className="control">
            <span className="control-label">App</span>
            <span className="appstate">
              {p.pwa.installed
                ? "Installed on this device"
                : p.pwa.canInstall
                  ? "Can be installed: use Install app"
                  : p.pwa.iosHint
                    ? "On iPhone: tap Share, then Add to Home Screen"
                    : "Open in Chrome or Edge to install"}
              {p.pwa.offlineReady && <span className="pill pill-good">Opens offline</span>}
            </span>
          </div>
          <div className="control">
            <span className="control-label">Demo noise</span>
            <div className="noise">
              <button className={`btn btn-sm ${p.noiseOn ? "btn-danger" : "btn-secondary"}`} onClick={p.toggleNoise} aria-pressed={p.noiseOn}>
                <Icon name={p.noiseOn ? "stop" : "volume"} size={16} /> {p.noiseOn ? "Stop factory noise" : "Play factory noise"}
              </button>
              <label className="range">
                <span className="sr-only">Factory noise volume</span>
                <input type="range" min={0} max={1} step={0.05} value={p.noiseVolume}
                       onChange={(e) => p.setNoiseVolume(Number(e.target.value))} />
                <span className="muted">{Math.round(p.noiseVolume * 100)}%</span>
              </label>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
