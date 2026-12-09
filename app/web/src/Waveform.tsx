import { useEffect, useRef, useState } from "react";
import { audioUrl } from "./api";
import type { Song } from "./api";

const BARS = 180;
const peaksCache = new Map<string, Promise<number[]>>();

/** Loudness peaks (0..1) for a song, decoded in the browser and kept for the session. */
function loadPeaks(url: string): Promise<number[]> {
  let p = peaksCache.get(url);
  if (!p) {
    p = (async () => {
      const r = await fetch(url);
      if (!r.ok) {
        let msg = "Couldn't load the audio.";
        try {
          const j = await r.json();
          msg = j.code === "requires_credit" ? "Press play to unlock it with a download credit." : j.error || msg;
        } catch {
          /* keep the general message */
        }
        throw new Error(msg);
      }
      const buf = await r.arrayBuffer();
      const ctx = new OfflineAudioContext(1, 1, 44100);
      const audio = await ctx.decodeAudioData(buf);
      const chans = Array.from({ length: audio.numberOfChannels }, (_, i) => audio.getChannelData(i));
      const step = Math.max(1, Math.floor(audio.length / BARS));
      const peaks: number[] = [];
      for (let b = 0; b < BARS; b++) {
        let max = 0;
        const end = Math.min(audio.length, (b + 1) * step);
        for (let i = b * step; i < end; i += 4)
          for (const c of chans) {
            const v = Math.abs(c[i]);
            if (v > max) max = v;
          }
        peaks.push(max);
      }
      const top = Math.max(...peaks, 0.001);
      return peaks.map((v) => v / top);
    })();
    peaksCache.set(url, p);
    p.catch(() => peaksCache.delete(url));
  }
  return p;
}

/** Waveform that shows play progress and seeks on click. */
export function Waveform({ song, active, onSeek }: { song: Song; active: boolean; onSeek: (fraction: number) => void }) {
  const url = audioUrl(song);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [peaks, setPeaks] = useState<number[] | null>(null);
  const [error, setError] = useState("");
  const [progress, setProgress] = useState(0);

  const [tries, setTries] = useState(0);
  useEffect(() => {
    let live = true;
    setPeaks(null);
    setError("");
    loadPeaks(url).then((p) => live && setPeaks(p), (e: Error) => live && setError(e.message));
    return () => {
      live = false;
    };
  }, [url, tries]);

  useEffect(() => {
    // After a song is unlocked, draw it again.
    const on = (e: Event) => {
      if ((e as CustomEvent<string>).detail === song.id) {
        peaksCache.delete(url);
        setTries((n) => n + 1);
      }
    };
    window.addEventListener("sf-unlocked", on);
    return () => window.removeEventListener("sf-unlocked", on);
  }, [song.id, url]);

  useEffect(() => {
    if (!active) {
      setProgress(0);
      return;
    }
    const on = (e: Event) => {
      const { time, duration } = (e as CustomEvent<{ time: number; duration: number }>).detail;
      setProgress(duration ? time / duration : 0);
    };
    window.addEventListener("sf-time", on);
    return () => window.removeEventListener("sf-time", on);
  }, [active]);

  useEffect(() => {
    const c = canvas.current;
    if (!c || !peaks) return;
    const dpr = window.devicePixelRatio || 1;
    const w = c.clientWidth;
    const h = c.clientHeight;
    c.width = w * dpr;
    c.height = h * dpr;
    const g = c.getContext("2d")!;
    g.scale(dpr, dpr);
    const grad = g.createLinearGradient(0, 0, w, 0);
    grad.addColorStop(0, "#ff7a1a");
    grad.addColorStop(1, "#e2338c");
    const bw = w / peaks.length;
    const played = progress * w;
    peaks.forEach((v, i) => {
      const x = i * bw;
      const bh = Math.max(2, v * (h - 4));
      g.fillStyle = active && x < played ? grad : active ? "rgba(255,255,255,.28)" : "rgba(255,255,255,.4)";
      g.fillRect(x + bw * 0.15, (h - bh) / 2, Math.max(1, bw * 0.7), bh);
    });
    if (!active) {
      g.globalCompositeOperation = "source-atop";
      g.fillStyle = grad;
      g.globalAlpha = 0.55;
      g.fillRect(0, 0, w, h);
    }
  }, [peaks, progress, active]);

  if (error) return <div className="wave wave-msg" title={error}>No waveform: {error}</div>;
  if (!peaks) return <div className="wave wave-msg loading">Drawing waveform…</div>;
  return (
    <canvas
      ref={canvas}
      className="wave"
      title="Click to play from here"
      onClick={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        onSeek(Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)));
      }}
    />
  );
}
