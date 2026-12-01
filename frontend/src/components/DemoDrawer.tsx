import { useEffect, useRef, useState } from "react";
import type { DemoStep } from "../types";
import { Icon } from "./Icon";

interface Props {
  open: boolean;
  steps: DemoStep[];
  onClose: () => void;
  onUse?: (text: string) => void;
}

export function DemoDrawer({ open, steps, onClose, onUse }: Props) {
  const [copied, setCopied] = useState<string | null>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (open) closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;

  const copy = async (t: string) => {
    try {
      await navigator.clipboard.writeText(t);
      setCopied(t);
      window.setTimeout(() => setCopied(null), 1500);
    } catch {
      /* clipboard blocked */
    }
  };

  return (
    <aside className="drawer" role="dialog" aria-modal="true" aria-labelledby="demo-h">
      <div className="drawer-head">
        <h2 id="demo-h">
          <span className="chip tone-blue" aria-hidden="true"><Icon name="book" /></span> Demo script
        </h2>
        <button ref={closeRef} className="btn btn-ghost btn-sm btn-icon" onClick={onClose} aria-label="Close demo script">
          <Icon name="close" size={16} />
        </button>
      </div>
      <p className="muted">From docs/DEMO_SCRIPT.md. Say the spoken lines; in mock mode, send the typed ones.</p>
      <ol className="steps">
        {steps.map((s) => (
          <li key={s.n}>
            <h3>
              <span className="stepnum" aria-hidden="true">{s.n}</span> {s.title}
            </h3>
            {s.setup.map((x, i) => (
              <p key={i} className="muted">
                Before: {x}
              </p>
            ))}
            {s.say.map((x, i) => {
              const clean = x.replace(/^\(mock\)\s*/, "").replace(/^"|"$/g, "");
              return (
                <div key={i} className="say">
                  <span>
                    <span className="kind">{x.startsWith("(mock)") ? "Type" : "Say"}</span> {clean}
                  </span>
                  <span className="say-btns">
                    <button className="btn btn-secondary btn-sm" onClick={() => copy(clean)} aria-label={`Copy: ${clean}`}>
                      <Icon name={copied === clean ? "check" : "copy"} size={16} /> {copied === clean ? "Copied" : "Copy"}
                    </button>
                    {onUse && (
                      <button className="btn btn-primary btn-sm" onClick={() => onUse(clean)} aria-label={`Send as typed text: ${clean}`}>
                        <Icon name="send" size={16} /> Send
                      </button>
                    )}
                  </span>
                </div>
              );
            })}
            {s.expect.map((x, i) => (
              <p key={i} className="expect">
                You should see: {x}
              </p>
            ))}
          </li>
        ))}
      </ol>
    </aside>
  );
}
