export type Service = "suno" | "mozart";

export interface Song {
  id: string;
  service: Service;
  title: string;
  status: string;
  duration?: number | null;
  style?: string;
  lyrics?: string;
  image?: string | null;
  has_audio?: boolean;
  created_at?: string | null;
  is_stem?: boolean;
  error?: string | null;
  /** A direct audio address (stems). */
  url?: string;
  /** Stems: where to POST to save into the SongForge folder, and the file's short id. */
  save_url?: string;
  save_tag?: string;
}

/** The key /api/saved uses for a song or stem. */
export const savedKey = (s: Song) => `${s.service}:${s.save_tag || s.id.slice(0, 8).replace(/[<>:"/\\|?*]/g, "_")}`;

export interface Job<R = CreateResult> {
  id: string;
  kind: string;
  label: string;
  status: "running" | "done" | "failed";
  result: R | null;
  error: string | null;
  started: number;
  finished: number | null;
}

export interface CreateResult {
  dry_run: boolean;
  text: string;
  price?: number | null;
  ids?: string[];
  job_id?: string;
  stems?: { id?: string; label?: string; part?: string; take?: number; failed?: boolean; title?: string }[];
}

export interface Account {
  name?: string | null;
  plan?: string | null;
  credits?: number | string | null;
  download_credits?: number | null;
  summary: string;
  error?: string | null;
}

export interface LoginState {
  state: "idle" | "waiting" | "done" | "failed";
  error: string | null;
  auth_url: string | null;
}

export interface SunoStatus {
  signed_in: boolean;
  login: LoginState;
}

export interface MozartStatus {
  has_key: boolean;
  key: string;
  key_source: string;
  plan_signed_in: boolean;
  login: LoginState;
}

export interface Recipe {
  label: string;
  genre: string;
  title: string;
  lyrics: string;
  style: string;
  exclude: string;
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  let data: any = null;
  try {
    data = await res.json();
  } catch {
    /* empty body */
  }
  if (!res.ok) throw new Error(data?.error || data?.detail?.[0]?.msg || data?.detail || `HTTP ${res.status}`);
  return data as T;
}

export const api = {
  get: <T,>(p: string) => call<T>("GET", p),
  post: <T,>(p: string, b: unknown = {}) => call<T>("POST", p, b),
  del: <T,>(p: string) => call<T>("DELETE", p),
};

export const audioUrl = (s: { service: Service; id: string; url?: string }, format = "mp3", download = false) =>
  s.url ? `${s.url}${download ? (s.url.includes("?") ? "&" : "?") + "download=1" : ""}`
  : s.service === "suno"
    ? `/api/suno/audio/${s.id}${download ? "?download=1" : ""}`
    : `/api/mozart/audio/${s.id}?format=${format}${download ? "&download=1" : ""}`;

export async function waitJob<R = CreateResult>(job: Job<R>, onTick?: (j: Job<R>) => void): Promise<R> {
  let j = job;
  while (j.status === "running") {
    await new Promise((r) => setTimeout(r, 1500));
    j = await api.get<Job<R>>(`/api/jobs/${j.id}`);
    onTick?.(j);
  }
  if (j.status === "failed") throw new Error(j.error || "The job failed.");
  return j.result as R;
}

export const isDone = (s: Song) =>
  ["complete", "completed", "succeeded", "done", "success"].includes(s.status);
export const isFailed = (s: Song) => ["error", "failed", "cancelled", "canceled"].includes(s.status);

export function fmtTime(sec?: number | null) {
  if (sec == null || !isFinite(sec)) return "–:––";
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}
