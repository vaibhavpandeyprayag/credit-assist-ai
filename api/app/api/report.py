"""The application report.

    GET /api/applications/{number}          the report's content as JSON (the web view)
    GET /api/applications/{number}/report   the same report as a PDF

Underwriters may open any application; a Relationship Manager only the ones they submitted.
"""
import asyncio
import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from app.api.auth import current_user
from app.services import application, report_pdf

router = APIRouter(prefix="/api", tags=["report"])
NUMBER = re.compile(r"^APP-\d{8}-[A-Z0-9]{5}$")


async def visible_application(number: str, user: dict[str, Any]) -> dict[str, Any]:
    """The application, if this user may see it (404 otherwise, whether or not it exists)."""
    if not NUMBER.match(number):
        raise HTTPException(404, "Application not found.")
    app = await asyncio.to_thread(application.get, number)
    mine = app and (app.get("submitted_by") or {}).get("username") == user["username"]
    if not app or not (user["role"] == "uw" or mine):
        raise HTTPException(404, "Application not found.")
    return app


@router.get("/applications/{number}")
async def details(number: str, user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
    return report_pdf.view(await visible_application(number, user))


@router.get("/applications/{number}/report")
async def report(number: str, user: dict[str, Any] = Depends(current_user)) -> Response:
    pdf = await asyncio.to_thread(report_pdf.render, await visible_application(number, user))
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{number}.pdf"', "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store"})
