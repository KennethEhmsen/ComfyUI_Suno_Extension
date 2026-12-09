import { useEffect, useRef, useState } from "react";
import { Download, Pause, Play, Volume2, VolumeX } from "lucide-react";
import { audioUrl, fmtTime } from "./api";
import { useStore } from "./store";
import { Cover } from "./SongCard";

export function Player() {
  const { playing, toast } = useStore();
  const ref = useRef<HTMLAudioElement>(null);
  const [paused, setPaused] = useState(true);
  const [time, setTime] = useState(0);
  const [dur, setDur] = useState(0);
  const [muted, setMuted] = useState(false);
  const pendingSeek = useRef<number | null>(null);

  useEffect(() => {
    const a = ref.current;
    if (!a || !playing) return;
    pendingSeek.current = null;
    a.src = audioUrl(playing);
    a.play().catch((e: Error) => {
      // NotSupportedError follows a failed load; onError already explains that one.
      if (e.name === "NotAllowedError") toast("Click play again to start the song.", "info");
    });
  }, [playing?.id, playing?.service, playing?.url]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const toggle = () => {
      const a = ref.current;
      if (!a) return;
      if (a.paused) a.play();
      else a.pause();
    };
    const key = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (e.code === "Space" && !["INPUT", "TEXTAREA", "SELECT", "BUTTON"].includes(t.tagName)) {
        e.preventDefault();
        toggle();
      }
    };
    // Waveforms ask to jump to a fraction of the song; wait for the length if it isn't known yet.
    const seek = (e: Event) => {
      const f = (e as CustomEvent<number>).detail;
      const a = ref.current;
      if (!a) return;
      if (a.duration && isFinite(a.duration) && !a.src.endsWith("about:blank")) {
        a.currentTime = f * a.duration;
        if (a.paused) a.play().catch(() => undefined);
      } else pendingSeek.current = f;
    };
    window.addEventListener("sf-toggle", toggle);
    window.addEventListener("sf-seek", seek);
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("sf-toggle", toggle);
      window.removeEventListener("sf-seek", seek);
      window.removeEventListener("keydown", key);
    };
  }, []);

  const pct = dur ? (time / dur) * 100 : 0;
  return (
    <footer className={`player ${playing ? "" : "idle"}`}>
      <audio
        ref={ref}
        muted={muted}
        onPlay={() => setPaused(false)}
        onPause={() => setPaused(true)}
        onTimeUpdate={(e) => {
          const a = e.currentTarget;
          setTime(a.currentTime);
          window.dispatchEvent(new CustomEvent("sf-time", { detail: { time: a.currentTime, duration: a.duration } }));
        }}
        onLoadedMetadata={(e) => {
          const a = e.currentTarget;
          setDur(a.duration);
          if (pendingSeek.current !== null && isFinite(a.duration)) {
            a.currentTime = pendingSeek.current * a.duration;
            pendingSeek.current = null;
          }
        }}
        onError={async () => {
          if (!playing) return;
          // The audio element hides the reason; ask the server once for its message.
          let msg = "The audio couldn't load. The song may still be finishing.";
          try {
            const r = await fetch(audioUrl(playing), { headers: { Range: "bytes=0-1" } });
            if (!r.ok) msg = (await r.json()).error || msg;
          } catch {
            /* keep the general message */
          }
          toast(msg, "error");
        }}
      />
      {playing ? (
        <>
          <div className="player-song">
            <Cover song={playing} size={46} />
            <div>
              <strong>{playing.title}</strong>
              <span>{playing.service === "suno" ? "Suno" : "Mozart"}{playing.style ? ` · ${playing.style}` : ""}</span>
            </div>
          </div>
          <div className="player-center">
            <button className="play-main" onClick={() => window.dispatchEvent(new Event("sf-toggle"))} title="Play / pause (space)">
              {paused ? <Play size={20} /> : <Pause size={20} />}
            </button>
            <span className="time">{fmtTime(time)}</span>
            <input
              className="seek"
              type="range"
              min={0}
              max={dur || 0}
              step={0.1}
              value={time}
              style={{ ["--pct" as string]: `${pct}%` }}
              onChange={(e) => {
                if (ref.current) ref.current.currentTime = Number(e.target.value);
              }}
            />
            <span className="time">{fmtTime(dur)}</span>
          </div>
          <div className="player-right">
            <button className="icon-btn" onClick={() => setMuted(!muted)} title="Mute">
              {muted ? <VolumeX size={18} /> : <Volume2 size={18} />}
            </button>
            <a className="icon-btn" href={audioUrl(playing, "mp3", true)} title="Download"><Download size={18} /></a>
          </div>
        </>
      ) : (
        <div className="player-empty">Pick a song to play it here. Space bar plays and pauses.</div>
      )}
    </footer>
  );
}
