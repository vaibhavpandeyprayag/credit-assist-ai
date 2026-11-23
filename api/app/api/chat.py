"""POST /api/chat: one user turn, streamed as server-sent events.

Request: {session_id, message?, action?}. A widget click is an action ({type, label, ...}); its label is
stored and shown as the user's message.
Events: message (new agent bubble), token ({delta}), block ({block}), why ({citations, rules}),
error ({message}), done ({pending_step, application_number}). Comment lines keep the connection alive
while a long step (such as the first spec compilation) runs.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agents.orchestrator import state as store
from app.agents.orchestrator.graph import run
from app.agents.orchestrator.state import Turn
from app.api.auth import own_session, require_role
from app.services import application

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["chat"])
HEARTBEAT_SECONDS = 10


class ChatRequest(BaseModel):
    session_id: str = Field(pattern=r"^[A-Za-z0-9_-]{8,64}$")
    message: str | None = Field(default=None, max_length=4000)
    action: dict[str, Any] | None = None


def sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str, ensure_ascii=False)}\n\n"


@router.post("/chat")
async def chat(body: ChatRequest, user: dict[str, Any] = Depends(require_role("rm"))) -> StreamingResponse:
    await asyncio.to_thread(own_session, body.session_id, user)
    queue: asyncio.Queue[tuple[str, Any] | None] = asyncio.Queue()

    async def produce() -> None:
        try:
            state, _ = await asyncio.to_thread(store.load, body.session_id)
            submitted_before = state.application_number
            state = state.model_copy(update={"turn": Turn(message=body.message, action=body.action),
                                             "route": None, "next": None})
            user_text = (body.action or {}).get("label") or body.message or ""
            transcript: list[dict[str, Any]] = [{"role": "user", "text": user_text, "action": body.action}] \
                if user_text else []
            final = state
            async for kind, payload in run(state):
                if kind == "state":
                    final = payload
                    continue
                event, data = payload["event"], payload["data"]
                if event == "message":
                    transcript.append({"role": "assistant", "text": "", "blocks": [], "why": None})
                elif transcript and transcript[-1]["role"] == "assistant":
                    if event == "token":
                        transcript[-1]["text"] += data["delta"]
                    elif event == "block":
                        transcript[-1]["blocks"].append(data["block"])
                    elif event == "why":
                        transcript[-1]["why"] = data
                await queue.put(("event", (event, data)))
            replies = " ".join(m["text"] for m in transcript if m["role"] == "assistant" and m["text"])
            if replies:
                final = final.model_copy(update={"history": [*final.history, {"role": "assistant", "text": replies}][-20:]})
            await asyncio.to_thread(store.save, final, transcript)
            if final.application_number and final.application_number != submitted_before:
                await asyncio.to_thread(application.set_submitter, final.application_number, user)
            await queue.put(("event", ("done", {"pending_step": final.pending_step,
                                                "application_number": final.application_number})))
        except Exception:
            log.exception("Chat turn failed for session %s", body.session_id)
            await queue.put(("event", ("error", {"message": "Something went wrong on our side. Please try again."})))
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
                event, data = item[1]
                yield sse(event, data)
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
