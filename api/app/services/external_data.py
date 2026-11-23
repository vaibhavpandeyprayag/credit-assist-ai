"""External data (bureau, KYC registry and similar), read from ./fixtures/external_data.json:

    {"<PAN>": {field_key: value, ...}, "default": {field_key: value, ...}}

A record is looked up by the applicant's PAN, falling back to "default". The text values
"{applicant_pan}" and "{applicant_name}" are replaced by the applicant's PAN and name, so a default
bureau record can echo the identity it was fetched for.

The first file is created once, after specs first compile, by one LLM call that proposes plausible
synthetic values for every external field key. Review it before relying on it.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from app import llm
from app.config import FIXTURES_DIR
from app.services.formatting import PAN

log = logging.getLogger(__name__)
PATH = FIXTURES_DIR / "external_data.json"


def exists() -> bool:
    return PATH.is_file()


def load() -> dict[str, Any]:
    if not PATH.is_file():
        return {}
    try:
        return json.loads(PATH.read_text(encoding="utf-8"))
    except ValueError:
        log.exception("fixtures/external_data.json is not valid JSON")
        return {}


def identity(facts: dict[str, dict[str, Any]]) -> dict[str, str | None]:
    """The applicant's PAN (the first PAN-shaped extracted value) and the name read from the same document."""
    pan, doc = None, None
    for key, f in facts.items():
        v = f.get("value")
        if isinstance(v, str) and PAN.fullmatch(v.strip().upper()) and "pan" in key:
            pan, doc = v.strip().upper(), f.get("doc_id")
            break
    name = None
    for key, f in facts.items():
        if key.endswith("_name") and f.get("doc_id") == doc and isinstance(f.get("value"), str):
            name = f["value"]
            break
    return {"pan": pan, "name": name}


def lookup(facts: dict[str, dict[str, Any]], keys: list[str]) -> dict[str, Any]:
    """Values for the requested external keys (missing keys are left out, i.e. Unknown)."""
    data = load()
    who = identity(facts)
    record = data.get(who["pan"] or "") or data.get("default") or {}
    out: dict[str, Any] = {}
    for k in keys:
        if k not in record:
            continue
        v = record[k]
        if isinstance(v, str):
            v = v.replace("{applicant_pan}", who["pan"] or "").replace("{applicant_name}", who["name"] or "")
            if not v:
                continue
        out[k] = v
    return out


def _schema(fields: list[Any]) -> dict[str, Any]:
    props: dict[str, Any] = {}
    for f in fields:
        t = {"integer": "integer", "number": "number", "amount": "number"}.get(f.type, "string")
        props[f.key] = {"type": t, "description": f"{f.description} (source: {f.source})"}
    record = {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}
    return {"type": "object", "additionalProperties": False, "required": ["default"], "properties": {"default": record}}


async def create_initial(fields: list[Any]) -> bool:
    """Write the first fixtures file (one LLM call). Returns False if it already exists."""
    if PATH.is_file() or not fields:
        return False
    listing = "\n".join(f"- {f.key} ({f.type}): {f.description}. Source: {f.source}." for f in fields)
    task = (
        "TASK: propose plausible synthetic values for an external-data record of a typical, creditworthy "
        "retail loan applicant at an Indian bank, one value per field listed above.\n"
        "- Use realistic Indian formats. Counts and amounts as plain numbers (rupees, no separators).\n"
        "- For a field that echoes the applicant's PAN, use the text {applicant_pan}; for a field that echoes "
        "the applicant's name, use {applicant_name}.\n"
        "- For status fields, use a clean outcome (for example no adverse record)."
    )
    data = await llm.structured(_schema(fields), llm.messages(f"EXTERNAL DATA FIELDS\n{listing}", task), "low",
                                name="external_data")
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps({"default": data["default"]}, indent=2), encoding="utf-8")
    log.warning("Created %s with synthetic values. Review it.", PATH)
    return True
