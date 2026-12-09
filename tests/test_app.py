"""The SongForge web app's API (app/songforge_app), with Suno and Mozart faked."""

import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
sys.path.insert(0, str(Path(__file__).parent.parent / "app"))

from fastapi.testclient import TestClient  # noqa: E402

from songforge_app import main, mozart_api, suno_api  # noqa: E402
from suno_ext import generate, mozart  # noqa: E402


class FakeSuno:
    def __init__(self):
        self.calls = []

    def call_tool(self, name, args=None, **_):
        self.calls.append((name, dict(args or {})))
        if name == "audio-create":
            return {"clips": [{"id": "clip-1"}, {"id": "clip-2"}]}
        if name == "account-usage":
            return {"credits_left": 500}
        if name == "audio-retrieve":
            return {"id": args["id"], "title": "Neon", "status": "complete",
                    "audio_url": "https://cdn.example/a.mp3", "metadata": {"duration": 61.5, "tags": "synthwave"}}
        if name == "library-list":
            return {"clips": [{"id": "s1", "title": "Song", "status": "complete"},
                              {"id": "s2", "title": "Song - Vocals", "status": "complete"}]}
        return {}


@pytest.fixture
def suno(monkeypatch):
    fake = FakeSuno()
    for mod in (generate, suno_api):
        monkeypatch.setattr(mod, "shared_client", lambda: fake)
    return fake


@pytest.fixture
def client():
    return TestClient(main.app)


def finish(client, job):
    for _ in range(200):
        j = client.get(f"/api/jobs/{job['id']}").json()
        if j["status"] != "running":
            return j
        time.sleep(0.02)
    raise AssertionError("job never finished")


def test_unknown_fields_are_refused(client):
    r = client.post("/api/suno/create", json={"kind": "simple", "params": {"prompt_injection": 1}})
    assert r.status_code == 400 and "Unknown field" in r.json()["error"]
    r = client.post("/api/mozart/create", json={"kind": "song", "params": {"nope": 1}})
    assert r.status_code == 400


def test_dry_run_creates_nothing(client, suno):
    job = client.post("/api/suno/create", json={"kind": "simple", "dry_run": True,
                                                "params": {"description": "a song"}}).json()
    j = finish(client, job)
    assert j["status"] == "done" and j["result"]["dry_run"] is True
    assert "10 credits" in j["result"]["text"] and "500" in j["result"]["text"]
    assert not [c for c in suno.calls if c[0] == "audio-create"]


def test_real_run_uses_a_fixed_idempotency_key(client, suno):
    body = {"kind": "simple", "dry_run": False, "run_number": 3, "params": {"description": "a song"}}
    a = finish(client, client.post("/api/suno/create", json=body).json())
    b = finish(client, client.post("/api/suno/create", json=body).json())
    assert a["result"]["ids"] == ["clip-1", "clip-2"]
    keys = [c[1]["idempotency_key"] for c in suno.calls if c[0] == "audio-create"]
    assert len(keys) == 2 and keys[0] == keys[1], "same inputs + take must replay, not pay twice"


def test_max_credits_refuses_before_spending(client, suno):
    job = client.post("/api/suno/create", json={"kind": "stems", "dry_run": False, "max_credits": 20,
                                                "params": {"clip_id": "x", "mode": "twelve"}}).json()
    j = finish(client, job)
    assert j["status"] == "failed" and "limit" in j["error"]
    assert not suno.calls


def test_songs_and_library_are_normalised(client, suno):
    s = client.get("/api/suno/songs?ids=abc").json()["songs"][0]
    assert s == {**s, "id": "abc", "service": "suno", "status": "complete", "duration": 61.5,
                 "style": "synthwave", "has_audio": True}
    lib = client.get("/api/suno/library").json()["songs"]
    assert [x["id"] for x in lib] == ["s1"], "stems are hidden by default"


def test_mozart_dry_run_and_limit(client, monkeypatch):
    class FakeMozart:
        def __init__(self):
            self.posts = []

        def post(self, path, body=None, idem=None):
            self.posts.append((path, body))
            if body.get("dry_run"):
                return {"estimate": {"credits_required": 25, "balance": 100, "balance_after": 75}}
            return {"job": {"id": "job-1", "status": "queued", "song_ids": ["m1", "m2"]}}

        def get(self, path, **_):
            return {"data": []}

    fake = FakeMozart()
    monkeypatch.setattr(mozart, "client", lambda: fake)
    dry = finish(client, client.post("/api/mozart/create", json={"kind": "song", "params": {"prompt": "x"}}).json())
    assert dry["result"]["dry_run"] and "25 credits" in dry["result"]["text"]
    capped = finish(client, client.post("/api/mozart/create", json={
        "kind": "song", "dry_run": False, "max_credits": 10, "params": {"prompt": "x"}}).json())
    assert capped["status"] == "failed" and "max_credits" in capped["error"]
    real = finish(client, client.post("/api/mozart/create", json={
        "kind": "song", "dry_run": False, "max_credits": 30, "params": {"prompt": "x"}}).json())
    assert real["result"]["ids"] == ["m1", "m2"] and real["result"]["job_id"] == "job-1"


