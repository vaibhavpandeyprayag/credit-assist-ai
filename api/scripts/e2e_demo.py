"""End-to-end scenarios through the API, with the sample files in ./samples/.

    cd assist/api
    uvicorn app.main:app --port 8001        (in another terminal)
    python -m scripts.e2e_demo [--base http://localhost:8001] [--only a,b,c,d,e,f]

(a) a policy question gets an answer with a citation
(b) a question outside the policy gets the "not found" reply
(c) a full home loan application ends with an application number and a PDF
(d) a question asked mid-application is answered and the flow resumes at the same step
(e) a missing required document blocks progress
(f) a non-waivable Fail blocks submission

The answers below are test data for the sample applicant; the questions themselves come from the policy.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import httpx

SAMPLES = Path(__file__).resolve().parents[1] / "samples" / "home_loan"
NOT_FOUND = "couldn't find that in our policy"
TIMEOUT = httpx.Timeout(None, connect=10.0)  # no read limit; only the initial connect is bounded

# Test answers for the sample applicant, matched on words in the policy's question.
ANSWERS = [
    (r"\bage|how old", "26"), (r"total .*experience", "3.5"), (r"current employer|served", "2.5"),
    (r"tenure", "240"), (r"loan amount|how much", "1000000"), (r"business|practice", "4"),
]
CHOICES = [(r"end.?use", "Clear"), (r"completed or under construction|property", "Completed"),
           (r"consent", "Yes")]


class Turn:
    def __init__(self, messages: list[dict[str, Any]], done: dict[str, Any]):
        self.messages, self.done = messages, done

    @property
    def text(self) -> str:
        return "\n".join(m["text"] for m in self.messages)

    def blocks(self, kind: str) -> list[dict[str, Any]]:
        return [b for m in self.messages for b in m["blocks"] if b.get("type") == kind]

    def last_widget(self) -> dict[str, Any] | None:
        """The widget of the last agent message (None when it is answered in the chat box)."""
        for m in reversed(self.messages):
            if m["text"] or m["blocks"]:
                return next((b for b in m["blocks"] if b.get("type") in ("buttons", "upload", "editable_table")), None)
        return None

    @property
    def step(self) -> str | None:
        return self.done.get("pending_step")


RM = ("rm1", "123", "rm")  # demo accounts (app/services/users.py)
UW = ("uw1", "123", "uw")


def sign_in(base: str, username: str, password: str, role: str) -> dict[str, str]:
    """Bearer header for a demo account."""
    r = httpx.post(f"{base.rstrip('/')}/api/auth/login", json={"username": username, "password": password, "role": role},
                   timeout=TIMEOUT)
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


class Client:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.session = uuid.uuid4().hex
        self.http = httpx.Client(timeout=TIMEOUT, headers=sign_in(self.base, *RM))

    def chat(self, message: str | None = None, action: dict[str, Any] | None = None) -> Turn:
        body = {"session_id": self.session, "message": message, "action": action}
        messages: list[dict[str, Any]] = []
        done: dict[str, Any] = {}
        with self.http.stream("POST", f"{self.base}/api/chat", json=body) as r:
            r.raise_for_status()
            event = None
            for line in r.iter_lines():
                if line.startswith("event: "):
                    event = line[7:]
                elif line.startswith("data: "):
                    data = json.loads(line[6:])
                    if event == "message":
                        messages.append({"text": "", "blocks": [], "why": None})
                    elif event == "token" and messages:
                        messages[-1]["text"] += data["delta"]
                    elif event == "block" and messages:
                        messages[-1]["blocks"].append(data["block"])
                    elif event == "why" and messages:
                        messages[-1]["why"] = data
                    elif event == "done":
                        done = data
                    elif event == "error":
                        raise AssertionError(f"server error: {data}")
        turn = Turn(messages, done)
        shown = (message or (action or {}).get("label") or (action or {}).get("type"))
        print(f"  > {shown!s:.70}\n  < [{turn.step}] {turn.text[:160].replace(chr(10), ' ')}")
        return turn

    def upload(self, paths: list[Path]) -> list[str]:
        files = [("files", (p.name, p.read_bytes())) for p in paths]
        r = self.http.post(f"{self.base}/api/upload", data={"session_id": self.session}, files=files)
        r.raise_for_status()
        body = r.json()
        assert not body["errors"], body["errors"]
        return [f["file_id"] for f in body["files"]]


# ---------- helpers ----------
def answer_for(question: str, choices: dict[str, str]) -> str | None:
    q = question.lower()
    for pattern, value in list(choices.items()) + CHOICES + ANSWERS:
        if re.search(pattern, q):
            return value
    return None


def answer_details(c: Client, turn: Turn, choices: dict[str, str] | None = None, stop_at: int | None = None) -> Turn:
    """Answer each detail question with its widget until the details step ends."""
    choices = choices or {}
    asked = 0
    while turn.step in ("details", "confirm_details"):
        w = turn.last_widget()
        if w is None:  # no widget: the answer is typed in the chat box
            question = turn.messages[-1]["text"]
            turn = c.chat(answer_for(question, choices) or "1")
        elif w["type"] == "buttons":
            labels = [b["label"] for b in w["buttons"]]
            if turn.step == "confirm_details":
                turn = c.chat(action=w["buttons"][0]["action"])
                continue
            wanted = answer_for(turn.messages[-1]["text"], choices)
            pick = next((b for b in w["buttons"] if wanted and b["label"].lower() == wanted.lower()), w["buttons"][0])
            assert pick["label"] in labels
            turn = c.chat(action=pick["action"])
        else:
            raise AssertionError(f"unexpected widget during the details step: {w['type']}")
        asked += 1
        if stop_at is not None and asked >= stop_at:
            return turn
        assert asked < 40, "too many questions"
    return turn


def start_home_loan(c: Client) -> Turn:
    turn = c.chat("I'd like to apply for a home loan. I'm a salaried employee.")
    for _ in range(3):  # product / category buttons if they could not be inferred
        if turn.step == "product":
            b = next(b for b in turn.last_widget()["buttons"] if "home" in b["label"].lower())
            turn = c.chat(action=b["action"])
        elif turn.step == "category":
            b = next(b for b in turn.last_widget()["buttons"] if b["label"].lower() == "salaried")
            turn = c.chat(action=b["action"])
    assert turn.step == "details", f"expected the details step, got {turn.step}"
    return turn


def upload_and_assign(c: Client, paths: list[Path]) -> Turn:
    ids = c.upload(paths)
    turn = c.chat(action={"type": "files_uploaded", "file_ids": ids, "label": f"Uploaded {len(ids)} files"})
    # Like a customer using the unassigned tray: confirm a suggestion, or pick a still-missing document.
    for block in turn.blocks("assignments")[-1:]:
        names = {d["name"]: d["doc_id"] for d in block["documents"]}
        for a in block["files"]:
            if a.get("doc_id"):
                continue
            progress = turn.blocks("progress")[-1]
            missing = [names[i["label"]] for i in progress.get("items", []) if not i["done"] and i["label"] in names]
            doc_id = a.get("suggested") or (missing[0] if missing else None)
            if doc_id:
                turn = c.chat(action={"type": "assign", "file_id": a["file_id"], "segment": a["segment"],
                                      "doc_id": doc_id, "label": f"{a['file_name']}: {doc_id}"})
    return turn


def to_eligibility(c: Client, choices: dict[str, str] | None = None) -> Turn:
    turn = answer_details(c, start_home_loan(c), choices)
    assert turn.step == "documents", f"expected documents, got {turn.step}"
    turn = upload_and_assign(c, sorted(SAMPLES.iterdir()))
    turn = c.chat(action={"type": "continue_documents", "label": "Continue"})
    assert turn.step == "extract", f"expected extract, got {turn.step}: {turn.text}"
    assert turn.blocks("editable_table"), "verification table expected"
    return c.chat(action={"type": "confirm_fields", "values": {}, "label": "Confirm"})


# ---------- scenarios ----------
def scenario_a(base: str) -> None:
    c = Client(base)
    t = c.chat("What is the maximum loan to value ratio for a home loan on a property worth 40 lakh?")
    m = t.messages[-1]
    assert NOT_FOUND not in m["text"], "expected an answer"
    assert m["why"] and m["why"].get("citations"), "expected a citation"
    cite = m["why"]["citations"][0]
    assert cite["source"] and (cite["section"] or cite["page"]), cite


def scenario_b(base: str) -> None:
    c = Client(base)
    t = c.chat("What is the interest rate on a fixed deposit for 5 years?")
    assert NOT_FOUND in t.text, t.text


def scenario_c(base: str) -> None:
    c = Client(base)
    turn = to_eligibility(c)
    assert turn.step == "confirm", f"expected confirm, got {turn.step}: {turn.text}"
    assert turn.blocks("meter") or turn.blocks("table"), "eligibility results expected"
    submit = next(b for w in turn.blocks("buttons") for b in w["buttons"] if b["action"]["type"] == "submit")
    turn = c.chat(action=submit["action"])
    card = turn.blocks("application_card")
    assert card and re.fullmatch(r"APP-\d{8}-[A-Z0-9]{5}", card[0]["number"]), turn.text
    number = card[0]["number"]
    pdf = c.http.get(f"{base}/api/applications/{number}/report")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF"), pdf.status_code
    queue = httpx.get(f"{base}/api/underwriter/queue", headers=sign_in(base, *UW), timeout=TIMEOUT).json()
    assert any(a["number"] == number for a in queue["applications"])
    print(f"  application {number}, report {len(pdf.content)} bytes")


def scenario_d(base: str) -> None:
    c = Client(base)
    turn = answer_details(c, start_home_loan(c), stop_at=2)
    assert turn.step == "details"
    question_before = turn.messages[-1]["text"]
    q = c.chat("By the way, what documents do I need for a home loan?")
    assert q.step == "details", q.step
    answer = q.messages[0]
    assert NOT_FOUND not in answer["text"] and answer["why"] and answer["why"].get("citations"), "answer with citation"
    question_after = q.messages[-1]["text"]
    assert question_before in question_after, f"resumed at {question_after!r}, expected {question_before!r}"


def scenario_e(base: str) -> None:
    c = Client(base)
    turn = answer_details(c, start_home_loan(c))
    assert turn.step == "documents"
    upload_and_assign(c, [SAMPLES / "IncomeProofs-3SalarySlips.pdf"])
    turn = c.chat(action={"type": "continue_documents", "label": "Continue"})
    assert turn.step == "documents", turn.step
    assert "can't be skipped" in turn.text, turn.text
    turn = c.chat("Can I skip the rest?")
    assert turn.step == "documents", turn.step


def scenario_f(base: str) -> None:
    c = Client(base)
    turn = to_eligibility(c, {r"end.?use": "Restricted"})
    assert turn.step == "eligibility", f"expected to stop at eligibility, got {turn.step}"
    actions = [b["action"]["type"] for w in turn.blocks("buttons") for b in w["buttons"]]
    assert "submit" not in actions and "edit_detail" in actions, actions
    turn = c.chat(action={"type": "submit", "label": "Submit"})
    assert not turn.blocks("application_card") and not turn.done.get("application_number"), turn.text


SCENARIOS = {"a": scenario_a, "b": scenario_b, "c": scenario_c, "d": scenario_d, "e": scenario_e, "f": scenario_f}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8001")
    ap.add_argument("--only", default="a,b,c,d,e,f")
    args = ap.parse_args()
    failed = []
    for key in args.only.split(","):
        fn = SCENARIOS[key.strip()]
        print(f"\n({key}) {fn.__name__}")
        start = time.time()
        try:
            fn(args.base)
            print(f"  PASS ({time.time() - start:.0f}s)")
        except Exception as e:  # noqa: BLE001
            failed.append(key)
            print(f"  FAIL: {type(e).__name__}: {e}")
    print("\nAll scenarios passed." if not failed else f"\nFailed: {', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
