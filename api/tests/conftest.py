"""Shared test setup."""
import pytest


@pytest.fixture(autouse=True)
def no_guide_review(monkeypatch):
    """The analysis-guide review reads the guide from MongoDB and calls the model: tests never do that. A test
    that needs guide findings puts them on the application ("guide_findings") itself."""
    from app.agents.qna import analytics

    async def none(app):
        return None

    monkeypatch.setattr(analytics, "guide_findings", none)
    from app.services import application
    monkeypatch.setattr(application, "save_guide_findings", lambda number, record: None)
