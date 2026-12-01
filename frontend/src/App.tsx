import { useCallback, useEffect, useRef, useState } from "react";
import { api, wsUrl } from "./api";
import { MicCapture } from "./audio/capture";
import { NoisePlayer, PcmPlayer } from "./audio/player";
import { Conversation } from "./components/Conversation";
import { DemoDrawer } from "./components/DemoDrawer";
import { GraphView } from "./components/GraphView";
import { Header } from "./components/Header";
import { MetricsStrip } from "./components/MetricsStrip";
import { GapsList, KbCounter, ToolLog, WorkOrders } from "./components/SidePanels";
import { SourcesPanel } from "./components/SourcesPanel";
import { median } from "./lang";
import { usePwa } from "./pwa";
import type {
  AppConfig, ChatMessage, DemoStep, Gap, GraphData, KbStats, Metrics, ServerEvent, SourceItem, ToolCallEvent, WorkOrder,
} from "./types";
import { type ConnState, UstaadSocket } from "./ws/client";

let nextMsgId = 1;
const CONFIG_KEY = "ustaad.config";

function readCachedConfig(): AppConfig | null {
  try {
    const raw = localStorage.getItem(CONFIG_KEY);
    return raw ? (JSON.parse(raw) as AppConfig) : null;
  } catch {
    return null;
  }
}

