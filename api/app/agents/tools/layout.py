"""Positioned words (from the PDF text layer or OCR) -> lines of cells.

Words close together form one cell; a wide gap starts a new cell. Table columns therefore
stay apart, which the bank statement parser relies on.
"""
from statistics import median

from app.agents.models import Cell, Line

Word = tuple[float, float, float, float, str, float]  # x0, y0, x1, y1, text, confidence

SAME_LINE = 0.5  # vertical centres closer than this many word-heights share a line
COLUMN_GAP = 1.0  # a horizontal gap wider than this many word-heights starts a new cell


def build_lines(words: list[Word]) -> list[Line]:
    words = [w for w in words if w[4].strip()]
    if not words:
        return []
    height = median(w[3] - w[1] for w in words) or 1.0
    words.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))

    rows: list[list[Word]] = []
    for w in words:
        if rows and abs(_center_y(w) - _row_y(rows[-1])) <= SAME_LINE * height:
            rows[-1].append(w)
        else:
            rows.append([w])

    lines: list[Line] = []
    for row in rows:
        row.sort(key=lambda w: w[0])
        cells: list[Cell] = []
        for x0, _y0, x1, _y1, text, conf in row:
            if cells and x0 - cells[-1].x1 <= COLUMN_GAP * height:
                last = cells[-1]
                last.text += " " + text
                last.x1 = max(last.x1, x1)
                last.confidence = min(last.confidence, conf)
            else:
                cells.append(Cell(x0, x1, text, conf))
        lines.append(Line(y=_row_y(row), cells=cells))
    return lines


def _center_y(w: Word) -> float:
    return (w[1] + w[3]) / 2


def _row_y(row: list[Word]) -> float:
    return sum(_center_y(w) for w in row) / len(row)
