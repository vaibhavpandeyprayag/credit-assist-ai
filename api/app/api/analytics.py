"""POST /api/applications/{number}/analytics/chat: the underwriter's analytics chat, streamed as server-sent events.

Underwriters only. Request: {message?, action?, history: [{role, text}]}; the conversation lives in the browser
and is not saved. Answers come from the saved application and the policy. The application changes only when
the underwriter confirms a decision card (action confirm_decision), which records it like the decision buttons.
Events (as in /api/chat): message, token ({delta}), block ({block}), why ({citations, rules}),
decided ({status, decision}), error ({message}), done ({}).
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator

from app.agents.orchestrator import analytics
from app.api.auth import require_role
from app.api.chat import HEARTBEAT_SECONDS, sse
from app.api.report import visible_application

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["analytics"])


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=8000)


class AnalyticsAction(BaseModel):
    """A widget click: a suggested prompt, or Confirm / Cancel on a decision card or an allowance card
    (letting an open check pass, marked as allowed by the underwriter)."""
    type: Literal["suggested_prompt", "confirm_decision", "cancel_decision", "confirm_allow", "cancel_allow"]
    label: str = Field(default="", max_length=200)
    decision: Literal["approve", "revert", "reject"] | None = None
    reason: str = Field(default="", max_length=2000)
    rule_id: str = Field(default="", max_length=40)
    note: str = Field(default="", max_length=1000)


class PendingCard(BaseModel):
    """The confirmation card awaiting an answer in the latest reply, sent with a typed message so a reply like
    'yes, go ahead' can confirm it (or 'no' cancel it)."""
    type: Literal["decision", "allowance"]
    decision: Literal["approve", "revert", "reject"] | None = None
    reason: str = Field(default="", max_length=2000)
    rule_id: str = Field(default="", max_length=40)
    note: str = Field(default="", max_length=1000)


class AnalyticsRequest(BaseModel):
    message: str = Field(default="", max_length=4000)
    action: AnalyticsAction | None = None
    history: list[Turn] = Field(default_factory=list, max_length=20)
    pending: PendingCard | None = None

    @model_validator(mode="after")
    def message_or_action(self) -> "AnalyticsRequest":
        if not self.message.strip() and self.action is None:
            raise ValueError("Send a message or an action.")
        return self


@router.post("/applications/{number}/analytics/chat")
async def analytics_chat(number: str, body: AnalyticsRequest,
                         user: dict[str, Any] = Depends(require_role("uw"))) -> StreamingResponse:
    app = await visible_application(number, user)
    queue: asyncio.Queue[tuple[str, dict[str, Any]] | None] = asyncio.Queue()

    async def produce() -> None:
        try:
            history = [t.model_dump() for t in body.history]
            action = body.action.model_dump() if body.action else None
            pending = body.pending.model_dump() if body.pending else None
            async for event, data in analytics.run(app, body.message.strip(), history, user, action, pending):
                await queue.put((event, data))
            await queue.put(("done", {}))
        except Exception:
            log.exception("Analytics chat failed for %s", number)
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
