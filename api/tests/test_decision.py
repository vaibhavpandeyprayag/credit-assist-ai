"""An underwriter's decision saved on an application is shown in its report, masked."""
from app.services import application, report_pdf

UW = {"username": "uw1", "name": "Uma Underwriter", "role": "uw"}


def test_report_view_shows_the_decision_masked():
    doc = {"number": "APP-20261120-AAAAA", "status": application.STATUS_REVERTED,
           "decision": {"decision": "revert", "status": application.STATUS_REVERTED,
                        "reason": "PAN ABCDE1234F does not match the bureau.", "by": UW, "at": None}}
    d = report_pdf.view(doc)["decision"]
    assert d["label"] == "Reverted to Relationship Manager" and d["by"] == "Uma Underwriter"
    assert "ABCDE1234F" not in d["reason"] and "ABCDE****F" in d["reason"]
    assert report_pdf.view({"number": "APP-20261120-AAAAA"})["decision"] is None
