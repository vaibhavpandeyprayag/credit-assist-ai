"""A drafted decision note is the note itself: labels like 'Draft for underwriter review:' are removed."""
import pytest

from app.agents.qna.analytics import strip_labels


@pytest.mark.parametrize("raw,clean", [
    ("- Draft for underwriter review: approve the requested ₹15,00,000 for 360 months.\n- NMI is ₹54,250.",
     "- approve the requested ₹15,00,000 for 360 months.\n- NMI is ₹54,250."),
    ("Draft: approve the application.", "approve the application."),
    ("**Approval note:** Approve; LTV is 17.65%.", "Approve; LTV is 17.65%."),
    ("Underwriter's confirmation remark: please provide the valuation report.", "please provide the valuation report."),
    ("Revert reason - share 6 months of bank statements.", "share 6 months of bank statements."),
    ("Draft awaiting confirmation:\n- FOIR is 27.28% against a 55% cap.", "- FOIR is 27.28% against a 55% cap."),
])
def test_labels_are_removed(raw, clean):
    assert strip_labels(raw) == clean


@pytest.mark.parametrize("text", [
    "- The application passes the listed eligibility checks (HL-ELG-01 to HL-ELG-22).",
    "- Provide the valuer's report; the agreement value alone is not enough.",
    "- The drafted sale agreement is not registered yet.",
])
def test_content_is_kept(text):
    assert strip_labels(text) == text