def test_other_sites_are_refused(client):
    r = client.get("/api/suno/status", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    assert client.get("/api/suno/status", headers={"Origin": "http://127.0.0.1:8777"}).status_code == 200


def test_mozart_key_round_trip(client):
    assert client.get("/api/mozart/status").json()["has_key"] is False
    st = client.post("/api/mozart/key", json={"key": "mz_test_1234567890"}).json()
    assert st["has_key"] and "1234567890" not in st["key"]
    assert client.delete("/api/mozart/key").json()["has_key"] is False


def test_https_only_audio(client, monkeypatch):
    monkeypatch.setattr(mozart_api, "_download_url", lambda sid, fmt: "http://insecure.example/a.mp3")
    assert client.get("/api/mozart/audio/x").status_code == 400


def test_audio_link_comes_from_download_when_clip_has_none(monkeypatch):
    class NoLink(FakeSuno):
        def call_tool(self, name, args=None, **_):
            self.calls.append((name, dict(args or {})))
            if name == "audio-retrieve":
                return {"id": args["id"], "status": "complete", "metadata": {"duration": 10}}
            if name == "audio-download":
                return {"status": "ok", "url": "https://s3.example/x.mp3", "expires_at": "2099-01-01T00:00:00Z"}
            return {}

    fake = NoLink()
    monkeypatch.setattr(suno_api, "shared_client", lambda: fake)
    suno_api._url_cache.clear()
    assert suno_api._audio_url("abc") == "https://s3.example/x.mp3"
    assert suno_api._audio_url("abc") == "https://s3.example/x.mp3"
    downloads = [c for c in fake.calls if c[0] == "audio-download"]
    assert downloads == [("audio-download", {"id": "abc", "format": "mp3"})], "cached, and never confirm=True"


def test_audio_link_refuses_to_spend_a_download_credit(monkeypatch):
    class Paid(FakeSuno):
        def call_tool(self, name, args=None, **_):
            self.calls.append((name, dict(args or {})))
            return {"status": "requires_credit"} if name == "audio-download" else {"id": "p", "status": "complete"}

    fake = Paid()
    monkeypatch.setattr(suno_api, "shared_client", lambda: fake)
    suno_api._url_cache.clear()
    with pytest.raises(suno_api.AppError, match="download credit"):
        suno_api._audio_url("p")
    assert all(not c[1].get("confirm") for c in fake.calls)


def test_account_reads_live_usage_shape(client, monkeypatch):
    class Live(FakeSuno):
        def call_tool(self, name, args=None, **_):
            if name == "account-usage":  # as Suno answered on 2026-12-09
                return {"allowed_models": ["v6"], "metered_features": {},
                        "suno_account": {"credits_remaining": 12631, "download_credits_remaining": 18,
                                         "plan": {"name": "Premier Plan", "period": "month"}}}
            return {"display_name": "Ehm"}

    monkeypatch.setattr(suno_api, "shared_client", lambda: Live())
    acc = client.get("/api/suno/account").json()
    assert (acc["credits"], acc["plan"], acc["download_credits"], acc["name"]) == (12631, "Premier Plan", 18, "Ehm")


def test_new_song_needs_a_confirmed_unlock(client, monkeypatch):
    class Paid(FakeSuno):
        def call_tool(self, name, args=None, **_):
            self.calls.append((name, dict(args or {})))
            if name == "audio-download":
                if args.get("confirm"):
                    return {"status": "ok", "url": "https://s3.example/new.mp3"}
                return {"status": "requires_credit"}
            return {"id": args["id"], "status": "complete"}

    fake = Paid()
    monkeypatch.setattr(suno_api, "shared_client", lambda: fake)
    suno_api._url_cache.clear()
    r = client.get("/api/suno/audio/new-song")
    assert r.status_code == 400 and r.json()["code"] == "requires_credit"
    assert not any(c[1].get("confirm") for c in fake.calls), "playing never spends a credit"
    assert client.post("/api/suno/unlock/new-song").json() == {"ok": True}
    assert ("audio-download", {"id": "new-song", "format": "mp3", "confirm": True}) in fake.calls
    assert suno_api._audio_url("new-song") == "https://s3.example/new.mp3"


def test_library_reads_past_pages_of_stems(client, monkeypatch):
    class Paged(FakeSuno):
        def call_tool(self, name, args=None, **_):
            self.calls.append((name, dict(args or {})))
            if not args.get("cursor"):
                return {"items": [{"id": f"st{i}", "title": f"Song - {p}", "status": "complete"} for i, p in enumerate(["Brass", "FX", "Synth"])]
                        + [{"id": "x", "title": "Song - Vocals", "status": "complete"}], "next_cursor": "c2"}
            return {"items": [{"id": "real", "title": "Real song", "status": "complete"}]}

    fake = Paged()
    monkeypatch.setattr(suno_api, "shared_client", lambda: fake)
    songs = client.get("/api/suno/library", params={"limit": 3}).json()["songs"]
    assert "real" in [s["id"] for s in songs] and "x" not in [s["id"] for s in songs]


def test_saved_files_are_found(client, monkeypatch, tmp_path):
    from songforge_app import media

    monkeypatch.setattr(media, "output_dir", lambda: tmp_path)
    (tmp_path / "suno").mkdir()
    (tmp_path / "suno" / "Neon - vocals_abcdef12.mp3").write_bytes(b"ID3")
    (tmp_path / "mozart").mkdir()
    (tmp_path / "mozart" / "Song - Drums_job12345-Drums.wav").write_bytes(b"RIFF")
    r = client.get("/api/saved", params={"items": "suno:abcdef12,suno:00000000,mozart:job12345-Drums,x:../y"}).json()
    assert r["suno:abcdef12"].endswith("Neon - vocals_abcdef12.mp3")
    assert r["suno:00000000"] is None and r["x:../y"] is None
    assert r["mozart:job12345-Drums"].endswith(".wav")
    assert mozart_api.stem_tag("job12345abc", "Drums") == "job12345-Drums"
