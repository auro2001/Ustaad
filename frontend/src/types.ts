// Shapes of the server events (see backend/app/live/bridge.py and docs/ARCHITECTURE.md).

export interface SourceItem {
  source_id: string;
  type: "fix" | "manual" | "ticket" | "chat" | string;
  origin?: "field" | "manual" | string;
  summary?: string;
  fix?: string;
  excerpt?: string;
  confidence?: number | null;
  last_confirmed?: string;
  where?: string;
  status?: string;
  times_worked?: number;
  times_failed?: number;
}

export interface GraphNode {
  id: string;
  type: string;
  label: string;
  text?: string;
  status?: string;
  used?: boolean;
  confidence?: number;
  where?: string;
}
export interface GraphEdge {
  src: string;
  dst: string;
  rel: string;
  used?: boolean;
}
export interface GraphData {
  nodes: GraphNode[];
  edges: GraphEdge[];
  used_ids: string[];
  new_ids?: string[];
  reason?: "answer" | "learned" | "overview";
}

export interface KbStats {
  nodes: number;
  fixes: number;
  edges?: number;
  gaps: number;
  superseded?: number;
  delta_nodes?: number;
  learned?: string;
  confidence_change?: { fix_id: string; before: number; after: number };
}

export interface ToolCallEvent {
  name: string;
  args: Record<string, unknown>;
  result: Record<string, unknown>;
  latency_ms: number;
  ok: boolean;
  write: boolean;
  turn_id: number;
  at: number;
}

export interface WorkOrder {
  work_order_id: string;
  machine: string;
  issue: string;
  priority: string;
  technician: string;
  status: string;
  created_at: string;
}

export interface Gap {
  id: number;
  question: string;
  machine_type?: string | null;
  technician?: string;
  created_at: string;
  status: string;
}

export interface Metrics {
  turns: number;
  latency_ms: { last: number | null; median: number | null; p95: number | null; n: number };
  tool_calls: number;
  tool_latency_ms: { median: number | null; p95: number | null };
  task_completion: number | null;
  resolved_queries: number;
  languages: string[];
  tokens_total: number;
  cost_usd_total: number | null;
  cost_per_resolved_query_usd: number | null;
  pricing_configured: boolean;
  eval?: Record<string, unknown> | null;
}

export interface AppConfig {
  clients: { id: string; name: string }[];
  technicians: { id: string; name: string; person: string }[];
  live_mode: string;
  model: string;
  ticketing: string;
  auth_required: boolean;
}

export interface DemoStep {
  n: number;
  title: string;
  say: string[];
  expect: string[];
  setup: string[];
}

export type ServerEvent =
  | { type: "ready" | "resumed"; model: string; mode: string; session_id: string }
  | { type: "transcript_in"; text: string; lang: string; turn_id: number }
  | { type: "transcript_out"; text: string; turn_id: number }
  | { type: "interrupted"; turn_id: number }
  | { type: "turn_complete"; turn_id: number }
  | ({ type: "tool_call" } & Omit<ToolCallEvent, "at">)
  | { type: "sources"; items: SourceItem[]; turn_id: number }
  | ({ type: "graph" } & GraphData)
  | ({ type: "kb_stats" } & KbStats)
  | { type: "metrics"; first_audio_latency_ms: number; turn_id: number; basis: string }
  | { type: "usage"; turn_id: number; usage: Record<string, unknown>; cost_usd: number | null }
  | { type: "reconnecting"; attempt: number; reason: string }
  | { type: "error"; code: string; message: string }
  | { type: "pong" };

export interface ChatMessage {
  id: number;
  role: "user" | "agent" | "system";
  text: string;
  final: boolean;
  interrupted?: boolean;
  lang?: string;
}
