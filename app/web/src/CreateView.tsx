import { useEffect, useState } from "react";
import { Music2, Sparkles, Wand2 } from "lucide-react";
import { api } from "./api";
import type { Recipe, Service } from "./api";
import { SongCard } from "./SongCard";
import { useStore, useTake } from "./store";
import { useCreate } from "./useCreate";
import { CreateBar, Empty, Field, Num, Segmented, Select, Take, Text, Toggle } from "./ui";

const VOCALS = [
  { value: "auto", label: "Any voice" },
  { value: "female", label: "Female" },
  { value: "male", label: "Male" },
];

function NeedSignIn({ service }: { service: Service }) {
  const { setView } = useStore();
  return (
    <div className="banner warn">
      {service === "suno" ? "Sign in to Suno first." : "Add your Mozart API key first."}{" "}
      <button className="link" onClick={() => setView("accounts")}>Open Accounts</button>
    </div>
  );
}

function SunoQuick() {
  const [description, setDescription] = useState("An upbeat synthwave song about driving through a neon city at night");
  const [instrumental, setInstrumental] = useState(false);
  const [title, setTitle] = useState("");
  const [duration, setDuration] = useState(0);
  const [take, setTake] = useTake("suno.simple");
  const { run, busy } = useCreate("suno");
  return (
    <>
      <Field label="Describe your song" hint="Genre, mood, instruments and what it's about. Suno writes the lyrics.">
        <Text rows={5} max={500} value={description} onChange={setDescription} />
      </Field>
      <div className="row">
        <Field label="Title" hint="Optional"><Text value={title} onChange={setTitle} max={100} /></Field>
        <Field label="Length (seconds)" hint="0 = Suno decides"><Num value={duration} min={0} max={360} onChange={setDuration} /></Field>
      </div>
      <div className="row center">
        <Toggle on={instrumental} onChange={setInstrumental} label="Instrumental" />
        <Take take={take} setTake={setTake} />
      </div>
      <CreateBar busy={busy} disabled={!description.trim() && !instrumental} label="Create 2 songs"
        note="About 10 credits. You see the price before anything is charged."
        onClick={() => run({ kind: "simple", label: "Create songs", take, setTake, title: title || undefined,
          params: { description, instrumental, title, duration_seconds: duration } })} />
    </>
  );
}

function SunoCustom({ preset }: { preset?: Recipe | null }) {
  const [lyrics, setLyrics] = useState("[Verse 1]\n\n[Chorus]\n");
  const [style, setStyle] = useState("");
  const [title, setTitle] = useState("");
  const [exclude, setExclude] = useState("");
  const [instrumental, setInstrumental] = useState(false);
  const [vocal, setVocal] = useState("auto");
  const [duration, setDuration] = useState(0);
  const [take, setTake] = useTake("suno.custom");
  const { run, busy } = useCreate("suno");
  useEffect(() => {
    if (preset) {
      setLyrics(preset.lyrics);
      setStyle(preset.style);
      setTitle(preset.title);
      setExclude(preset.exclude);
    }
  }, [preset]);
  return (
    <>
      <Field label="Lyrics" hint="Use [Verse], [Chorus], [Bridge] to mark sections.">
        <Text rows={9} mono max={5000} value={lyrics} onChange={setLyrics} />
      </Field>
      <Field label="Style" hint="Genre, tempo, key, instruments, voice.">
        <Text rows={3} max={1000} value={style} onChange={setStyle} />
      </Field>
      <div className="row">
        <Field label="Title"><Text value={title} onChange={setTitle} max={100} /></Field>
        <Field label="Leave out" hint="Things you don't want"><Text value={exclude} onChange={setExclude} max={1000} /></Field>
      </div>
      <div className="row">
        <Field label="Voice"><Select value={vocal} options={VOCALS} onChange={setVocal} /></Field>
        <Field label="Length (seconds)" hint="0 = Suno decides"><Num value={duration} min={0} max={360} onChange={setDuration} /></Field>
      </div>
      <div className="row center">
        <Toggle on={instrumental} onChange={setInstrumental} label="Instrumental" />
        <Take take={take} setTake={setTake} />
      </div>
      <CreateBar busy={busy} disabled={!lyrics.trim() && !instrumental} label="Create 2 songs"
        note="About 10 credits. You see the price before anything is charged."
        onClick={() => run({ kind: "custom", label: "Create songs", take, setTake, title: title || undefined,
          params: { lyrics, style, title, exclude, instrumental, vocal_gender: vocal, duration_seconds: duration } })} />
    </>
  );
}

