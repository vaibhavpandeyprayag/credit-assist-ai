"""Editing "My documents" starts a fresh document set: new uploads replace the earlier files."""
import asyncio

from app.agents.orchestrator import graph
from app.agents.orchestrator.state import AppState, Turn


def test_edit_documents_drops_earlier_files_and_what_was_read(monkeypatch):
    async def spec_of(_state):
        return None  # the documents branch does not read the spec

    monkeypatch.setattr(graph, "spec_of", spec_of)
    state = AppState(
        session_id="s-edit-docs", pending_step="confirm",
        uploaded_files=[{"file_id": "f1", "name": "PAN.png"}],
        assignments=[{"file_id": "f1", "segment": 0, "doc_id": "HL-DOC-02"}],
        statements=[{"file_id": "f2"}], face_match={"status": "compared"},
        extracted_facts={"hl_pan_number": {"value": "ABCDE1234F"}}, external_data={"bureau_score": 760},
        eligibility_result={"outcome": "Eligible"},
        turn=Turn(action={"type": "edit", "step": "documents"}),
    )
    update = asyncio.run(graph.edit_node(state))
    assert update["next"] == "requirements"
    for key, empty in (("uploaded_files", []), ("assignments", []), ("statements", []), ("face_match", None),
                       ("extracted_facts", {}), ("external_data", {}), ("eligibility_result", None)):
        assert update[key] == empty, key
    # With nothing assigned, every required document is missing again (the progress starts at 0).
    after = state.model_copy(update=update)
    required = [{"doc_id": "HL-DOC-02", "name": "PAN card"}]
    assert graph.missing_documents(after, required) == required
