import { useEffect, useState } from "react";
import { CheckCircle2, Download, GitBranch, HardDriveDownload, Layers, Loader2, Pause, Play, Shuffle, SlidersHorizontal } from "lucide-react";
import { api, audioUrl, savedKey, waitJob } from "./api";
import type { CreateResult, Job, Song } from "./api";
import { Cover, SongCard } from "./SongCard";
import { useStore, useTake } from "./store";
import { useCreate } from "./useCreate";
import { CreateBar, Empty, Field, Num, Segmented, Take, Text, Toggle } from "./ui";
import { Waveform } from "./Waveform";

function Extend({ song }: { song: Song }) {
  const [lyrics, setLyrics] = useState("");
  const [style, setStyle] = useState("");
  const [at, setAt] = useState(0);
  const [take, setTake] = useTake(`suno.extend.${song.id}`);
  const [joining, setJoining] = useState(false);
  const [lastIds, setLastIds] = useState<string[]>([]);
  const { run, busy } = useCreate("suno");
  const { toast, addRecent, watch } = useStore();

  async function join() {
    setJoining(true);
    try {
      const r = await waitJob<{ ids: string[]; text: string }>(await api.post<Job<{ ids: string[]; text: string }>>("/api/suno/full-song", { clip_id: lastIds[0] }));
      addRecent(r.ids.map((id) => ({ id, service: "suno" as const, status: "queued", title: `${song.title} (full)` })));
      watch("suno", r.ids);
      toast("Full song is being joined. It shows under Create.", "success");
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setJoining(false);
    }
  }

  return (
    <>
      <p className="muted">Continue the song with a new part. The result is only the new part; join it to get the whole track.</p>
      <Field label="Lyrics for the new part" hint="Empty = Suno continues on its own.">
        <Text rows={6} mono value={lyrics} onChange={setLyrics} max={5000} />
      </Field>
      <div className="row">
        <Field label="Style" hint="Empty = keep the song's style."><Text value={style} onChange={setStyle} max={1000} /></Field>
        <Field label="Continue at (seconds)" hint="0 = from the end"><Num value={at} min={0} max={1200} step={0.5} onChange={setAt} /></Field>
      </div>
      <div className="row center"><span /><Take take={take} setTake={setTake} /></div>
      <CreateBar busy={busy} label="Extend" note="About 10 credits."
        onClick={async () => {
          const r = await run({ kind: "extend", label: "Extend", take, setTake, title: `${song.title} (extended)`,
            params: { clip_id: song.id, lyrics, style, continue_at: at } });
          if (r?.ids?.length) setLastIds(r.ids);
        }} />
      {lastIds.length > 0 && (
        <button className="btn ghost" onClick={join} disabled={joining}>
          {joining ? <Loader2 className="spin" size={16} /> : <GitBranch size={16} />} Join into one full song (free)
        </button>
      )}
    </>
  );
}

function CoverForm({ song }: { song: Song }) {
  const [style, setStyle] = useState("acoustic folk, warm upright bass, brushed snare");
  const [lyrics, setLyrics] = useState("");
  const [title, setTitle] = useState("");
  const [instrumental, setInstrumental] = useState(false);
  const [take, setTake] = useTake(`${song.service}.cover.${song.id}`);
  const { run, busy } = useCreate(song.service);
  return (
    <>
      <p className="muted">Make a new version of the song in another style.</p>
      <Field label="New style"><Text rows={3} value={style} onChange={setStyle} max={1000} /></Field>
      <Field label="Lyrics" hint={song.service === "suno" ? "Empty = instrumental cover." : "Optional new lyrics."}>
        <Text rows={5} mono value={lyrics} onChange={setLyrics} max={3000} />
      </Field>
      <div className="row"><Field label="Title"><Text value={title} onChange={setTitle} /></Field></div>
      <div className="row center">
        {song.service === "mozart" ? <Toggle on={instrumental} onChange={setInstrumental} label="Instrumental" /> : <span />}
        <Take take={take} setTake={setTake} />
      </div>
      <CreateBar busy={busy} disabled={!style.trim()} label="Make 2 covers"
        note={song.service === "suno" ? "About 10 credits." : "About 27 credits."}
        onClick={() => run({ kind: "cover", label: "Cover", take, setTake, title: title || `${song.title} (cover)`,
          params: song.service === "suno"
            ? { clip_id: song.id, style, lyrics, title }
            : { song_id: song.id, prompt: style, lyrics, title, instrumental } })} />
    </>
  );
}

function StemPlayer({ stem, savedPath, onSaved }: { stem: Song; savedPath?: string | null; onSaved: (path: string) => void }) {
  const { play, playing, toast } = useStore();
  const [saving, setSaving] = useState(false);
  const on = playing?.id === stem.id;
  async function save() {
    if (!stem.save_url) return;
    setSaving(true);
    try {
      const r = await api.post<{ path: string }>(stem.save_url);
      onSaved(r.path);
      toast(`Saved to ${r.path}`, "success");
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setSaving(false);
    }
  }
  return (
    <div className={`stem ${on ? "playing" : ""}`}>
      <button className="play-btn small" onClick={() => play(stem)}>{on ? <Pause size={16} /> : <Play size={16} />}</button>
      <div className="stem-body">
        <div className="stem-head">
          <strong>{stem.title}</strong>
          {savedPath
            ? <span className="saved-badge yes" title={savedPath}><CheckCircle2 size={14} /> Saved</span>
            : savedPath === null && <span className="saved-badge" title="Not in your SongForge folder yet">Not saved</span>}
        </div>
        <Waveform song={stem} active={on} onSeek={(f) => {
          if (!on) play(stem);
          window.dispatchEvent(new CustomEvent("sf-seek", { detail: f }));
        }} />
      </div>
      {!savedPath && stem.save_url && (
        <button className="icon-btn" onClick={save} disabled={saving} title="Save to your SongForge folder">
          {saving ? <Loader2 className="spin" size={16} /> : <HardDriveDownload size={16} />}
        </button>
      )}
      <a className="icon-btn" href={audioUrl(stem, "mp3", true)} title="Download in the browser"><Download size={16} /></a>
    </div>
  );
}

