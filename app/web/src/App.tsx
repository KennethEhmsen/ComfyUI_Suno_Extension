import { CheckCircle2, CircleAlert, Info, Library, SlidersHorizontal, Sparkles, UserRound } from "lucide-react";
import type { ReactNode } from "react";
import { AccountsView } from "./AccountsView";
import { CreateView } from "./CreateView";
import { LibraryView } from "./LibraryView";
import { Player } from "./Player";
import { StudioView } from "./StudioView";
import { useStore } from "./store";
import type { View } from "./store";
import { Logo } from "./ui";

const NAV: { view: View; label: string; icon: ReactNode }[] = [
  { view: "create", label: "Create", icon: <Sparkles size={18} /> },
  { view: "library", label: "Library", icon: <Library size={18} /> },
  { view: "studio", label: "Studio", icon: <SlidersHorizontal size={18} /> },
  { view: "accounts", label: "Accounts", icon: <UserRound size={18} /> },
];

function Dot({ on, label }: { on?: boolean; label: string }) {
  const { setView } = useStore();
  return (
    <button className="status-dot" onClick={() => setView("accounts")}>
      <span className={`dot ${on ? "on" : ""}`} /> {label}
      <span className="muted">{on ? "connected" : "not connected"}</span>
    </button>
  );
}

function Confirm() {
  const { confirm, closeConfirm } = useStore();
  if (!confirm) return null;
  return (
    <div className="modal-back" onClick={() => closeConfirm(false)}>
      <div className="modal" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal>
        <h2>{confirm.title}</h2>
        <p className="pre">{confirm.body}</p>
        <div className="modal-actions">
          <button className="btn ghost" onClick={() => closeConfirm(false)}>Cancel</button>
          <button className="btn primary" autoFocus onClick={() => closeConfirm(true)}>{confirm.confirm}</button>
        </div>
      </div>
    </div>
  );
}

function Toasts() {
  const { toasts } = useStore();
  return (
    <div className="toasts">
      {toasts.map((t) => (
        <div key={t.id} className={`toast ${t.kind}`}>
          {t.kind === "error" ? <CircleAlert size={16} /> : t.kind === "success" ? <CheckCircle2 size={16} /> : <Info size={16} />}
          <span>{t.text}</span>
        </div>
      ))}
    </div>
  );
}

export default function App() {
  const { view, setView, suno, mozart } = useStore();
  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <Logo />
          <div>
            <strong>SongForge</strong>
            <span>Suno &amp; Mozart</span>
          </div>
        </div>
        <nav>
          {NAV.map((n) => (
            <button key={n.view} className={view === n.view ? "active" : ""} onClick={() => setView(n.view)}>
              {n.icon}
              {n.label}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          <Dot on={suno?.signed_in} label="Suno" />
          <Dot on={mozart?.has_key || mozart?.plan_signed_in} label="Mozart" />
        </div>
      </aside>
      <main className="main">
        {view === "create" && <CreateView />}
        {view === "library" && <LibraryView />}
        {view === "studio" && <StudioView />}
        {view === "accounts" && <AccountsView />}
      </main>
      <Player />
      <Confirm />
      <Toasts />
    </div>
  );
}
