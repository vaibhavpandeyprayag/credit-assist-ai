"""The spec compiler: the single place that turns policy chunks into typed specs.

For a (product, applicant category) it runs several retrieval queries per item type, deduplicates the
chunks, and asks the LLM (strict structured output, medium effort) to fill the shapes in
specs/models.py. Code then drops every item whose source_chunk_id is missing or not among the chunks
given to that call, and every item whose expression fails expr.validate (logged).

Results are cached in memory and in ./.cache/specs/<corpus hash>/, never in MongoDB. list_products()
and list_categories() go through the same path and cache. The cache follows the policy text only: after
changing a prompt or a shape in this module or specs/models.py, delete ./.cache/specs and restart, so the
specs are compiled again.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from pydantic import BaseModel, Field

from app import llm
from app.config import CACHE_DIR
from app.rag import retriever, store
from app.rag.models import RetrievedChunk
from app.specs import expr
from app.specs.models import (ApplicationDetail, Category, CrossCheck, DocumentSpec, ExternalField, FieldSpec,
                              Metric, NarrationLabel, Product, ProductSpec, Rule, SlabTable)

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

RESOLVE_ROUNDS = 3
KEYS_PER_QUERY = 3

EXPRESSIONS = """Expressions (conditions, formulas, asked_when) use ONLY this language:
- numbers without units or commas (INR 5,00,000 (5 lakh) -> 500000; 10.00 percent -> 10; 3 years -> 3);
- text values in single quotes exactly as the policy writes them ('Salaried', 'Under construction');
- snake_case keys exactly as the passages name them (never invent a key);
- + - * / and parentheses; == != < <= > >=; and, or, not; key in ['A', 'B'] and key not in ['A', 'B'];
- functions: if(cond, a, b), min(a, b, ...), max(a, b, ...), abs(x), round(x, digits),
  emi(principal, annual_rate_percent, months), pv(emi, annual_rate_percent, months),
  years_between(date1, date2), months_between(date1, date2) (whole calendar months), today(),
  slab('table_key', value).
