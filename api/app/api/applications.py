"""Submitted applications.

    GET /api/rm/dashboard         counts and the latest 5 applications of the signed-in Relationship Manager
    GET /api/rm/applications      every application the signed-in Relationship Manager submitted
    GET /api/underwriter/queue    the submitted applications (Underwriters only)
"""
import asyncio
from typing import Any

from fastapi import APIRouter, Depends

from app.api.auth import require_role
from app.services import application

router = APIRouter(prefix="/api", tags=["applications"])


@router.get("/rm/dashboard")
async def rm_dashboard(user: dict[str, Any] = Depends(require_role("rm"))) -> dict:
    return await asyncio.to_thread(application.dashboard, user["username"])


@router.get("/rm/applications")
async def rm_applications(user: dict[str, Any] = Depends(require_role("rm"))) -> dict:
    items = await asyncio.to_thread(application.submitted_by, user["username"])
    return {"applications": items, "count": len(items)}


@router.get("/underwriter/queue")
async def queue(_: dict[str, Any] = Depends(require_role("uw"))) -> dict:
    items = await asyncio.to_thread(application.queue)
    return {"applications": items, "count": len(items)}
