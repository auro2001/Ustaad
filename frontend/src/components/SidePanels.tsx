import type { Gap, KbStats, ToolCallEvent, WorkOrder } from "../types";
import { Icon, PanelTitle } from "./Icon";

const TOOL_NAMES: Record<string, string> = {
  search_knowledge: "Searched knowledge",
  create_work_order: "Created work order",
  log_fix_note: "Saved fix",
  record_fix_outcome: "Recorded outcome",
  flag_knowledge_gap: "Logged a gap",
};

export function WorkOrders({ items, system }: { items: WorkOrder[]; system: string }) {
  return (
    <section className="panel tone-line-amber" aria-labelledby="wo-h">
      <PanelTitle id="wo-h" icon="clipboard" tone="amber"
                  extra={<span className="pill pill-warn" title={`Stored in ${system}, not a real ticketing system`}>Mock system</span>}>
        Work orders
      </PanelTitle>
      {items.length === 0 ? (
        <p className="empty">None for this site yet. Say "ticket bana do" and confirm the read-back.</p>
      ) : (
        <ul className="orders">
          {items.map((w) => (
            <li key={w.work_order_id} className={`order prio-${w.priority}`}>
              <div className="order-top">
                <span className="sid">{w.work_order_id}</span>
                <span className={`pill prio-pill prio-${w.priority}`}>{w.priority} priority</span>
              </div>
              <strong>{w.machine}</strong>
              <span>{w.issue}</span>
              <span className="muted">Raised by {w.technician}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function KbCounter({ stats, pulse }: { stats: KbStats | null; pulse: number }) {
  const delta = stats?.delta_nodes ?? 0;
  return (
    <section className="panel tone-line-green" aria-labelledby="kb-h">
      <PanelTitle id="kb-h" icon="layers" tone="green">
        Knowledge base
      </PanelTitle>
      <div key={pulse} className={`kb ${pulse ? "pulse" : ""}`} role="status" aria-live="polite">
        <div className="kbnum tone-green">
          <b>{stats?.fixes ?? "–"}</b>
          <span>confirmed fixes</span>
        </div>
        <div className="kbnum tone-violet">
          <b>{stats?.nodes ?? "–"}</b>
          <span>linked facts</span>
        </div>
        <div className="kbnum tone-coral">
          <b>{stats?.gaps ?? "–"}</b>
          <span>open gaps</span>
        </div>
      </div>
      {stats?.learned && delta > 0 && (
        <p className="learned">
          <Icon name="check" /> Just learned {stats.learned}: {delta} new {delta === 1 ? "fact" : "facts"} linked into the graph.
        </p>
      )}
      {stats?.confidence_change && (
        <p className="learned">
          <Icon name="arrowUp" /> {stats.confidence_change.fix_id} confidence went from {Math.round(stats.confidence_change.before * 100)}% to{" "}
          {Math.round(stats.confidence_change.after * 100)}%.
        </p>
      )}
    </section>
  );
}

export function GapsList({ items, onTask }: { items: Gap[]; onTask: (id: number) => void }) {
  return (
    <section className="panel tone-line-coral" aria-labelledby="gaps-h">
      <PanelTitle id="gaps-h" icon="help" tone="coral">
        Questions Ustaad could not answer
      </PanelTitle>
      {items.length === 0 ? (
        <p className="empty">None so far. When Ustaad does not know, it says so and the question lands here for an expert.</p>
      ) : (
        <ul className="gaps">
          {items.map((g) => (
            <li key={g.id}>
              <span>
                {g.question}
                {g.machine_type ? <span className="muted"> ({g.machine_type})</span> : null}
              </span>
              <button className="btn btn-secondary btn-sm" onClick={() => onTask(g.id)}>
                <Icon name="send" size={16} /> Send to experts
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function ToolLog({ items }: { items: ToolCallEvent[] }) {
  return (
    <section className="panel tone-line-slate toolpanel" aria-labelledby="tl-h">
      <details>
        <summary>
          <PanelTitle id="tl-h" icon="terminal" tone="slate" extra={<span className="count">{items.length} tool {items.length === 1 ? "call" : "calls"}</span>}>
            Behind the scenes
          </PanelTitle>
          <span className="btn btn-ghost btn-sm disclosure" aria-hidden="true">
            <span className="when-closed">Show</span>
            <span className="when-open">Hide</span>
          </span>
        </summary>
        {items.length === 0 && <p className="empty">Every tool Ustaad calls shows here with its arguments, result and time.</p>}
        <ol className="toollog">
          {items.map((t, i) => {
            const err = t.result.error as string | undefined;
            const summary =
              err ??
              (t.result.work_order_id as string) ??
              (t.result.fix_id ? `${t.result.fix_id}${t.result.deduplicated ? ", merged with an existing fix" : ""}` : undefined) ??
              (Array.isArray(t.result.results) ? `${(t.result.results as unknown[]).length} sources found` : "done");
            return (
              <li key={i} className={err ? "bad" : "good"}>
                <details>
                  <summary>
                    <span className={`pill ${err ? "pill-bad" : "pill-good"}`}>{err ? "Refused" : "Done"}</span>
                    <span className="tname">{TOOL_NAMES[t.name] ?? t.name}</span>
                    <span className="muted">{Math.round(t.latency_ms)} ms</span>
                    <span className="res">{String(summary).slice(0, 90)}</span>
                  </summary>
                  <pre>{JSON.stringify({ tool: t.name, args: t.args, result: t.result }, null, 2).slice(0, 4000)}</pre>
                </details>
              </li>
            );
          })}
        </ol>
      </details>
    </section>
  );
}
