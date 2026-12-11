"""Recover organizer table cells from text drawing operations, including clipped cells."""
import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

import pymupdf

from license_sahulat.dataset import FIELDS, ROOT, parse_dataset

PRACTICE_FIELDS = ("id", "query", "language", "expected_ids", "type")
MIRROR = str.maketrans("()[]{}<>", ")(][}{><")


def restore_cell(spans):
    """Undo visual ordering for an Urdu cell. The PDF has shaped glyphs, no ActualText."""
    if not any(run["bidi"] % 2 for run in spans):
        return "".join(run["glyphs"] for run in spans)
    visual = sorted(spans, key=lambda span: span["x"])
    parts = []
    for run in reversed(visual):
        glyphs = run["glyphs"]
        if run["bidi"] % 2:
            glyphs = glyphs[::-1].translate(MIRROR)
        # Expand presentation-form ligatures after reversing glyph order.
        glyphs = "".join(
            unicodedata.normalize("NFKC", ch)
            if "\ufb50" <= ch <= "\ufdff" or "\ufe70" <= ch <= "\ufeff" else ch
            for ch in glyphs
        )
        parts.append(glyphs)
    return "".join(parts).strip()


def spans_in_rows(path, prefix, count):
    rows = {}
    with pymupdf.open(path) as document:
        for page in document:
            row_id = None
            for span in page.get_texttrace():
                glyphs = "".join(chr(char[0]) for char in span["chars"])
                x, y = span["chars"][0][2]
                if x < 60 and re.fullmatch(rf"{prefix}\d+", glyphs):
                    if glyphs in rows:
                        raise ValueError("Duplicate PDF row ID.")
                    row_id = glyphs
                    rows[row_id] = []
                    row_y = y
                elif row_id and abs(y - row_y) < 1:
                    if "\ufffd" in glyphs or "\0" in glyphs:
                        raise ValueError(f"{row_id} contains an unmapped glyph.")
                    rows[row_id].append(dict(x=round(x, 4), bidi=span["bidi_lvl"], glyphs=glyphs))
    expected = [f"{prefix}{i:02d}" for i in range(1, count + 1)]
    if list(rows) != expected:
        raise ValueError("PDF row IDs differ from the official initial manifest.")
    return rows


def near(span, x):
    return abs(span["x"] - x) < 0.6


def recover_kb(path):
    rows = spans_in_rows(path, "L", 154)
    recovered = []
    rtl_cells = {}
    for key, spans in rows.items():
        # The rightmost origin of an RTL cell equals its fixed left-to-right column
        # boundary after glyph shaping. Drawing order keeps each cell together.
        urls = [i for i, span in enumerate(spans) if near(span, 279.9) and (
            span["glyphs"].startswith(("https://", "http://", "unverified-"))
        )]
        if len(urls) != 1 or urls[0] < 2 or len(spans) - urls[0] != 3:
            raise ValueError(f"{key} does not have identifiable source, date and language cells.")
        split = urls[0]
        title_runs, content_runs = spans[:1], spans[1:split]
        title, body = restore_cell(title_runs), restore_cell(content_runs)
        if any(run["bidi"] % 2 for run in spans[:split]):
            rtl_cells[key] = {"title": title_runs, "text": content_runs}
            for runs, restored in [(title_runs, title), (content_runs, body)]:
                raw_numbers = Counter(re.findall(r"\d[\d,]*", " ".join(run["glyphs"] for run in runs)))
                if raw_numbers != Counter(re.findall(r"\d[\d,]*", restored)):
                    raise ValueError(f"{key} has ambiguous numeric ordering.")
        recovered.append((key, title, body, *[span["glyphs"] for span in spans[split:]]))
    return recovered, rtl_cells


def recover_practice(path, record_ids):
    rows = spans_in_rows(path, "Q", 30)
    recovered = []
    for key, spans in rows.items():
        languages = [i for i, span in enumerate(spans) if near(span, 204.1) and (
            span["glyphs"] in {"en", "ur", "roman_ur", "roman_ur_misspelled"}
        )]
        if len(languages) != 1 or not near(spans[-1], 355.6):
            raise ValueError(f"{key} has ambiguous practice fields.")
        split = languages[0]
        query = restore_cell(spans[:split])
        expected = "".join(span["glyphs"] for span in spans[split + 1:-1])
        if not query or any(record not in record_ids for record in expected.split(";") if record):
            raise ValueError(f"{key} has an empty query or invalid expected passage ID.")
        recovered.append((key, query, spans[split]["glyphs"], expected, spans[-1]["glyphs"]))
    return recovered


def emit(path, columns, rows):
    with path.open("w", encoding="utf-8", newline="") as out:
        csv.writer(out).writerows([columns, *rows])


def main():
    folder = ROOT / ".runtime" / "recovered"
    folder.mkdir(parents=True, exist_ok=True)
    kb, rtl = recover_kb(ROOT / "license_kb.pdf")
    practice = recover_practice(ROOT / "test_queries.pdf", {row[0] for row in kb})
    emit(folder / "license_kb.csv", FIELDS, kb)
    emit(folder / "test_queries.csv", PRACTICE_FIELDS, practice)
    dataset = parse_dataset((folder / "license_kb.csv").read_bytes())
    manifest = {
        "origin": "organizer PDF table drawing operations",
        "pdf_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                       for name in ("license_kb.pdf", "test_queries.pdf")},
        "recovered_kb_sha256": dataset.checksum,
        "passages": len(kb),
        "practice_queries": len(practice),
        "urdu_passage_glyph_runs": rtl,
        "validation_warnings": dataset.warnings,
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Recovered {len(kb)} passages and {len(practice)} practice queries.")
    print(f"Restored logical Urdu ordering for {len(rtl)} passages. Dataset {dataset.version}.")
    for warning in dataset.warnings:
        print(warning)


if __name__ == "__main__":
    main()
