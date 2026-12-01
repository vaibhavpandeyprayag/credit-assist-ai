"""Entry point for the revert follow-up chat (the Relationship Manager's Action tab; only the orchestrator
imports agents).

When the RM first opens the Action tab of a reverted application, the revert follower agent turns the
underwriter's remark into a list of requests. Each later turn reads the RM's typed message or uploaded
PDFs / images for those requests; code validates the values and works out what is still missing. When
everything is in, eligibility is re-checked with the new values (the rule engine, as at submission) and the
RM is asked to resubmit. Until then the values are kept on the revert record only: the application itself, as
the underwriter sees it, does not change. Resubmitting updates the same application: the new values, the re-checked
eligibility, the status (back to awaiting review), a history entry, and the revert's record in `reverts`
(remark, requests, answers, files, conversation, eligibility before and after).

Events (as in the other chats): message, token ({delta}), block ({block}), resubmitted ({status}).
"""
from __future__ import annotations

import asyncio
import logging
import secrets
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Any

from app import llm
from app.agents.eligibility import agent as eligibility
from app.agents.intake import agent as intake
from app.agents.qna.analytics import application_context
from app.agents.revert_follower import agent as follower
from app.services import application, face_match, files
from app.services.formatting import display
from app.specs import compiler
from app.specs.models import ProductSpec

log = logging.getLogger(__name__)
Event = tuple[str, dict[str, Any]]
ITEM_TYPES = {"amount", "number", "integer", "date", "enum", "text"}
UPLOAD = {"type": "upload", "accept": files.accepted_types(), "multiple": True, "max_mb": files.MAX_FILE_MB}


# ---------- events ----------
def _say(text: str) -> list[Event]:
    return [("message", {}), ("token", {"delta": text})]


def _block(b: dict[str, Any]) -> Event:
    return "block", {"block": b}


def _buttons(items: list[tuple[str, dict[str, Any]]]) -> Event:
    return _block({"type": "buttons", "buttons": [{"label": label, "action": {**a, "label": label}}
                                                  for label, a in items]})


def _record(transcript: list[dict[str, Any]], event: Event) -> None:
    """Keep the turn's messages as the client shows them, so the conversation reloads as it was."""
    kind, data = event
    if kind == "message":
        transcript.append({"role": "assistant", "text": "", "blocks": [], "at": datetime.now(timezone.utc)})
    elif transcript and transcript[-1]["role"] == "assistant":
        if kind == "token":
            transcript[-1]["text"] += data["delta"]
        elif kind == "block":
            b = data["block"]
            blocks = transcript[-1]["blocks"]
            same = next((i for i, x in enumerate(blocks) if b.get("id") and x.get("id") == b["id"]), None)
            if same is None:
                blocks.append(b)
            else:
                blocks[same] = b


# ---------- the application's fields ----------
async def _spec(app: dict[str, Any]) -> ProductSpec | None:
    try:
        return await compiler.compile_spec((app.get("product") or {}).get("product_id", ""), app.get("category") or "")
    except Exception:  # noqa: BLE001 - the follow-up still works without re-checking eligibility
        log.exception("Spec not available for %s", app.get("number"))
        return None


