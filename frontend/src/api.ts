// Small REST helper. The demo token (if the server requires one) comes from ?token= or localStorage.

const KEY = "ustaad.token";

export function getToken(): string {
  const fromUrl = new URLSearchParams(location.search).get("token");
  if (fromUrl) {
    try {
      localStorage.setItem(KEY, fromUrl);
    } catch {
      /* storage blocked */
    }
    return fromUrl;
  }
  try {
    return localStorage.getItem(KEY) ?? "";
  } catch {
    return "";
  }
}

export function setToken(t: string): void {
  try {
    localStorage.setItem(KEY, t);
  } catch {
    /* ignore */
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const t = getToken();
  if (t) headers.set("X-Demo-Token", t);
  const res = await fetch(path, { ...init, headers });
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return (await res.json()) as T;
}

export function wsUrl(params: Record<string, string>): string {
  const q = new URLSearchParams(params);
  const t = getToken();
  if (t) q.set("token", t);
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${location.host}/ws?${q.toString()}`;
}
