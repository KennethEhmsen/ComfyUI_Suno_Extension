"""Streams song audio from Suno's and Mozart's file links to the page, and saves copies."""

from __future__ import annotations

import glob
import re
from pathlib import Path
from urllib.parse import urlparse

import requests
from fastapi import Request
from fastapi.responses import StreamingResponse

from .core import AppError, output_dir

PASS_HEADERS = ("content-type", "content-length", "content-range", "accept-ranges", "last-modified", "etag")


def _check(url: str) -> None:
    if urlparse(url).scheme != "https":
        raise AppError("Refusing to load audio from a non-HTTPS address.")


def proxy_audio(url: str, request: Request, download_name: str | None = None,
                auth: str | None = None) -> StreamingResponse:
    """Pass the file through, with Range support so the player can seek. ``auth`` is a bearer
    token for the first host only (requests drops it on a redirect to another host)."""
    _check(url)
    headers = {"Authorization": f"Bearer {auth}"} if auth else {}
    if request.headers.get("range"):
        headers["Range"] = request.headers["range"]
    try:
        up = requests.get(url, headers=headers, stream=True, timeout=(10, 120))
    except requests.RequestException as exc:
        raise AppError(f"Couldn't load the audio ({type(exc).__name__}).") from None
    ctype = up.headers.get("content-type", "")
    if up.status_code not in (200, 206) or "json" in ctype or "html" in ctype:
        up.close()
        raise AppError(f"The audio link answered HTTP {up.status_code}. Try again in a moment.")
    out = {k: v for k, v in up.headers.items() if k.lower() in PASS_HEADERS}
    out.setdefault("Accept-Ranges", "bytes")
    if download_name:
        out["Content-Disposition"] = f'attachment; filename="{download_name}"'

    def body():
        try:
            yield from up.iter_content(1 << 16)
        finally:
            up.close()

    return StreamingResponse(body(), status_code=up.status_code, headers=out,
                             media_type=up.headers.get("content-type", "audio/mpeg"))


def safe_name(text: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", str(text or "song")).strip(" ._")[:80]
    return name or "song"


def save_tag(song_id: str) -> str:
    """The short id at the end of a saved file's name."""
    return safe_name(song_id[:8])


def saved_path(service: str, tag: str) -> str | None:
    """The saved file for this song or stem, if there is one."""
    if service not in ("suno", "mozart") or not tag or tag != safe_name(tag):
        return None
    folder = output_dir() / service
    if not folder.is_dir():
        return None
    for path in sorted(folder.glob(f"*_{glob.escape(tag)}.*")):
        if path.is_file() and path.stat().st_size > 0:
            return str(path)
    return None


def save_audio(url: str, service: str, title: str, song_id: str, ext: str, tag: str | None = None) -> str:
    """Download to <output>/<service>/<title>_<tag>.<ext> and return the path.
    The tag is the song id's first 8 characters unless given (stems)."""
    _check(url)
    folder = output_dir() / service
    folder.mkdir(parents=True, exist_ok=True)
    path: Path = folder / f"{safe_name(title)}_{tag or save_tag(song_id)}.{ext}"
    try:
        with requests.get(url, stream=True, timeout=(10, 300)) as res:
            if res.status_code != 200:
                raise AppError(f"Download failed (HTTP {res.status_code}).")
            with open(path, "wb") as f:
                for chunk in res.iter_content(1 << 16):
                    f.write(chunk)
    except requests.RequestException as exc:
        raise AppError(f"Download failed ({type(exc).__name__}).") from None
    return str(path)
