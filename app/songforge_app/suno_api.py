"""Suno routes: sign-in, account, library, create (simple, custom, extend, cover, stems), audio."""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from .core import JOBS, AppError, as_float, first, ids_of, node_text
from .media import proxy_audio, save_audio
from suno_ext import oauth  # noqa: E402  (core puts the repo on sys.path)
from suno_ext.custom import SunoGenerateCustom, load_recipes, recipe_label
from suno_ext.generate import PRICE_ESTIMATES, SunoGenerateSimple, find_audio_url
from suno_ext.library import clip_field, is_stem_clip, library_items
from suno_ext.mcp_client import MCPError, shared_client, reset_shared_client
from suno_ext.nodes import _find, summarize_account
from suno_ext.remix import (SunoCover, SunoExtend, SunoFullSong, SunoStems, stem_failed, stem_id, stem_part,
                            stems_from_group)

router = APIRouter(prefix="/api/suno", tags=["suno"])
_login: dict[str, Any] = {"attempt": None, "state": "idle", "error": None}


# ------------------------------------------------------------------ sign-in

@router.get("/status")
def status() -> dict[str, Any]:
    st = oauth.status()
    st.pop("credentials_file", None)
    return {**st, "login": {"state": _login["state"], "error": _login["error"],
                            "auth_url": getattr(_login["attempt"], "auth_url", None)
                            if _login["state"] == "waiting" else None}}


@router.post("/sign-in")
def sign_in() -> dict[str, Any]:
    """Open suno.com's sign-in page; a loopback listener on :8765 receives the code."""
    old = _login.get("attempt")
    if old is not None:
        old.close()
    try:
        attempt = oauth.start_login(open_browser=True)
    except oauth.AuthError as exc:
        raise AppError(str(exc)) from None
    _login.update(attempt=attempt, state="waiting", error=None)

    def wait():
        try:
            attempt.wait(300)
            reset_shared_client()
            if _login["attempt"] is attempt:
                _login.update(state="done", error=None)
        except Exception as exc:
            if _login["attempt"] is attempt:
                _login.update(state="failed", error=str(exc))

    threading.Thread(target=wait, daemon=True).start()
    return {"auth_url": attempt.auth_url}


class Pasted(BaseModel):
    url: str = Field(max_length=4000)


@router.post("/sign-in/paste")
def sign_in_paste(body: Pasted) -> dict[str, Any]:
    try:
        oauth.finish_with_pasted(body.url)
    except oauth.AuthError as exc:
        raise AppError(str(exc)) from None
    reset_shared_client()
    _login.update(state="done", error=None)
    return status()


@router.post("/sign-out")
def sign_out() -> dict[str, Any]:
    oauth.sign_out()
    reset_shared_client()
    _login.update(attempt=None, state="idle", error=None)
    return status()


# ------------------------------------------------------------------ account

@router.get("/account")
def account() -> dict[str, Any]:
    client = shared_client()
    out: dict[str, Any] = {}
    for tool in ("account-me", "account-usage"):
        try:
            out[tool] = client.call_tool(tool)
        except MCPError as exc:
            out[tool] = {"error": str(exc)}
    me, usage = out["account-me"], out["account-usage"]
    plan = _find(usage, "plan", "plan_name", "tier", "subscription")
    if isinstance(plan, dict):
        plan = _find(plan, "name", "id", "tier")
    acct = usage.get("suno_account") if isinstance(usage, dict) else None
    return {
        "name": _find(me, "display_name", "handle", "username", "name"),
        "plan": plan if isinstance(plan, (str, int, float)) else None,
        "download_credits": (acct or {}).get("download_credits_remaining"),
        "credits": _find(usage, "credits_remaining", "credits_left", "credits", "total_credits_left", "remaining_credits"),
        "summary": summarize_account(out),
        "error": me.get("error") if isinstance(me, dict) else None,
    }


# ------------------------------------------------------------------ songs

def song(clip: dict[str, Any]) -> dict[str, Any]:
    """One Suno clip in the app's shape."""
    meta = clip.get("metadata") or {}
    return {
        "id": str(clip.get("id") or ""),
        "service": "suno",
        "title": clip.get("title") or "(untitled)",
        "status": str(clip.get("status") or "").lower(),
        "duration": as_float(clip_field(clip, "duration")),
        "style": clip_field(clip, "tags", "style") or "",
        "lyrics": first(meta, "lyrics", "prompt") or first(clip, "lyrics", "prompt") or "",
        "image": first(clip, "cover_image_url", "image_large_url", "image_url", "cover_image_large_url"),
        "has_audio": bool(find_audio_url(clip)) or str(clip.get("status") or "").lower() in ("streaming", "complete"),
        "created_at": clip.get("created_at"),
        "is_stem": is_stem_clip(clip),
        "error": clip.get("error"),
    }


