import type { SourceItem } from "../types";
import { PanelTitle } from "./Icon";

const TYPE_LABEL: Record<string, string> = { fix: "Field fix", manual: "Manual", ticket: "Past ticket", chat: "Team chat" };

function sentence(t: string) {
  const v = t.replace(/^ups(?=\s)/i, "UPS");
  return v.charAt(0).toUpperCase() + v.slice(1);
}

function Where({ where }: { where?: string }) {
  if (!where) return null;
  if (where.startsWith("earlier job")) return <span className="pill pill-good">This site</span>;
  if (where === "another client site") return <span className="pill pill-hatch">Another client site</span>;
  return <span className="pill">All sites</span>;
}

function Gauge({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const lit = Math.round(value * 10);
  const tone = value >= 0.7 ? "hi" : value >= 0.5 ? "mid" : "lo";
  return (
    <span className="gauge" title="Confidence = (times worked + 1) / (times tried + 2)">
      <span className="segs" aria-hidden="true">
        {Array.from({ length: 10 }, (_, i) => (
          <span key={i} className={i < lit ? `seg on ${tone}` : "seg"} />
        ))}
      </span>
      <span>{pct}% confident</span>
    </span>
  );
}

export function SourcesPanel({ items }: { items: SourceItem[] | null }) {
  return (
    <section className="panel tone-line-teal" aria-labelledby="src-h">
      <PanelTitle id="src-h" icon="search" tone="teal" extra={items?.length ? <span className="count">{items.length} sources</span> : undefined}>
        Why this answer
      </PanelTitle>
      {items === null && (
        <p className="empty">Ask a question. The manuals, tickets and field fixes Ustaad used will appear here.</p>
      )}
      {items && items.length === 0 && (
        <p className="empty">Nothing in the knowledge base matched. Ustaad logged it as a gap for an expert.</p>
      )}
      <div className="tags">
        {items?.map((s, i) => {
          const kind = s.type === "fix" && s.origin === "manual" ? "manual" : s.type;
          return (
            <article key={s.source_id} className={`tag kind-${kind} ${i === 0 ? "tag-lead" : ""}`}>
              <header>
                <span className="hole" aria-hidden="true" />
                <span className="kind">{s.type === "fix" && s.origin === "manual" ? "Manual procedure" : (TYPE_LABEL[s.type] ?? s.type)}</span>
                <span className="sid">{s.source_id}</span>
                {i === 0 && <span className="pill pill-lead">Used for the answer</span>}
                <Where where={s.where} />
                {s.status && <span className="pill pill-bad">Outdated</span>}
              </header>
              {s.summary && <h3>{sentence(s.summary.replace(/^alternative: /, "Alternative: ").replace(" -> caused by ", ", caused by "))}</h3>}
              <p>{s.fix ?? s.excerpt}</p>
              <footer>
                {typeof s.confidence === "number" && <Gauge value={s.confidence} />}
                {typeof s.times_worked === "number" && (
                  <span className="muted">
                    Worked {s.times_worked} of {s.times_worked + (s.times_failed ?? 0)} times
                  </span>
                )}
                {s.last_confirmed && <span className="muted">Last confirmed {s.last_confirmed}</span>}
              </footer>
            </article>
          );
        })}
      </div>
    </section>
  );
}
