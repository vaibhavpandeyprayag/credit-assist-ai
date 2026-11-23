"""QnA agent: rewrite the question with the history, retrieve, answer only from the returned chunks.

Yields QnaToken while the answer streams, then one QnaResult. Never touches application state.
"""
from collections.abc import AsyncIterator

from app import llm
from app.agents.qna import prompts, tools
from app.agents.qna.schemas import QnaResult, QnaToken, StandaloneQuestion
from app.config import settings
from app.rag import retriever
from app.rag.models import Citation


async def standalone(question: str, history: list[dict]) -> str:
    convo = tools.history_text(history)
    if not convo:
        return question
    try:
        r = await llm.structured(StandaloneQuestion, llm.messages(f"CONVERSATION\n{convo}",
                                                                  prompts.REWRITE.format(question=question)), "low")
        return r.query.strip() or question
    except llm.LLMError:
        return question


async def answer(question: str, history: list[dict]) -> AsyncIterator[QnaToken | QnaResult]:
    query = await standalone(question, history)
    chunks = await retriever.retrieve(query)
    if not chunks or retriever.best_score(chunks) < settings.retrieval_min_score:
        yield QnaResult(found=False, answer=prompts.NOT_FOUND_REPLY)
        return

    context, used = tools.passages(chunks)
    convo = tools.history_text(history)
    instructions = prompts.ANSWER.format(question=question,
                                         history=f"Earlier conversation (context only, not a source):\n{convo}\n\n"
                                         if convo else "")
    buffer, streaming, full = "", False, ""
    async for delta in llm.stream_text(llm.messages(context, instructions), "medium"):
        full += delta
        if streaming:
            yield QnaToken(text=delta)
            continue
        buffer += delta
        if len(buffer.lstrip()) >= len(prompts.NOT_FOUND_TOKEN):
            if buffer.lstrip().startswith(prompts.NOT_FOUND_TOKEN):
                yield QnaResult(found=False, answer=prompts.NOT_FOUND_REPLY)
                return
            streaming = True
            yield QnaToken(text=buffer)
    if not streaming:
        if not buffer.strip() or buffer.strip().startswith(prompts.NOT_FOUND_TOKEN):
            yield QnaResult(found=False, answer=prompts.NOT_FOUND_REPLY)
            return
        yield QnaToken(text=buffer)
    citations = tools.cited(full, used) or [Citation.of(c) for c in used[:2]]
    yield QnaResult(found=True, answer=full.strip(), citations=citations)