@router.get("/library")
def library(source: str = "my", query: str = "", limit: int = 24, liked: bool = False,
            include_stems: bool = False) -> dict[str, Any]:
    limit = max(1, min(int(limit), 50))
    args: dict[str, Any] = {"limit": limit}
    if source == "liked":
        tool = "library-liked"
    elif source == "search" or query.strip():
        tool, args["query"] = "library-search", query.strip()[:200]
    else:
        tool = "library-list"
    if liked and tool != "library-liked":
        args["liked"] = True
    try:
        res = shared_client().call_tool(tool, args)
    except MCPError as exc:
        raise AppError(str(exc)) from None
    songs = [song(c) for c in library_items(res)]
    if not include_stems:
        songs = [s for s in songs if not s["is_stem"]]
    return {"songs": songs}


@router.get("/songs")
def songs(ids: str) -> dict[str, Any]:
    """Current state of some clips (for polling after a create)."""
    client = shared_client()
    out = []
    for cid in ids_of(ids)[:12]:
        try:
            out.append(song({**client.call_tool("audio-retrieve", {"id": cid}), "id": cid}))
        except MCPError as exc:
            out.append({"id": cid, "service": "suno", "status": "error", "error": str(exc)})
    return {"songs": out}


@router.get("/recipes")
def recipes() -> dict[str, Any]:
    return {"recipes": [{"label": recipe_label(r), **r} for r in load_recipes()]}


_url_cache: dict[tuple[str, str], tuple[str, float]] = {}


def _audio_url(cid: str, fmt: str = "mp3") -> str:
    """A playable link for a song. Suno's clip replies often carry no audio link, so ask
    audio-download (free for your own songs' mp3) and keep the signed link until shortly before
    it expires; the player asks again on every seek. Never spends a download credit."""
    hit = _url_cache.get((cid, fmt))
    if hit and hit[1] > time.time():
        return hit[0]
    client = shared_client()
    url = None
    if fmt == "mp3":
        try:
            url = find_audio_url(client.call_tool("audio-retrieve", {"id": cid}))
        except MCPError as exc:
            raise AppError(str(exc)) from None
    expires = time.time() + 600
    if not url:
        try:
            dl = client.call_tool("audio-download", {"id": cid, "format": fmt})
            for _ in range(3):
                if str(dl.get("status", "")).lower() != "processing":
                    break
                dl = client.call_tool("audio-download", {"id": cid, "format": fmt})
        except MCPError as exc:
            raise AppError(f"Suno wouldn't give a download link: {exc}") from None
        status = str(dl.get("status", "")).lower()
        if status == "requires_credit" or dl.get("requires_credit"):
            raise AppError("Suno wants a download credit for this song, so the app won't load it. "
                           "Play it on suno.com, or download it there.")
        if status == "processing":
            raise AppError("Suno is still preparing this file. Try again in a few seconds.")
        url = dl.get("url") or find_audio_url(dl)
        if not url:
            raise AppError("This song has no audio yet. Wait until it has finished, then try again.")
        exp = _expiry(dl.get("expires_at"))
        if exp:
            expires = exp - 120
    _url_cache[(cid, fmt)] = (url, expires)
    return url


def _expiry(value: Any) -> float | None:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


STREAM_URL = "https://api.suno.com/v0/audio/{id}/stream"
_no_stream: dict[str, str] = {}  # clip id -> why the stream failed


@router.get("/audio/{cid}")
def audio(cid: str, request: Request, download: bool = False):
    """Play a song. Order: a free link from the clip or an earlier download; Suno's stream
    endpoint (with your sign-in, spends nothing); then audio-download, which is free only for
    songs that were downloaded before and never spends a download credit here."""
    name = f"suno-{cid[:8]}.mp3" if download else None
    cached = _url_cache.get((cid, "mp3"))
    if cached and cached[1] > time.time():
        try:
            return proxy_audio(cached[0], request, name)
        except AppError:
            _url_cache.pop((cid, "mp3"), None)
    stream_error = _no_stream.get(cid)
    if stream_error is None:
        try:
            return proxy_audio(STREAM_URL.format(id=cid), request, name, auth=oauth.access_token())
        except (AppError, oauth.AuthError) as exc:
            stream_error = str(exc)
            print(f"[SongForge] Suno stream for {cid} not available ({exc}); trying a download link")
            _no_stream[cid] = stream_error
    try:
        return proxy_audio(_audio_url(cid), request, name)
    except AppError as exc:
        # Say why the free stream didn't work too, so the cause is visible in the app.
        raise AppError(f"{exc} (Suno's stream said: {stream_error})") from None


@router.post("/save/{cid}")
def save(cid: str, title: str = "") -> dict[str, Any]:
    return {"path": save_audio(_audio_url(cid), "suno", title or cid, cid, "mp3")}


# ------------------------------------------------------------------ create

class CreateBody(BaseModel):
    kind: str = Field(pattern="^(simple|custom|extend|cover|stems)$")
    run_number: int = Field(1, ge=1, le=2**31 - 1)
    dry_run: bool = True
    max_credits: int = Field(0, ge=0)
    params: dict[str, Any] = {}