function Stems({ song }: { song: Song }) {
  const [mode, setMode] = useState(song.service === "suno" ? "two" : "twoStem");
  const [take, setTake] = useTake(`${song.service}.stems.${song.id}`);
  const [result, setResult] = useState<CreateResult | null>(null);
  const { run, busy } = useCreate(song.service);
  const [saved, setSaved] = useState<Record<string, string | null>>({});
  const fileTitle = (part: string) => encodeURIComponent(`${song.title} - ${part}`);
  const stems: Song[] = (result?.stems || []).filter((s) => !s.failed).map((s, i) => {
    if (song.service === "suno") {
      const part = `${s.part}${s.take ? ` · take ${s.take}` : ""}`;
      return { id: s.id!, service: "suno", status: "complete", title: part,
        save_url: `/api/suno/save/${s.id}?title=${fileTitle(part)}` };
    }
    const label = s.label || "stem";
    const base = `/api/mozart/stems/${result!.job_id}/${encodeURIComponent(label)}`;
    return { id: `${result!.job_id}-${i}`, service: "mozart", status: "complete", title: label, url: base,
      save_url: `${base}/save?title=${fileTitle(label)}`,
      save_tag: `${(result!.job_id || "").slice(0, 8)}-${label}`.replace(/[<>:"/\\|?*]/g, "_") };
  });
  const keys = stems.map(savedKey).join(",");
  useEffect(() => {
    if (!keys) return;
    api.get<Record<string, string | null>>(`/api/saved?items=${encodeURIComponent(keys)}`).then(setSaved, () => undefined);
  }, [keys]);
  return (
    <>
      <p className="muted">Split the song into separate parts. Waiting for the split can take a few minutes.</p>
      <Field label="Parts">
        <Segmented value={mode} onChange={setMode} options={song.service === "suno"
          ? [{ value: "two", label: "Vocals + instrumental" }, { value: "twelve", label: "12 instruments" }]
          : [{ value: "twoStem", label: "Vocals + instrumental" }, { value: "fourStem", label: "Instruments" }]} />
      </Field>
      <div className="row center"><span /><Take take={take} setTake={setTake} /></div>
      <CreateBar busy={busy} label="Split into stems"
        note={song.service === "suno" ? (mode === "two" ? "About 10 credits." : "About 50 credits.") : "About 23 credits per minute of song."}
        onClick={async () => setResult(await run({ kind: "stems", label: "Split into stems", take, setTake,
          params: song.service === "suno" ? { clip_id: song.id, mode } : { song_id: song.id, mode } }))} />
      {stems.length > 0 && <div className="stems">{stems.map((s) => (
        <StemPlayer key={s.id} stem={s} savedPath={saved[savedKey(s)]}
          onSaved={(path) => setSaved((m) => ({ ...m, [savedKey(s)]: path }))} />
      ))}</div>}
    </>
  );
}

export function StudioView() {
  const { studioSong: song, studioTab, setStudioTab, setView, recent } = useStore();
  if (!song)
    return (
      <section className="panel wide">
        <header className="panel-head"><h1><SlidersHorizontal size={22} /> Studio</h1></header>
        <Empty icon={<SlidersHorizontal size={28} />} title="Pick a song to work on">
          <p>Use the Extend, Cover or Stems buttons on any song, in Create or Library.</p>
          <button className="btn primary" onClick={() => setView("library")}>Open Library</button>
        </Empty>
        {recent.length > 0 && <div className="song-list">{recent.slice(0, 6).map((s) => <SongCard key={s.service + s.id} song={s} compact />)}</div>}
      </section>
    );
  const tabs = [
    ...(song.service === "suno" ? [{ value: "extend" as const, label: <><GitBranch size={15} /> Extend</> }] : []),
    { value: "cover" as const, label: <><Shuffle size={15} /> Cover</> },
    { value: "stems" as const, label: <><Layers size={15} /> Stems</> },
  ];
  const tab = song.service === "mozart" && studioTab === "extend" ? "cover" : studioTab;
  return (
    <div className="split">
      <section className="panel form-panel">
        <header className="panel-head"><h1><SlidersHorizontal size={22} /> Studio</h1></header>
        <div className="studio-song">
          <Cover song={song} size={88} />
          <div>
            <span className={`svc ${song.service}`}>{song.service === "suno" ? "Suno" : "Mozart"}</span>
            <h2>{song.title}</h2>
            {song.style && <p className="muted clamp">{song.style}</p>}
          </div>
        </div>
        <Segmented value={tab} onChange={setStudioTab} options={tabs} />
        <div className="form" key={song.service + song.id + tab}>
          {tab === "extend" && <Extend song={song} />}
          {tab === "cover" && <CoverForm song={song} />}
          {tab === "stems" && <Stems song={song} />}
        </div>
      </section>
      <section className="panel feed">
        <header className="panel-head"><h2>Lyrics</h2></header>
        {song.lyrics ? <pre className="lyrics">{song.lyrics}</pre> : <p className="muted">No lyrics for this song.</p>}
      </section>
    </div>
  );
}
