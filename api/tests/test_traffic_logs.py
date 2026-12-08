"""API traffic middleware and the log handler (no database)."""
import json
import logging
import time

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from app.observability import logs, traffic


def _app(saved):
    app = FastAPI()
    app.add_middleware(traffic.TrafficMiddleware)

    @app.get("/api/items/{item_id}")
    def item(item_id: int):
        if item_id == 0:
            raise HTTPException(404, "no")
        return {"id": item_id}

    @app.get("/api/stream")
    def stream():
        def body():
            yield b"a"
            time.sleep(0.05)
            yield b"b"
        return StreamingResponse(body())

    @app.get("/api/observability/summary")
    def obs():
        return {}

    return app


def test_requests_are_recorded_with_route_status_and_duration(monkeypatch):
    saved = []
    monkeypatch.setattr(traffic, "_save", saved.append)
    with TestClient(_app(saved)) as c:
        c.get("/api/items/5")
        c.get("/api/items/0")
        c.get("/api/stream")
        c.get("/api/observability/summary")  # not recorded
        c.get("/api/nowhere")
    routes = [(r["method"], r["route"], r["status"]) for r in saved]
    assert routes == [("GET", "/api/items/{item_id}", 200), ("GET", "/api/items/{item_id}", 404),
                      ("GET", "/api/stream", 200), ("GET", "/api/nowhere", 404)]
    assert saved[2]["duration_ms"] >= 45  # a stream is timed until its last byte
    assert saved[3]["matched"] is False


def test_every_api_route_is_listed_and_admin_pages_are_not():
    routes = traffic.api_routes(_app([]))
    assert ("GET", "/api/items/{item_id}") in routes and ("GET", "/api/stream") in routes
    assert not any(p.startswith("/api/observability") for _, p in routes)


def test_request_id_reaches_the_handler_and_user_is_read_from_the_token(monkeypatch):
    from app.observability import context
    from app.services import users

    saved, seen = [], []
    monkeypatch.setattr(traffic, "_save", saved.append)
    app = FastAPI()
    app.add_middleware(traffic.TrafficMiddleware)

    @app.get("/api/whoami")
    def whoami():
        seen.append(context.current_request())
        return {}

    token, _ = users.create_token({"username": "rm1", "role": "rm"})
    with TestClient(app) as c:
        c.get("/api/whoami?x=1", headers={"Authorization": f"Bearer {token}"})
        c.get("/api/whoami")
    first, second = saved
    assert seen == [first["request_id"], second["request_id"]] and first["request_id"] != second["request_id"]
    assert (first["user"], first["role"], first["query"], first["path"]) == ("rm1", "rm", "x=1", "/api/whoami")
    assert second["user"] is None and first["response_bytes"] == 2  # "{}"
    assert context.current_request() is None  # reset after the request


def test_request_and_response_are_saved_with_secrets_masked(monkeypatch):
    saved = []
    monkeypatch.setattr(traffic, "_save", saved.append)
    app = FastAPI()
    app.add_middleware(traffic.TrafficMiddleware)

    @app.post("/api/login")
    def login(body: dict):
        return {"access_token": "abc", "user": {"username": body["username"]}}

    @app.get("/api/file")
    def file():
        from fastapi import Response
        return Response(b"%PDF-1.4 binary", media_type="application/pdf")

    with TestClient(app) as c:
        c.post("/api/login", json={"username": "rm1", "password": "123", "session_id": "s-1"},
               headers={"Authorization": "Bearer xyz"})
        c.get("/api/file")
    login_rec, file_rec = saved
    req = json.loads(login_rec["request"]["body"])
    assert req == {"username": "rm1", "password": "***", "session_id": "s-1"}
    assert login_rec["request"]["headers"]["authorization"] == "***"
    assert json.loads(login_rec["response"]["body"]) == {"access_token": "***", "user": {"username": "rm1"}}
    assert login_rec["session_id"] == "s-1"
    assert file_rec["response"]["body"].startswith("[application/pdf content, 15 bytes")


def test_totals_split_errors():
    reqs = [{"status": 200, "duration_ms": 10}, {"status": 404, "duration_ms": 20},
            {"status": 500, "duration_ms": 30}, {"status": None, "duration_ms": 40}]
    t = traffic._totals(reqs)
    assert (t["requests"], t["client_errors"], t["server_errors"], t["no_response"]) == (4, 1, 1, 1)
    assert t["avg_ms"] == 25 and t["max_ms"] == 40


def test_log_handler_queues_records_and_skips_noisy_loggers(monkeypatch):
    monkeypatch.setattr(logs.MongoLogHandler, "_run", lambda self: None)  # no writer thread
    h = logs.MongoLogHandler()
    try:
        raise ValueError("boom")
    except ValueError:
        h.emit(logging.LogRecord("app.api.chat", logging.ERROR, __file__, 1, "Chat turn failed for %s", ("s1",),
                                 __import__("sys").exc_info()))
    h.emit(logging.LogRecord("uvicorn.access", logging.INFO, __file__, 1, "GET / 200", (), None))
    doc = h._queue.get_nowait()
    assert (doc["level"], doc["logger"], doc["message"]) == ("ERROR", "app.api.chat", "Chat turn failed for s1")
    assert "ValueError: boom" in doc["trace"]
    assert h._queue.empty()  # the access line was skipped
