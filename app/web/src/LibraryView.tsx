import { useCallback, useEffect, useState } from "react";
import { Library, Loader2, RefreshCw, Search } from "lucide-react";
import { api } from "./api";
import type { Service, Song } from "./api";
import { SongCard } from "./SongCard";
import { useStore } from "./store";
import { Empty, Segmented, Toggle } from "./ui";

export function LibraryView() {
  const { suno, mozart, setView } = useStore();
  const [service, setService] = useState<Service>(() => (localStorage.getItem("sf.libService") as Service) || "suno");
  const [query, setQuery] = useState("");
  const [liked, setLiked] = useState(false);
  const [songs, setSongs] = useState<Song[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const ready = service === "suno" ? suno?.signed_in : mozart?.has_key;

  const load = useCallback(async () => {
    if (!ready) return;
    setLoading(true);
    setError(null);
    try {
      const qs = service === "suno"
        ? `source=${liked ? "liked" : query.trim() ? "search" : "my"}&query=${encodeURIComponent(query)}&limit=40`
        : "limit=40";
      const r = await api.get<{ songs: Song[] }>(`/api/${service}/library?${qs}`);
      const q = query.trim().toLowerCase();
      setSongs(service === "mozart" && q ? r.songs.filter((s) => `${s.title} ${s.style}`.toLowerCase().includes(q)) : r.songs);
    } catch (e) {
      setError((e as Error).message);
      setSongs([]);
    } finally {
      setLoading(false);
    }
  }, [service, query, liked, ready]);

  useEffect(() => {
    localStorage.setItem("sf.libService", service);
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [service, liked, ready]);

  return (
    <section className="panel wide">
      <header className="panel-head">
        <h1><Library size={22} /> Library</h1>
        <Segmented size="lg" value={service} onChange={setService}
          options={[{ value: "suno", label: "Suno" }, { value: "mozart", label: "Mozart" }]} />
      </header>
      <form className="toolbar" onSubmit={(e) => { e.preventDefault(); load(); }}>
        <div className="search">
          <Search size={16} />
          <input placeholder={service === "suno" ? "Search titles and styles" : "Filter by title or prompt"} value={query} onChange={(e) => setQuery(e.target.value)} />
        </div>
        {service === "suno" && <Toggle on={liked} onChange={setLiked} label="Liked" />}
        <button type="submit" className="btn ghost" disabled={loading}>
          {loading ? <Loader2 className="spin" size={16} /> : <RefreshCw size={16} />} Refresh
        </button>
      </form>
      {!ready ? (
        <Empty icon={<Library size={28} />} title={service === "suno" ? "Sign in to Suno to see your songs" : "Add your Mozart API key to see your songs"}>
          <button className="btn primary" onClick={() => setView("accounts")}>Open Accounts</button>
        </Empty>
      ) : error ? (
        <div className="banner error">{error}</div>
      ) : !songs.length && !loading ? (
        <Empty icon={<Library size={28} />} title="No songs found" />
      ) : (
        <div className="song-grid">
          {songs.map((s) => <SongCard key={s.service + s.id} song={s} />)}
        </div>
      )}
    </section>
  );
}