def catalog(spec: ProductSpec | None, app: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The application's details and document fields by key, with their current value, for the planner.
    The photo match (computed) and bank statement aggregates (computed from transactions) are left out."""
    if spec is None:
        return {}
    details = {d["key"]: d for d in app.get("details") or []}
    facts = {f["key"]: f for f in app.get("extracted_facts") or []}
    out: dict[str, dict[str, Any]] = {}
    for d in spec.details:
        out[d.key] = {"label": d.question, "type": d.type if d.type in ITEM_TYPES else "text",
                      "allowed_values": d.allowed_values, "current": (details.get(d.key) or {}).get("display"),
                      "where": "detail"}
    for doc in spec.documents:
        for f in doc.fields:
            if f.aggregate or face_match.is_photo_key(f.key) or f.key in out:
                continue
            out[f.key] = {"label": f"{f.description} ({doc.name})", "type": f.type if f.type in ITEM_TYPES else "text",
                          "allowed_values": f.allowed_values, "current": (facts.get(f.key) or {}).get("display"),
                          "where": "field", "doc_id": doc.doc_id, "document": doc.name, "description": f.description}
    # Inputs the rules read that nothing in the application provides (e.g. a valuer's value): exactly what
    # an underwriter asks for when a check is Unknown. Checks the underwriter allowed have passed, so the
    # inputs only they read are not offered.
    provided = set(out) | {e.key for e in spec.external_fields} | {m.key for m in spec.metrics} | \
        {s.output_key for s in spec.slabs} | {f.key for d in spec.documents for f in d.fields} | \
        {f.key for f in spec.not_applicable_fields}
    allowed = {a.get("rule_id") for a in app.get("allowances") or []}
    rules = [r for r in spec.rules if r.rule_id not in allowed]
    checks = [c for c in spec.cross_checks if c.check_id not in allowed]
    for key in sorted(compiler.used_keys(rules, checks, spec.metrics, [], []) - provided):
        if face_match.is_photo_key(key):
            continue
        label = _label(key)
        out[key] = {"label": label, "type": _type_of(key), "allowed_values": [],
                    "current": (facts.get(key) or {}).get("display"), "where": "input", "doc_id": None,
                    "document": "Provided after revert", "description": label, "missing_input": True}
    return out


def _label(key: str) -> str:
    words = key.removesuffix("_inr").removesuffix("_pct").replace("_", " ").strip()
    return words[:1].upper() + words[1:] + (" (INR)" if key.endswith("_inr") else (" (%)" if key.endswith("_pct") else ""))


def _type_of(key: str) -> str:
    if key.endswith("_inr"):
        return "amount"
    if key.endswith(("_pct", "_percent")):
        return "number"
    if key.endswith(("_date", "_on")):
        return "date"
    if key.endswith(("_count", "_months", "_days", "_years", "_count_12m")):
        return "integer"
    return "text"


def unknown_checks(result: dict[str, Any], cat: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Checks the rule engine could not run (Unknown) in a fresh evaluation, each with the inputs it still
    needs that the RM can give (followed through formulas: ltv_pct -> valuer_value_inr)."""
    out = []
    for r in result.get("results", []):
        keys = [k for k in r.get("inputs_needed") or [] if k in cat]
        if r["status"] == "Unknown" and keys:
            out.append({"rule_id": r["rule_id"], "text": r["text"], "keys": keys})
    return out


def formulas(spec: ProductSpec | None) -> list[str]:
    """The computed figures (LTV, FOIR, ...) with their formulas, so the planner can ask for their inputs."""
    return [f"{m.key} = {m.formula}" for m in spec.metrics] if spec else []


# ---------- re-checking eligibility with the new values ----------
async def recheck(app: dict[str, Any], spec: ProductSpec, rec: dict[str, Any], explain: bool) -> dict[str, Any]:
    """Eligibility with the revert's values applied to the application's details and fields. Returns
    {result, details, facts, changes: {values, rules}}; `details` / `facts` are the application's lists updated."""
    cat = catalog(spec, app)
    details = {d["key"]: d.get("value") for d in app.get("details") or []}
    facts = {f["key"]: {"value": f.get("value"), "confidence": f.get("confidence"), "doc_id": f.get("doc_id"),
                        "source_page": f.get("page"), "method": f.get("method"), "confirmed": f.get("confirmed")}
             for f in app.get("extracted_facts") or []}
    value_changes = []
    # The value each field had before this revert, kept on the record the first time the field is updated
    # (the application itself is updated as soon as a value arrives).
    originals = rec.setdefault("originals", {})
    for r in rec["requests"]:
        got = rec["values"].get(r["id"])
        key = r.get("key")
        if not got or key not in cat:
            continue
        current = details.get(key) if cat[key]["where"] == "detail" else (facts.get(key) or {}).get("value")
        originals.setdefault(key, display(key, current) if current is not None else "Not provided")
        if cat[key]["where"] == "detail":
            details[key] = got["value"]
        else:  # a document field, or a rule input nothing else provides: saved as a field of the application
            facts[key] = {**facts.get(key, {"doc_id": cat[key]["doc_id"]}), "value": got["value"],
                          "confidence": got.get("confidence"), "source_page": got.get("page"), "method": "revert",
                          "confirmed": False}
        value_changes.append({"key": key, "label": r["label"], "before": originals[key], "after": got["display"]})

    face = (app.get("eligibility_result") or {}).get("face_match")
    result = eligibility.evaluate(spec, details, facts, app.get("external_data") or {}, face)
    if app.get("allowances"):  # checks the underwriter let pass stay passed (with their marker)
        result = eligibility.allow(result, app["allowances"])
    if explain:
        result["explanation"] = await eligibility.explain(result)
    # Compared with eligibility when the application was reverted (it is re-checked during the revert).
    old = (rec.get("eligibility_before") or {}).get("statuses") or {
        r["rule_id"]: r["status"] for r in (app.get("eligibility_result") or {}).get("results", [])}
    rule_changes = [{"rule_id": r["rule_id"], "text": r["text"], "before": old[r["rule_id"]],
                     "after": r["status"], "value": r["value_display"]}
                    for r in result["results"] if r["rule_id"] in old and old[r["rule_id"]] != r["status"]]

    by_key = {d.key: d for d in spec.details}
    new_details = [dict(d) for d in app.get("details") or []]
    for key, value in details.items():
        d = by_key.get(key)
        row = next((x for x in new_details if x["key"] == key), None)
        if d is None or (row is not None and row.get("value") == value):
            continue
        entry = {"key": key, "question": d.question, "value": value, "display": intake.display(d, value)}
        if row is None:
            new_details.append(entry)
        else:
            row.update(entry)
    new_facts = [dict(f) for f in app.get("extracted_facts") or []]
    for key, f in facts.items():
        row = next((x for x in new_facts if x["key"] == key), None)
        if f.get("method") != "revert":
            continue
        entry = {"key": key, "value": f["value"], "display": display(key, f["value"]), "confidence": f.get("confidence"),
                 "doc_id": f.get("doc_id"), "page": f.get("source_page"), "method": "revert", "confirmed": False}
        if row is None:
            new_facts.append({**entry, "description": cat[key]["description"], "document": cat[key]["document"]})
        else:
            row.update(entry)
    return {"result": result, "details": new_details, "facts": new_facts,
            "changes": {"values": value_changes, "rules": rule_changes}}


def _snapshot(result: dict[str, Any] | None) -> dict[str, Any]:
    result = result or {}
    return {"outcome": result.get("outcome"), "counts": result.get("counts"),
            "statuses": {r["rule_id"]: r["status"] for r in result.get("results", [])}}


# ---------- one turn ----------
class _Turn:
    def __init__(self, app: dict[str, Any], user: dict[str, Any]):
        self.app, self.user = app, user
        self.rec: dict[str, Any] | None = application.current_revert(app)
        self.fields: dict[str, Any] = {}  # what to save on the open revert record


async def _start(t: _Turn) -> AsyncIterator[Event]:
    """Plan the requests from the underwriter's remark and greet the RM with them (once per revert)."""
    app = t.app
    decision = app.get("decision") or {}
    reason = decision.get("reason") or ""
    status_id = f"revert-plan-{uuid.uuid4().hex[:10]}"
    yield "message", {}
    yield _block({"type": "status", "id": status_id, "state": "busy",
                  "label": "Reading the underwriter's remark and the application"})
    spec = await _spec(app)
    cat = catalog(spec, app)
    # Checks the rule engine can't run now, with the inputs each needs (a fresh evaluation, so results saved
    # before inputs were traced through formulas still give them).
    unknown = unknown_checks((await recheck(app, spec, {"requests": [], "values": {}}, explain=False))["result"],
                             cat) if spec else []
    try:
        requests = await follower.plan(application_context(app), reason, cat, formulas(spec), unknown)
    except llm.LLMError:
        log.exception("Revert plan failed for %s", app["number"])
        requests = follower.fallback_plan(cat, reason)
    record = {"n": len(app.get("reverts") or []) + 1, "status": application.REVERT_OPEN,
              "decision": decision, "reason": reason, "session_id": "rv" + secrets.token_hex(12),
              "started_at": datetime.now(timezone.utc),
              "started_by": {"username": t.user["username"], "name": t.user["name"], "role": t.user["role"]},
              "requests": requests, "values": {}, "documents": [], "messages": [], "originals": {},
              # Eligibility when reverted: the application is re-checked as values arrive, so the changes
              # this revert made are measured against this.
              "eligibility_before": _snapshot(app.get("eligibility_result"))}
    doc = await asyncio.to_thread(application.start_revert, app["number"], record)
    t.app, t.rec = doc or app, application.current_revert(doc or app)
    if not t.rec or t.rec.get("session_id") != record["session_id"]:
        yield _block({"type": "status", "id": status_id, "state": "done", "label": "Already started in another tab"})
        return
    yield _block({"type": "status", "id": status_id, "state": "done", "label": "Requests prepared"})
    by = (decision.get("by") or {}).get("name") or "The underwriter"
    remark = "\n".join(f"> {line}" for line in reason.splitlines() if line.strip()) or "> -"
    yield "token", {"delta": f"{by} reverted application **{app['number']}** with this remark:\n\n{remark}\n\n"
                             "To resubmit it, I need the items below. Type the values here, or attach a PDF or image "
                             "and I'll read them from it."}
    # The issues the underwriter's review listed (saved with the revert decision), with the policy's reason.
    issues = decision.get("issues") or []
    if issues:
        yield _block({"type": "table", "title": "Issues listed by the underwriter",
                      "columns": ["Item", "Status", "Why it's open", "What you need to do"], "status_column": 1,
                      "rows": [[i["item"], i["status"], i["reason"], i["todo"]] for i in issues]})
    for e in _ask(t, [], []):
        yield e


def _progress(rec: dict[str, Any]) -> Event:
    miss = {r["id"] for r in follower.missing(rec["requests"], rec["values"], rec["documents"])}
    return _block({"type": "progress", "label": "Requested by the underwriter",
                   "done": len(rec["requests"]) - len(miss), "total": len(rec["requests"]),
                   "items": [{"label": r["label"] + (" (document)" if r["kind"] == "document" else ""),
                              "done": r["id"] not in miss} for r in rec["requests"]]})


def _ack(got: list[str], problems: list[str]) -> list[Event]:
    """What was received and what is wrong with the rest."""
    if not got and not problems:
        return []
    lines = [f"- {g}" for g in got] + [f"- {p}" for p in problems]
    return _say(("Got it:\n" if got else "") + "\n".join(lines))


def _ask(t: _Turn, got: list[str], problems: list[str]) -> list[Event]:
    """What was received, what is wrong, and the next request (or nothing when complete)."""
    return _ack(got, problems) + _next(t)


async def _apply(t: _Turn, keys: list[str]) -> AsyncIterator[Event]:
    """Values for the application's fields arrived: show what eligibility would be with them. Nothing is written
    into the application yet: the values stay on the revert record and go into the application only when the RM
    resubmits (_resubmit), so the underwriter keeps seeing the application as it was reverted."""
    spec = await _spec(t.app)
    if spec is None or t.rec is None:
        return
    rec = t.rec
    status_id = f"revert-apply-{uuid.uuid4().hex[:10]}"
    yield "message", {}
    yield _block({"type": "status", "id": status_id, "state": "busy", "label": "Re-checking eligibility with the new values"})
    check = await recheck(t.app, spec, rec, explain=False)  # a preview: computed, not saved
    t.fields["originals"] = rec.get("originals", {})
    yield _block({"type": "status", "id": status_id, "state": "done", "label": "Eligibility re-checked"})
    result = check["result"]
    labels = {r["key"]: r["label"] for r in rec["requests"] if r.get("key")}
    changed = [c for c in check["changes"]["values"] if c["key"] in keys]
    yield "token", {"delta": "Noted for the application: "
                             + "; ".join(f"{labels.get(c['key'], c['label'])}: {c['before']} → {c['after']}"
                                         for c in changed)
                             + ". It's updated when you resubmit; until then the underwriter sees it as reverted. "
                               "Eligibility with these values:"}
    before = (rec.get("eligibility_before") or {}).get("outcome") or "-"
    yield _block({"type": "result_card", "title": "Eligibility", "outcome": result["outcome"],
                  "fields": [{"label": "When reverted", "value": before}, {"label": "Now", "value": result["outcome"]},
                             *[{"label": f"{r['rule_id']} {r['text']}", "value": r["status"]}
                               for r in result["results"] if r["status"] != "Pass"][:6]]})
    if check["changes"]["rules"]:
        yield _block({"type": "table", "columns": ["Check", "When reverted", "Now"], "status_column": 2,
                      "rows": [[f"{c['rule_id']} {c['text']}", c["before"], c["after"]]
                               for c in check["changes"]["rules"]]})


def _next(t: _Turn) -> list[Event]:
    """Progress, and the next request while something is missing."""
    rec = t.rec or {}
    out: list[Event] = []
    miss = follower.missing(rec["requests"], rec["values"], rec["documents"])
    out.append(_progress(rec))
    if miss:
        nxt = miss[0]
        hint = (f" Options: {', '.join(nxt['allowed_values'])}." if nxt["allowed_values"] else "")
        how = ("Upload it as a PDF or image." if nxt["kind"] == "document" else
               "Type it here, or upload the PDF or image it's on and I'll read it.")
        out += _say(f"Next: please {'upload' if nxt['kind'] == 'document' else 'send'} the **{nxt['label']}**."
                    + hint + f" {how}"
                    + (f" (Underwriter: \"{nxt['asked_because']}\")" if nxt.get("asked_because") else ""))
        # Always offered while something is missing: a value can be read from a document too.
        out.append(_block(UPLOAD))
    return out


def _changes(rec: dict[str, Any], check: dict[str, Any] | None) -> list[list[str]]:
    """The changes this revert made, as rows [what, before, after]: values written into the application, other
    answers, files uploaded, checks whose status changed and the eligibility outcome. Shown to the RM before and
    after resubmitting, and kept in the history for the underwriter."""
    rows: list[list[str]] = []
    written = set()
    for c in (check or {}).get("changes", {}).get("values", []):
        rows.append([c["label"], c["before"], c["after"]])
        written.add(c["label"])
    for r in rec["requests"]:  # answers that aren't a field of the application (kept with the revert)
        got = rec["values"].get(r["id"])
        if r["kind"] == "value" and got and r["label"] not in written:
            rows.append([r["label"], "-", got["display"]])
    # Only files that answered a request; ones that matched nothing are not changes.
    rows += [[f"Document: {d['name']}", "-", "Uploaded"] for d in application.used_documents(rec["documents"])]
    rows += [[f"{c['rule_id']} {c['text']}", c["before"], c["after"]] for c in (check or {}).get("changes", {}).get("rules", [])]
    before = (rec.get("eligibility_before") or {}).get("outcome")
    after = ((check or {}).get("result") or {}).get("outcome")
    if before and after and before != after:
        rows.append(["Eligibility outcome", before, after])
    return rows


def _changes_block(rows: list[list[str]], title: str) -> Event:
    return _block({"type": "table", "title": title, "columns": ["What changed", "Before", "Now"], "rows": rows})


async def _complete(t: _Turn) -> AsyncIterator[Event]:
    """Everything is in: re-check eligibility with the new values and offer to resubmit."""
    rec = t.rec or {}
    spec = await _spec(t.app)
    fields = [{"label": r["label"], "value": rec["values"][r["id"]]["display"] if r["kind"] == "value" else
               ", ".join(d["name"] for d in rec["documents"] if r["id"] in d.get("request_ids", []))}
              for r in rec["requests"]]
    if spec is None:
        for e in _say("Everything the underwriter asked for is here. I couldn't re-check eligibility just now; the "
                      "underwriter will see your answers. Resubmit the application?"):
            yield e
        yield _block({"type": "result_card", "title": "Ready to resubmit", "outcome": None, "fields": fields})
        yield _buttons([("Resubmit to underwriter", {"type": "submit_revert"})])
        return
    # The values are on the revert record only; this check applies them without writing anything, to see what
    # the requests did not resolve (they are written into the application on resubmission).
    check = await recheck(t.app, spec, rec, explain=False)
    result = check["result"]
    # A check the requests were for that is still Unknown: ask for the inputs it still needs.
    cat = catalog(spec, t.app)
    targeted = {i for r in rec["requests"] for i in r.get("rule_ids", [])}
    still = [u for u in unknown_checks(result, cat) if u["rule_id"] in targeted]
    if still:
        grown = follower.add_check_inputs(rec["requests"], still, cat)
        if len(grown) > len(rec["requests"]):
            added = [r["label"] for r in grown[len(rec["requests"]):]]
            rec["requests"] = grown
            t.fields["requests"] = grown
            for e in _say(f"{', '.join(u['rule_id'] + ' ' + u['text'] for u in still)} still can't be checked: it also "
                          f"needs {', '.join(added)}."):
                yield e
            for e in _ask(t, [], []):
                yield e
            return
    before = (rec.get("eligibility_before") or {}).get("outcome") or "-"
    fields += [{"label": "Eligibility when reverted", "value": before},
               {"label": "Eligibility now", "value": result["outcome"]}]
    yield "message", {}
    yield "token", {"delta": "Everything the underwriter asked for is here."
                             + (" Resubmit to write the new values into the application and send it back to the "
                                "underwriter." if check["changes"]["values"] else "")}
    yield _block({"type": "result_card", "title": "Ready to resubmit", "outcome": result["outcome"], "fields": fields})
    # The list of changes the underwriter will get with the resubmission.
    if rows := _changes(rec, check):
        yield _changes_block(rows, "Changes made for the underwriter")
    if still:
        for e in _say(f"Note: {', '.join(u['rule_id'] + ' ' + u['text'] for u in still)} is still Unknown with these "
                      "values; the underwriter will see that."):
            yield e
    if not result["can_submit"]:
        names = ", ".join(r["text"] for r in result["results"] if r["rule_id"] in result["blocking"][:3])
        for e in _say(f"With these values the application doesn't meet: {names}. It can't be resubmitted as it "
                      "stands. Type a corrected value if one is wrong."):
            yield e
        return
    yield _buttons([("Resubmit to underwriter", {"type": "submit_revert"})])


async def _resubmit(t: _Turn) -> AsyncIterator[Event]:
    rec = t.rec or {}
    if follower.missing(rec["requests"], rec["values"], rec["documents"]):
        for e in _ask(t, [], ["Some requested items are still missing, so it can't be resubmitted yet."]):
            yield e
        return
    status_id = f"revert-submit-{uuid.uuid4().hex[:10]}"
    yield "message", {}
    yield _block({"type": "status", "id": status_id, "state": "busy", "label": "Re-checking eligibility and resubmitting"})
    spec = await _spec(t.app)
    updates: dict[str, Any] = {}
    check: dict[str, Any] | None = None
    # Records without a snapshot (started before it was kept): the application's eligibility now is still the
    # one from when it was reverted, as nothing is written into the application before resubmission.
    revert_fields: dict[str, Any] = {"eligibility_before": rec.get("eligibility_before")
                                     or _snapshot(t.app.get("eligibility_result"))}
    if spec is not None:
        check = await recheck(t.app, spec, rec, explain=True)
        result = check["result"]
        if not result["can_submit"]:
            yield _block({"type": "status", "id": status_id, "state": "error", "label": "Not resubmitted"})
            yield "token", {"delta": "With these values the application doesn't meet a rule that can't be waived, "
                                     "so it can't be resubmitted. Type a corrected value if one is wrong."}
            return
        updates = {"details": check["details"], "extracted_facts": check["facts"], "eligibility_result": result}
        revert_fields |= {"eligibility_after": {"outcome": result["outcome"], "counts": result.get("counts")},
                          "changes": check["changes"]}
    # The generated list of changes, for the history entry the underwriter sees.
    changes = _changes(rec, check)
    note = ("Changes: " + "; ".join(f"{w}: {b} → {a}" if b != "-" else f"{w}: {a}" for w, b, a in changes))[:600] \
        if changes else ""
    try:
        doc = await asyncio.to_thread(application.resubmit, t.app["number"], rec["n"], updates,
                                      {**revert_fields, "values": rec["values"], "documents": rec["documents"]},
                                      note, t.user)
    except application.DecisionError as e:
        yield _block({"type": "status", "id": status_id, "state": "error", "label": "Not resubmitted"})
        yield "token", {"delta": str(e)}
        return
    log.info("%s: resubmitted after revert %s by %s", t.app["number"], rec["n"], t.user["username"])
    yield _block({"type": "status", "id": status_id, "state": "done", "label": "Resubmitted"})
    outcome = (updates.get("eligibility_result") or {}).get("outcome")
    yield "token", {"delta": f"Done. Application **{t.app['number']}** is back with the underwriter for review"
                             + (f", with eligibility re-checked: **{outcome}**." if outcome else ".")
                             + " The underwriter gets this list of changes with it, in the application's history."}
    if changes:
        yield _changes_block(changes, "Changes resubmitted")
    yield "resubmitted", {"status": doc["status"]}


async def _turn(t: _Turn, message: str, action: dict[str, Any] | None) -> AsyncIterator[Event]:
    kind = (action or {}).get("type")
    if t.app.get("status") != application.STATUS_REVERTED:
        if kind != "start":
            for e in _say("This application isn't reverted, so nothing is needed from you here."):
                yield e
        return
    if t.rec is None:
        async for e in _start(t):
            yield e
        return
    if kind == "start":
        return  # already started: the conversation so far is loaded with the application
    if kind == "submit_revert":
        async for e in _resubmit(t):
            yield e
        return

    rec = t.rec
    got, problems = [], []
    found_ids: set[str] = set()  # requests answered in this turn
    if kind == "files_uploaded":
        status_id = f"revert-read-{uuid.uuid4().hex[:10]}"
        yield "message", {}
        yield _block({"type": "status", "id": status_id, "state": "busy", "label": "Reading the uploaded files"})
        for fid in (action or {}).get("file_ids") or []:
            record = await asyncio.to_thread(files.get, str(fid), rec["session_id"])
            if not record:
                continue
            try:
                found, doc_items, issues = await follower.read_document(record, rec["requests"], rec["values"])
            except llm.LLMError:
                log.exception("Reading %s failed", record["name"])
                problems.append(f"I couldn't read {record['name']}. Please try again or type the values.")
                continue
            rec["values"].update(found)
            found_ids |= set(found)
            rec["documents"].append({**files.public(record), "request_ids": doc_items, "values": sorted(found)})
            labels = {r["id"]: r["label"] for r in rec["requests"]}
            got += [f"{labels[i]}: {v['display']} (from {record['name']}" + (f", page {v['page']})" if v.get("page")
                                                                             else ")") for i, v in found.items()]
            got += [f"{labels[i]}: {record['name']}" for i in doc_items]
            problems += issues
            if not found and not doc_items:
                problems.append(f"{record['name']} doesn't match any of the requests; it's kept with the revert.")
        yield _block({"type": "status", "id": status_id, "state": "done", "label": "Files read"})
    elif message:
        try:
            found, issues, wants_submit = await follower.read_message(message, rec["requests"], rec["values"])
        except llm.LLMError:
            for e in _say("I couldn't read that just now. Please send it again."):
                yield e
            return
        rec["values"].update(found)
        found_ids |= set(found)
        labels = {r["id"]: r["label"] for r in rec["requests"]}
        got += [f"{labels[i]}: {v['display']}" for i, v in found.items()]
        problems += issues
        if wants_submit and not found and not follower.missing(rec["requests"], rec["values"], rec["documents"]):
            async for e in _resubmit(t):
                yield e
            return
        if not found and not issues:
            problems.append("I didn't find any of the requested values in that message.")
    t.fields = {"values": rec["values"], "documents": rec["documents"]}
    for e in _ack(got, problems):
        yield e
    # Values for the application's own fields go into the application at once, then eligibility is re-checked.
    keys = [r["key"] for r in rec["requests"] if r.get("key") and r["id"] in found_ids]
    if keys:
        async for e in _apply(t, keys):
            yield e
    for e in _next(t):
        yield e
    if not follower.missing(rec["requests"], rec["values"], rec["documents"]):
        async for e in _complete(t):
            yield e


async def run(app: dict[str, Any], user: dict[str, Any], message: str = "", action: dict[str, Any] | None = None
              ) -> AsyncIterator[Event]:
    """(event, data) pairs for one turn; the turn's messages are saved on the revert record."""
    shown = (action or {}).get("label") or message
    transcript: list[dict[str, Any]] = []
    if shown and (action or {}).get("type") != "start":
        transcript.append({"role": "user", "text": shown, "blocks": [], "at": datetime.now(timezone.utc)})
    t = _Turn(app, user)
    async for e in _turn(t, message, action):
        _record(transcript, e)
        yield e
    if t.rec and (transcript or t.fields):
        await asyncio.to_thread(application.save_revert, app["number"], t.rec["n"], t.fields, transcript)


def public(app: dict[str, Any]) -> dict[str, Any]:
    """The Action tab's data: whether a follow-up is open, its upload session and its conversation.
    A reverted application not started yet has no conversation (the client starts it); once resubmitted
    or decided, the latest revert's conversation is shown read-only."""
    reverted = app.get("status") == application.STATUS_REVERTED
    rec = application.current_revert(app)
    reverts = app.get("reverts") or []
    shown = rec if reverted else (reverts[-1] if reverts else None)
    return {
        "status": app.get("status"),
        "can_follow_up": reverted,
        "open": rec is not None,
        "n": shown["n"] if shown else None,
        "session_id": rec["session_id"] if rec else None,
        "messages": [{"role": m["role"], "text": m.get("text", ""), "blocks": m.get("blocks", [])}
                     for m in (shown or {}).get("messages", [])],
    }
