"""Admin only; days=0 for all time.

    GET /api/observability/summary?days=7
    GET /api/observability/agents/{agent}/calls?days=7&limit=200   one agent's calls, newest first
    GET /api/observability/calls/{id}                               everything saved for one call
    GET /api/observability/models?days=7                            each model's usage, cost and price
    GET /api/observability/uploads?days=7                           uploaded files: statistics and the list
    GET /api/observability/uploads/{file_id}                        one file, its classification and model calls
    GET /api/observability/sessions                                 conversations with their model usage
    GET /api/observability/sessions/{id}                            one conversation with its calls by turn
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from app.api.auth import require_role
from app.observability import report, sessions, uploads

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
