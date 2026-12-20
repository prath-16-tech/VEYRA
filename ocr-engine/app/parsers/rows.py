"""Group OCR lines into visual rows, keeping provenance for every character.

A prescription line such as ``Tab Paracetamol 500 mg   1-0-1   x 5 days`` often
comes back from OCR as three boxes. Parsers work on the joined row text; when a
regex matches a span of that text, ``Row.provenance`` says which boxes the span
came from and what their (lowest) confidence was.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional

from app.extraction.engine import TextLine


@dataclass
class Provenance:
    confidence: Optional[float]
    box_ids: list[int] = field(default_factory=list)
    lines: list[TextLine] = field(default_factory=list)

    @staticmethod
    def merge(*items: Optional["Provenance"]) -> "Provenance":
        present = [p for p in items if p is not None and p.box_ids]
        if not present:
            return Provenance(None)
        ids: list[int] = []
        lines: list[TextLine] = []
        for p in present:
            for ln in p.lines:
                if ln.id not in ids:
                    ids.append(ln.id)
                    lines.append(ln)
        confs = [p.confidence for p in present if p.confidence is not None]
        return Provenance(min(confs) if confs else None, sorted(ids), lines)


@dataclass
class Row:
    page: int
    lines: list[TextLine]
    text: str = ""
    spans: list[tuple[int, int, TextLine]] = field(default_factory=list)

    @classmethod
    def from_lines(cls, lines: list[TextLine], page: Optional[int] = None) -> "Row":
        row = cls(page=page if page is not None else (lines[0].page if lines else 1), lines=list(lines))
        parts: list[str] = []
        pos = 0
        for ln in lines:
            if parts:
                pos += 1  # the joining space
            parts.append(ln.text)
            row.spans.append((pos, pos + len(ln.text), ln))
            pos += len(ln.text)
        row.text = " ".join(parts)
        return row

    @property
    def y_min(self) -> float:
        return min(ln.y_min for ln in self.lines)

    @property
    def y_max(self) -> float:
        return max(ln.y_max for ln in self.lines)

    @property
    def y_center(self) -> float:
        return (self.y_min + self.y_max) / 2

    @property
    def height(self) -> float:
        return max(1.0, self.y_max - self.y_min)

    def provenance(self, start: int, end: int) -> Provenance:
        """Boxes overlapping text[start:end] and their lowest confidence."""
        hit = [ln for s, e, ln in self.spans if s < end and e > start]
        if not hit:
            return Provenance(None)
        return Provenance(min(ln.confidence for ln in hit), sorted(ln.id for ln in hit), hit)

    def all_provenance(self) -> Provenance:
        return self.provenance(0, len(self.text))


def join_rows(rows: Iterable[Row]) -> Row:
    """Concatenate rows (e.g. a medication written over two lines) into one Row."""
    rows = list(rows)
    lines = [ln for r in rows for ln in r.lines]
    return Row.from_lines(lines, page=rows[0].page if rows else 1)


def group_rows(lines: Iterable[TextLine]) -> list[Row]:
    """Group lines that share a baseline into rows, in reading order."""
    ordered = sorted(lines, key=lambda ln: (ln.page, ln.y_center, ln.x_min))
    groups: list[list[TextLine]] = []
    for ln in ordered:
        if groups:
            current = groups[-1]
            if current[0].page == ln.page and _same_row(current, ln):
                current.append(ln)
                continue
        groups.append([ln])
    rows = [Row.from_lines(sorted(g, key=lambda ln: ln.x_min)) for g in groups]
    return rows


def _same_row(group: list[TextLine], ln: TextLine) -> bool:
    y0 = min(g.y_min for g in group)
    y1 = max(g.y_max for g in group)
    overlap = min(y1, ln.y_max) - max(y0, ln.y_min)
    ref_height = min(sum(g.height for g in group) / len(group), ln.height)
    return overlap >= 0.5 * ref_height