function SunoRecipes({ onPick }: { onPick: (r: Recipe) => void }) {
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  useEffect(() => {
    api.get<{ recipes: Recipe[] }>("/api/suno/recipes").then((r) => setRecipes(r.recipes)).catch(() => {});
  }, []);
  return (
    <div className="recipes">
      <p className="muted">Ready-made songs from the Suno lyrics and styles guide. Pick one to fill in the Custom form, then change what you like.</p>
      <div className="recipe-grid">
        {recipes.map((r) => (
          <button key={r.label} className="recipe" onClick={() => onPick(r)}>
            <span className="genre">{r.genre}</span>
            <strong>{r.title}</strong>
            <span className="style">{r.style.slice(0, 110)}…</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function MozartSong() {
  const [prompt, setPrompt] = useState("An upbeat synthwave song about driving through a neon city at night, gated drums, warm analog bass, female vocals");
  const [lyrics, setLyrics] = useState("");
  const [title, setTitle] = useState("");
  const [instrumental, setInstrumental] = useState(false);
  const [take, setTake] = useTake("mozart.song");
  const { run, busy } = useCreate("mozart");
  return (
    <>
      <Field label="Describe your song" hint="Style, mood, instruments, voice, topic.">
        <Text rows={5} max={10000} value={prompt} onChange={setPrompt} />
      </Field>
      <Field label="Lyrics" hint="Optional. Empty = Mozart writes them.">
        <Text rows={6} mono max={3000} value={lyrics} onChange={setLyrics} />
      </Field>
      <div className="row">
        <Field label="Title"><Text value={title} onChange={setTitle} max={200} /></Field>
      </div>
      <div className="row center">
        <Toggle on={instrumental} onChange={(v) => { setInstrumental(v); if (v) setLyrics(""); }} label="Instrumental" />
        <Take take={take} setTake={setTake} />
      </div>
      <CreateBar busy={busy} disabled={!prompt.trim()} label="Create 2 songs" note="25 credits on your API key."
        onClick={() => run({ kind: "song", label: "Create songs", take, setTake, title: title || undefined,
          params: { prompt, lyrics, title, instrumental } })} />
    </>
  );
}

const INSTRUMENTS = ["drums", "bass", "keys", "guitar", "synth", "strings", "pad", "vocal_chops", "other"];
const KEYS = ["C", "C#", "Db", "D", "D#", "Eb", "E", "F", "F#", "Gb", "G", "G#", "Ab", "A", "A#", "Bb", "B"];

function MozartLoop() {
  const [instrument, setInstrument] = useState("drums");
  const [prompt, setPrompt] = useState("Tight minimal techno groove, punchy kick, crisp hats");
  const [bpm, setBpm] = useState(124);
  const [key, setKey] = useState("A");
  const [mode, setMode] = useState("minor");
  const [bars, setBars] = useState("8");
  const [take, setTake] = useTake("mozart.loop");
  const { run, busy } = useCreate("mozart");
  return (
    <>
      <Field label="Instrument"><Segmented value={instrument} onChange={setInstrument}
        options={INSTRUMENTS.map((i) => ({ value: i, label: i.replace("_", " ") }))} /></Field>
      <Field label="Sound" hint="Describe the groove or sound."><Text rows={3} value={prompt} onChange={setPrompt} max={1000} /></Field>
      <div className="row">
        <Field label="BPM"><Num value={bpm} min={40} max={240} onChange={setBpm} /></Field>
        <Field label="Key"><Select value={key} options={KEYS} onChange={setKey} /></Field>
        <Field label="Scale"><Select value={mode} options={["minor", "major"]} onChange={setMode} /></Field>
        <Field label="Bars"><Select value={bars} options={["8", "16", "32", "64"]} onChange={setBars} /></Field>
      </div>
      <div className="row center"><span /><Take take={take} setTake={setTake} /></div>
      <CreateBar busy={busy} label="Create 2 loops" note="About 33 credits per minute of loop."
        onClick={() => run({ kind: "loop", label: "Create loops", take, setTake,
          params: { instrument, prompt, bpm, key, key_mode: mode, bars } })} />
    </>
  );
}

function MozartPlan() {
  const { mozart, setView } = useStore();
  const [prompt, setPrompt] = useState("Warm indie folk song about a long train ride, acoustic guitar, soft harmonies");
  const [lyrics, setLyrics] = useState("");
  const [title, setTitle] = useState("");
  const [vocal, setVocal] = useState("auto");
  const [instrumental, setInstrumental] = useState(false);
  const [take, setTake] = useTake("mozart.plan");
  const { run, busy } = useCreate("mozart");
  if (!mozart?.plan_signed_in)
    return <div className="banner warn">This uses your Mozart plan credits and needs your Mozart account sign-in. <button className="link" onClick={() => setView("accounts")}>Open Accounts</button></div>;
  return (
    <>
      <Field label="Describe your song"><Text rows={4} value={prompt} onChange={setPrompt} max={10000} /></Field>
      <Field label="Lyrics" hint="Optional"><Text rows={5} mono value={lyrics} onChange={setLyrics} max={3000} /></Field>
      <div className="row">
        <Field label="Title"><Text value={title} onChange={setTitle} /></Field>
        <Field label="Voice"><Select value={vocal} options={[...VOCALS, { value: "neutral", label: "Neutral" }]} onChange={setVocal} /></Field>
      </div>
      <div className="row center">
        <Toggle on={instrumental} onChange={setInstrumental} label="Instrumental" />
        <Take take={take} setTake={setTake} />
      </div>
      <CreateBar busy={busy} label="Create 2 songs" note="Uses your Mozart plan credits."
        onClick={() => run({ kind: "plan_song", label: "Create songs", take, setTake, title: title || undefined,
          params: { prompt, lyrics, title, instrumental, vocal_gender: vocal } })} />
    </>
  );
}

export function CreateView() {
  const { suno, mozart, recent, removeRecent } = useStore();
  const [service, setService] = useState<Service>(() => (localStorage.getItem("sf.service") as Service) || "suno");
  const [sunoMode, setSunoMode] = useState<"quick" | "custom" | "recipes">("quick");
  const [mozMode, setMozMode] = useState<"song" | "loop" | "plan">("song");
  const [preset, setPreset] = useState<Recipe | null>(null);
  useEffect(() => localStorage.setItem("sf.service", service), [service]);

  return (
    <div className="split">
      <section className="panel form-panel">
        <header className="panel-head">
          <h1><Sparkles size={22} /> Create</h1>
          <Segmented size="lg" value={service} onChange={setService}
            options={[{ value: "suno", label: "Suno" }, { value: "mozart", label: "Mozart" }]} />
        </header>
        {service === "suno" ? (
          <>
            <Segmented value={sunoMode} onChange={setSunoMode} options={[
              { value: "quick", label: "Quick" }, { value: "custom", label: "Custom" }, { value: "recipes", label: "Recipes" }]} />
            {suno && !suno.signed_in && <NeedSignIn service="suno" />}
            <div className="form">
              {sunoMode === "quick" && <SunoQuick />}
              {sunoMode === "custom" && <SunoCustom preset={preset} />}
              {sunoMode === "recipes" && <SunoRecipes onPick={(r) => { setPreset(r); setSunoMode("custom"); }} />}
            </div>
          </>
        ) : (
          <>
            <Segmented value={mozMode} onChange={setMozMode} options={[
              { value: "song", label: "Song" }, { value: "loop", label: "Instrument loop" }, { value: "plan", label: "Plan credits" }]} />
            {mozart && !mozart.has_key && mozMode !== "plan" && <NeedSignIn service="mozart" />}
            <div className="form">
              {mozMode === "song" && <MozartSong />}
              {mozMode === "loop" && <MozartLoop />}
              {mozMode === "plan" && <MozartPlan />}
            </div>
          </>
        )}
      </section>
      <section className="panel feed">
        <header className="panel-head"><h2><Music2 size={18} /> Your new songs</h2></header>
        {recent.length ? (
          <div className="song-list">
            {recent.map((s) => <SongCard key={s.service + s.id} song={s} compact onRemove={() => removeRecent(s)} />)}
          </div>
        ) : (
          <Empty icon={<Wand2 size={28} />} title="Nothing here yet">
            <p>Songs you create show up here while they are made. Play them as soon as they are ready.</p>
          </Empty>
        )}
      </section>
    </div>
  );
}
