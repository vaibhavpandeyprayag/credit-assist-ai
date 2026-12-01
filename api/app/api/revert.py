"""The Relationship Manager's follow-up on a reverted application (the Action tab).

    GET  /api/applications/{number}/revert        {status, can_follow_up, open, n, session_id, messages}
    POST /api/applications/{number}/revert/chat   {message?, action?} -> server-sent events

Relationship Managers only, and only for applications they submitted. The first action is {type: "start"}:
the revert follower reads the underwriter's remark and asks for what is needed. Files are uploaded with
POST /api/upload using the revert's `session_id`, then sent as {type: "files_uploaded", file_ids}.
{type: "submit_revert"} resubmits the application. The conversation is saved on the application.
Events: message, token ({delta}), block ({block}), resubmitted ({status}), error ({message}), done ({}).
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator

from app.agents.orchestrator import revert
from app.api.auth import require_role
from app.api.chat import HEARTBEAT_SECONDS, sse
from app.api.report import visible_application

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["revert"])


class RevertAction(BaseModel):
    type: Literal["start", "files_uploaded", "submit_revert"]
    label: str = Field(default="", max_length=300)
    file_ids: list[str] = Field(default_factory=list, max_length=20)


class RevertRequest(BaseModel):
    message: str = Field(default="", max_length=4000)
    action: RevertAction | None = None

    @model_validator(mode="after")
    def message_or_action(self) -> "RevertRequest":
        if not self.message.strip() and self.action is None:
            raise ValueError("Send a message or an action.")
        return self


@router.get("/applications/{number}/revert")
async def follow_up(number: str, user: dict[str, Any] = Depends(require_role("rm"))) -> dict[str, Any]:
    return revert.public(await visible_application(number, user))


@router.post("/applications/{number}/revert/chat")
async def follow_up_chat(number: str, body: RevertRequest,
                         user: dict[str, Any] = Depends(require_role("rm"))) -> StreamingResponse:
    app = await visible_application(number, user)
    queue: asyncio.Queue[tuple[str, dict[str, Any]] | None] = asyncio.Queue()

    async def produce() -> None:
        try:
            action = body.action.model_dump() if body.action else None
            async for event, data in revert.run(app, user, body.message.strip(), action):
                await queue.put((event, data))
            await queue.put(("done", {}))
        except Exception:
            log.exception("Revert follow-up failed for %s", number)
            await queue.put(("error", {"message": "Something went wrong on our side. Please try again."}))
        finally:
            await queue.put(None)

    async def stream():
        task = asyncio.create_task(produce())
        try:
            while True:
                try:
                    item = await asyncio.wait_for(queue.get(), HEARTBEAT_SECONDS)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                if item is None:
                    break
                yield sse(*item)
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