export default function App() {
  const [config, setConfig] = useState<AppConfig | null>(readCachedConfig);
  const [technician, setTechnician] = useState("tech-1");
  const [client, setClient] = useState("client-1");
  const [running, setRunning] = useState(false);
  const [conn, setConn] = useState<ConnState>("idle");
  const [connDetail, setConnDetail] = useState<string | undefined>();
  const [mode, setMode] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sources, setSources] = useState<SourceItem[] | null>(null);
  const [graph, setGraph] = useState<GraphData | null>(null);
  const [graphTitle, setGraphTitle] = useState("Everything Ustaad knows");
  const [kb, setKb] = useState<KbStats | null>(null);
  const [kbPulse, setKbPulse] = useState(0);
  const [tools, setTools] = useState<ToolCallEvent[]>([]);
  const [workOrders, setWorkOrders] = useState<WorkOrder[]>([]);
  const [gaps, setGaps] = useState<Gap[]>([]);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [latencies, setLatencies] = useState<number[]>([]);
  const [latencyBasis, setLatencyBasis] = useState<string | null>(null);
  const [lang, setLang] = useState<string | null>(null);
  const [micMode, setMicMode] = useState<"open" | "ptt">("open");
  const [noiseSuppression, setNoiseSuppression] = useState(true);
  const [ptt, setPtt] = useState(false);
  const [level, setLevel] = useState(0);
  const [micError, setMicError] = useState<string | null>(null);
  const [noiseOn, setNoiseOn] = useState(false);
  const [noiseVolume, setNoiseVolume] = useState(0.4);
  const [demoOpen, setDemoOpen] = useState(false);
  const [steps, setSteps] = useState<DemoStep[]>([]);
  const [agentSpeaking, setAgentSpeaking] = useState(false);
  const [banner, setBanner] = useState<string | null>(null);
  const pwa = usePwa();

  const sock = useRef<UstaadSocket | null>(null);
  const mic = useRef(new MicCapture());
  const player = useRef(new PcmPlayer());
  const noise = useRef(new NoisePlayer());
  const curUser = useRef<number | null>(null);
  const curAgent = useRef<number | null>(null);
  const clientRef = useRef(client);
  clientRef.current = client;

  // ------------------------------------------------------------------ app config
  // The site and technician lists are remembered on this device so the installed app still
  // shows them when it opens without signal.
  const [serverUp, setServerUp] = useState<boolean | null>(null);
  const loadConfig = useCallback(async () => {
    try {
      const c = await api<AppConfig>("/api/config");
      setConfig(c);
      setMode(c.live_mode);
      setServerUp(true);
      setBanner(null);
      try {
        localStorage.setItem(CONFIG_KEY, JSON.stringify(c));
      } catch {
        /* storage blocked: fine, just not remembered */
      }
    } catch (e) {
      setServerUp(false);
      const msg = (e as Error).message ?? "";
      setBanner(
        msg.startsWith("401")
          ? "This deployment needs an access token. Open the link you were given, the one that ends in ?token=."
          : /^\d{3}/.test(msg)
            ? `Ustaad's server returned an error (${msg.slice(0, 3)}). Try again in a minute.`
            : "Can't reach Ustaad's server right now. The app is ready and connects as soon as the server answers.",
      );
    }
  }, []);

  // ------------------------------------------------------------------ REST refreshers
  const refreshWorkOrders = useCallback(async () => {
    try {
      setWorkOrders((await api<{ items: WorkOrder[] }>(`/api/work_orders?client=${clientRef.current}`)).items);
    } catch {
      /* shown via banner on initial load */
    }
  }, []);
  const refreshGaps = useCallback(async () => {
    try {
      setGaps((await api<{ items: Gap[] }>(`/api/gaps?client=${clientRef.current}`)).items);
    } catch {
      /* ignore */
    }
  }, []);
  const refreshMetrics = useCallback(async () => {
    try {
      setMetrics(await api<Metrics>("/api/metrics"));
    } catch {
      /* ignore */
    }
  }, []);
  const loadOverview = useCallback(async () => {
    try {
      const g = await api<GraphData>(`/api/graph/overview?client=${clientRef.current}`);
      setGraph({ ...g, reason: "overview" });
      setGraphTitle("Everything Ustaad knows");
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    void loadConfig();
    api<{ steps: DemoStep[] }>("/api/demo_script").then((d) => setSteps(d.steps)).catch(() => undefined);
    api<KbStats>("/api/kb_stats").then(setKb).catch(() => undefined);
    void refreshMetrics();
    const t = window.setInterval(refreshMetrics, 10_000);
    return () => window.clearInterval(t);
  }, [refreshMetrics]);

  useEffect(() => {
    void refreshWorkOrders();
    void refreshGaps();
    void loadOverview();
    setSources(null);
  }, [client, refreshWorkOrders, refreshGaps, loadOverview]);

  // server unreachable (offline, or backend down): keep retrying quietly until it answers
  useEffect(() => {
    if (serverUp !== false || !pwa.online) return;
    void loadConfig();
    const t = window.setInterval(() => void loadConfig(), 8000);
    return () => window.clearInterval(t);
  }, [serverUp, pwa.online, loadConfig]);

  // home-screen shortcut "Start talking": land with the talk button focused (audio still needs a tap)
  useEffect(() => {
    if (new URLSearchParams(location.search).get("action") === "talk") {
      (document.querySelector(".talk") as HTMLButtonElement | null)?.focus();
    }
  }, []);

  // ------------------------------------------------------------------ transcript merging
  const appendTo = (role: "user" | "agent", text: string, lng?: string) => {
    const ref = role === "user" ? curUser : curAgent;
    setMessages((ms) => {
      const id = ref.current;
      if (id != null) {
        return ms.map((m) => (m.id === id ? { ...m, text: m.text + text, lang: lng ?? m.lang } : m));
      }
      const nid = nextMsgId++;
      ref.current = nid;
      return [...ms, { id: nid, role, text, final: false, lang: lng }];
    });
    if (role === "user") curAgent.current = null;
  };
  const system = (text: string) => setMessages((ms) => [...ms, { id: nextMsgId++, role: "system", text, final: true }]);

  // ------------------------------------------------------------------ server events
  const onEvent = useCallback(
    (e: ServerEvent) => {
      switch (e.type) {
        case "ready":
        case "resumed":
          setMode(e.mode);
          if (e.type === "resumed") system("Back online. The conversation continues where it left off.");
          break;
        case "transcript_in":
          appendTo("user", e.text, e.lang);
          if (e.lang && e.lang !== "unknown") setLang(e.lang);
          break;
        case "transcript_out":
          curUser.current = null;
          appendTo("agent", e.text);
          break;
        case "interrupted":
          player.current.stopAll();
          if (curAgent.current != null) {
            const id = curAgent.current;
            setMessages((ms) => ms.map((m) => (m.id === id ? { ...m, interrupted: true, final: true } : m)));
          }
          curAgent.current = null;
          break;
        case "turn_complete":
          curUser.current = null;
          curAgent.current = null;
          void refreshMetrics();
          break;
        case "tool_call": {
          const t: ToolCallEvent = { ...e, at: Date.now() };
          setTools((ts) => [t, ...ts].slice(0, 100));
          if (e.name === "create_work_order" && e.ok) void refreshWorkOrders();
          if (e.name === "flag_knowledge_gap" && e.ok) void refreshGaps();
          break;
        }
        case "sources":
          setSources(e.items);
          break;
        case "graph":
          setGraph(e);
          setGraphTitle(e.reason === "learned" ? "Just learned" : "Behind this answer");
          break;
        case "kb_stats":
          setKb(e);
          if ((e.delta_nodes ?? 0) > 0 || e.confidence_change) setKbPulse((p) => p + 1);
          if (e.confidence_change) {
            const c = e.confidence_change;
            setSources((s) => s?.map((x) => (x.source_id === c.fix_id ? { ...x, confidence: c.after } : x)) ?? s);
          }
          break;
        case "metrics":
          setLatencies((l) => [...l, e.first_audio_latency_ms].slice(-50));
          setLatencyBasis(e.basis);
          break;
        case "reconnecting":
          system(`Connection dropped. Reconnecting (try ${e.attempt}), keep talking when it is back.`);
          break;
        case "error":
          system(`Error: ${e.message}`);
          break;
        default:
          break;
      }
    },
    [refreshGaps, refreshMetrics, refreshWorkOrders],
  );

  // ------------------------------------------------------------------ session lifecycle
  const startMic = useCallback(async () => {
    try {
      await mic.current.start({
        noiseSuppression,
        onFrame: (pcm) => sock.current?.sendAudio(pcm),
        onLevel: (r) => setLevel(r),
      });
      mic.current.enabled = micMode === "open";
      setMicError(null);
    } catch (err) {
      const e = err as DOMException;
      setMicError(
        e.name === "NotAllowedError"
          ? "Microphone permission was denied. Allow it in the browser's site settings."
          : e.name === "NotFoundError"
            ? "No microphone found."
            : `Microphone unavailable: ${e.message}.`,
      );
    }
  }, [noiseSuppression, micMode]);

  const start = useCallback(async () => {
    await player.current.unlock(); // inside the click gesture: satisfies autoplay policy
    player.current.onPlaying = setAgentSpeaking;
    setMessages([]);
    setSources(null);
    setTools([]);
    setLatencies([]);
    setLang(null);
    curUser.current = curAgent.current = null;
    const s = new UstaadSocket(() => wsUrl({ technician, client }), {
      onEvent,
      onAudio: (b) => player.current.play(b),
      onState: (st, d) => {
        setConn(st);
        setConnDetail(d);
        if (st === "failed") system(`Connection failed${d ? `: ${d}` : ""}. Press Start to try again.`);
      },
    });
    sock.current = s;
    s.connect();
    setRunning(true);
    await startMic();
  }, [technician, client, onEvent, startMic]);

  const stop = useCallback(async () => {
    sock.current?.close();
    sock.current = null;
    player.current.stopAll();
    await mic.current.stop();
    setRunning(false);
    setPtt(false);
    setLevel(0);
  }, []);

  // restart the session when technician/client changes mid-session
  const startRef = useRef(start);
  startRef.current = start;
  const prevKey = useRef(`${technician}|${client}`);
  useEffect(() => {
    const key = `${technician}|${client}`;
    if (key === prevKey.current) return;
    prevKey.current = key;
    if (running) void stop().then(() => startRef.current());
  }, [technician, client, running, stop]);

  // mic mode / noise suppression changes
  useEffect(() => {
    mic.current.enabled = micMode === "open" || ptt;
  }, [micMode, ptt]);
  useEffect(() => {
    if (running && mic.current.running) void startMic();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [noiseSuppression]);

  // device change and tab backgrounding
  useEffect(() => {
    const onDevice = () => {
      if (running && mic.current.running) void startMic();
    };
    const onVis = () => {
      if (document.visibilityState === "visible") {
        void player.current.resume();
        void mic.current.resume();
      }
    };
    navigator.mediaDevices?.addEventListener?.("devicechange", onDevice);
    document.addEventListener("visibilitychange", onVis);
    return () => {
      navigator.mediaDevices?.removeEventListener?.("devicechange", onDevice);
      document.removeEventListener("visibilitychange", onVis);
    };
  }, [running, startMic]);

  useEffect(() => () => void stop(), [stop]);

  // ------------------------------------------------------------------ actions
  const sendText = (t: string) => {
    if (!sock.current?.isOpen) return;
    player.current.stopAll(); // typing while Ustaad talks is an interruption too
    curUser.current = curAgent.current = null;
    setMessages((ms) => [...ms, { id: nextMsgId++, role: "user", text: t, final: true }]);
    sock.current.sendJson({ type: "text", text: t });
  };
  const pttDown = () => {
    player.current.stopAll();
    setPtt(true);
  };
  const pttUp = () => {
    if (!ptt) return;
    setPtt(false);
    sock.current?.sendJson({ type: "ptt_end" });
  };
  const toggleNoise = () => {
    if (noiseOn) noise.current.stop();
    else noise.current.start(noiseVolume);
    setNoiseOn(!noiseOn);
  };
  const gapToTask = async (id: number) => {
    try {
      const r = await api<{ work_order_id: string }>(`/api/gaps/${id}/task`, { method: "POST" });
      system(`Gap ${id} sent to the knowledge team as ${r.work_order_id}.`);
      void refreshGaps();
      void refreshWorkOrders();
    } catch (e) {
      system(`Could not create task: ${(e as Error).message}`);
    }
  };

  const lastLatency = latencies.length ? latencies[latencies.length - 1] : null;

  return (
    <div className="app">
      <a href="#main" className="skip">
        Skip to content
      </a>
      <Header
        config={config}
        technician={technician}
        client={client}
        setTechnician={setTechnician}
        setClient={setClient}
        conn={conn}
        connDetail={connDetail}
        mode={mode}
        lang={lang}
        micMode={micMode}
        setMicMode={setMicMode}
        noiseSuppression={noiseSuppression}
        setNoiseSuppression={setNoiseSuppression}
        noiseOn={noiseOn}
        toggleNoise={toggleNoise}
        noiseVolume={noiseVolume}
        setNoiseVolume={(v) => {
          setNoiseVolume(v);
          noise.current.setVolume(v);
        }}
        openDemo={() => setDemoOpen(true)}
        pwa={pwa}
      />
      {!pwa.online && (
        <div className="notice banner" role="status">
          You are offline. Ustaad opened from this device, but it needs a connection to answer, save fixes or raise work orders. It reconnects by itself when the signal is back.
        </div>
      )}
      {pwa.online && banner && (
        <div className="notice notice-bad banner" role="alert">
          {banner}
        </div>
      )}
      <main id="main" className="grid">
        <div className="col col-left">
          <Conversation
            messages={messages}
            onSendText={sendText}
            canSend={conn === "open"}
            micError={micError}
            micMode={micMode}
            pttActive={ptt}
            onPttDown={pttDown}
            onPttUp={pttUp}
            running={running}
            conn={conn}
            level={level}
            agentSpeaking={agentSpeaking}
            onStart={() => {
              if (!pwa.online) {
                system("You are offline. Move to a spot with signal and press the button again.");
                return;
              }
              void start();
            }}
            onStop={() => void stop()}
            lastLatency={lastLatency}
            medianLatency={median(latencies)}
            latencyBasis={latencyBasis}
          />
        </div>
        <div className="col col-mid">
          <SourcesPanel items={sources} />
          <GraphView graph={graph} title={graphTitle} />
        </div>
        <div className="col col-right">
          <KbCounter stats={kb} pulse={kbPulse} />
          <WorkOrders items={workOrders} system={config?.ticketing ?? "mock"} />
          <GapsList items={gaps} onTask={(id) => void gapToTask(id)} />
          <ToolLog items={tools} />
        </div>
      </main>
      <MetricsStrip m={metrics} />
      <DemoDrawer open={demoOpen} steps={steps} onClose={() => setDemoOpen(false)} onUse={conn === "open" ? sendText : undefined} />
    </div>
  );
}
