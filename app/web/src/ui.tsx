import type { ReactNode } from "react";
import { Info, Loader2, RotateCcw } from "lucide-react";

export function Field({ label, hint, children, right }: { label: string; hint?: string; children: ReactNode; right?: ReactNode }) {
  return (
    <label className="field">
      <span className="field-label">
        {label}
        {right}
      </span>
      {children}
      {hint && <span className="field-hint">{hint}</span>}
    </label>
  );
}

export function Text({ value, onChange, placeholder, rows, max, mono }: {
  value: string; onChange: (v: string) => void; placeholder?: string; rows?: number; max?: number; mono?: boolean;
}) {
  if (rows)
    return (
      <div className="textarea-wrap">
        <textarea className={mono ? "mono" : ""} rows={rows} value={value} placeholder={placeholder}
          maxLength={max} onChange={(e) => onChange(e.target.value)} />
        {max && <span className="count">{value.length}/{max}</span>}
      </div>
    );
  return <input value={value} placeholder={placeholder} maxLength={max} onChange={(e) => onChange(e.target.value)} />;
}

export function Num({ value, onChange, min, max, step }: { value: number; onChange: (v: number) => void; min?: number; max?: number; step?: number }) {
  return <input type="number" value={value} min={min} max={max} step={step} onChange={(e) => onChange(Number(e.target.value))} />;
}

export function Toggle({ on, onChange, label }: { on: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button type="button" className={`toggle ${on ? "on" : ""}`} onClick={() => onChange(!on)} aria-pressed={on}>
      <span className="knob" />
      <span>{label}</span>
    </button>
  );
}

export function Segmented<T extends string>({ value, options, onChange, size }: {
  value: T; options: { value: T; label: ReactNode }[]; onChange: (v: T) => void; size?: "lg";
}) {
  return (
    <div className={`segmented ${size || ""}`}>
      {options.map((o) => (
        <button key={o.value} type="button" className={o.value === value ? "active" : ""} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Select({ value, options, onChange }: { value: string; options: (string | { value: string; label: string })[]; onChange: (v: string) => void }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)}>
      {options.map((o) => typeof o === "string"
        ? <option key={o} value={o}>{o}</option>
        : <option key={o.value} value={o.value}>{o.label}</option>)}
    </select>
  );
}

export function Take({ take, setTake }: { take: number; setTake: (n: number) => void }) {
  return (
    <div className="take" title="The same inputs with the same take give the same songs again, free. A new take makes new songs.">
      <span>Take</span>
      <input type="number" min={1} value={take} onChange={(e) => setTake(Number(e.target.value))} />
      <button type="button" className="icon-btn" onClick={() => setTake(1)} title="Back to take 1"><RotateCcw size={14} /></button>
    </div>
  );
}

export function CreateBar({ busy, disabled, onClick, label, note }: { busy: string | null; disabled?: boolean; onClick: () => void; label: string; note?: string }) {
  return (
    <div className="create-bar">
      <button type="button" className="btn primary big" disabled={!!busy || disabled} onClick={onClick}>
        {busy ? <><Loader2 className="spin" size={18} /> {busy}</> : label}
      </button>
      {note && <span className="note"><Info size={14} /> {note}</span>}
    </div>
  );
}

export function Waves({ active, n = 28 }: { active?: boolean; n?: number }) {
  return (
    <div className={`waves ${active ? "active" : ""}`} aria-hidden>
      {Array.from({ length: n }, (_, i) => (
        <span key={i} style={{ animationDelay: `${(i % 7) * 0.09}s`, height: `${30 + 60 * Math.abs(Math.sin(i * 0.9) * Math.cos(i * 0.31))}%` }} />
      ))}
    </div>
  );
}

export function Empty({ icon, title, children }: { icon: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <div className="empty-icon">{icon}</div>
      <h3>{title}</h3>
      {children}
    </div>
  );
}

export function Logo({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
      <defs>
        <linearGradient id="sfg" x1="0" x2="1">
          <stop offset="0" stopColor="#ff7a1a" />
          <stop offset="1" stopColor="#e2338c" />
        </linearGradient>
      </defs>
      <path d="M6 34c6 0 6-16 12-16s6 28 12 28 6-32 12-32 6 20 14 20" fill="none" stroke="url(#sfg)" strokeWidth="5.5" strokeLinecap="round" />
    </svg>
  );
}
