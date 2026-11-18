#!/usr/bin/env python3
"""Validate Swadeshi Bank Credit Assist AI policy corpus documents."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML required: pip install pyyaml")
    sys.exit(2)

ROOT = Path(__file__).resolve().parent
PARAMS_PATH = ROOT / "00_parameters.yaml"

FRONT_MATTER_FIELDS = ["doc_id", "title", "version", "effective_date", "product", "stage", "source_type"]


def load_params(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def collect_param_numbers(obj, out: set[str]):
    """Collect string representations of all numeric values in params for matching."""
    if isinstance(obj, dict):
        for v in obj.values():
            collect_param_numbers(v, out)
    elif isinstance(obj, list):
        for v in obj:
            collect_param_numbers(v, out)
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        # store several forms
        if isinstance(obj, float):
            # normalize common forms
            s = f"{obj}"
            out.add(s)
            out.add(f"{obj:.2f}")
            out.add(f"{obj:.1f}")
            out.add(f"{obj:.0f}")
            # percent-like might appear as 8.50 or 8.5
            out.add(str(round(obj, 2)).rstrip('0').rstrip('.'))
            out.add(str(round(obj, 1)))
        else:
            out.add(str(obj))
            # also allow comma formatted
            s = str(obj)
            out.add(f"{obj:,}")
        # lakh/crore context not stored numerically same way; we'll be permissive for large numbers in params
    elif isinstance(obj, str):
        # keep strings as-is for possible matches
        pass


def param_number_set(params) -> set[str]:
    out: set[str] = set()
    collect_param_numbers(params, out)
    # add some common derived/formatted forms from known values
    # flatten all scalars for easier contains check
    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)
        else:
            yield o
    for v in walk(params):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out.add(str(v))
            if isinstance(v, float):
                out.add(f"{v:.2f}")
                out.add(f"{v:.1f}")
            out.add(f"{v:,}")
    return out


def parse_front_matter(text: str):
    if not text.startswith("---"):
        return None, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None, text
    fm_text = parts[1]
    body = parts[2]
    try:
        fm = yaml.safe_load(fm_text) or {}
    except Exception:
        return {}, body
    return fm, body


def extract_clause_ids(text: str):
    # clause IDs like P03-4.2.1 in headings or text
    return re.findall(r"\b(P\d{2}[a-z]?-\d+(?:\.\d+)*)\b", text, re.IGNORECASE)


def extract_defined_clause_ids(text: str):
    # defined/citable clauses: in headings or as bold clause markers at line start
    ids = []
    for line in text.splitlines():
        m1 = re.findall(r"^#+\s+.*?\b(P\d{2}[a-z]?-\d+(?:\.\d+)*)\b", line, re.IGNORECASE)
        m2 = re.findall(r"^\s*\*\*(P\d{2}[a-z]?-\d+(?:\.\d+)*)\*\*", line, re.IGNORECASE)
        for cid in m1 + m2:
            ids.append(cid)
    return ids


def heading_level(line: str):
    m = re.match(r"^(#{1,6})\s+", line)
    return len(m.group(1)) if m else 0


def in_example_section(lines, idx):
    """Check if current line is under a heading containing 'Example' or 'Worked' example context."""
    # find nearest preceding heading
    for j in range(idx, -1, -1):
        lv = heading_level(lines[j])
        if lv:
            h = lines[j].strip().lower()
            if "example" in h:
                return True
            # if we hit a higher or equal section that's not example, keep searching up? no, nearest governs
            return False
    return False


def is_in_fenced_example(lines, idx):
    # detect if inside fenced code block that appears after an Example heading context - rough heuristic
    in_fence = False
    fence_start = None
    for j in range(idx + 1):
        if lines[j].strip().startswith("```"):
            if not in_fence:
                in_fence = True
                fence_start = j
            else:
                in_fence = False
                fence_start = None
    return in_fence


def check_tables(lines):
    issues = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if '|' in line and line.strip().startswith('|'):
            # start of table block
            block = [line]
            j = i + 1
            while j < len(lines) and '|' in lines[j] and lines[j].strip():
                block.append(lines[j])
                j += 1
            if len(block) >= 2:
                # check separator row
                sep = block[1].strip()
                if not re.match(r"^\|?[\s:\-\|]+\|?$", sep) or '---' not in sep:
                    issues.append(f"Table separator malformed near line {i+1}")
                # column counts
                def cols(r):
                    r = r.strip()
                    if r.startswith('|'): r = r[1:]
                    if r.endswith('|'): r = r[:-1]
                    return len(r.split('|'))
                c0 = cols(block[0])
                for k, r in enumerate(block[1:], start=1):
                    if cols(r) != c0:
                        issues.append(f"Table column mismatch near line {i+1} row {k}")
                        break
            i = j
        else:
            i += 1
    return issues


def extract_numbers_and_percents(text):
    # find INR amounts and percentages
    results = []
    num_pat = r"\d+(?:,\d+)*(?:\.\d+)?"
    # percentages like 8.50%, 10 %
    for m in re.finditer(rf"(?<![\w/])({num_pat})\s*%", text):
        results.append((m.group(0), m.start(), m.end(), 'pct'))
    # INR amounts like INR 50,000 or Rs. 5,00,000 or ₹1,00,000
    for m in re.finditer(rf"(?:INR|Rs\.?|₹)\s*({num_pat})", text, re.IGNORECASE):
        results.append((m.group(0), m.start(), m.end(), 'inr'))
    # also plain large numbers with lakh/crore words
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(lakh|crore)\b", text, re.IGNORECASE):
        results.append((m.group(0), m.start(), m.end(), 'inr_word'))
    return results


def number_in_params(token: str, params: dict, param_nums: set[str]) -> bool:
    # normalize token
    t = token.strip()
    # remove currency symbols/words
    t_clean = re.sub(r"^(INR|Rs\.?|₹)\s*", "", t, flags=re.IGNORECASE).strip()
    t_clean = re.sub(r"\s*%$", "", t_clean).strip()
    t_clean = t_clean.replace(',', '')
    # lakh/crore handling: compare semantic? easier: allow if appears in any example values or common doc forms; but rule states must be in 00_parameters.yaml
    m = re.match(r"(\d+(?:\.\d+)?)\s*(lakh|crore)$", t, re.IGNORECASE)
    if m:
        val = float(m.group(1))
        unit = m.group(2).lower()
        num = val * (100000 if unit == 'lakh' else 10000000)
        # check against param ints
        for v in str(int(num)), str(num), f"{num:.0f}":
            if v in param_nums:
                return True
        # also 5L/1Cr appear in text as words sometimes not in params as string; but params has 500000 etc.
        return str(int(num)) in param_nums
    # direct numeric
    if t_clean in param_nums:
        return True
    try:
        f = float(t_clean)
        # try variants
        for cand in (str(f), f"{f:.2f}", f"{f:.1f}", f"{f:.0f}", str(int(f)) if f.is_integer() else None):
            if cand and cand in param_nums:
                return True
        # compare numerically against all param numbers
        for p in param_nums:
            try:
                if abs(float(p.replace(',', '')) - f) < 1e-9:
                    return True
            except Exception:
                pass
    except Exception:
        pass
    # allow years/dates-like numbers that are standard in text? 2026, 1.0, 90 days appear as numbers but 90 days captured differently; percentages/numbers here are the target
    return False


def validate_file(path: Path, params, param_nums, all_doc_ids):
    issues = []
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    fm, body = parse_front_matter(text)
    if fm is None:
        issues.append("Missing or malformed YAML front matter")
        fm = {}
    else:
        for f in FRONT_MATTER_FIELDS:
            if f not in fm:
                issues.append(f"Front matter missing field: {f}")
    # disclaimer
    if "disclaimer" not in text.lower():
        issues.append("Disclaimer line missing")
    # clause IDs (definitions owned by this doc)
    doc_id = str(fm.get("doc_id", "")).strip() if fm else ""
    defined_ids = extract_defined_clause_ids(text)
    for cid in defined_ids:
        if doc_id and not cid.upper().startswith(doc_id.upper() + "-"):
            issues.append(f"Defined clause ID {cid} does not match doc_id {doc_id}")
    # uniqueness of defined clause IDs within file
    seen = {}
    for cid in defined_ids:
        u = cid.upper()
        seen[u] = seen.get(u, 0) + 1
    for cid, cnt in seen.items():
        if cnt > 1:
            issues.append(f"Duplicate defined clause ID: {cid}")

    # tables
    issues.extend(check_tables(lines))
    # related docs references exist (Pxx tokens)
    if "related documents" in text.lower():
        # find doc refs like P01, P04a etc
        refs = set(re.findall(r"\b(P\d{2}[a-z]?)\b", body))
        for r in refs:
            if r.upper() != doc_id.upper() and r.upper() not in all_doc_ids:
                issues.append(f"Related document reference not found: {r}")
    # numbers/percentages must be in params or in Example block
    # build example line mask
    example_mask = [False] * len(lines)
    current_example_level = None
    for i, line in enumerate(lines):
        lv = heading_level(line)
        if lv:
            if "example" in line.lower():
                current_example_level = lv
                example_mask[i] = True
            elif current_example_level is not None and lv <= current_example_level:
                current_example_level = None
        if current_example_level is not None:
            example_mask[i] = True
    in_fence = False
    for i, line in enumerate(lines):
        if line.strip().startswith("```"):
            in_fence = not in_fence
        if in_fence and i > 0 and example_mask[i-1]:
            example_mask[i] = True
    for i, line in enumerate(lines):
        if example_mask[i]:
            continue
        # skip front matter and html comments
        if line.strip().startswith('<!--'):
            continue
        nums = extract_numbers_and_percents(line)
        for token, _, _, kind in nums:
            # ignore version/date-like percentages? effective date handled; version 1.0 appears in fm
            if token.strip() in ('1.0%',):  # unlikely
                continue
            # ignore clause numbering artifacts not captured
            if not number_in_params(token, params, param_nums):
                issues.append(f"Line {i+1}: value '{token}' not found in 00_parameters.yaml or Example block")
    return issues


def main():
    if not PARAMS_PATH.exists():
        print(f"Missing {PARAMS_PATH}")
        return 2
    params = load_params(PARAMS_PATH)
    param_nums = param_number_set(params)
    # gather doc ids from existing md files with front matter
    all_doc_ids = set()
    md_files = sorted(ROOT.glob("P*.md"))
    for p in md_files:
        fm, _ = parse_front_matter(p.read_text(encoding="utf-8"))
        if fm and fm.get("doc_id"):
            all_doc_ids.add(str(fm["doc_id"]).upper())
    # also include docs that will be created? for phase validation, only check existing
    any_fail = False
    if not md_files:
        print("No policy documents (P*.md) found to validate.")
    for p in md_files:
        issues = validate_file(p, params, param_nums, all_doc_ids)
        if issues:
            any_fail = True
            print(f"FAIL: {p.name}")
            for iss in issues:
                print(f"  - {iss}")
        else:
            print(f"OK: {p.name}")
    # clause ID uniqueness across corpus (defined clauses only)
    global_ids = {}
    for p in md_files:
        text = p.read_text(encoding="utf-8")
        for cid in set(extract_defined_clause_ids(text)):
            global_ids.setdefault(cid.upper(), []).append(p.name)
    for cid, files in global_ids.items():
        if len(files) > 1:
            any_fail = True
            print(f"FAIL: Defined clause ID {cid} appears in multiple files: {', '.join(files)}")
    if any_fail:
        print("\nValidation FAILED")
        return 1
    print("\nValidation PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
