// Small stroke icon set (24px grid, 1.8px stroke). Decorative by default: pair with visible text.

const PATHS: Record<string, string> = {
  mic: "M12 3a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3zM5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21",
  stop: "M6 6h12v12H6z",
  send: "M4 12l16-8-6 16-2.5-6.5L4 12z",
  sliders: "M4 7h10M18 7h2M4 17h4M12 17h8M14 4v6M8 14v6",
  book: "M5 4h9a4 4 0 0 1 4 4v12H9a4 4 0 0 1-4-4V4zM5 16a3 3 0 0 1 3-3h10",
  copy: "M9 9h10v11H9zM5 15V4h10",
  check: "M5 12.5l4.5 4.5L19 7",
  close: "M6 6l12 12M18 6L6 18",
  chat: "M4 5h16v11H9l-5 4V5z",
  search: "M11 4a7 7 0 1 1 0 14 7 7 0 0 1 0-14zM16.5 16.5L21 21",
  graph: "M6 7a2 2 0 1 0 0-.01M18 6a2 2 0 1 0 0-.01M12 18a2 2 0 1 0 0-.01M7.7 7.8l3.2 8.4M16.4 7.4l-3.4 8.8M8 6.6l8-.4",
  layers: "M12 4l9 5-9 5-9-5 9-5zM3 14l9 5 9-5",
  clipboard: "M9 4h6v3H9zM7 5H5v15h14V5h-2M8 12h8M8 16h5",
  help: "M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7v.5M12 17.5v.01M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18z",
  terminal: "M4 5h16v14H4zM8 10l3 2-3 2M13 15h3",
  volume: "M4 10h4l5-4v12l-5-4H4zM16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11",
  arrowUp: "M12 19V5M6 11l6-6 6 6",
  download: "M12 4v11M7 10l5 5 5-5M5 20h14",
  wave: "M3 12h2M7 8v8M11 5v14M15 9v6M19 11v2",
  hand: "M8 11V5.5a1.5 1.5 0 0 1 3 0V11M11 10V4.5a1.5 1.5 0 0 1 3 0V11M14 10.5V6a1.5 1.5 0 0 1 3 0v8a6 6 0 0 1-6 6h-.5A5.5 5.5 0 0 1 5 14.5V12a1.5 1.5 0 0 1 3 0",
};

export function Icon({ name, size = 18, className }: { name: keyof typeof PATHS | string; size?: number; className?: string }) {
  return (
    <svg
      className={`icon ${className ?? ""}`}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d={PATHS[name] ?? ""} />
    </svg>
  );
}

/** Panel heading with a tinted icon chip; `tone` picks the panel's meaning colour. */
export function PanelTitle({ id, icon, tone, children, extra }: {
  id: string; icon: string; tone: string; children: React.ReactNode; extra?: React.ReactNode;
}) {
  return (
    <div className="ptitle">
      <span className={`chip tone-${tone}`}>
        <Icon name={icon} size={18} />
      </span>
      <h2 id={id}>{children}</h2>
      {extra}
    </div>
  );
}
