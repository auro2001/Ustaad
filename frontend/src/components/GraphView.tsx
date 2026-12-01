import { useEffect, useRef, useState } from "react";
import cytoscape, { type Core, type ElementDefinition } from "cytoscape";
import type { GraphData, GraphNode } from "../types";
import { Icon, PanelTitle } from "./Icon";

// Colour AND shape per type, so the legend does not depend on colour alone.
const STYLE: Record<string, { color: string; shape: cytoscape.Css.NodeShape; label: string }> = {
  MachineType: { color: "#9DB4CC", shape: "round-rectangle", label: "Machine type" },
  Symptom: { color: "#F0A33A", shape: "diamond", label: "Symptom" },
  RootCause: { color: "#EF6B61", shape: "triangle", label: "Root cause" },
  Fix: { color: "#45C07A", shape: "ellipse", label: "Fix" },
  ManualChunk: { color: "#9C82EA", shape: "rectangle", label: "Manual" },
  Ticket: { color: "#3B7DDD", shape: "hexagon", label: "Ticket" },
  ChatNote: { color: "#2FB8A6", shape: "round-hexagon", label: "Chat" },
  Technician: { color: "#C9D1D9", shape: "vee", label: "Technician" },
  Client: { color: "#F2F4F5", shape: "star", label: "This site" },
};

function short(s: string, n = 34) {
  return s.length > n ? s.slice(0, n - 1) + "…" : s;
}

interface Props {
  graph: GraphData | null;
  title: string;
}

