import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { api, isDone, isFailed } from "./api";
import type { MozartStatus, Service, Song, SunoStatus } from "./api";

export type View = "create" | "library" | "studio" | "accounts";

export interface Toast {
  id: number;
  kind: "info" | "error" | "success";
  text: string;
}

export interface Confirm {
  title: string;
  body: string;
  confirm: string;
  resolve: (ok: boolean) => void;
}

interface Store {
  view: View;
  setView: (v: View) => void;
  suno: SunoStatus | null;
  mozart: MozartStatus | null;
  refreshStatus: () => Promise<void>;
  recent: Song[];
  addRecent: (songs: Song[]) => void;
  updateSongs: (songs: Song[]) => void;
  removeRecent: (s: Song) => void;
  playing: Song | null;
  play: (s: Song) => void;
  studioSong: Song | null;
  openStudio: (s: Song, tab?: "extend" | "cover" | "stems") => void;
  studioTab: "extend" | "cover" | "stems";
  setStudioTab: (t: "extend" | "cover" | "stems") => void;
  toasts: Toast[];
  toast: (text: string, kind?: Toast["kind"]) => void;
  confirm: Confirm | null;
  ask: (title: string, body: string, confirm?: string) => Promise<boolean>;
  closeConfirm: (ok: boolean) => void;
  maxCredits: number;
  setMaxCredits: (n: number) => void;
  watch: (service: Service, ids: string[]) => void;
}

const Ctx = createContext<Store | null>(null);

const load = <T,>(key: string, fallback: T): T => {
  try {
    const v = localStorage.getItem(key);
    return v ? (JSON.parse(v) as T) : fallback;
  } catch {
    return fallback;
  }
};

export function StoreProvider({ children }: { children: ReactNode }) {
  const [view, setView] = useState<View>("create");
  const [suno, setSuno] = useState<SunoStatus | null>(null);
  const [mozart, setMozart] = useState<MozartStatus | null>(null);
  const [recent, setRecent] = useState<Song[]>(() => load("sf.recent", []));
  const [playing, setPlaying] = useState<Song | null>(null);
  const [studioSong, setStudioSong] = useState<Song | null>(null);
  const [studioTab, setStudioTab] = useState<"extend" | "cover" | "stems">("extend");
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [confirm, setConfirm] = useState<Confirm | null>(null);
  const [maxCredits, setMaxCreditsState] = useState<number>(() => load("sf.maxCredits", 100));
  const watching = useRef<Record<string, Service>>({});

  useEffect(() => localStorage.setItem("sf.recent", JSON.stringify(recent.slice(0, 60))), [recent]);

  const toast = useCallback((text: string, kind: Toast["kind"] = "info") => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t, { id, kind, text }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), kind === "error" ? 9000 : 5000);
  }, []);

  const refreshStatus = useCallback(async () => {
    const [s, m] = await Promise.allSettled([
      api.get<SunoStatus>("/api/suno/status"),
      api.get<MozartStatus>("/api/mozart/status"),
    ]);
    if (s.status === "fulfilled") setSuno(s.value);
    if (m.status === "fulfilled") setMozart(m.value);
  }, []);

  useEffect(() => {
    refreshStatus();
  }, [refreshStatus]);

  const addRecent = useCallback((songs: Song[]) => {
    setRecent((r) => {
      const ids = new Set(songs.map((s) => s.service + s.id));
      return [...songs, ...r.filter((x) => !ids.has(x.service + x.id))];
    });
  }, []);

  const updateSongs = useCallback((songs: Song[]) => {
    const byKey = new Map(songs.map((s) => [s.service + s.id, s]));
    setRecent((r) => r.map((x) => ({ ...x, ...(byKey.get(x.service + x.id) || {}) })));
    setPlaying((p) => (p && byKey.has(p.service + p.id) ? { ...p, ...byKey.get(p.service + p.id)! } : p));
  }, []);

  const removeRecent = useCallback((s: Song) => {
    setRecent((r) => r.filter((x) => !(x.id === s.id && x.service === s.service)));
  }, []);

  // Poll songs that are still being made until they finish.
  const watch = useCallback((service: Service, ids: string[]) => {
    ids.forEach((id) => (watching.current[id] = service));
  }, []);

  useEffect(() => {
    recent.filter((s) => !isDone(s) && !isFailed(s)).forEach((s) => (watching.current[s.id] = s.service));
    const t = setInterval(async () => {
      const entries = Object.entries(watching.current);
      for (const service of ["suno", "mozart"] as Service[]) {
        const ids = entries.filter(([, sv]) => sv === service).map(([id]) => id);
        if (!ids.length) continue;
        try {
          const res = await api.get<{ songs: Song[] }>(`/api/${service}/songs?ids=${ids.join(",")}`);
          updateSongs(res.songs);
          res.songs.forEach((s) => {
            if (isDone(s) || isFailed(s)) delete watching.current[s.id];
          });
        } catch {
          /* try again next tick */
        }
      }
    }, 5000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const ask = useCallback(
    (title: string, body: string, confirmText = "Create") =>
      new Promise<boolean>((resolve) => setConfirm({ title, body, confirm: confirmText, resolve })),
    [],
  );
  const closeConfirm = useCallback(
    (ok: boolean) =>
      setConfirm((c) => {
        c?.resolve(ok);
        return null;
      }),
    [],
  );

  const setMaxCredits = useCallback((n: number) => {
    setMaxCreditsState(n);
    localStorage.setItem("sf.maxCredits", JSON.stringify(n));
  }, []);

  const play = useCallback((s: Song) => {
    setPlaying((p) => {
      if (p && p.id === s.id && p.service === s.service) {
        window.dispatchEvent(new Event("sf-toggle"));
        return p;
      }
      return s;
    });
  }, []);

  const openStudio = useCallback((s: Song, tab?: "extend" | "cover" | "stems") => {
    setStudioSong(s);
    if (tab) setStudioTab(tab);
    setView("studio");
  }, []);

  const value = useMemo<Store>(
    () => ({
      view, setView, suno, mozart, refreshStatus, recent, addRecent, updateSongs, removeRecent,
      playing, play, studioSong, openStudio, studioTab, setStudioTab, toasts, toast,
      confirm, ask, closeConfirm, maxCredits, setMaxCredits, watch,
    }),
    [view, suno, mozart, refreshStatus, recent, addRecent, updateSongs, removeRecent, playing, play, studioSong,
     openStudio, studioTab, toasts, toast, confirm, ask, closeConfirm, maxCredits, setMaxCredits, watch],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useStore = () => {
  const s = useContext(Ctx);
  if (!s) throw new Error("StoreProvider missing");
  return s;
};

/** Persisted run number ("take") per form. */
export function useTake(key: string): [number, (n: number) => void] {
  const [n, setN] = useState<number>(() => load(`sf.take.${key}`, 1));
  const set = (v: number) => {
    const x = Math.max(1, Math.floor(v) || 1);
    setN(x);
    localStorage.setItem(`sf.take.${key}`, JSON.stringify(x));
  };
  return [n, set];
}
