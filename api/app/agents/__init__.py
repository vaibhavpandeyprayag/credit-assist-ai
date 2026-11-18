"""Agents, built with LangGraph.

    orchestrator.py    A1 Orchestrator: plans the work, fans out one Document Agent run per
                       document, reviews the results and sends weak ones back once with OCR.
    document_agent.py  A2 Document Agent: read -> extract -> validate, for one document.
    extractors/        one extractor per extraction mode (llm, hybrid, code, none).
    tools/             deterministic helpers: PDF reading, OCR, layout, LLM call, PII, validation.
    models.py          data passed between the parts, and the results returned to the UI.
"""
