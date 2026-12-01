export const LANG_LABELS: Record<string, string> = {
  en: "English",
  hi: "Hindi",
  "hi-mixed": "Hindi + English",
  hinglish: "Hinglish",
  ta: "Tamil",
  "ta-mixed": "Tamil + English",
  tanglish: "Tanglish",
  unknown: "—",
};

export function langLabel(code?: string | null): string {
  if (!code) return "—";
  return LANG_LABELS[code] ?? code;
}

export function median(xs: number[]): number | null {
  if (!xs.length) return null;
  const v = [...xs].sort((a, b) => a - b);
  const m = Math.floor(v.length / 2);
  return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
}
