"""Field-level accuracy on the synthetic samples.

    python -m app.evaluate                 # real PaddleOCR (OCR_ENGINE settings)
    python -m app.evaluate --engine oracle # perfect OCR text: measures the parsers alone
    python -m app.evaluate --json          # machine-readable output

For each sample in sample_documents/labels.json it compares every expected
field (header fields, and each medication / lab field) with the output.
Fields expected to be null must stay null; a value there counts as "invented".
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Optional

from rapidfuzz import fuzz

from app.config import get_settings
from app.extraction.engine import FakeOCREngine, OCREngine, TextLine, get_engine, rect_box
from app.extraction.pipeline import ExtractionError, extract_sync

SAMPLES = Path(__file__).resolve().parent.parent / "sample_documents"
MED_FIELDS = ["medicineName", "strength", "dosage", "frequency", "duration"]
LAB_FIELDS = ["testName", "result", "units", "referenceRange", "flag"]


def norm(value: Any) -> Optional[str]:
    if value is None:
        return None
    s = str(value).casefold().replace("µ", "u").replace("μ", "u")
    s = re.sub(r"\s*([/\-–+<>])\s*", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


class Tally:
    def __init__(self) -> None:
        self.correct = 0
        self.total = 0
        self.invented = 0
        self.misses: list[str] = []

    def check(self, label: str, expected: Any, got: Any) -> None:
        self.total += 1
        if norm(expected) == norm(got):
            self.correct += 1
            return
        if expected is None and got is not None:
            self.invented += 1
        self.misses.append(f"{label}: expected {expected!r}, got {got!r}")

    @property
    def accuracy(self) -> float:
        return self.correct / self.total if self.total else 0.0


def _pair(expected: list[dict], got: list[dict], key: str) -> list[tuple[dict, Optional[dict]]]:
    """Match expected items to output items by name similarity (each output used once)."""
    pairs: list[tuple[dict, Optional[dict]]] = []
    unused = list(got)
    for exp in expected:
        best, best_score = None, 0.0
        for item in unused:
            score = fuzz.ratio(norm(exp[key]) or "", norm(item.get(key)) or "")
            if score > best_score:
                best, best_score = item, score
        if best is not None and best_score >= 70:
            unused.remove(best)
            pairs.append((exp, best))
        else:
            pairs.append((exp, None))
    return pairs


def score_document(name: str, label: dict, sd: Optional[dict], tally: Tally) -> None:
    sd = sd or {}
    tally.check(f"{name} document_type", label["document_type"], sd.get("document_type"))
    header = {
        "prescriber": lambda d: (d.get("prescriber") or {}).get("name"),
        "clinic": lambda d: (d.get("clinic") or {}).get("name"),
        "lab_name": lambda d: (d.get("lab_name") or {}).get("name"),
        "document_date": lambda d: (d.get("document_date") or {}).get("value"),
    }
    for key, getter in header.items():
        if key in label:
            tally.check(f"{name} {key}", label[key], getter(sd))
    for key, fields, list_key in (("medicineName", MED_FIELDS, "medications"), ("testName", LAB_FIELDS, "labs")):
        if list_key not in label:
            continue
        for exp, got in _pair(label[list_key], sd.get(list_key) or [], key):
            for f in fields:
                tally.check(f"{name} {exp[key]}.{f}", exp.get(f), (got or {}).get(f))


class OracleEngine(FakeOCREngine):
    """Returns the exact text drawn on the sample: isolates parser accuracy from OCR errors."""


def oracle_for(truth_lines: list[dict]) -> OCREngine:
    lines = [TextLine(t["text"], 0.99, rect_box(*t["box"]), page=t.get("page", 1)) for t in truth_lines]
    return OracleEngine(lines=lines, name="oracle")


def run(engine_name: str) -> dict[str, Any]:
    labels = json.loads((SAMPLES / "labels.json").read_text(encoding="utf-8"))
    truth = json.loads((SAMPLES / "ground_truth_lines.json").read_text(encoding="utf-8"))
    settings = get_settings()
    overall = Tally()
    docs = []
    for name, label in labels.items():
        data = (SAMPLES / name).read_bytes()
        engine = get_engine() if engine_name == "paddle" else oracle_for(truth[name])
        tally = Tally()
        started = time.perf_counter()
        try:
            if engine_name == "oracle" and name.endswith(".pdf") and "text" in name:
                engine = FakeOCREngine()  # text PDFs never call the engine anyway
            result = extract_sync(data, label["document_type"], engine=engine, settings=settings)
            sd, status, error = result.structured_data, result.extraction_status, None
            engine_used = result.engine
        except ExtractionError as exc:
            sd, status, error, engine_used = None, "failed", exc.reason, None
        seconds = time.perf_counter() - started
        score_document(name, label, sd, tally)
        overall.correct += tally.correct
        overall.total += tally.total
        overall.invented += tally.invented
        docs.append(
            {
                "document": name,
                "status": status,
                "error": error,
                "engine": engine_used,
                "seconds": round(seconds, 1),
                "fields_correct": tally.correct,
                "fields_total": tally.total,
                "accuracy": round(tally.accuracy, 3),
                "invented": tally.invented,
                "misses": tally.misses,
            }
        )
    return {
        "engine": engine_name,
        "documents": docs,
        "fields_correct": overall.correct,
        "fields_total": overall.total,
        "accuracy": round(overall.accuracy, 3),
        "invented": overall.invented,
    }


def print_report(report: dict[str, Any]) -> None:
    print(f"\nEngine: {report['engine']}\n")
    print(f"| {'Document':<22} | {'Status':<9} | {'Fields':>7} | {'Accuracy':>8} | {'Invented':>8} | {'Time':>6} |")
    print(f"|{'-' * 24}|{'-' * 11}|{'-' * 9}|{'-' * 10}|{'-' * 10}|{'-' * 8}|")
    for d in report["documents"]:
        fields = f"{d['fields_correct']}/{d['fields_total']}"
        print(f"| {d['document']:<22} | {d['status']:<9} | {fields:>7} | {d['accuracy']:>8.1%} | {d['invented']:>8} | {d['seconds']:>5.1f}s |")
    total = f"{report['fields_correct']}/{report['fields_total']}"
    print(f"| {'**All**':<22} | {'':<9} | {total:>7} | {report['accuracy']:>8.1%} | {report['invented']:>8} | {'':>6} |")
    misses = [(d["document"], m) for d in report["documents"] for m in d["misses"]]
    if misses:
        print("\nMisses:")
        for _, m in misses:
            print(f"- {m}")
    errors = [d for d in report["documents"] if d["error"]]
    for d in errors:
        print(f"- {d['document']} failed: {d['error']}")


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", choices=["paddle", "oracle"], default="paddle")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    args = parser.parse_args(argv)
    report = run(args.engine)
    if args.json:
        json.dump(report, sys.stdout, indent=2)
        print()
    else:
        print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