ALLOWED = {
    "simple": {"description", "instrumental", "title", "duration_seconds", "model"},
    "custom": {"lyrics", "style", "title", "instrumental", "exclude", "duration_seconds", "vocal_gender",
               "weirdness", "style_influence", "variety", "model", "max_mode"},
    "extend": {"clip_id", "continue_at", "lyrics", "style", "title", "instrumental"},
    "cover": {"clip_id", "style", "lyrics", "title", "exclude"},
    "stems": {"clip_id", "mode"},
}
PRICE_KEY = {"simple": "audio-create", "custom": "audio-create", "extend": "audio-extensions-create",
             "cover": "audio-covers-create"}


def _clean(kind: str, params: dict[str, Any]) -> dict[str, Any]:
    bad = set(params) - ALLOWED[kind]
    if bad:
        raise AppError(f"Unknown field(s) for {kind}: {', '.join(sorted(bad))}")
    return {k: v for k, v in params.items() if v is not None}


def _price(kind: str, p: dict[str, Any]) -> int | None:
    key = f"audio-stems-create:{p.get('mode', 'two')}" if kind == "stems" else PRICE_KEY[kind]
    return PRICE_ESTIMATES.get(key)


def run_create(body: CreateBody) -> dict[str, Any]:
    p = _clean(body.kind, body.params)
    price = _price(body.kind, p)
    if not body.dry_run and body.max_credits and price and price > body.max_credits:
        raise AppError(f"This costs about {price} credits, more than your limit of {body.max_credits}. "
                       "Nothing was created.")
    rn, dry = body.run_number, body.dry_run
    if body.kind == "simple":
        out = SunoGenerateSimple().run(description=p.get("description", ""),
                                       instrumental=bool(p.get("instrumental")), run_number=rn,
                                       model=p.get("model", ""), duration_seconds=int(p.get("duration_seconds") or 0),
                                       title=p.get("title", ""), dry_run=dry)
    elif body.kind == "custom":
        out = SunoGenerateCustom().run(
            lyrics=p.get("lyrics", ""), style=p.get("style", ""), title=p.get("title", ""),
            instrumental=bool(p.get("instrumental")), run_number=rn, exclude=p.get("exclude", ""),
            model=p.get("model", ""), duration_seconds=int(p.get("duration_seconds") or 0),
            vocal_gender=p.get("vocal_gender", "auto"), weirdness=float(p.get("weirdness", -1)),
            style_influence=float(p.get("style_influence", -1)), variety=int(p.get("variety", -1)),
            dry_run=dry, max_mode=bool(p.get("max_mode")))
    elif body.kind == "extend":
        out = SunoExtend().run(clip_id=str(p.get("clip_id", "")), song=1,
                               continue_at=float(p.get("continue_at") or 0), run_number=rn,
                               instrumental=p.get("instrumental", "match source"), dry_run=dry,
                               lyrics=p.get("lyrics", ""), style=p.get("style", ""), title=p.get("title", ""))
    elif body.kind == "cover":
        out = SunoCover().run(clip_id=str(p.get("clip_id", "")), song=1, style=p.get("style", ""),
                              run_number=rn, dry_run=dry, lyrics=p.get("lyrics", ""),
                              title=p.get("title", ""), exclude=p.get("exclude", ""))
    else:
        out = SunoStems().run(clip_id=str(p.get("clip_id", "")), song=1, mode=p.get("mode", "two"),
                              run_number=rn, max_wait_seconds=900, dry_run=dry)
        if dry:
            return {"dry_run": True, "text": node_text(out), "price": price}
        group = json.loads(out["result"][0])
        stems = [{"id": stem_id(s), "part": stem_part(s) or str(s.get("title") or "stem"),
                  "take": s.get("take"), "failed": stem_failed(s), "title": s.get("title")}
                 for s in stems_from_group(group)]
        return {"dry_run": False, "text": node_text(out), "stems": [s for s in stems if s["id"]]}
    text = node_text(out)
    if dry:
        return {"dry_run": True, "text": text, "price": price}
    return {"dry_run": False, "text": text, "ids": ids_of(out["result"][0]), "price": price}


@router.post("/create")
def create(body: CreateBody) -> dict[str, Any]:
    _clean(body.kind, body.params)  # fail fast on bad fields
    label = f"Suno {body.kind}" + (" (dry run)" if body.dry_run else "")
    return JOBS.start(f"suno.{body.kind}", lambda: run_create(body), label)


class FullSongBody(BaseModel):
    clip_id: str


@router.post("/full-song")
def full_song(body: FullSongBody) -> dict[str, Any]:
    """Join an extension with the song it continues. Free."""
    def work():
        out = SunoFullSong().run(clip_id=body.clip_id, song=1)
        return {"ids": ids_of(out["result"][0]), "text": node_text(out)}
    return JOBS.start("suno.full_song", work, "Suno full song")
