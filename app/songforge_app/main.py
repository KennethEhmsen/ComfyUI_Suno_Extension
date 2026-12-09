"""The SongForge app server: JSON API under /api and the built page at /."""

from __future__ import annotations

import argparse
import os
import threading
import webbrowser
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .core import JOBS, AppError, config_dir, output_dir
from . import mozart_api, suno_api
from .media import saved_path
from suno_ext.mcp_client import MCPError
from suno_ext.mozart_client import MozartError
from suno_ext.oauth import AuthError

DIST = Path(__file__).resolve().parent.parent / "web" / "dist"

app = FastAPI(title="SongForge", version=__version__)
app.include_router(suno_api.router)
app.include_router(mozart_api.router)


@app.exception_handler(AppError)
@app.exception_handler(MCPError)
@app.exception_handler(MozartError)
@app.exception_handler(AuthError)
async def friendly_error(_request: Request, exc: Exception):
    body = {"error": str(exc)}
    if getattr(exc, "code", None) and isinstance(exc, AppError):
        body["code"] = exc.code
    return JSONResponse(body, status_code=400)


@app.get("/api/saved")
def saved(items: str = "") -> dict[str, str | None]:
    """Which songs or stems are already in the SongForge folder. items = service:tag,..."""
    out: dict[str, str | None] = {}
    for item in items.split(",")[:200]:
        service, _, tag = item.partition(":")
        if tag:
            out[item] = saved_path(service, tag)
    return out


@app.middleware("http")
async def local_only(request: Request, call_next):
    """The API acts with your sign-ins, so only answer this computer's own pages."""
    origin = request.headers.get("origin")
    if origin and not origin.startswith(("http://127.0.0.1", "http://localhost", "http://[::1]")):
        return JSONResponse({"error": "Requests from other sites are refused."}, status_code=403)
    return await call_next(request)


@app.get("/api/info")
def info():
    return {"version": __version__, "config_dir": str(config_dir()), "output_dir": str(output_dir())}


@app.get("/api/jobs")
def jobs():
    return {"jobs": JOBS.list()}


@app.get("/api/jobs/{job_id}")
def job(job_id: str):
    j = JOBS.get(job_id)
    if not j:
        raise HTTPException(404, "No such job (the app may have restarted).")
    return j


if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str):
        f = (DIST / path).resolve()
        if path and f.is_file() and DIST in f.parents:
            return FileResponse(f)
        # Always check for a newer page, so a restart with new code is picked up on reload.
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
else:
    @app.get("/", include_in_schema=False)
    def no_page():
        return JSONResponse({"error": "The page isn't built yet. Run: cd app/web && npm install && npm run build"})


def run() -> None:
    ap = argparse.ArgumentParser(description="SongForge: Suno and Mozart in your browser")
    ap.add_argument("--port", type=int, default=int(os.environ.get("SONGFORGE_PORT", 8777)))
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    import uvicorn

    url = f"http://127.0.0.1:{args.port}"
    print(f"SongForge {__version__} on {url}  (sign-ins in {config_dir()}, songs saved to {output_dir()})")
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
