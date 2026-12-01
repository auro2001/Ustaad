// PWA wiring: service-worker registration, update prompt, install prompt, online state.
import { useCallback, useEffect, useState } from "react";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

export interface PwaState {
  online: boolean;
  installed: boolean;
  canInstall: boolean;
  iosHint: boolean;
  updateReady: boolean;
  offlineReady: boolean;
  install: () => Promise<void>;
  applyUpdate: () => void;
}

function standalone(): boolean {
  return window.matchMedia?.("(display-mode: standalone)").matches || (navigator as { standalone?: boolean }).standalone === true;
}

export function usePwa(): PwaState {
  const [online, setOnline] = useState(navigator.onLine);
  const [installed, setInstalled] = useState(standalone());
  const [prompt, setPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [waiting, setWaiting] = useState<ServiceWorker | null>(null);
  const [offlineReady, setOfflineReady] = useState(false);

  useEffect(() => {
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    const bip = (e: Event) => {
      e.preventDefault(); // show our own "Install app" button instead of the browser mini-bar
      setPrompt(e as BeforeInstallPromptEvent);
    };
    const done = () => {
      setInstalled(true);
      setPrompt(null);
    };
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    window.addEventListener("beforeinstallprompt", bip);
    window.addEventListener("appinstalled", done);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
      window.removeEventListener("beforeinstallprompt", bip);
      window.removeEventListener("appinstalled", done);
    };
  }, []);

  useEffect(() => {
    // dev server has no sw.js; secure contexts only (HTTPS or localhost)
    if (!import.meta.env.PROD || !("serviceWorker" in navigator) || !window.isSecureContext) return;
    let reg: ServiceWorkerRegistration | undefined;
    const track = (w: ServiceWorker | null) => {
      if (!w) return;
      w.addEventListener("statechange", () => {
        if (w.state === "installed") {
          if (navigator.serviceWorker.controller) setWaiting(w); // an older version is running
          else setOfflineReady(true); // first install
        }
      });
    };
    navigator.serviceWorker
      .register("/sw.js", { scope: "/" })
      .then((r) => {
        reg = r;
        if (r.waiting && navigator.serviceWorker.controller) setWaiting(r.waiting);
        if (r.active && !navigator.serviceWorker.controller) setOfflineReady(true);
        track(r.installing);
        r.addEventListener("updatefound", () => track(r.installing));
      })
      .catch(() => undefined);
    // check for a new version when the tab comes back to the front
    const vis = () => {
      if (document.visibilityState === "visible") void reg?.update().catch(() => undefined);
    };
    document.addEventListener("visibilitychange", vis);
    let reloading = false;
    const onCtl = () => {
      if (reloading) return;
      reloading = true;
      window.location.reload();
    };
    navigator.serviceWorker.addEventListener("controllerchange", onCtl);
    return () => {
      document.removeEventListener("visibilitychange", vis);
      navigator.serviceWorker.removeEventListener("controllerchange", onCtl);
    };
  }, []);

  const install = useCallback(async () => {
    if (!prompt) return;
    await prompt.prompt();
    const { outcome } = await prompt.userChoice;
    if (outcome === "accepted") setInstalled(true);
    setPrompt(null);
  }, [prompt]);

  const applyUpdate = useCallback(() => {
    waiting?.postMessage({ type: "SKIP_WAITING" }); // controllerchange then reloads the page
  }, [waiting]);

  const ua = navigator.userAgent;
  const iosHint = !installed && /iPhone|iPad|iPod/.test(ua) && /Safari/.test(ua) && !/CriOS|FxiOS/.test(ua);

  return { online, installed, canInstall: !!prompt && !installed, iosHint, updateReady: !!waiting, offlineReady, install, applyUpdate };
}
