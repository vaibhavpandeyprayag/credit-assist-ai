from app.llm import _wait_hint


def test_wait_hint_parses_provider_delays():
    assert _wait_hint(Exception("Please retry in 12.5s.")) == 13.5
    assert _wait_hint(Exception("Please retry in 19h46m13.8s.")) > 19 * 3600
    assert _wait_hint(Exception("'retryDelay': '71173s'")) == 71174
    assert _wait_hint(Exception("slow down")) == 30.0
