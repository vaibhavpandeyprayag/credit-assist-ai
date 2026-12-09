"""Admin only; days=0 for all time.

    GET /api/observability/summary?days=7
    GET /api/observability/agents/{agent}/calls?days=7&limit=200   one agent's calls, newest first
    GET /api/observability/calls/{id}                               everything saved for one call
    GET /api/observability/models?days=7                            each model's usage, cost and price
    GET /api/observability/uploads?days=7                           uploaded files: statistics and the list
    GET /api/observability/uploads/{file_id}                        one file, its classification and model calls
    GET /api/observability/uploads/{file_id}/content                the file's bytes, to view it
    GET /api/observability/traffic?days=7                           API requests: totals, by endpoint, failures
    GET /api/observability/traffic/requests?days=7[&method=&route=] the newest requests (of one endpoint), one row each
    GET /api/observability/traffic/requests/{id}                    one request, its model calls and log entries
    GET /api/observability/logs?days=7&level=info&limit=200         application logs, newest first
    GET /api/observability/sessions                                 conversations with their model usage
    GET /api/observability/sessions/{id}                            one conversation with its calls by turn
    GET /api/observability/evals/{eval_id}/runs                     one eval's saved runs and its page run
    POST /api/observability/evals/{eval_id}/run                     run one eval in the background (409 if running)
    GET /api/observability/evals/{eval_id}/job                      progress of the run started from the page
    GET /api/observability/evals/{eval_id}/runs/{run_id}            one saved run of one eval, with every case
"""
from __future__ import annotations

import asyncio
from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response, status
from gridfs.errors import NoFile

from app.api.auth import require_role
from app.observability import evals, logs, report, sessions, traffic, uploads
from app.services import files

router = APIRouter(prefix="/api/observability", tags=["observability"], dependencies=[Depends(require_role("admin"))])


@router.get("/summary")
async def summary(days: int = Query(7, ge=0, le=3650)) -> dict[str, Any]:
    return await asyncio.to_thread(report.summary, days)


@router.get("/calls/{call_id}")
async def call(call_id: str = Path(pattern=r"^[0-9a-f]{24}$")) -> dict[str, Any]:
    detail = await asyncio.to_thread(report.call_detail, call_id)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call not found.")
    return detail


@router.get("/models")
async def models(days: int = Query(7, ge=0, le=3650)) -> dict[str, Any]:
    return await asyncio.to_thread(report.models, days)


@router.get("/uploads")
async def uploads_summary(days: int = Query(7, ge=0, le=3650)) -> dict[str, Any]:
    return await asyncio.to_thread(uploads.summary, days)


@router.get("/uploads/{file_id}")
async def upload_detail(file_id: str = Path(pattern=r"^[0-9a-f]{32}$")) -> dict[str, Any]:
    detail = await asyncio.to_thread(uploads.file_detail, file_id)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found.")
    return detail


@router.get("/uploads/{file_id}/content")
async def upload_content(file_id: str = Path(pattern=r"^[0-9a-f]{32}$")) -> Response:
    record = await asyncio.to_thread(files.get, file_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found.")
    try:
        data = await asyncio.to_thread(files.data, record)
    except NoFile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "The file's contents are no longer stored.") from None
    return Response(data, media_type=record.get("content_type") or "application/octet-stream", headers={
        "Content-Disposition": f"inline; filename*=UTF-8''{quote(record.get('name') or 'file')}",
        "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


@router.get("/traffic")
async def traffic_summary(request: Request, days: int = Query(7, ge=0, le=3650)) -> dict[str, Any]:
    return await asyncio.to_thread(traffic.summary, days, traffic.api_routes(request.app))


@router.get("/traffic/requests")
async def traffic_requests(days: int = Query(7, ge=0, le=3650),
                           limit: int = Query(traffic.MAX_LISTED, ge=1, le=traffic.MAX_LISTED),
                           method: str | None = Query(None, pattern=r"^[A-Z]{3,7}$"),
                           route: str | None = Query(None, max_length=300)) -> dict[str, Any]:
    return await asyncio.to_thread(traffic.requests_list, days, limit, method, route)


@router.get("/traffic/requests/{req_id}")
async def traffic_request(req_id: str = Path(pattern=r"^[0-9a-f]{24}$")) -> dict[str, Any]:
    detail = await asyncio.to_thread(traffic.request_detail, req_id)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found.")
    return detail


@router.get("/logs")
async def logs_list(days: int = Query(7, ge=0, le=3650), level: str = Query("info", pattern=r"^(info|warning|error)$"),
                    limit: int = Query(200, ge=1, le=logs.MAX_LOGS)) -> dict[str, Any]:
    return await asyncio.to_thread(logs.recent, days, level, limit)


@router.get("/sessions")
async def sessions_list() -> dict[str, Any]:
    return await asyncio.to_thread(sessions.list_sessions)


@router.get("/sessions/{session_id}")
async def session(session_id: str = Path(pattern=r"^[A-Za-z0-9_-]{8,64}$")) -> dict[str, Any]:
    detail = await asyncio.to_thread(sessions.session_detail, session_id)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found.")
    return detail


@router.get("/agents/{agent}/calls")
async def agent_calls(agent: str = Path(pattern=r"^[a-z0-9_]{1,40}$"), days: int = Query(7, ge=0, le=3650),
                      limit: int = Query(200, ge=1, le=report.MAX_LIST)) -> dict[str, Any]:
    return await asyncio.to_thread(report.calls_of, agent, days, limit)


EvalId = Annotated[str, Path(pattern="^(" + "|".join(evals.EVAL_IDS) + ")$")]


@router.get("/evals/{eval_id}/runs")
async def eval_runs(eval_id: EvalId) -> dict[str, Any]:
    return await asyncio.to_thread(evals.runs, eval_id)


@router.post("/evals/{eval_id}/run", status_code=status.HTTP_202_ACCEPTED)
async def eval_run(eval_id: EvalId, user: dict[str, Any] = Depends(require_role("admin"))) -> dict[str, Any]:
    try:
        return {"job": evals.start(eval_id, user["username"])}
    except evals.AlreadyRunning:
        raise HTTPException(status.HTTP_409_CONFLICT, "This eval is already running.") from None


@router.get("/evals/{eval_id}/job")
async def eval_job(eval_id: EvalId) -> dict[str, Any]:
    return {"job": evals.job(eval_id)}


@router.get("/evals/{eval_id}/runs/{run_id}")
async def eval_run_detail(eval_id: EvalId, run_id: str = Path(pattern=evals.RUN_ID_PATTERN)) -> dict[str, Any]:
    detail = await asyncio.to_thread(evals.run_detail, eval_id, run_id)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Eval run not found.")
    return detail
