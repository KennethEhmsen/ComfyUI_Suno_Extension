import { useState } from "react";
import { api, waitJob } from "./api";
import type { CreateResult, Job, Service, Song } from "./api";
import { useStore } from "./store";

/**
 * Every paid action goes the same way: a free dry run first (price + balance), a confirm dialog,
 * then the real call with the form's take number, so a retry of the same inputs replays for free.
 */
export function useCreate(service: Service) {
  const { ask, toast, addRecent, watch, maxCredits } = useStore();
  const [busy, setBusy] = useState<string | null>(null);

  async function run(opts: {
    kind: string;
    label: string;
    params: Record<string, unknown>;
    take: number;
    setTake?: (n: number) => void;
    title?: string;
  }): Promise<CreateResult | null> {
    const body = { kind: opts.kind, params: opts.params, run_number: opts.take, max_credits: maxCredits };
    try {
      setBusy("Checking the price…");
      const dry = await waitJob(await api.post<Job>(`/api/${service}/create`, { ...body, dry_run: true }));
      setBusy(null);
      const limit = maxCredits ? `\n\nYour limit: ${maxCredits} credits per action (Accounts page).` : "";
      const ok = await ask(
        `${opts.label}?`,
        `${dry.text.replace(/ ?Nodes after this one are skipped\.?/g, "")}${limit}\n\nTake #${opts.take}: the same inputs with the same take give the same result again without a new charge.`,
        "Create",
      );
      if (!ok) return null;
      setBusy(service === "suno" ? "Suno is starting…" : "Mozart is working…");
      const res = await waitJob(await api.post<Job>(`/api/${service}/create`, { ...body, dry_run: false }), (j) => {
        if (j.status === "running") setBusy(`${opts.label}… ${Math.round((Date.now() / 1000 - j.started))} s`);
      });
      if (res.ids?.length) {
        const songs: Song[] = res.ids.map((id, i) => ({
          id, service, status: "queued", title: opts.title || `${opts.label} ${i + 1}`,
          created_at: new Date().toISOString(),
        }));
        addRecent(songs);
        watch(service, res.ids);
      }
      opts.setTake?.(opts.take + 1);
      toast(res.text || "Started.", "success");
      return res;
    } catch (e) {
      toast((e as Error).message, "error");
      return null;
    } finally {
      setBusy(null);
    }
  }

  return { run, busy };
}
