"""LLM observability: every model call is recorded (agent, conversation, latency, status, tokens, cost) in the
`llm_calls` collection and summarised for the Admin dashboard.

    context.py   which agent and which conversation a call belongs to
    pricing.py   model prices (USD per 1M tokens) and the cost of a call
    recorder.py  track(): wraps one call attempt in app/llm.py and saves its record
    report.py    the dashboard summary (by agent, by application)
    sessions.py  conversations with their usage, and one conversation turn by turn
    uploads.py   statistics of the files uploaded across sessions
    api.py       the Admin-only endpoints under /api/observability
"""
