"""Shared plumbing for the SongForge app: settings, background jobs and song normalising.

The app reuses the ComfyUI pack's own code (``suno_ext``): the Suno MCP client and sign-in,
the Mozart REST and MCP clients, and the node classes for every paid action. Calling the nodes'
``run`` keeps their checks, prices and fixed idempotency keys, so the app is as credit-safe as
the nodes.
"""

from __future__ import annotations

import os
import sys
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


def config_dir() -> Path:
    """Where sign-ins and keys live. SONGFORGE_CONFIG_DIR wins; point it at ComfyUI's
    user/suno folder to share sign-ins with the ComfyUI nodes."""
    return Path(os.environ.get("SONGFORGE_CONFIG_DIR") or Path.home() / ".songforge").expanduser()


def output_dir() -> Path:
    return Path(os.environ.get("SONGFORGE_OUTPUT_DIR") or Path.home() / "Music" / "SongForge").expanduser()


# The pack reads its folder from this variable; set it before suno_ext is imported.
os.environ.setdefault("SUNO_EXT_CONFIG_DIR", str(config_dir()))


class AppError(RuntimeError):
    """An error whose message is safe and useful to show in the app. ``code`` lets the page
    offer a next step (for example ``requires_credit``)."""

    def __init__(self, message: str, code: str | None = None):
        super().__init__(message)
        self.code = code


# ------------------------------------------------------------------ jobs

class Jobs:
    """Runs slow calls (generation, stems) in threads; the page polls /api/jobs/<id>."""

    def __init__(self, workers: int = 4, keep_s: float = 6 * 3600):
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="songforge-job")
        self._jobs: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._keep_s = keep_s

    def start(self, kind: str, fn: Callable[[], Any], label: str = "") -> dict[str, Any]:
        job = {"id": uuid.uuid4().hex[:12], "kind": kind, "label": label or kind, "status": "running",
               "result": None, "error": None, "started": time.time(), "finished": None}
        with self._lock:
            self._prune()
            self._jobs[job["id"]] = job

        def work():
            try:
                job["result"] = fn()
                job["status"] = "done"
            except Exception as exc:  # shown to the user
                job["status"] = "failed"
                job["error"] = str(exc) or type(exc).__name__
                if not isinstance(exc, AppError):
                    traceback.print_exc()
            job["finished"] = time.time()

        self._pool.submit(work)
        return self.get(job["id"])

    def get(self, job_id: str) -> dict[str, Any] | None:
        job = self._jobs.get(job_id)
        return dict(job) if job else None

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return sorted((dict(j) for j in self._jobs.values()), key=lambda j: -j["started"])

    def _prune(self) -> None:
        now = time.time()
        for jid in [j for j, v in self._jobs.items() if v["finished"] and now - v["finished"] > self._keep_s]:
            del self._jobs[jid]


JOBS = Jobs()


# ------------------------------------------------------------------ helpers

def ids_of(text: str) -> list[str]:
    return [p.strip() for p in str(text or "").replace(";", ",").split(",") if p.strip()]


def node_text(out: dict[str, Any]) -> str:
    """The text a node shows (dry-run price, summary)."""
    return "\n".join(str(t) for t in ((out.get("ui") or {}).get("text") or []))


def first(d: Any, *keys: str) -> Any:
    if isinstance(d, dict):
        for k in keys:
            v = d.get(k)
            if v not in (None, "", [], {}):
                return v
    return None


def as_float(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None