export function GraphView({ graph, title }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const cy = useRef<Core | null>(null);
  const [selected, setSelected] = useState<GraphNode | null>(null);

  useEffect(() => {
    if (!box.current) return;
    const inst = cytoscape({
      container: box.current,
      wheelSensitivity: 0.25,
      style: [
        {
          selector: "node",
          style: {
            "background-color": "data(color)",
            shape: "data(shape)" as unknown as cytoscape.Css.NodeShape,
            label: "data(short)",
            color: "#F2F4F5",
            "font-family": "Barlow, sans-serif",
            "font-size": 9,
            "text-outline-color": "#1E262E",
            "text-outline-width": 2,
            "text-wrap": "wrap",
            "text-max-width": "90px",
            "text-valign": "bottom",
            "text-margin-y": 3,
            width: 18,
            height: 18,
            opacity: 0.55,
            "border-width": 0,
          },
        },
        { selector: "node[?used]", style: { opacity: 1, width: 30, height: 30, "border-width": 3, "border-color": "#F2F4F5", "font-size": 11, "font-weight": "bold" } },
        { selector: "node[status = 'superseded']", style: { "border-style": "dashed", "border-width": 2, "border-color": "#F0635A", opacity: 0.4 } },
        { selector: "node.fresh", style: { "border-width": 5, "border-color": "#45C07A", opacity: 1, width: 36, height: 36 } },
        { selector: "node:selected", style: { "border-width": 4, "border-color": "#3B7DDD" } },
        {
          selector: "edge",
          style: {
            width: 1,
            "line-color": "#46525E",
            "target-arrow-color": "#46525E",
            "target-arrow-shape": "triangle",
            "curve-style": "bezier",
            "arrow-scale": 0.6,
            label: "",
            "font-size": 7,
            color: "#AEB9C4",
            "text-outline-color": "#1E262E",
            "text-outline-width": 2,
          },
        },
        { selector: "edge[?used]", style: { width: 3, "line-color": "#F2F4F5", "target-arrow-color": "#F2F4F5", label: "data(rel)" } },
        { selector: "edge[rel = 'SUPERSEDES']", style: { "line-style": "dashed", "line-color": "#F0635A" } },
      ],
    });
    inst.on("tap", "node", (e) => setSelected(e.target.data("raw") as GraphNode));
    inst.on("tap", (e) => {
      if (e.target === inst) setSelected(null);
    });
    cy.current = inst;
    return () => inst.destroy();
  }, []);

  useEffect(() => {
    const inst = cy.current;
    if (!inst || !graph) return;
    const merge = graph.reason === "learned";
    const els: ElementDefinition[] = [];
    // the whole-graph overview is too dense to label every node; click a node to read it
    const dense = graph.nodes.length > 30;
    for (const n of graph.nodes) {
      const st = STYLE[n.type] ?? { color: "#999", shape: "ellipse" as const };
      els.push({
        group: "nodes",
        data: { id: n.id, short: dense && !n.used ? "" : short(`${n.id}\n${n.label}`), color: st.color, shape: st.shape, used: !!n.used, status: n.status, raw: n },
      });
    }
    for (const e of graph.edges) {
      els.push({ group: "edges", data: { id: `${e.src}|${e.rel}|${e.dst}`, source: e.src, target: e.dst, rel: e.rel, used: !!e.used } });
    }
    if (merge) {
      // "it learns": keep the current graph, add new nodes, animate them in
      inst.nodes().forEach((n) => {
        n.data("used", false);
      });
      inst.edges().forEach((e) => {
        e.data("used", false);
      });
      for (const el of els) {
        const existing = inst.getElementById(el.data.id as string);
        if (existing.nonempty()) existing.data(el.data);
        else inst.add(el);
      }
    } else {
      inst.elements().remove();
      inst.add(els);
    }
    const layout = inst.layout({ name: "cose", animate: false, padding: 18, nodeRepulsion: () => 9000, idealEdgeLength: () => 70 } as cytoscape.LayoutOptions);
    layout.run();
    for (const id of graph.new_ids ?? []) {
      const n = inst.getElementById(id);
      if (n.empty()) continue;
      n.addClass("fresh");
      n.animate({ style: { width: 46, height: 46 } }, { duration: 450 })
        .animate({ style: { width: 30, height: 30 } }, { duration: 450 })
        .animate({ style: { width: 46, height: 46 } }, { duration: 450 })
        .animate({ style: { width: 30, height: 30 } }, { duration: 450, complete: () => window.setTimeout(() => n.removeClass("fresh"), 4000) });
    }
    setSelected(null);
  }, [graph]);

  const used = graph?.used_ids.length ?? 0;
  return (
    <section className="panel graph-panel tone-line-violet" aria-labelledby="graph-h">
      <PanelTitle id="graph-h" icon="graph" tone="violet" extra={<span className="count">{title}</span>}>
        Knowledge graph
      </PanelTitle>
      <div
        ref={box}
        className="graph"
        role="img"
        aria-label={`Knowledge graph with ${graph?.nodes.length ?? 0} nodes, ${used} used for the current answer. Click a node for details.`}
      />
      {graph && graph.nodes.length === 0 && (
        <p className="graph-empty">Nothing in the knowledge graph matched this question.</p>
      )}
      <ul className="legend" aria-label="Legend">
        {Object.entries(STYLE).map(([k, v]) => (
          <li key={k}>
            <span className={`sw sw-${v.shape}`} style={{ background: v.color }} aria-hidden="true" />
            {v.label}
          </li>
        ))}
        <li>
          <span className="sw sw-used" aria-hidden="true" /> Used for this answer (thick outline, labelled links)
        </li>
      </ul>
      {graph && graph.used_ids.length > 0 && (
        <p className="path" aria-label="Grounding path">
          Grounded on {graph.used_ids.join(", ")}
        </p>
      )}
      {selected && (
        <div className="node-detail" role="dialog" aria-label={`Node ${selected.id}`}>
          <div className="card-top">
            <span className="sid">{selected.id}</span>
            <span className="pill">{STYLE[selected.type]?.label ?? selected.type}</span>
            {selected.status === "superseded" && <span className="pill pill-bad">Superseded</span>}
            {typeof selected.confidence === "number" && <span className="pill pill-good">{Math.round(selected.confidence * 100)}% confident</span>}
            {selected.where && <span className="pill">{selected.where}</span>}
            <button className="btn btn-ghost btn-sm btn-icon" onClick={() => setSelected(null)} aria-label="Close node details">
              <Icon name="close" size={16} />
            </button>
          </div>
          <strong>{selected.label}</strong>
          {selected.text && <p>{selected.text}</p>}
        </div>
      )}
    </section>
  );
}
