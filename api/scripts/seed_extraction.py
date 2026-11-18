"""Add extraction specs to a product in the product master. Run from the api folder:

    .venv\\Scripts\\python -m scripts.seed_extraction retail_home            # apply
    .venv\\Scripts\\python -m scripts.seed_extraction retail_home --dry-run  # check only

Only adds `documents[].extraction` (matched by key) and the top-level `db_lookups`.
No other field is changed, reordered or removed; the script verifies this after
writing. A JSON backup of the product is written first. Safe to re-run.
"""
import argparse
import json
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bson import json_util

from app.config import settings
from app.db import get_db
from app.models.extraction import DbLookup, ExtractionField, ExtractionSpec, all_field_keys
from scripts.extraction_specs import SPECS

POLICY_REF = re.compile(r"\bP\d{2}[a-z]?\b")  # e.g. P09, P04a
ADDED_TO_DOCUMENT = "extraction"
ADDED_TO_PRODUCT = "db_lookups"
TRANSACTION_COLUMNS = ["date", "narration", "debit", "credit", "balance"]


def _texts(fields: list[ExtractionField]):
    for f in fields:
        yield f"{f.key}.label", f.label
        yield f"{f.key}.description", f.description
        yield from _texts(f.fields or [])


def check(product: dict[str, Any], specs: dict[str, ExtractionSpec], lookups: list[DbLookup]) -> list[str]:
    """Problems that must be fixed before writing (empty = OK)."""
    problems: list[str] = []
    docs = {d["key"]: d for d in product["documents"]}

    for key in specs.keys() - docs.keys():
        problems.append(f"spec '{key}' has no matching documents[] item")
    for key in docs.keys() - specs.keys():
        problems.append(f"documents[] item '{key}' has no spec")

    for key, spec in specs.items():
        doc = docs.get(key)
        if doc is None:
            continue
        if doc["type"] != "file":
            if spec.mode != "code" or not any(f.validation and f.validation.pattern for f in spec.fields):
                problems.append(f"{key}: non-file items need mode 'code' with pattern validation")
        if key == "photographs" and spec.mode != "none":
            problems.append("photographs: mode must be 'none'")
        if key == "bank_statements":
            tx = [f for f in spec.fields if f.type == "array"]
            if spec.mode != "hybrid" or len(tx) != 1 or tx[0].key != "transactions" \
                    or [c.key for c in tx[0].fields or []] != TRANSACTION_COLUMNS:
                problems.append(f"bank_statements: needs mode 'hybrid' and one 'transactions' array with {TRANSACTION_COLUMNS}")
        for where, text in [("notes", spec.notes), *_texts(spec.fields)]:
            if POLICY_REF.search(text):
                problems.append(f"{key}.{where}: contains a policy reference")

    extracted = set().union(*(all_field_keys(s.fields) for s in specs.values()))
    for lk in lookups:
        if lk.key in extracted:
            problems.append(f"db_lookup '{lk.key}' is also an extraction field")
    lookup_keys = [lk.key for lk in lookups]
    if len(set(lookup_keys)) != len(lookup_keys):
        problems.append("db_lookups: duplicate keys")
    return problems


def _dump_field(f: ExtractionField) -> dict[str, Any]:
    """Properties in schema order, all present (null when not applicable); `fields` only on arrays/objects."""
    out: dict[str, Any] = {
        "key": f.key,
        "label": f.label,
        "type": f.type,
        "required": f.required,
        "description": f.description,
        "format": f.format,
        "enum_values": f.enum_values,
        "validation": f.validation.model_dump(exclude_none=True) if f.validation else None,
        "min_confidence": f.min_confidence,
        "pii": f.pii,
    }
    if f.fields:
        out["fields"] = [_dump_field(c) for c in f.fields]
    return out


def _dump_spec(s: ExtractionSpec) -> dict[str, Any]:
    return {"mode": s.mode, "notes": s.notes, "fields": [_dump_field(f) for f in s.fields]}


def _strip_added(product: dict[str, Any]) -> dict[str, Any]:
    """The product as it would be without anything this script adds (for comparison)."""
    copy = {k: v for k, v in product.items() if k != ADDED_TO_PRODUCT}
    copy["documents"] = [{k: v for k, v in d.items() if k != ADDED_TO_DOCUMENT} for d in product["documents"]]
    return copy


def _same_including_order(a: Any, b: Any) -> bool:
    return json.dumps(a, default=str) == json.dumps(b, default=str)  # dict key order counts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("product_code", choices=sorted(SPECS))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    module = SPECS[args.product_code]

    col = get_db()[settings.products_collection]
    before = col.find_one({"_id": args.product_code})
    if not before:
        print(f"product '{args.product_code}' not found")
        return 1

    specs = {k: ExtractionSpec(**v) for k, v in module.DOCUMENTS.items()}  # schema validation
    lookups = [DbLookup(**lk) for lk in module.DB_LOOKUPS]
    problems = check(before, specs, lookups)
    if problems:
        print("NOT written. Fix these first:", *problems, sep="\n  - ")
        return 1
    n_fields = sum(len(all_field_keys(s.fields)) for s in specs.values())
    print(f"valid: {len(specs)} document specs, {n_fields} fields (incl. nested), {len(lookups)} db lookups")
    if args.dry_run:
        return 0

    backup = Path(tempfile.gettempdir()) / f"products_{args.product_code}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    backup.write_text(json_util.dumps(before, indent=2), encoding="utf-8")
    print("backup:", backup)

    # One atomic update; each spec lands on the documents[] item with the same key.
    keys = list(specs)
    update = {f"documents.$[d{i}].{ADDED_TO_DOCUMENT}": _dump_spec(specs[k]) for i, k in enumerate(keys)}
    update[ADDED_TO_PRODUCT] = [lk.model_dump() for lk in lookups]
    col.update_one(
        {"_id": args.product_code},
        {"$set": update},
        array_filters=[{f"d{i}.key": k} for i, k in enumerate(keys)],
    )

    after = col.find_one({"_id": args.product_code})
    unchanged = _same_including_order(_strip_added(before), _strip_added(after))
    every_doc = all(ADDED_TO_DOCUMENT in d for d in after["documents"])
    appended = all(list(d)[-1] == ADDED_TO_DOCUMENT for d in after["documents"]) and list(after)[-1] == ADDED_TO_PRODUCT
    print("existing fields unchanged, same order:", unchanged)
    print("every document has an extraction spec:", every_doc)
    print("added keys placed after existing ones:", appended)
    return 0 if unchanged and every_doc else 1


if __name__ == "__main__":
    sys.exit(main())
