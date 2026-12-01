import type { Metrics } from "../types";
import { langLabel } from "../lang";

function ms(v: number | null | undefined) {
  if (v == null) return "–";
  return v < 1000 ? `${Math.round(v)} ms` : `${(v / 1000).toFixed(1)} s`;
}

export function MetricsStrip({ m }: { m: Metrics | null }) {
  const cost = m?.cost_per_resolved_query_usd;
  const items: [string, string, string?][] = [
    ["Turns", String(m?.turns ?? "–")],
    ["Median answer time", ms(m?.latency_ms.median), m?.latency_ms.p95 != null ? `p95 ${ms(m.latency_ms.p95)}` : undefined],
    ["Tool calls", String(m?.tool_calls ?? "–"), m?.tool_latency_ms.median != null ? `median ${ms(m.tool_latency_ms.median)}` : undefined],
    ["Tasks completed", m?.task_completion != null ? `${Math.round(m.task_completion * 100)}%` : "–"],
    ["Questions answered from sources", String(m?.resolved_queries ?? "–")],
    ["Cost per answered question", cost != null ? `$${cost.toFixed(4)}` : m?.pricing_configured ? "–" : "Prices not set"],
    ["Languages heard", m?.languages.length ? m.languages.map(langLabel).join(", ") : "–"],
  ];
  return (
    <footer className="metrics" aria-label="Session metrics">
      <dl>
        {items.map(([k, v, extra]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>
              {v}
              {extra && <span className="muted"> ({extra})</span>}
            </dd>
          </div>
        ))}
      </dl>
    </footer>
  );
}
