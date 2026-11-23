#!/usr/bin/env python3
"""Validate the rewritten Credit Assist policy corpus.

Run: python rewrite/validate.py [--strict]

Checks (from the rewrite brief):
- banned words and phrases
- duplicate IDs
- every key used in a condition, formula or check is defined exactly once
- every document field is used by at least one rule, check or metric
- every required document has a field table
- table width consistency
- heading structure (one H1, numbered H2, no heading deeper than H3)
- H3 length and table-size limits
- cross-references point to existing IDs

In phases before the last one, keys owned by a later phase may be undefined.
Those findings are reported as warnings; --strict promotes them to errors.
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT_DIR = ROOT.parent / "BankInternalPolicy"

NON_CORPUS_MD = {"MAPPING.md", "ASSUMPTIONS.md", "CHANGES.md"}

BANNED = [
    r"\boptional\b",
    r"\bpreferably\b",
    r"\bpreferred\b",
    r"\bindicative\b",
    r"\bmay\s+be\s+requested\b",
    r"\bif\s+available\b",
    r"\bwhere\s+applicable\b",
    r"\bas\s+applicable\b",
    r"\betc\.",
    r"\band\s+so\s+on\b",
    r"\btypically\b",
    r"\bgenerally\b",
    r"\busually\b",
    r"\bapproximately\b",
]
BANNED_RE = [re.compile(p, re.IGNORECASE) for p in BANNED]

POLICY_H2 = [
    "1 Purpose and Scope",
    "2 Applicant Categories",
    "3 Application Details to Collect",
    "4 Eligibility Rules",
    "5 Loan Limits and Tenure",
    "6 Pricing and Fees",
    "7 Post-Sanction Requirements",
    "8 Exceptions and Approvals",
    "9 Worked Examples",
    "10 Related Documents",
    "11 Version History",
]
SOP_H2 = [
    "1 Purpose and Scope",
    "2 Outcome Definitions and Conventions",
    "3 Required Documents",
    "4 Fields to Extract",
    "5 External Data Fields",
    "6 Cross-Verification Checks",
    "7 Document Validity Rules",
    "8 Related Documents",
    "9 Version History",
]
ANALYSIS_H2 = [
    "1 Purpose and Scope",
    "2 Computed Metrics",
    "3 Income Computation",
    "4 Obligation Computation",
    "5 Bank Statement Analysis",
    "6 Assessment Method",
    "7 Worked Examples",
    "8 Related Documents",
    "9 Version History",
]
EXPECTED_H2 = {
    "P01": POLICY_H2,
    "P02": POLICY_H2,
    "P03": POLICY_H2,
    "P09": SOP_H2,
    "P04a": ANALYSIS_H2,
    "P04b": ANALYSIS_H2,
}

H1_RE = re.compile(r"^#\s+(.+?)\s*$")
H2_RE = re.compile(r"^##\s+(.+?)\s*$")
H3_RE = re.compile(r"^###\s+(.+?)\s*$")
H4_RE = re.compile(r"^#{4,}\s+")
DOC_ID_IN_H1_RE = re.compile(r"\b(P\d{2}[a-z]?)\b")
ID_RE = re.compile(r"\b(?:HL|PL|MS)-(?:ELG|DOC|XCK)-\d{2}\b")
CLAUSE_RE = re.compile(r"\bP\d{2}[a-z]?-\d+\.\d+\b")
KEY_RE = re.compile(r"`([a-z][a-z0-9_]{2,})`")
SNAKE_RE = re.compile(r"\b[a-z][a-z0-9_]{2,}\b")
KEY_OK_RE = re.compile(r"^[a-z][a-z0-9_]*$")

STOPWORDS = {
    "and", "or", "not", "in", "on", "at", "to", "the", "of", "for", "is", "are",
    "be", "by", "with", "from", "as", "if", "then", "per", "min", "max", "pct",
    "inr", "yes", "no", "fail", "refer", "pass", "unknown", "this", "that", "key",
    "id", "ids", "rule", "rules", "doc", "docs", "check", "checks", "value", "values",
    "unit", "units", "slab", "table", "field", "fields", "metric", "metrics", "date",
    "name", "type", "amount", "amounts", "rate", "rates", "term", "terms", "true",
    "false", "none", "null", "case", "cases", "loan", "loans", "bank", "applicant",
    "abs", "average", "sum", "count", "min", "max", "over", "months", "recomputed",
}

USAGE_COLUMNS = {
    "input field keys",
    "condition",
    "formula",
    "fields compared",
    "fields compared (field keys)",
    "inputs",
}
DEFINITION_COLUMNS = {
    "field key": "key",
    "metric key": "key",
    "rule id": "id",
    "document id": "id",
    "check id": "id",
}


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


def split_row(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


def table_blocks(lines: list[str]):
    i = 0
    while i < len(lines):
        if lines[i].strip().startswith("|"):
            start = i
            while i < len(lines) and lines[i].strip().startswith("|"):
                i += 1
            yield start, lines[start:i]
        else:
            i += 1


def check_tables(path: Path, lines: list[str], report: Report) -> list[tuple[int, list[str]]]:
    """Check width/separator consistency; return blocks as (start index, rows)."""
    blocks = []
    for start, block in table_blocks(lines):
        rows = [split_row(line) for line in block]
        blocks.append((start, rows))
        widths = {len(row) for row in rows}
        if len(widths) != 1:
            report.error(f"{path.name}:{start + 1} table has inconsistent column counts {sorted(widths)}")
            continue
        if len(rows) < 2:
            report.error(f"{path.name}:{start + 1} table has no separator row")
            continue
        for cell in rows[1]:
            if not re.fullmatch(r":?-{3,}:?", cell):
                report.error(f"{path.name}:{start + 1} malformed table separator cell {cell!r}")
                break
    return blocks


def doc_id_of(path: Path, lines: list[str], report: Report) -> str | None:
    h1 = [line for line in lines if H1_RE.match(line)]
    if not h1:
        report.error(f"{path.name}: missing H1 document title")
        return None
    match = DOC_ID_IN_H1_RE.search(h1[0])
    if not match:
        report.error(f"{path.name}: H1 does not contain a document ID")
        return None
    doc_id = match.group(1)
    expected_title = EXPECTED_H2.get(doc_id)
    if expected_title is None:
        report.error(f"{path.name}: unknown document ID {doc_id}")
    return doc_id


def check_headings(path: Path, lines: list[str], doc_id: str | None, report: Report) -> None:
    h1 = [line for line in lines if H1_RE.match(line)]
    if len(h1) != 1:
        report.error(f"{path.name}: expected exactly one H1, found {len(h1)}")
    if any(H4_RE.match(line) for line in lines):
        report.error(f"{path.name}: heading deeper than H3 found")
    h2 = [m.group(1) for line in lines if (m := H2_RE.match(line))]
    if doc_id and doc_id in EXPECTED_H2:
        if h2 != EXPECTED_H2[doc_id]:
            report.error(
                f"{path.name}: H2 sequence mismatch\n  expected: {EXPECTED_H2[doc_id]}\n  found:    {h2}"
            )
    else:
        for title in h2:
            if not re.match(r"^\d+\s", title):
                report.error(f"{path.name}: H2 is not numbered: {title!r}")


def check_h3_limits(path: Path, lines: list[str], report: Report) -> None:
    blocks: list[tuple[int, list[str]]] = []
    current: tuple[int, list[str]] | None = None
    for idx, line in enumerate(lines):
        if H3_RE.match(line) or H2_RE.match(line) or H1_RE.match(line):
            if current is not None:
                blocks.append(current)
            current = (idx, [line]) if H3_RE.match(line) else None
        elif current is not None:
            current[1].append(line)
    if current is not None:
        blocks.append(current)
    for start, block in blocks:
        title = H3_RE.match(block[0]).group(1)
        words = len("\n".join(block).split())
        if words > 300:
            report.error(f"{path.name}:{start + 1} H3 {title!r} has {words} words (limit 300)")
        tables = [b for _, b in table_blocks(block)]
        if len(tables) > 1:
            report.error(f"{path.name}:{start + 1} H3 {title!r} has {len(tables)} tables (limit 1)")
        for rows in tables:
            data_rows = max(0, len(rows) - 2)
            if data_rows > 25:
                report.error(f"{path.name}:{start + 1} H3 {title!r} table has {data_rows} rows (limit 25)")


def check_banned(path: Path, text: str, report: Report) -> None:
    for idx, line in enumerate(text.splitlines(), start=1):
        for pattern in BANNED_RE:
            if pattern.search(line):
                report.error(f"{path.name}:{idx} banned wording {pattern.pattern!r}")


def collect_ids_and_keys(
    path: Path,
    doc_id: str | None,
    blocks: list[tuple[int, list[str]]],
    text: str,
    id_defs: dict[str, list[str]],
    key_defs: dict[str, list[str]],
    used_keys: dict[str, list[str]],
    report: Report,
) -> None:
    owner = "policy" if doc_id in {"P01", "P02", "P03"} else "sop" if doc_id == "P09" else "analysis" if doc_id in {"P04a", "P04b"} else "other"

    for start, rows in blocks:
        header = [cell.lower() for cell in rows[0]]
        for cell in header:
            if cell not in DEFINITION_COLUMNS and cell not in USAGE_COLUMNS:
                continue
            col = header.index(cell)
            for row in rows[2:]:
                if col >= len(row):
                    continue
                cell_text = row[col].strip()
                if cell in DEFINITION_COLUMNS:
                    kind = DEFINITION_COLUMNS[cell]
                    if kind == "id":
                        for ident in ID_RE.findall(cell_text):
                            id_defs[ident].append(f"{path.name}:{start + 1}")
                    else:
                        for token in SNAKE_RE.findall(cell_text):
                            if token in STOPWORDS or not KEY_OK_RE.match(token):
                                continue
                            key_defs[token].append(f"{path.name}:{start + 1}:{owner}")
                elif cell in USAGE_COLUMNS:
                    for token in KEY_RE.findall(cell_text):
                        if token in STOPWORDS or not KEY_OK_RE.match(token):
                            continue
                        used_keys[token].append(f"{path.name}:{start + 1}")

    for ident in ID_RE.findall(text):
        id_defs.setdefault(ident, [])
    for ident in CLAUSE_RE.findall(text):
        id_defs.setdefault(ident, [])
    for key in KEY_RE.findall(text):
        if key not in STOPWORDS:
            used_keys[key].append(path.name)


def check_required_documents(
    blocks: list[tuple[int, list[str]]], lines: list[str], report: Report
) -> None:
    required: set[str] = set()
    for _, rows in blocks:
        header = [cell.lower() for cell in rows[0]]
        if "document id" in header:
            col = header.index("document id")
            for row in rows[2:]:
                if col < len(row):
                    required.update(ID_RE.findall(row[col]))
    extracted: set[str] = set()
    for line in lines:
        if H3_RE.match(line):
            extracted.update(ID_RE.findall(line))
    missing = required - extracted
    if missing:
        report.error(f"Required documents without a Fields to Extract table: {sorted(missing)}")


def untouched_doc_ids() -> set[str]:
    if not INPUT_DIR.is_dir():
        return set()
    ids = set()
    for path in INPUT_DIR.iterdir():
        match = re.match(r"^(P\d{2}[a-z]?)[._]", path.name)
        if match:
            ids.add(match.group(1))
    return ids


def main(argv: list[str]) -> int:
    strict = "--strict" in argv
    report = Report()

    all_md = sorted(ROOT.glob("*.md"))
    corpus = [p for p in all_md if p.name not in NON_CORPUS_MD]

    id_defs: dict[str, list[str]] = defaultdict(list)
    key_defs: dict[str, list[str]] = defaultdict(list)
    used_keys: dict[str, list[str]] = defaultdict(list)
    referenced_ids: set[str] = set()
    referenced_keys: set[str] = set()
    sop_blocks: list[tuple[int, list[str]]] = []
    sop_lines: list[str] = []

    print(f"Corpus documents found: {len(corpus)}")
    for path in all_md:
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        before = len(report.errors)
        blocks = check_tables(path, lines, report)
        if path.name not in NON_CORPUS_MD:
            doc_id = doc_id_of(path, lines, report)
            check_headings(path, lines, doc_id, report)
            check_h3_limits(path, lines, report)
            check_banned(path, text, report)
            collect_ids_and_keys(path, doc_id, blocks, text, id_defs, key_defs, used_keys, report)
            if doc_id == "P09":
                sop_blocks = blocks
                sop_lines = lines
            referenced_ids.update(ID_RE.findall(text))
            referenced_ids.update(CLAUSE_RE.findall(text))
            referenced_ids.update(DOC_ID_IN_H1_RE.findall(text))
            referenced_keys.update(KEY_RE.findall(text))
        status = "OK" if len(report.errors) == before else "FAIL"
        print(f"{status}: {path.name}")

    for ident, sources in id_defs.items():
        if len(sources) > 1:
            report.error(f"Duplicate ID {ident} defined in {sources}")

    for key, sources in key_defs.items():
        if len(sources) > 1:
            report.error(f"Key {key} defined more than once: {sources}")

    for key in sorted(set(used_keys) - set(key_defs)):
        report.warn(f"Undefined key used in a condition, formula or check: {key} ({used_keys[key][0]})")
    for key in sorted(set(referenced_keys) - set(key_defs)):
        msg = f"Cross-reference to undefined key: {key}"
        if not any(key in w for w in report.warnings):
            report.warn(msg)

    doc_field_keys = {
        key for key, sources in key_defs.items() if any(":sop:" in source for source in sources)
    }
    for key in sorted(doc_field_keys - set(used_keys)):
        report.warn(f"Document field {key} is not used by any rule, check or metric")

    if sop_blocks:
        check_required_documents(sop_blocks, sop_lines, report)

    known_ids = set(id_defs) | untouched_doc_ids()
    for ident in sorted(referenced_ids - known_ids):
        report.error(f"Cross-reference to unknown ID: {ident}")

    print()
    for msg in report.errors:
        print(f"ERROR: {msg}")
    for msg in report.warnings:
        print(f"WARNING: {msg}")
    if not report.errors and not report.warnings:
        print("No findings.")

    failed = bool(report.errors) or (strict and bool(report.warnings))
    print(f"\nValidation {'FAILED' if failed else 'PASSED'} "
          f"({len(report.errors)} errors, {len(report.warnings)} warnings)")
    if failed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
