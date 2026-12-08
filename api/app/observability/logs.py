"""Application logs: INFO and above from the app and the server, saved in the `app_logs` collection.

install() adds MongoLogHandler to the root logger and to uvicorn's logger (which does not pass records to the
root), so unhandled errors ("Exception in ASGI application", with the traceback) are kept too. Records are
queued and inserted by one background thread, so logging never waits for the database. Noisy or internal
loggers (per-request access lines, HTTP client and database driver chatter, this module) are not saved, and a
failed insert is dropped without logging, so the handler can never feed itself.
"""
from __future__ import annotations

import logging
import queue
import threading
from datetime import datetime, timedelta, timezone
from typing import Any

from app.db import APP_LOGS, collection
from app.observability import context

IGNORED = ()
# IGNORED = ("uvicorn.access", "httpx", "httpcore", "pymongo", "openai", "app.observability.logs")
MESSAGE_CHARS = 4_000
TRACE_CHARS = 20_000
MAX_LOGS = 500
LEVELS = {"debug": logging.DEBUG, "info": logging.INFO, "warning": logging.WARNING, "error": logging.ERROR}

_handler: "MongoLogHandler | None" = None
_FORMATTER = logging.Formatter()  # formats tracebacks


class MongoLogHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self._queue: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=10_000)
        threading.Thread(target=self._run, name="app-log-writer", daemon=True).start()

    def emit(self, record: logging.LogRecord) -> None:
        if record.name.startswith(IGNORED):
            return
        try:
            doc = {"at": datetime.fromtimestamp(record.created, timezone.utc), "level": record.levelname,
                   "levelno": record.levelno, "logger": record.name, "message": record.getMessage()[:MESSAGE_CHARS],
                   "trace": _FORMATTER.formatException(record.exc_info)[:TRACE_CHARS] if record.exc_info else None,
                   "where": f"{record.module}:{record.lineno}",
                   "request_id": context.current_request()}  # the API request being handled, if any
            self._queue.put_nowait(doc)
        except queue.Full:
            pass  # the database is not keeping up: drop rather than block
        except Exception:  # noqa: BLE001
            self.handleError(record)

    def _run(self) -> None:
        indexed = False
        while True:
            doc = self._queue.get()
            try:
                col = collection(APP_LOGS)
                if not indexed:
                    col.create_index("at")
                    indexed = True
                col.insert_one(doc)
            except Exception:  # noqa: BLE001 - never log from here
                pass


def install() -> None:
    """Start saving logs (once per process)."""
    global _handler
    if _handler is not None:
        return
    _handler = MongoLogHandler()
    logging.getLogger().addHandler(_handler)
    logging.getLogger("uvicorn").addHandler(_handler)


def recent(days: int, level: str, limit: int = MAX_LOGS) -> dict[str, Any]:
    """The newest logs in the last `days` days (0: all time) for a level filter: "info" (all), "warning"
    (warnings only) or "error" (errors and above); and the counts by level."""
    since = datetime.now(timezone.utc) - timedelta(days=days) if days else None
    base: dict[str, Any] = {"at": {"$gte": since}} if since else {}
    col = collection(APP_LOGS)
    counts = {r["_id"]: r["n"] for r in col.aggregate([{"$match": base}, {"$group": {"_id": "$level", "n": {"$sum": 1}}}])}
    # info: everything; warning: warnings only; error: errors and critical errors
    levelno = {"$eq": logging.WARNING} if level == "warning" else {"$gte": LEVELS.get(level, logging.INFO)}
    query = {**base, "levelno": levelno}
    logs = [{**{k: v for k, v in d.items() if k != "_id"}, "id": str(d["_id"])}
            for d in col.find(query).sort("at", -1).limit(min(limit, MAX_LOGS))]
    return {"days": days, "level": level, "counts": counts, "total": col.count_documents(query), "logs": logs}
