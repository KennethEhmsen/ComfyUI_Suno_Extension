"""Mozart routes: API key, plan sign-in (MCP), account, library, create (song, cover, stems, loop,
plan song) and audio."""

from __future__ import annotations

import json
import os
import threading
import uuid
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from .core import JOBS, AppError, as_float, ids_of, node_text
from .media import proxy_audio, safe_name, save_audio
from suno_ext import mozart_client as mc
from suno_ext import mozart_mcp, oauth
from suno_ext.mozart import (MozartCover, MozartGenerate, MozartInstrumentLoop, MozartStems, client,
                             find_stem, stem_outputs, summarize_account)

router = APIRouter(prefix="/api/mozart", tags=["mozart"])
_login: dict[str, Any] = {"attempt": None, "state": "idle", "error": None}


def _call(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except mc.MozartError as exc:
        raise AppError(str(exc)) from None


# ------------------------------------------------------------------ key + account

@router.get("/status")
def status() -> dict[str, Any]:
    key = mc.api_key()
    plan = oauth.status(oauth.MOZART)
    return {"has_key": bool(key), "key": mc.mask(key) if key else "", "key_source": ("env" if os.environ.get("MOZART_API_KEY", "").strip() else "file" if key else ""),
            "plan_signed_in": plan["signed_in"],
            "login": {"state": _login["state"], "error": _login["error"],
                      "auth_url": getattr(_login["attempt"], "auth_url", None)
                      if _login["state"] == "waiting" else None}}


class KeyBody(BaseModel):
    key: str = Field(min_length=8, max_length=400)


@router.post("/key")
def save_key(body: KeyBody) -> dict[str, Any]:
    mc.save_key(body.key.strip())
    return status()


@router.delete("/key")
def remove_key() -> dict[str, Any]:
    mc.remove_key()
    return status()


@router.get("/account")
def account() -> dict[str, Any]:
    c = client()
    me = _call(c.get, "me")
    try:
        credits = c.get("credits")
    except mc.MozartError as exc:
        credits = {"error": str(exc)}
    plan = me.get("plan")
    return {"name": (me.get("user") or {}).get("email") if isinstance(me.get("user"), dict) else me.get("email"),
            "plan": plan.get("name") if isinstance(plan, dict) else plan,
            "credits": credits.get("available", credits.get("balance")) if "error" not in credits else None,
            "summary": summarize_account(me, credits)}


@router.post("/plan/sign-in")
def plan_sign_in() -> dict[str, Any]:
    """Sign in with the Mozart account (MCP, plan credits)."""
    old = _login.get("attempt")
    if old is not None:
        old.close()
    try:
        attempt = oauth.start_login(open_browser=True, p=oauth.MOZART)
    except oauth.AuthError as exc:
        raise AppError(str(exc)) from None
    _login.update(attempt=attempt, state="waiting", error=None)

    def wait():
        try:
            attempt.wait(300)
            mozart_mcp.reset_client()
            if _login["attempt"] is attempt:
                _login.update(state="done", error=None)
        except Exception as exc:
            if _login["attempt"] is attempt:
                _login.update(state="failed", error=str(exc))

    threading.Thread(target=wait, daemon=True).start()
    return {"auth_url": attempt.auth_url}


@router.post("/plan/sign-out")
def plan_sign_out() -> dict[str, Any]:
    oauth.sign_out(oauth.MOZART)
    mozart_mcp.reset_client()
    return status()


# ------------------------------------------------------------------ songs

def song(s: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(s.get("id") or ""),
        "service": "mozart",
        "title": s.get("title") or "(untitled)",
        "status": str(s.get("status") or "").lower(),
        "duration": as_float(s.get("duration_seconds")),
        "style": s.get("prompt") or "",
        "lyrics": s.get("lyrics") or "",
        "image": s.get("cover_art_url"),
        "has_audio": str(s.get("status") or "").lower() in ("succeeded", "complete", "completed"),
        "created_at": s.get("created_at"),
        "source": s.get("source"),
        "error": (s.get("error") or {}).get("message") if isinstance(s.get("error"), dict) else s.get("error"),
    }


@router.get("/library")
def library(limit: int = 24, source: str = "any") -> dict[str, Any]:
    params: dict[str, Any] = {"limit": max(1, min(int(limit), 100))}
    if source in ("api", "mcp", "cli"):
        params["source"] = source
    res = _call(client().get, "songs", **params)
    return {"songs": [song(s) for s in res.get("data") or [] if isinstance(s, dict)]}


@router.get("/songs")
def songs(ids: str) -> dict[str, Any]:
    c = client()
    out = []
    for sid in ids_of(ids)[:12]:
        try:
            out.append(song(c.get(f"songs/{sid}")))
        except mc.MozartError as exc:
            out.append({"id": sid, "service": "mozart", "status": "error", "error": str(exc)})
    return {"songs": out}


def _download_url(sid: str, fmt: str) -> str:
    if fmt not in ("mp3", "wav"):
        raise AppError("Format must be mp3 or wav.")
    # A fresh key each time: downloads are free and old keys may replay an expired link.
    dl = _call(client().post, f"songs/{sid}/download", {"format": fmt}, idem="dl-" + uuid.uuid4().hex)
    if not dl.get("url"):
        raise AppError("Mozart gave no download link. Is the song finished?")
    return dl["url"]


@router.get("/audio/{sid}")
def audio(sid: str, request: Request, format: str = "mp3", download: bool = False):
    return proxy_audio(_download_url(sid, format), request,
                       f"mozart-{sid[:8]}.{format}" if download else None)


@router.post("/save/{sid}")
def save(sid: str, format: str = "wav", title: str = "") -> dict[str, Any]:
    return {"path": save_audio(_download_url(sid, format), "mozart", title or sid, sid, format)}


@router.get("/stems/{job_id}/{label}")
def stem_audio(job_id: str, label: str, request: Request, download: bool = False):
    """A stem from a finished stems job; the job is read again for a fresh link."""
    job = _call(client().get, f"jobs/{job_id}")
    stem = find_stem(stem_outputs(job), label)
    if not stem or not stem.get("url"):
        raise AppError(f"No '{label}' stem in this job.")
    return proxy_audio(stem["url"], request, f"mozart-{label}.wav" if download else None)


def stem_tag(job_id: str, label: str) -> str:
    return safe_name(f"{job_id[:8]}-{label}")


@router.post("/stems/{job_id}/{label}/save")
def save_stem(job_id: str, label: str, title: str = "") -> dict[str, Any]:
    job = _call(client().get, f"jobs/{job_id}")
    stem = find_stem(stem_outputs(job), label)
    if not stem or not stem.get("url"):
        raise AppError(f"No '{label}' stem in this job.")
    return {"path": save_audio(stem["url"], "mozart", title or label, job_id, "wav", tag=stem_tag(job_id, label))}


# ------------------------------------------------------------------ create

class CreateBody(BaseModel):
    kind: str = Field(pattern="^(song|cover|stems|loop|plan_song)$")
    run_number: int = Field(1, ge=1, le=2**31 - 1)
    dry_run: bool = True
    max_credits: int = Field(0, ge=0)
    params: dict[str, Any] = {}


ALLOWED = {
    "song": {"prompt", "lyrics", "title", "instrumental", "duration_seconds"},
    "cover": {"song_id", "prompt", "lyrics", "title", "instrumental", "prompt_strength", "creative_variation"},
    "stems": {"song_id", "mode"},
    "loop": {"instrument", "bars", "bpm", "key", "key_mode", "prompt", "title"},
    "plan_song": {"prompt", "lyrics", "title", "instrumental", "vocal_gender", "prompt_strength",
                  "lyrics_strength", "creative_variation"},
}


def run_create(body: CreateBody) -> dict[str, Any]:
    bad = set(body.params) - ALLOWED[body.kind]
    if bad:
        raise AppError(f"Unknown field(s) for {body.kind}: {', '.join(sorted(bad))}")
    p = {k: v for k, v in body.params.items() if v is not None}
    rn, dry, cap = body.run_number, body.dry_run, body.max_credits
    try:
        if body.kind == "song":
            out = MozartGenerate().run(prompt=p.get("prompt", ""), instrumental=bool(p.get("instrumental")),
                                       run_number=rn, lyrics=p.get("lyrics", ""), title=p.get("title", ""),
                                       duration_seconds=int(p.get("duration_seconds") or 0), dry_run=dry,
                                       max_credits=cap)
        elif body.kind == "cover":
            out = MozartCover().run(song_id=str(p.get("song_id", "")), song=1, prompt=p.get("prompt", ""),
                                    run_number=rn, lyrics=p.get("lyrics", ""),
                                    instrumental=bool(p.get("instrumental")), title=p.get("title", ""),
                                    prompt_strength=float(p.get("prompt_strength", -1)),
                                    creative_variation=float(p.get("creative_variation", -1)),
                                    dry_run=dry, max_credits=cap)
        elif body.kind == "loop":
            out = MozartInstrumentLoop().run(instrument=p.get("instrument", "drums"), bars=str(p.get("bars", "8")),
                                             bpm=int(p.get("bpm", 120)), key=p.get("key", "C"),
                                             key_mode=p.get("key_mode", "minor"), run_number=rn,
                                             prompt=p.get("prompt", ""), title=p.get("title", ""),
                                             dry_run=dry, max_credits=cap or 66)
        elif body.kind == "plan_song":
            out = mozart_mcp.MozartMCPGenerate().run(
                prompt=p.get("prompt", ""), instrumental=bool(p.get("instrumental")), run_number=rn,
                lyrics=p.get("lyrics", ""), title=p.get("title", ""), vocal_gender=p.get("vocal_gender", "auto"),
                prompt_strength=float(p.get("prompt_strength", -1)),
                lyrics_strength=float(p.get("lyrics_strength", -1)),
                creative_variation=float(p.get("creative_variation", -1)), dry_run=dry, max_wait_seconds=900)
        else:
            out = MozartStems().run(song_id=str(p.get("song_id", "")), song=1, mode=p.get("mode", "twoStem"),
                                    run_number=rn, max_wait_seconds=900, dry_run=dry, max_credits=cap or 100)
            if dry:
                return {"dry_run": True, "text": node_text(out)}
            job = json.loads(out["result"][0])
            return {"dry_run": False, "text": node_text(out), "job_id": str(job.get("id") or ""),
                    "stems": [{"label": str(s.get("label") or "stem")} for s in stem_outputs(job)]}
    except mc.MozartError as exc:
        raise AppError(str(exc)) from None
    text = node_text(out)
    if dry:
        return {"dry_run": True, "text": text}
    return {"dry_run": False, "text": text, "ids": ids_of(out["result"][0]), "job_id": out["result"][3]}


@router.post("/create")
def create(body: CreateBody) -> dict[str, Any]:
    bad = set(body.params) - ALLOWED[body.kind]
    if bad:
        raise AppError(f"Unknown field(s) for {body.kind}: {', '.join(sorted(bad))}")
    label = f"Mozart {body.kind.replace('_', ' ')}" + (" (dry run)" if body.dry_run else "")
    return JOBS.start(f"mozart.{body.kind}", lambda: run_create(body), label)