No other functions or operators. Write the EMI formula P*r*(1+r)^n/((1+r)^n-1) as emi(...) and the
reverse (present value) formula as pv(...), with the annual rate in percent and the tenure in months.
The average of a single value is the value itself. Use true for an unconditional item."""

CITE = ("For every item set source_chunk_id to the id of the passage it was read from, exactly as written "
        "after 'id='. Use only the passages above; leave out anything they do not state.")

# The passages are text extracted from PDFs, so a line wrap can split a word ("non- professional").
PDF_TEXT = ("The passages are text extracted from PDFs: a word split by a line wrap (for example 'non- professional' "
            "or 'Self- employed') is one word; copy names, keys and allowed values without the break "
            "('non-professional', 'Self-employed').")


# ---------- LLM output shapes ----------
class ProductList(BaseModel):
    products: list[Product]


class CategoryList(BaseModel):
    categories: list[Category]


class Detail(ApplicationDetail):
    implied_value: str | None = Field(description="the answer fixed by the chosen applicant category, or null")


class DetailList(BaseModel):
    details: list[Detail]


class DocumentDraft(BaseModel):
    source_chunk_id: str
    doc_id: str
    name: str
    required_for: list[str]
    validity: str
    condition: str
    hint: str


class DocumentList(BaseModel):
    documents: list[DocumentDraft]


class DocumentFields(BaseModel):
    doc_id: str
    fields: list[FieldSpec]
    narration_labels: list[NarrationLabel]


class FieldsList(BaseModel):
    documents: list[DocumentFields]


class ExternalList(BaseModel):
    fields: list[ExternalField]


class CheckList(BaseModel):
    checks: list[CrossCheck]


class RulesAndSlabs(BaseModel):
    rules: list[Rule]
    slabs: list[SlabTable]
    other_category_keys: list[str] = Field(
        description="keys read only by the rules left out because they apply to other categories")


class Resolved(BaseModel):
    metrics: list[Metric]
    slabs: list[SlabTable]
    details: list[Detail]


# ---------- cache ----------
_memory: dict[str, Any] = {}
_locks: dict[str, asyncio.Lock] = {}
_hash: dict[str, Any] = {"value": None, "at": 0.0}


async def corpus_hash() -> str:
    loop = asyncio.get_running_loop()
    if _hash["value"] is None or loop.time() - _hash["at"] > 60:
        _hash["value"] = await asyncio.to_thread(store.corpus_hash)
        _hash["at"] = loop.time()
    return _hash["value"]


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:60]


async def _cached(name: str, model: type[T], build: Callable[[], Awaitable[T]]) -> T:
    h = await corpus_hash()
    key = f"{h}/{name}"
    if key in _memory:
        return _memory[key]
    lock = _locks.setdefault(key, asyncio.Lock())
    async with lock:
        if key in _memory:
            return _memory[key]
        path = CACHE_DIR / "specs" / h / f"{name}.json"
        if path.is_file():
            value = model.model_validate_json(path.read_text(encoding="utf-8"))
        else:
            value = await build()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value.model_dump_json(indent=2), encoding="utf-8")
        _memory[key] = value
        return value


def clear_memory() -> None:
    _memory.clear()
    _hash["value"] = None


# ---------- retrieval ----------
async def gather_chunks(queries: list[str], top_k: int | None = None) -> list[RetrievedChunk]:
    """Several queries, deduplicated, in first-seen order (with complete split tables)."""
    results = await asyncio.gather(*(retriever.retrieve(q, top_k=top_k, expand_parts=True) for q in queries))
    seen: dict[str, RetrievedChunk] = {}
    for chunks in results:
        for c in chunks:
            seen.setdefault(c.id, c)
    return list(seen.values())


def passages(chunks: list[RetrievedChunk]) -> str:
    parts = []
    for c in chunks:
        where = ", ".join(str(x) for x in (c.source, c.section, f"p.{c.page}" if c.page else None) if x)
        parts.append(f"=== passage id={c.id} ({where}) ===\n{c.text}")
    return "POLICY PASSAGES\n\n" + "\n\n".join(parts) + "\n\nEND OF PASSAGES"


async def _ask(model: type[T], chunks: list[RetrievedChunk], task: str) -> T:
    return await llm.structured(model, llm.messages(passages(chunks), task), "medium")


# ---------- validation (pure, tested) ----------
def keep_cited(items: list[T], chunk_ids: set[str], kind: str, dropped: list[str]) -> list[T]:
    """Items without a source_chunk_id among the given chunks are dropped."""
    out = []
    for item in items:
        cid = (getattr(item, "source_chunk_id", None) or "").strip()
        if cid and cid in chunk_ids:
            out.append(item)
        else:
            label = getattr(item, "key", None) or getattr(item, "rule_id", None) or getattr(item, "doc_id", None) \
                or getattr(item, "check_id", None) or getattr(item, "name", None)
            dropped.append(f"{kind} {label}: no valid source_chunk_id ({cid or 'missing'})")
            log.warning("Dropped %s %s: source_chunk_id %r not among the retrieved chunks", kind, label, cid)
    return out


def keep_valid(items: list[T], attr: str, kind: str, dropped: list[str], slab_tables: set[str] | None = None) -> list[T]:
    """Items whose expression is not valid in the expression language are dropped."""
    out = []
    for item in items:
        src = getattr(item, attr)
        try:
            expr.validate(src, slab_tables)
            out.append(item)
        except expr.ExprError as e:
            label = getattr(item, "key", None) or getattr(item, "rule_id", None) or getattr(item, "doc_id", None) \
                or getattr(item, "check_id", None)
            dropped.append(f"{kind} {label}: invalid expression {src!r} ({e})")
            log.warning("Dropped %s %s: invalid expression %r (%s)", kind, label, src, e)
    return out


def unique(items: list[T], attr: str) -> list[T]:
    seen, out = set(), []
    for item in items:
        k = getattr(item, attr)
        if k not in seen:
            seen.add(k)
            out.append(item)
    return out


def valid_slabs(slabs: list[SlabTable], dropped: list[str]) -> list[SlabTable]:
    out = []
    for s in slabs:
        s.key = slug(s.key or s.name)
        if not s.rows or not expr.KEY.match(s.output_key or "") or not expr.KEY.match(s.input_key or ""):
            dropped.append(f"slab {s.key}: no rows or invalid keys")
            continue
        out.append(s)
    return out


def slab_metrics(slabs: list[SlabTable]) -> list[Metric]:
    """Each slab supplies its output key: output_key = slab('table', input_key)."""
    return [Metric(source_chunk_id=s.source_chunk_id, key=s.output_key, formula=f"slab('{s.key}', {s.input_key})",
                   inputs=[s.input_key], unit="", rounding=None) for s in slabs]


def applies_to(doc: DocumentDraft | DocumentSpec, category: str) -> bool:
    wanted = {x.strip().casefold() for x in doc.required_for}
    return category.casefold() in wanted or any(w.startswith("all") for w in wanted)


def metric_order(metrics: list[Metric], dropped: list[str]) -> list[Metric]:
    """Metrics in dependency order; metrics in a cycle are dropped."""
    by_key = {m.key: m for m in metrics}
    deps = {m.key: {n for n in expr.names(m.formula) if n in by_key and n != m.key} for m in metrics}
    ordered, done, visiting = [], set(), set()

    def visit(k: str) -> bool:
        if k in done:
            return True
        if k in visiting:
            return False
        visiting.add(k)
        ok = all(visit(d) for d in deps[k])
        visiting.discard(k)
        if ok:
            done.add(k)
            ordered.append(by_key[k])
        return ok

    for m in metrics:
        if not visit(m.key) and m.key not in done:
            dropped.append(f"metric {m.key}: circular formula")
    return ordered


# ---------- products and categories ----------
async def list_products() -> list[Product]:
    async def build() -> ProductList:
        chunks = await gather_chunks([
            "loan product credit policy purpose and scope",
            "this policy applies to the loan product and its applicant categories",
            "loan products offered by the bank product brochure",
        ])
        r = await _ask(ProductList, chunks, (
            "TASK: list the loan products for which the passages contain a product credit policy (a policy that "
            "defines applicant categories and eligibility rules for that product). One entry per product; no "
            "duplicates. product_id: snake_case of the product name. description: one short plain-English "
            "sentence for a customer. " + CITE))
        dropped: list[str] = []
        items = keep_cited(r.products, {c.id for c in chunks}, "product", dropped)
        for p in items:  # a stable id from the name, without bracketed abbreviations
            p.product_id = slug(re.sub(r"\(.*?\)", "", p.name)) or slug(p.product_id)
        return ProductList(products=unique(items, "product_id"))

    return (await _cached("products", ProductList, build)).products


async def list_categories(product_id: str) -> list[Category]:
    product = await get_product(product_id)
    if product is None:
        return []

    async def build() -> CategoryList:
        chunks = await gather_chunks([f"{product.name} applicant categories and their definitions",
                                      f"{product.name} applies to which applicants category definition"])
        r = await _ask(CategoryList, chunks, (
            f"TASK: list the applicant categories the passages define for the {product.name} product, in the "
            "order given, with each category's definition as written. Only categories of this product. " + CITE))
        dropped: list[str] = []
        return CategoryList(categories=unique(keep_cited(r.categories, {c.id for c in chunks}, "category", dropped),
                                              "name"))

    return (await _cached(f"categories_{product_id}", CategoryList, build)).categories


async def get_product(product_id: str) -> Product | None:
    return next((p for p in await list_products() if p.product_id == product_id), None)


# ---------- the full spec ----------
async def compile_spec(product_id: str, category_name: str) -> ProductSpec | None:
    product = await get_product(product_id)
    categories = await list_categories(product_id)
    category = next((c for c in categories if c.name.casefold() == category_name.casefold()), None)
    if product is None or category is None:
        return None

    async def build() -> ProductSpec:
        return await _compile(product, category, [c.name for c in categories])

    return await _cached(f"spec_{product_id}_{slug(category.name)}", ProductSpec, build)


async def external_fields() -> list[ExternalField]:
    async def build() -> ExternalList:
        chunks = await gather_chunks(["external data fields obtained from the credit bureau and other sources",
                                      "field key source description bureau score registry screening provider"])
        r = await _ask(ExternalList, chunks, (
            "TASK: list every external data field the passages say the bank obtains from an outside source "
            "(credit bureau, registries, portals, screening providers), with its key, source and description. "
            "type: integer, number, amount (rupees), date, month, text or enum. " + CITE))
        dropped: list[str] = []
        return ExternalList(fields=unique(keep_cited(r.fields, {c.id for c in chunks}, "external", dropped), "key"))

    return (await _cached("external_fields", ExternalList, build)).fields


async def _compile(product: Product, category: Category, all_categories: list[str]) -> ProductSpec:
    p, cat = product.name, category.name
    others = [c for c in all_categories if c != cat]
    dropped: list[str] = []
    used_chunks: dict[str, RetrievedChunk] = {}

    async def call(model: type[T], queries: list[str], task: str) -> tuple[T, set[str]]:
        chunks = await gather_chunks(queries)
        for c in chunks:
            used_chunks.setdefault(c.id, c)
        return await _ask(model, chunks, task), {c.id for c in chunks}

    category_note = (
        f"The applicant category is '{cat}'" + (f" (other categories of this product: {', '.join(others)})"
                                                if others else "") + ".")

    # ---- stage A: details, documents, rules and slabs, external fields (in parallel) ----
    details_t = call(DetailList, [f"{p} application details to collect: field key, question to ask, type and "
                                  "allowed values, asked when", f"{p} questions the bank shall ask the applicant"], (
        f"TASK: list the application details the {p} policy says to collect, in the order given. {category_note}\n"
        "- question: the policy's question reworded as one short plain-English question to the applicant "
        "('you'), keeping its meaning.\n"
        "- type: integer, number, amount (rupees), date, text, or enum (a fixed list of answers: put them in "
        "allowed_values exactly as written). min_value / max_value: only a range the policy states.\n"
        "- asked_when: an expression over keys collected earlier; 'true' when the policy only names an "
        "application stage at which the applicant answers (such as 'At login', 'At loan detail capture', 'At "
        "income detail capture'). Use 'false' when the passages use the detail only for the other categories "
        f"(for example a rule whose condition restricts it to a category other than '{cat}'), and 'false' when "
        "the bank works the value out itself at a later stage rather than asking the applicant (its asked-when is "
        "a bank step such as 'At financial analysis' or 'After bureau score is available').\n"
        "- implied_value: when the answer is fixed by the applicant category (for example the detail's allowed "
        "values are the category names), that value; otherwise null.\n" + PDF_TEXT + "\n" + EXPRESSIONS + "\n"
        + CITE))
    docs_t = call(DocumentList, [f"required documents for {p}: document ID, document, required for category, "
                                 "recency or validity, condition", f"{p} document checklist {cat}"], (
        f"TASK: list the documents the passages require for the {p} product at application, in the order "
        f"given. {category_note} Include every row of the {p} table (all categories); copy 'required for "
        "category' as a list of category names, or ['All categories'].\n"
        "- condition: an expression over application detail keys when the row has a condition, else 'true'.\n"
        "- hint: one sentence on how to recognise this document on a page (what it looks like, typical "
        "headings), for a page classifier.\n" + EXPRESSIONS + "\n" + CITE))
    rules_t = call(RulesAndSlabs, [f"{p} eligibility rules: rule ID, rule, input field keys, condition, if not "
                                   "met, waivable", f"{p} slab table supplies key maximum",
                                   f"{p} slab table assigns grade from score band", f"{p} eligibility "
                                   f"conditions for {cat} applicants", f"{p} threshold table supplied key",
                                   # Rules stated as numbered clauses outside the eligibility table.
                                   "document validity rules: accept OVD valid on verification date, salary slips "
                                   "within 3 months, bank statement covers months",
                                   f"{p} {cat} refer for clarification where variance percent exceeds; flag a "
                                   "credit spike or round-trip pair"], (
        f"TASK: compile the {p} eligibility rules and slab tables that apply to this applicant. {category_note}\n"
        "Rules:\n"
        f"- Go through the {p} eligibility rules table row by row, in order, and give one rule for every rule ID "
        "in it, except those left out below. One rule per rule ID. text: the rule's name. condition: the "
        "expression that is true when the rule is met. outcome: the 'if not met' value (Fail or Refer). "
        "waivable: true when the policy says Yes.\n"
        "- Also give a rule for each numbered clause (bold ID such as P09-7.1 or P04a-3.4.2) that accepts a "
        f"document or refers or flags a case by comparing a key with a fixed limit, for the {p} product and this "
        "applicant: document validity (an OVD valid on the verification date, salary slips within a stated "
        "number of months, a statement covering the stated period) and analysis thresholds (a variance or "
        "multiple that sends the case for clarification or review). rule_id: the clause ID exactly as written. "
        "text: a short name. condition: true when the case is in order (the rule passes), so it is the opposite "
        "of what the clause refers or flags: 'refer where x > 10' -> x <= 10; 'flag where a <= 2 and b <= 3' -> "
        "not (a <= 2 and b <= 3); 'flag where m > 2' -> m <= 2. A date on or after today -> "
        "years_between(today(), date_key) >= 0; a month key (a month and year, such as a salary slip month) "
        "within N months -> months_between(month_key, today()) <= N; any other date within N months -> "
        "years_between(date_key, today()) * 12 <= N. outcome: Fail for a document the clause does not accept (an expired or out-of-date document "
        "fails), Refer for a clause that refers, flags or asks for clarification. waivable: false unless the "
        "clause says it may be waived. Use only keys the passages define (for this product's documents, not "
        "another product's); leave out a clause that needs a key or a value the passages do not give, and a "
        "clause that only defines a computation without a limit.\n"
        "- Leave out rules that apply only to the other categories (their condition restricts them to another "
        f"category). When a condition contains a clause that only restates the category '{cat}', drop that "
        "clause and keep the rest. List in other_category_keys the keys that only those left-out rules read.\n"
        "- When a condition combines a case restriction with a requirement (for example 'property is under "
        "construction and plan approval = Yes'), write it with if(): if(case, requirement, true), so the rule "
        "passes when the case does not apply.\n"
        "Slab tables (tables that supply a key from ranges or grades):\n"
        "- key: snake_case table key; output_key: the key it supplies; input_key: the key it is looked up by.\n"
        "- rows: numeric ranges in rupees or units as plain numbers ('Up to 30,00,000' -> upper 3000000, "
        "upper_inclusive true; 'Above 30,00,000 and up to 75,00,000' -> lower 3000000 exclusive, upper 7500000 "
        "inclusive); for a grade or text slab set match to the grade and lower/upper null. value: the output.\n"
        "- A table that gives one output per row for several keys becomes one slab per output key.\n"
        "- A table that assigns a grade from a score band (for example '650-699' -> 'CR4') is a slab too: "
        "rows with numeric lower/upper (inclusive) and the grade as value.\n"
        "- A threshold table that supplies one fixed value per key is not a slab: leave it out here.\n"
        + PDF_TEXT + "\n" + EXPRESSIONS + "\n" + CITE))
    ext_t = external_fields()
    (details_r, details_ids), (docs_r, docs_ids), (rules_r, rules_ids), externals = await asyncio.gather(
        details_t, docs_t, rules_t, ext_t)

    details = keep_valid(keep_cited(details_r.details, details_ids, "detail", dropped), "asked_when", "detail",
                         dropped)
    drafts = keep_valid(unique(keep_cited(docs_r.documents, docs_ids, "document", dropped), "doc_id"),
                        "condition", "document", dropped)
    slabs = valid_slabs(keep_cited(rules_r.slabs, rules_ids, "slab", dropped), dropped)
    rules = keep_cited(rules_r.rules, rules_ids, "rule", dropped)
    other_category_only = set(rules_r.other_category_keys)

    # ---- stage B: fields per document, cross-checks ----
    documents: list[DocumentSpec] = []
    if drafts:
        fields_r, fields_ids = await call(FieldsList, [f"fields to extract from {d.doc_id} {d.name}" for d in drafts], (
            "TASK: for each document below, list the fields the passages say to extract from it.\n"
            + "\n".join(f"- {d.doc_id}: {d.name}" for d in drafts) + "\n"
            "- Use the field table of that document ID. When a passage says fields defined under another "
            "document are read from this document, include those fields as well.\n"
            "- type: integer, number, amount (rupees), date, month, text or enum (allowed_values exactly as "
            "written); format: as written (for example 'Date (DD-MM-YYYY)').\n"
            "- aggregate: only for bank statements, for fields that are numeric summaries over the transaction "
            "rows. Leave it null for every other field (and for values the applicant declares). ops: sum (total "
            "of the column), monthly_average (total / months covered), count (number of matching rows), last "
            "(the latest matching amount, e.g. a monthly salary credit), average (mean of matching amounts), "
            "max, min, days_covered, months_covered, daily_balance_sum (sum of each day's closing balance), "
            "daily_balance_average, recurring_debit (a debit amount repeated in at least two months). column: "
            "credit, debit, balance or none. label: a narration label such as salary, emi or cheque_return "
            "(null for all rows). window_days: only the last N days (null for the whole statement).\n"
            "- A number of transactions of one kind in the statement (for example returned cheques, ECS or NACH "
            "returns, 'return instances' or bounces) is an aggregate too: op count, column none, with the label "
            "of that kind (for example cheque_return).\n"
            "- narration_labels: for a bank statement, define each label used by an aggregate, with lowercase "
            "keywords that identify it in a transaction narration. Empty for other documents.\n" + PDF_TEXT + "\n"
            + CITE))
        by_doc = {d.doc_id: d for d in fields_r.documents}
        for d in drafts:
            got = by_doc.get(d.doc_id)
            fields = unique(keep_cited(got.fields, fields_ids, "field", dropped), "key") if got else []
            documents.append(DocumentSpec(**d.model_dump(), fields=fields,
                                          narration_labels=got.narration_labels if got else []))
    # Documents of other categories: their fields are known keys, but this applicant does not provide them.
    provided = {f.key for d in documents if applies_to(d, cat) for f in d.fields}
    not_applicable = unique([f for d in documents if not applies_to(d, cat) for f in d.fields
                             if f.key not in provided], "key")
    documents = [d for d in documents if applies_to(d, cat)]

    known = ({d.key for d in details} | {f.key for d in documents for f in d.fields} | {e.key for e in externals})
    available = [f"{f.key} ({', '.join(f.allowed_values)})" if getattr(f, "allowed_values", None) else f.key
                 for f in [*details, *(f for d in documents for f in d.fields), *externals]]
    checks_r, checks_ids = await call(CheckList, [f"{p} cross-verification checks: check ID, fields compared, "
                                                  "tolerance, if mismatch"], (
        f"TASK: list the {p} cross-verification checks. {category_note} Available keys for this applicant "
        f"(allowed text values in brackets): {'; '.join(available)}.\n"
        f"- Go through the {p} checks table row by row, in order, and give one entry for every check ID in it "
        "that can be compared (see below); do not skip any such check.\n"
        "- Text values in a condition must be one of the key's allowed values.\n"
        "- condition: an expression that is true when the check passes. Exact match -> a == b; a tolerance in "
        "percent -> abs(a - b) / b * 100 <= tolerance; a range of times -> a / b >= low and a / b <= high. "
        "Name or address matches with minor differences -> a == b (a mismatch goes to review).\n"
        "- Compare only keys from the available list (drop the others from the comparison). A check needs at "
        "least two available keys to compare, or one available key and the fixed value its tolerance names (for "
        "example a key that must be 'Pass'). Leave out a check that cannot be compared this way: never write a "
        "condition that is always true (such as 'true').\n"
        "- outcome: the 'if mismatch' value (Fail or Refer).\n" + PDF_TEXT + "\n" + EXPRESSIONS + "\n" + CITE))
    checks = keep_cited(checks_r.checks, checks_ids, "check", dropped)

    # ---- stage C: resolve every key the rules, checks and conditions need ----
    metrics: list[Metric] = []
    known |= {f.key for f in not_applicable}
    rule_names: set[str] = set()
    for r in rules:
        try:
            rule_names |= expr.names(r.condition)
        except expr.ExprError:
            pass
    # Details the rules read may be computable (a grade from a score slab): look for that once.
    maybe_computed = sorted((rule_names & {d.key for d in details}) - {s.output_key for s in slabs})
    for round_ in range(RESOLVE_ROUNDS):
        defined = known | {d.key for d in details} | {m.key for m in metrics} | {s.output_key for s in slabs}
        needed: set[str] = set()
        for src in ([r.condition for r in rules] + [c.condition for c in checks] + [m.formula for m in metrics]
                    + [d.condition for d in documents] + [d.asked_when for d in details]):
            try:
                needed |= expr.names(src)
            except expr.ExprError:
                continue
        missing = sorted(needed - defined)
        extra = maybe_computed if round_ == 0 else []
        if not missing and not extra:
            break
        queries = []
        for i in range(0, len(missing), KEYS_PER_QUERY):
            words = ", ".join(k.replace("_", " ") for k in missing[i:i + KEYS_PER_QUERY])
            queries += [f"{p} formula for {words}", f"field key {words}: question to ask, metric or definition"]
        queries += [f"{p} slab table assigns {k.replace('_', ' ')}" for k in extra]
        queries.append(f"{p} interest rate base rate spread")
        also = (f"\nAlso, for these application detail keys, add a metric or slab ONLY when the passages compute "
                f"the value from other values (for example a grade assigned from a score band); otherwise leave "
                f"them out and do not repeat them as details: {', '.join(extra)}." if extra else "")
        res, res_ids = await call(Resolved, queries, (
            f"TASK: define these keys for the {p} product ({category_note}): {', '.join(missing) or 'none'}.{also}\n"
            "- A computed metric (formula, input keys, unit, rounding in decimal places) -> metrics. Include "
            "the metrics their formulas need when the passages define them. A value the passages fix in a "
            "clause or a threshold table (a rate, a percentage, a minimum) -> a metric whose formula is that "
            "number. When a formula needs the annual interest rate, use the key the passages define for it.\n"
            "- Dates cannot be subtracted: a number of days between two dates (for example 'date2 - date1') -> "
            "years_between(date1, date2) * 365.\n"
            "- r and n in policy formulas are the monthly rate and the number of months: never use them as "
            "keys. Write the formula with emi() or pv(), the annual rate key in percent and the key the policy "
            "defines for the requested tenure in months.\n"
            "- A value supplied by a slab table -> slabs (same rules as slab tables: key, output_key, "
            "input_key, rows with plain numbers, match for grades).\n"
            "- A value the policy tells the bank to ask the applicant in its list of application details -> "
            "details (plain-English question, type, allowed_values, min/max, asked_when 'true', implied_value "
            "null). Never create a detail for a value read from a document or obtained from an external "
            "source.\n"
            "- Leave out keys the passages do not define.\n" + EXPRESSIONS + "\n" + CITE))
        metrics += keep_cited(res.metrics, res_ids, "metric", dropped)
        slabs += valid_slabs(keep_cited(res.slabs, res_ids, "slab", dropped), dropped)
        details += keep_valid(keep_cited(res.details, res_ids, "detail", dropped), "asked_when", "detail", dropped)
        if not (res.metrics or res.slabs or res.details) and round_ > 0:
            break

    slabs = unique(unique(slabs, "key"), "output_key")
    tables = {s.key for s in slabs}
    details = unique(details, "key")
    documented = {f.key for d in documents for f in d.fields} | {e.key for e in externals} | {
        f.key for f in not_applicable}
    metrics = [m for m in unique(metrics + slab_metrics(slabs), "key")
               if m.key not in documented and expr.KEY.match(m.key)]
    metrics = metric_order(keep_valid(metrics, "formula", "metric", dropped, tables), dropped)
    computed = {m.key for m in metrics}
    details = [d for d in details if d.key not in computed and d.key not in documented]  # known: never asked
    rules = unique(keep_valid(rules, "condition", "rule", dropped, tables), "rule_id")
    checks = unique(keep_valid(checks, "condition", "check", dropped, tables), "check_id")
    for d in documents:
        d.fields = [f for f in d.fields if expr.KEY.match(f.key)]
        for f in d.fields:  # the format has its own attribute; keep descriptions readable
            f.description = re.sub(r"\s*\((?:format|type)\b[^)]*\)\s*$", "", f.description, flags=re.I).strip()
    details = [d for d in details if expr.KEY.match(d.key)]  # keys broken by PDF line wraps are dropped
    used = used_keys(rules, checks, metrics, documents, details)
    for d in details:
        if d.key in other_category_only and d.key not in used:
            d.asked_when = "false"  # only rules of other categories need it
    for d in details:
        if d.implied_value is None and d.type == "enum":
            # A question whose options include the applicant's category is answered by the category.
            d.implied_value = next((v for v in d.allowed_values if v.casefold() == cat.casefold()), None)

    chunk_meta = {cid: {"source": c.source, "section": c.section, "page": c.page} for cid, c in used_chunks.items()}
    spec = ProductSpec(corpus_hash=await corpus_hash(), product=product, category=category,
                       details=[ApplicationDetail(**d.model_dump(exclude={"implied_value"})) for d in details],
                       documents=documents, external_fields=externals, cross_checks=checks, metrics=metrics,
                       slabs=slabs, rules=rules, chunks=chunk_meta, dropped=dropped,
                       implied={d.key: d.implied_value for d in details if d.implied_value})
    spec.not_applicable_fields = not_applicable
    log.info("Compiled %s / %s: %d details, %d documents, %d rules, %d metrics, %d slabs, %d checks, %d dropped",
             p, cat, len(spec.details), len(documents), len(rules), len(metrics), len(slabs), len(checks), len(dropped))
    return spec


def used_keys(rules: list[Rule], checks: list[CrossCheck], metrics: list[Metric], documents: list[DocumentSpec],
              details: list[ApplicationDetail]) -> set[str]:
    """Keys read by rules, checks, document conditions and asked_when, plus everything their metrics read."""
    def safe(src: str) -> set[str]:
        try:
            return expr.names(src)
        except expr.ExprError:
            return set()

    formulas = {m.key: safe(m.formula) for m in metrics}
    todo = set()
    for src in [r.condition for r in rules] + [c.condition for c in checks] + [d.condition for d in documents] + [
            d.asked_when for d in details]:
        todo |= safe(src)
    used: set[str] = set()
    while todo:
        k = todo.pop()
        if k not in used:
            used.add(k)
            todo |= formulas.get(k, set())
    return used


def dump(spec: ProductSpec) -> str:
    return json.dumps(spec.model_dump(), indent=2)
