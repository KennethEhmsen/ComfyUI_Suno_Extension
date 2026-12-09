import { useEffect, useState } from "react";
import { CheckCircle2, ExternalLink, KeyRound, Loader2, LogIn, LogOut, ShieldCheck, UserRound } from "lucide-react";
import { api } from "./api";
import type { Account } from "./api";
import { useStore } from "./store";
import { Field, Num, Text } from "./ui";

function AccountBox({ service, enabled }: { service: "suno" | "mozart"; enabled: boolean }) {
  const [acc, setAcc] = useState<Account | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (!enabled) return setAcc(null);
    setErr(null);
    api.get<Account>(`/api/${service}/account`).then(setAcc).catch((e) => setErr((e as Error).message));
  }, [service, enabled]);
  if (!enabled) return null;
  if (err) return <div className="banner error">{err}</div>;
  if (!acc) return <div className="muted"><Loader2 className="spin" size={14} /> Reading your account…</div>;
  return (
    <div className="stats">
      <div><span>Credits</span><strong className="grad">{acc.credits ?? "?"}</strong></div>
      {acc.plan && <div><span>Plan</span><strong>{String(acc.plan)}</strong></div>}
      {acc.download_credits != null && <div><span>Downloads left</span><strong>{acc.download_credits}</strong></div>}
      {acc.name && <div><span>Account</span><strong>{String(acc.name)}</strong></div>}
    </div>
  );
}

function useLoginPoll(active: boolean) {
  const { refreshStatus } = useStore();
  useEffect(() => {
    if (!active) return;
    const t = setInterval(refreshStatus, 2000);
    return () => clearInterval(t);
  }, [active, refreshStatus]);
}

export function AccountsView() {
  const { suno, mozart, refreshStatus, toast, maxCredits, setMaxCredits } = useStore();
  const [paste, setPaste] = useState("");
  const [key, setKey] = useState("");
  const [info, setInfo] = useState<{ config_dir: string; output_dir: string; version: string } | null>(null);
  useLoginPoll(suno?.login.state === "waiting" || mozart?.login.state === "waiting");
  useEffect(() => {
    api.get<typeof info>("/api/info").then(setInfo).catch(() => {});
  }, []);

  const act = async (fn: () => Promise<unknown>, ok?: string) => {
    try {
      await fn();
      if (ok) toast(ok, "success");
    } catch (e) {
      toast((e as Error).message, "error");
    }
    refreshStatus();
  };

  return (
    <div className="accounts">
      <section className="panel">
        <header className="panel-head"><h1><UserRound size={22} /> Suno</h1>
          {suno?.signed_in && <span className="pill ok"><CheckCircle2 size={14} /> Signed in</span>}</header>
        {suno?.signed_in ? (
          <>
            <AccountBox service="suno" enabled />
            <button className="btn ghost" onClick={() => act(() => api.post("/api/suno/sign-out"), "Signed out of Suno.")}><LogOut size={16} /> Sign out</button>
          </>
        ) : (
          <>
            <p className="muted">Sign in with your suno.com account. Your browser opens Suno's page; when you approve, it comes back here by itself.</p>
            <button className="btn primary" onClick={() => act(() => api.post("/api/suno/sign-in"))}><LogIn size={16} /> Sign in to Suno</button>
            {suno?.login.state === "waiting" && (
              <div className="banner">
                <Loader2 className="spin" size={14} /> Waiting for Suno…{" "}
                {suno.login.auth_url && <a href={suno.login.auth_url} target="_blank" rel="noreferrer">Open the page again <ExternalLink size={12} /></a>}
              </div>
            )}
            {suno?.login.state === "failed" && <div className="banner error">{suno.login.error}</div>}
            <Field label="Didn't come back?" hint="Paste the address your browser ended on (it starts with http://localhost:8765/callback).">
              <div className="inline">
                <Text value={paste} onChange={setPaste} placeholder="http://localhost:8765/callback?code=…" />
                <button className="btn ghost" disabled={!paste} onClick={() => act(() => api.post("/api/suno/sign-in/paste", { url: paste }), "Signed in to Suno.")}>Finish</button>
              </div>
            </Field>
          </>
        )}
      </section>

      <section className="panel">
        <header className="panel-head"><h1><KeyRound size={22} /> Mozart</h1>
          {mozart?.has_key && <span className="pill ok"><CheckCircle2 size={14} /> Key saved</span>}</header>
        {mozart?.has_key ? (
          <>
            <p className="muted">API key {mozart.key} {mozart.key_source === "env" ? "(from MOZART_API_KEY)" : ""}</p>
            <AccountBox service="mozart" enabled />
            {mozart.key_source !== "env" && (
              <button className="btn ghost" onClick={() => act(() => api.del("/api/mozart/key"), "Mozart key removed.")}><LogOut size={16} /> Remove key</button>
            )}
          </>
        ) : (
          <Field label="API key" hint="Create one at mozartai.com → Developers. It is saved on this computer only.">
            <div className="inline">
              <input type="password" value={key} onChange={(e) => setKey(e.target.value)} placeholder="mz_…" />
              <button className="btn primary" disabled={key.length < 8} onClick={() => act(async () => { await api.post("/api/mozart/key", { key }); setKey(""); }, "Mozart key saved.")}>Save</button>
            </div>
          </Field>
        )}
        <div className="divider" />
        <h3>Plan credits (Mozart account)</h3>
        {mozart?.plan_signed_in ? (
          <button className="btn ghost" onClick={() => act(() => api.post("/api/mozart/plan/sign-out"), "Signed out of your Mozart account.")}><LogOut size={16} /> Sign out</button>
        ) : (
          <>
            <p className="muted">Optional. Sign in with your Mozart account to make songs on your plan's credits instead of API credits.</p>
            <button className="btn ghost" onClick={() => act(() => api.post("/api/mozart/plan/sign-in"))}><LogIn size={16} /> Sign in with Mozart</button>
            {mozart?.login.state === "waiting" && <div className="banner"><Loader2 className="spin" size={14} /> Waiting for Mozart…</div>}
            {mozart?.login.state === "failed" && <div className="banner error">{mozart.login.error}</div>}
          </>
        )}
      </section>

      <section className="panel">
        <header className="panel-head"><h1><ShieldCheck size={22} /> Credit safety</h1></header>
        <p className="muted">Every action first shows its price and asks you to confirm. Anything above your limit is refused before it starts.</p>
        <Field label="Limit per action (credits)" hint="0 = no limit">
          <Num value={maxCredits} min={0} max={10000} onChange={setMaxCredits} />
        </Field>
        {info && (
          <div className="paths">
            <div><span>Songs are saved to</span><code>{info.output_dir}</code></div>
            <div><span>Sign-ins are kept in</span><code>{info.config_dir}</code></div>
            <div><span>Version</span><code>{info.version}</code></div>
          </div>
        )}
      </section>
    </div>
  );
}
