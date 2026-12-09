import { useState } from "react";
import { AlertTriangle, Download, FolderDown, GitBranch, Layers, Loader2, Pause, Play, Shuffle, X } from "lucide-react";
import { api, audioUrl, fmtTime, isDone, isFailed } from "./api";
import type { Song } from "./api";
import { useStore } from "./store";
import { Waves } from "./ui";

export function Cover({ song, size = 64 }: { song: Song; size?: number }) {
  const hue = [...song.id].reduce((a, c) => a + c.charCodeAt(0), 0) % 60;
  return song.image ? (
    <img className="cover" src={song.image} alt="" width={size} height={size} loading="lazy" />
  ) : (
    <div className="cover gen" style={{ width: size, height: size, filter: `hue-rotate(${hue - 30}deg)` }}>
      <Waves n={7} />
    </div>
  );
}

export function SongCard({ song, compact, onRemove }: { song: Song; compact?: boolean; onRemove?: () => void }) {
  const { play, playing, openStudio, toast } = useStore();
  const [saving, setSaving] = useState(false);
  const ready = isDone(song) || (song.service === "suno" && song.status === "streaming");
  const failed = isFailed(song);
  const isPlaying = playing?.id === song.id;

  async function save() {
    setSaving(true);
    try {
      const fmt = song.service === "mozart" ? "&format=wav" : "";
      const r = await api.post<{ path: string }>(`/api/${song.service}/save/${song.id}?title=${encodeURIComponent(song.title)}${fmt}`);
      toast(`Saved to ${r.path}`, "success");
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className={`song-card ${compact ? "compact" : ""} ${isPlaying ? "playing" : ""}`}>
      <div className="song-art">
        <Cover song={song} size={compact ? 56 : 72} />
        <button className="play-btn" disabled={!ready} onClick={() => play(song)} title={ready ? "Play" : "Not ready yet"}>
          {!ready && !failed ? <Loader2 className="spin" size={20} /> : isPlaying ? <Pause size={20} /> : <Play size={20} />}
        </button>
      </div>
      <div className="song-main">
        <div className="song-title">
          <span className={`svc ${song.service}`}>{song.service === "suno" ? "Suno" : "Mozart"}</span>
          <strong title={song.title}>{song.title}</strong>
        </div>
        <div className="song-meta">
          {failed ? (
            <span className="bad"><AlertTriangle size={13} /> {song.error || "failed"}</span>
          ) : ready ? (
            <span>{fmtTime(song.duration)}{song.style ? ` · ${song.style}` : ""}</span>
          ) : (
            <span className="pending">{song.status || "queued"}… <Waves n={10} active /></span>
          )}
        </div>
      </div>
      <div className="song-actions">
        {ready && (
          <>
            <a className="icon-btn" href={audioUrl(song, "mp3", true)} title="Download mp3"><Download size={16} /></a>
            <button className="icon-btn" onClick={save} disabled={saving} title={`Save to your SongForge folder${song.service === "mozart" ? " (wav)" : ""}`}>
              {saving ? <Loader2 className="spin" size={16} /> : <FolderDown size={16} />}
            </button>
            {song.service === "suno" && (
              <button className="icon-btn" onClick={() => openStudio(song, "extend")} title="Extend"><GitBranch size={16} /></button>
            )}
            <button className="icon-btn" onClick={() => openStudio(song, "cover")} title="Cover"><Shuffle size={16} /></button>
            <button className="icon-btn" onClick={() => openStudio(song, "stems")} title="Stems"><Layers size={16} /></button>
          </>
        )}
        {onRemove && <button className="icon-btn subtle" onClick={onRemove} title="Remove from this list"><X size={16} /></button>}
      </div>
    </div>
  );
}
