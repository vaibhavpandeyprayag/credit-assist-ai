"""Generic, structure-aware PDF chunker (PyMuPDF4LLM based).

    chunk_pdf(path) -> list[Chunk]

Nothing here depends on document wording, numbering schemes or section names.
Everything is derived from structure the parser exposes: heading levels, tables,
lists, paragraphs, bold lead-ins, page boundaries, and token counts.

Pipeline
  1. Parse each page's markdown into typed blocks (heading, paragraph, labelled
     paragraph, list, table, code).
  2. Drop running headers/footers (blocks repeated across most pages).
  3. Stitch page breaks: tables continued on the next page (repairing repeated or
     fused header rows) and sentences cut by a page boundary.
  4. Build a heading tree (document title = a lone leading H1; bold-only short
     lines are promoted to sub-headings).
  5. Emit chunks top-down: a section whose whole subtree fits chunk_max_tokens stays one
     chunk; otherwise its own text and each child section are emitted separately,
     and oversized text is split on atomic boundaries (tables by rows with the
     header repeated, lists by items, paragraphs by sentence with overlap).
  6. Merge small neighbours (same parent first), render, attach metadata, validate.

Optional hooks (module-level) let you add domain knowledge without touching the
algorithm: ID_PREFIX_FN, SECTION_EXCLUDE, ENRICH.
"""
from __future__ import annotations

import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from app.config import settings
from app.rag.models import Chunk
from app.services.chunking_constants import (
    BOLD_LEAD,
    BOLD_ONLY,
    BR,
    HEADING_MD,
    IMAGE_PLACEHOLDER,
    LIST_ITEM,
    TABLE_SEP,
    TERMINAL,
)

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Hooks (all optional). Callables, so they stay here rather than in .env.
# Set them from your code, e.g. `chunking.ENRICH = my_fn`.
# --------------------------------------------------------------------------- #
# Chunk id prefix from the file. Default: first '_'/space separated token of the file name.
ID_PREFIX_FN: Callable[[Path], str] | None = None
# Return True for a heading path (tuple of titles, outermost first) to leave out of the index.
SECTION_EXCLUDE: Callable[[tuple[str, ...]], bool] | None = None
# Post-process every chunk (add metadata, normalise text...). Must return the chunk.
ENRICH: Callable[[Chunk], Chunk] | None = None


# --------------------------------------------------------------------------- #
# Token counting
# --------------------------------------------------------------------------- #
_enc: Any = None
_enc_tried = False


def ntok(text: str) -> int:
    global _enc, _enc_tried
    if not _enc_tried:
        _enc_tried = True
        try:
            import tiktoken

            _enc = tiktoken.get_encoding("cl100k_base")
        except Exception:  # offline or not installed -> approximate
            _enc = None
    return len(_enc.encode(text)) if _enc else -(-len(text) // 4)


# --------------------------------------------------------------------------- #
# Data structures
# --------------------------------------------------------------------------- #
@dataclass
class Block:
    kind: str  # heading | pseudo | labelled | para | list | table | code
    text: str = ""
    level: int = 0
    label: str | None = None  # bold lead-in of a labelled paragraph
    rows: list[list[str]] = field(default_factory=list)  # tables: rows[0] = header
    page: int = 0
    page_end: int = 0
    path: tuple[str, ...] = ()


@dataclass
class Node:
    title: str
    level: int
    path: tuple[str, ...]
    blocks: list[Block] = field(default_factory=list)
    children: list["Node"] = field(default_factory=list)


@dataclass
class Unit:
    blocks: list[Block]
    members: list[tuple[str, ...]]  # heading paths covered (for the citation label)
    part: tuple[int, int] | None = None  # (index, total) when an oversized unit was split


# --------------------------------------------------------------------------- #
# Text / table helpers
# --------------------------------------------------------------------------- #
def _strip_md(s: str) -> str:
    s = BR.sub(" ", s)
    s = re.sub(r"</?\w+[^>]*>", " ", s)
    s = s.replace("**", "").replace("__", "").replace("`", "")
    return re.sub(r"\s+", " ", s).strip()


def _join_lines(lines: list[str]) -> str:
    """Join wrapped lines; a line-end hyphen before a lowercase word keeps the hyphen."""
    out = ""
    for ln in (x.strip() for x in lines):
        if not ln:
            continue
        if not out:
            out = ln
        elif out.endswith("-") and ln[:1].islower():
            out += ln
        else:
            out += " " + ln
    return BR.sub(" ", out)


def _shape(rows: list[list[str]]) -> list[list[str]]:
    """Make every row the same width without ever dropping a cell."""
    if not rows:
        return rows
    n = max(len(r) for r in rows)
    return [r + [""] * (n - len(r)) for r in rows]


def _normalize_table(rows: list[list[str]]) -> list[list[str]]:
    """PyMuPDF4LLM fuses header+value of a one-data-row table into '**Head**<br>value' cells."""
    if len(rows) == 1 and rows[0] and all(BR.search(c) and c.lstrip().startswith("**") for c in rows[0]):
        parts = [BR.split(c) for c in rows[0]]
        widths = {len(p) for p in parts}
        if len(widths) == 1 and next(iter(widths)) >= 2:
            return _shape([list(r) for r in zip(*parts)])
    return _shape(rows)


def _render_row(cells: list[str]) -> str:
    return "| " + " | ".join(_strip_md(c) for c in cells) + " |"


def _render_table(rows: list[list[str]]) -> str:
    rows = _shape(rows)
    if not rows:
        return ""
    n = len(rows[0])
    lines = [_render_row(rows[0]), "|" + "---|" * n] + [_render_row(r) for r in rows[1:]]
    text = "\n".join(lines)
    if settings.chunk_table_row_sentences and n >= 2 and 1 <= len(rows) - 1 <= settings.chunk_max_row_sentence_rows:
        hdr = [_strip_md(c) or f"col{i + 1}" for i, c in enumerate(rows[0])]
        sents = []
        for r in rows[1:]:
            r = [_strip_md(c) for c in r]
            facts = "; ".join(f"{h} = {v}" for h, v in zip(hdr[1:], r[1:]) if v)
            sents.append(f"- {r[0]}: {facts}" if facts else f"- {r[0]}")
        text += "\nTable rows:\n" + "\n".join(sents)
    return text


def _render_block(b: Block) -> str:
    return _render_table(b.rows) if b.kind == "table" else b.text


# --------------------------------------------------------------------------- #
# Step 1: parse a page into blocks
# --------------------------------------------------------------------------- #
def _split_cells(line: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def _text_block(text: str, page: int) -> Block:
    if BOLD_ONLY.match(text) and len(text.split()) <= settings.chunk_pseudo_heading_max_words and not text.rstrip("*").endswith("."):
        return Block("pseudo", _strip_md(text), page=page, page_end=page)
    m = BOLD_LEAD.match(text)
    if m and len(text) > m.end():
        return Block("labelled", text, label=_strip_md(m.group("label")), page=page, page_end=page)
    return Block("para", text, page=page, page_end=page)


def _parse_page(md: str, page: int) -> list[Block]:
    blocks: list[Block] = []
    para: list[str] = []
    lines = md.replace("\u00a0", " ").splitlines()

    def flush() -> None:
        if para:
            text = _join_lines(para)
            if text:
                blocks.append(_text_block(text, page))
            para.clear()

    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        if not ln or IMAGE_PLACEHOLDER.match(ln):
            flush()
        elif ln.startswith("```"):
            flush()
            code = [lines[i]]
            i += 1
            while i < len(lines):
                code.append(lines[i])
                if lines[i].strip().startswith("```"):
                    break
                i += 1
            blocks.append(Block("code", "\n".join(code), page=page, page_end=page))
        elif (m := HEADING_MD.match(ln)):
            flush()
            blocks.append(Block("heading", _strip_md(m.group(2)), level=len(m.group(1)), page=page, page_end=page))
        elif ln.startswith("|"):
            flush()
            tbl: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                if not TABLE_SEP.match(lines[i].strip()):
                    tbl.append(_split_cells(lines[i]))
                i += 1
            blocks.append(Block("table", rows=_normalize_table(tbl), page=page, page_end=page))
            continue
        elif LIST_ITEM.match(ln):
            flush()
            items: list[str] = []
            while i < len(lines) and lines[i].strip() and not lines[i].strip().startswith(("|", "#", "```")):
                if LIST_ITEM.match(lines[i].strip()):
                    items.append(lines[i].strip())
                else:  # wrapped continuation of the previous item
                    items[-1] = _join_lines([items[-1], lines[i]])
                i += 1
            blocks.append(Block("list", "\n".join(items), page=page, page_end=page))
            continue
        else:
            para.append(ln)
        i += 1
    flush()
    merged: list[Block] = []
    for b in blocks:  # loose list: items separated by blank lines arrive as separate blocks
        if merged and b.kind == "list" and merged[-1].kind == "list":
            merged[-1].text += "\n" + b.text
        else:
            merged.append(b)
    return merged


# --------------------------------------------------------------------------- #
# Step 2: remove running headers / footers
# --------------------------------------------------------------------------- #
def _drop_furniture(pages: list[list[Block]]) -> list[list[Block]]:
    n = len(pages)
    if n < settings.chunk_furniture_min_pages:
        return pages

    def key(b: Block) -> str | None:
        if b.kind in ("table", "list", "code") or len(b.text.split()) > settings.chunk_furniture_max_words:
            return None
        return re.sub(r"\d+", "#", re.sub(r"\s+", " ", b.text.lower())).strip() or None

    seen: Counter[str] = Counter()
    for blocks in pages:
        for k in {key(b) for b in blocks} - {None}:
            seen[k] += 1
    furniture = {k for k, c in seen.items() if c >= max(settings.chunk_furniture_min_pages, settings.chunk_furniture_page_share * n)}
    kept_heading: set[str] = set()
    out: list[list[Block]] = []
    for blocks in pages:
        keep = []
        for b in blocks:
            k = key(b)
            if k in furniture:
                if b.kind == "heading" and k not in kept_heading:  # e.g. a title repeated as page header
                    kept_heading.add(k)
                    keep.append(b)
                continue
            keep.append(b)
        out.append(keep)
    return out


# --------------------------------------------------------------------------- #
# Step 3: stitch page boundaries
# --------------------------------------------------------------------------- #
def _is_continuation(prev: Block, cur: Block) -> bool:
    hdr = [_strip_md(c) for c in prev.rows[0]]
    hset = {h.lower() for h in hdr if h}
    parts = [_strip_md(p) for c in cur.rows[0] for p in BR.split(c)]
    removed = [p for p in parts if p and p.lower() in hset]
    rest = [p for p in parts if p and p.lower() not in hset]
    if removed and (not rest or len(rest) == len(hdr)):  # repeated header, clean or fused with a value row
        return True
    return len(cur.rows[0]) == len(hdr)


def _merge_tables(prev: Block, cur: Block) -> None:
    hdr = [_strip_md(c) for c in prev.rows[0]]
    n = len(hdr)
    hset = {h.lower() for h in hdr if h}
    for row in cur.rows:
        cells: list[str] = []
        for c in row:
            for part in BR.split(c):
                p = _strip_md(part)
                if p and p.lower() not in hset:
                    cells.append(p)
        if not cells:  # a repeated header row
            continue
        if len(cells) != n:
            log.warning("table row width %d != %d after stitching: %s", len(cells), n, cells)
        prev.rows.append(cells)
    prev.rows = _shape(prev.rows)
    prev.page_end = cur.page_end


def _stitch(pages: list[list[Block]]) -> list[Block]:
    out: list[Block] = []
    for blocks in pages:
        if out and blocks:
            prev, cur = out[-1], blocks[0]
            if prev.kind == "table" and cur.kind == "table" and prev.rows and cur.rows and _is_continuation(prev, cur):
                _merge_tables(prev, cur)
                blocks = blocks[1:]
            elif prev.kind == "list" and cur.kind == "list":  # list continued on the next page
                prev.text += "\n" + cur.text
                prev.page_end = cur.page_end
                blocks = blocks[1:]
            elif (
                prev.kind in ("para", "labelled")
                and cur.kind == "para"
                and not prev.text.rstrip().endswith(TERMINAL)
                and (cur.text[:1].islower() or prev.text.rstrip().endswith((",", "-")))
            ):
                prev.text = _join_lines([prev.text, cur.text])
                prev.page_end = cur.page_end
                blocks = blocks[1:]
        out.extend(blocks)
    return out


# --------------------------------------------------------------------------- #
# Step 4: heading tree
# --------------------------------------------------------------------------- #
def _build_tree(blocks: list[Block], stem: str) -> tuple[str, Node, list[Block]]:
    """Return (document title, root node, all content blocks)."""
    last_real = 1
    for b in blocks:  # bold-only short lines become sub-headings under the last real heading
        if b.kind == "heading":
            last_real = b.level
        elif b.kind == "pseudo":
            b.kind, b.level = "heading", min(last_real + 1, 6)

    heads = [b for b in blocks if b.kind == "heading"]
    h1 = [h for h in heads if h.level == 1]
    title_block = h1[0] if len(h1) == 1 and blocks and blocks[0] is h1[0] else None
    levels = [h.level for h in heads if h is not title_block]
    root_level = min(levels) if levels else 1

    root = Node("", root_level - 1, ())
    stack = [root]
    content: list[Block] = []
    for b in blocks:
        if b is title_block:
            continue
        if b.kind == "heading":
            lvl = max(b.level, root_level)
            while len(stack) > 1 and stack[-1].level >= lvl:
                stack.pop()
            node = Node(b.text, lvl, stack[-1].path + (b.text,))
            stack[-1].children.append(node)
            stack.append(node)
        else:
            b.path = stack[-1].path
            stack[-1].blocks.append(b)
            content.append(b)
    title = title_block.text if title_block else re.sub(r"[_\s]+", " ", stem).strip()
    return title, root, content


# --------------------------------------------------------------------------- #
# Rendering + sizing
# --------------------------------------------------------------------------- #
def _render_blocks(blocks: list[Block]) -> str:
    lines: list[str] = []
    prev: tuple[str, ...] = ()
    for b in blocks:
        common = 0
        while common < min(len(prev), len(b.path)) and prev[common] == b.path[common]:
            common += 1
        for i in range(common, len(b.path)):
            lines.append(f"{'#' * (i + 2)} {b.path[i]}")
        prev = b.path
        lines.append(_render_block(b))
    return "\n".join(x for x in lines if x)


def _tokens(blocks: list[Block]) -> int:
    return ntok(_render_blocks(blocks))


# --------------------------------------------------------------------------- #
# Step 5: split oversized text on atomic boundaries
# --------------------------------------------------------------------------- #
def _atomics(blocks: list[Block]) -> list[list[Block]]:
    """Blocks that must stay together: [intro line ending ':'] + table + [short note after]."""
    out: list[list[Block]] = []
    i = 0
    while i < len(blocks):
        b = blocks[i]
        if b.kind == "table":
            grp = [b]
            if out and len(out[-1]) == 1 and out[-1][0].kind in ("para", "labelled") and out[-1][0].text.rstrip().endswith(":") and out[-1][0].path == b.path:
                grp = out.pop() + grp
            if i + 1 < len(blocks) and blocks[i + 1].kind == "para" and blocks[i + 1].path == b.path and ntok(blocks[i + 1].text) <= 60:
                grp.append(blocks[i + 1])
                i += 1
            out.append(grp)
        else:
            out.append([b])
        i += 1
    return out


def _clone(b: Block, **kw: Any) -> Block:
    d = dict(kind=b.kind, text=b.text, level=b.level, label=b.label, rows=b.rows, page=b.page, page_end=b.page_end, path=b.path)
    d.update(kw)
    return Block(**d)


def _split_table(tbl: Block, budget: int) -> list[Block]:
    header, rows = tbl.rows[0], tbl.rows[1:]
    pieces: list[Block] = []
    cur: list[list[str]] = []
    for r in rows:
        if cur and ntok(_render_table([header] + cur + [r])) > budget:
            pieces.append(_clone(tbl, rows=[header] + cur))
            cur = []
        cur.append(r)
    if cur:
        pieces.append(_clone(tbl, rows=[header] + cur))
    return pieces


def _split_lines(b: Block, budget: int) -> list[Block]:
    pieces: list[list[str]] = []
    cur: list[str] = []
    for ln in b.text.splitlines():
        if cur and ntok("\n".join(cur + [ln])) > budget:
            pieces.append(cur)
            cur = []
        cur.append(ln)
    if cur:
        pieces.append(cur)
    return [_clone(b, text="\n".join(p)) for p in pieces]


def _split_text(b: Block, budget: int) -> list[Block]:
    """Sentence split with token overlap: the only place overlap is used."""
    sents = re.split(r"(?<=[.!?])\s+(?=\S)", b.text)
    pieces: list[list[str]] = []
    cur: list[str] = []
    for s in sents:
        if cur and ntok(" ".join(cur + [s])) > budget:
            pieces.append(list(cur))
            tail: list[str] = []
            for sent in reversed(cur):
                if ntok(" ".join([sent] + tail)) > settings.chunk_overlap_tokens:
                    break
                tail.insert(0, sent)
            cur = tail
        cur.append(s)
    if cur:
        pieces.append(cur)
    out = []
    for n, p in enumerate(pieces):
        txt = " ".join(p)
        if n and b.label:
            txt = f"**{b.label}** (cont.) {txt}"
        out.append(_clone(b, text=txt))
    return out


def _shrink(b: Block, budget: int) -> list[Block]:
    if b.kind == "table":
        return _split_table(b, budget)
    if b.kind in ("list", "code"):
        return _split_lines(b, budget)
    return _split_text(b, budget)


def _split_unit(unit: Unit) -> list[Unit]:
    if _tokens(unit.blocks) <= settings.chunk_max_tokens:
        return [unit]
    groups: list[list[Block]] = []
    for atom in _atomics(unit.blocks):
        if ntok(_render_blocks(atom)) <= settings.chunk_hard_max_tokens:
            groups.append(atom)
            continue
        for b in atom:
            groups += [[p] for p in (_shrink(b, settings.chunk_max_tokens) if ntok(_render_block(b)) > settings.chunk_hard_max_tokens else [b])]
    pieces: list[list[Block]] = []
    cur: list[Block] = []
    for g in groups:
        if cur and _tokens(cur + g) > settings.chunk_max_tokens:
            pieces.append(cur)
            cur = []
        cur += g
    if cur:
        pieces.append(cur)
    if len(pieces) > 1 and _tokens(pieces[-1]) < settings.chunk_min_tokens and _tokens(pieces[-2] + pieces[-1]) <= settings.chunk_hard_max_tokens:
        last = pieces.pop()
        pieces[-1] += last
    total = len(pieces)
    return [Unit(p, list(unit.members), (i, total) if total > 1 else None) for i, p in enumerate(pieces, 1)]


def _subtree(n: Node) -> list[Block]:
    return n.blocks + [b for c in n.children for b in _subtree(c)]


def _emit(n: Node) -> list[Unit]:
    """Keep a whole subtree together when it fits; otherwise split own text, then children."""
    if SECTION_EXCLUDE and n.path and SECTION_EXCLUDE(n.path):
        return []
    blocks = [b for b in _subtree(n) if not (SECTION_EXCLUDE and b.path and SECTION_EXCLUDE(b.path))]
    if not blocks:
        return []
    if n.path and _tokens(blocks) <= settings.chunk_max_tokens:
        return [Unit(blocks, [n.path])]
    units: list[Unit] = []
    if n.blocks:
        units += _split_unit(Unit(n.blocks, [n.path]))
    for c in n.children:
        units += _emit(c)
    return units


# --------------------------------------------------------------------------- #
# Step 6: merge small neighbours
# --------------------------------------------------------------------------- #
def _parent(u: Unit) -> tuple[str, ...]:
    return u.members[0][:-1] if u.members and u.members[0] else ()


def _merge_small(units: list[Unit]) -> list[Unit]:
    def merge_pass(items: list[Unit], strict: bool) -> list[Unit]:
        out: list[Unit] = []
        for u in items:
            if out:
                p = out[-1]
                small = settings.chunk_min_tokens if strict else settings.chunk_min_tokens // 2
                if (
                    p.part is None
                    and u.part is None
                    and (_tokens(p.blocks) < small or _tokens(u.blocks) < small)
                    and (not strict or _parent(p) == _parent(u))
                    and _tokens(p.blocks + u.blocks) <= settings.chunk_max_tokens
                ):
                    p.blocks += u.blocks
                    p.members += [m for m in u.members if m not in p.members]
                    continue
            out.append(u)
        return out

    return merge_pass(merge_pass(units, strict=True), strict=False)


# --------------------------------------------------------------------------- #
# Metadata helpers
# --------------------------------------------------------------------------- #
def _id_prefix(path: Path) -> str:
    if ID_PREFIX_FN:
        return ID_PREFIX_FN(path)
    first = re.split(r"[\s_]+", path.stem.strip())[0] or path.stem
    return re.sub(r"[^A-Za-z0-9.-]+", "-", first).strip("-") or "doc"


def _section_label(u: Unit) -> str | None:
    names: list[str] = []
    for p in u.members:
        if p:
            nm = " > ".join(p[-2:])
            if nm not in names:
                names.append(nm)
    if not names:
        return None
    label = names[0] if len(names) == 1 else ("; ".join(names) if len(names) <= 3 else f"{names[0]} \u2026 {names[-1]}")
    return f"{label} (part {u.part[0]}/{u.part[1]})" if u.part else label


def _chunk_type(blocks: list[Block]) -> str:
    kinds = {b.kind for b in blocks}
    if kinds == {"table"}:
        return "table"
    if kinds == {"list"}:
        return "list"
    return "mixed" if kinds & {"table", "list", "code"} else "text"


# --------------------------------------------------------------------------- #
# Core: pages (markdown) -> chunks. Separate from PDF reading so it is testable.
# --------------------------------------------------------------------------- #
def _chunk_pages(pages: list[tuple[int, str]], path: Path) -> list[Chunk]:
    parsed = [_parse_page(md, pg) for pg, md in pages]
    blocks = _stitch(_drop_furniture(parsed))
    title, root, content = _build_tree(blocks, path.stem)
    units = _merge_small([s for u in _emit(root) for s in _split_unit(u)])

    prefix = _id_prefix(path)
    chunks: list[Chunk] = []
    for n, u in enumerate(units, start=1):
        body = _render_blocks(u.blocks)
        labels = list(dict.fromkeys(b.label for b in u.blocks if b.label))[:50]
        metadata: dict[str, Any] = {
            "doc_id": prefix,
            "doc_title": title,
            "chunk_type": _chunk_type(u.blocks),
            "heading_path": list(u.blocks[0].path),
            "labels": labels,
            "has_table": any(b.kind == "table" for b in u.blocks),
            "n_tables": sum(b.kind == "table" for b in u.blocks),
            "page_end": max(b.page_end for b in u.blocks),
            "source_file": path.name,
        }
        chunk = Chunk(
            id=f"{prefix}-{n:04d}",
            text=f"[{title}]\n{body}",
            source=title,
            section=_section_label(u),
            page=min(b.page for b in u.blocks),
            metadata=metadata,
        )
        chunk.metadata["tokens"] = ntok(chunk.text)
        chunks.append(ENRICH(chunk) if ENRICH else chunk)
    _validate(content, chunks)
    return chunks


# --------------------------------------------------------------------------- #
# Validation (logs warnings; never raises)
# --------------------------------------------------------------------------- #
def _validate(content: list[Block], chunks: list[Chunk]) -> None:
    kept = [b for b in content if not (SECTION_EXCLUDE and b.path and SECTION_EXCLUDE(b.path))]
    all_text = "\n".join(c.text for c in chunks)
    for b in kept:
        if b.kind == "table":
            for r in b.rows[1:]:
                if _render_row(r) not in all_text:
                    log.warning("table row missing from chunks: %s", _render_row(r))
    num = re.compile(r"\d[\d,]*\.?\d*")
    missing = set(num.findall(" ".join(_render_block(b) for b in kept))) - set(num.findall(all_text))
    if missing:
        log.warning("numbers missing from chunks: %s", sorted(missing)[:10])
    for c in chunks:
        lines = c.text.splitlines()
        if c.metadata["has_table"] and not any(l.startswith("|---") for l in lines):
            log.warning("%s: table without separator row", c.id)
        if lines and lines[-1].startswith("#"):
            log.warning("%s: ends with an orphan heading", c.id)
        if c.metadata["tokens"] > settings.chunk_hard_max_tokens + 60:
            log.warning("%s: %d tokens exceeds limit", c.id, c.metadata["tokens"])


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def _read_pages(path: Path) -> list[tuple[int, str]]:
    import pymupdf4llm

    def run(**kw: Any) -> list[dict]:
        for extra in (dict(header=False, footer=False, **kw), kw, {}):
            try:
                return pymupdf4llm.to_markdown(str(path), page_chunks=True, **extra)
            except TypeError:  # older/newer versions reject some keywords
                continue
        return []

    pages = run(use_ocr=False)
    if sum(len(p.get("text", "")) for p in pages) < 50:  # scanned PDF: retry once with OCR
        log.warning("%s has no text layer; retrying with OCR", path.name)
        pages = run(use_ocr=True)
    out = []
    for i, p in enumerate(pages, start=1):
        meta = p.get("metadata", {})
        out.append((int(meta.get("page_number") or meta.get("page") or i), p.get("text", "")))
    return out


def chunk_pdf(path: Path) -> list[Chunk]:
    """Split one PDF into structure-aware chunks (see module docstring)."""
    path = Path(path)
    return _chunk_pages(_read_pages(path), path)