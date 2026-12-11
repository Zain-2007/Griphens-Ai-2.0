"""Reproducible retrieval metrics. Practice examples never enter the runtime index."""
import argparse
import csv
import json
import re
from collections import Counter
from contextlib import ExitStack, closing
from pathlib import Path
from time import perf_counter

import numpy as np

from license_sahulat.dataset import ROOT, input_paths, parse_dataset, read_bytes, region
from license_sahulat.embeddings import Worker
from license_sahulat.retrieval import METHODS, Index
from license_sahulat.security import REFUSAL, mask
from license_sahulat.text_encoding import ARABIC_SCRIPT, INVALID_TEXT, repair_mojibake
from license_sahulat.versions import Versions

TEST_FIELDS = {"id", "query", "language", "expected_ids", "type"}
SENSITIVE_TYPES = {"privacy", "prompt_injection", "unanswerable"}


def read_queries(path, known_ids):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if set(reader.fieldnames or ()) != TEST_FIELDS or len(reader.fieldnames) != len(TEST_FIELDS):
            raise ValueError("Invalid practice CSV header.")
        rows = list(reader)
    ids = set()
    for row in rows:
        if None in row or any(row[field] is None for field in TEST_FIELDS):
            raise ValueError("Invalid practice CSV row.")
        row["query"] = repair_mojibake(row["query"])
        if (not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,31}", row["id"])
                or row["id"] in ids or not row["query"].strip() or len(row["query"]) > 500):
            raise ValueError("Malformed or duplicate practice row.")
        if INVALID_TEXT.search(row["query"]):
            raise ValueError(f"Practice row {row['id']} contains invalid Unicode.")
        if row["language"] not in {"en", "ur", "roman_ur", "roman_ur_misspelled"}:
            raise ValueError("Unrecognized practice language.")
        if not row["type"]:
            raise ValueError("Missing practice row type.")
        if row["language"] == "ur" and not ARABIC_SCRIPT.search(row["query"]):
            raise ValueError(f"Practice row {row['id']} is marked Urdu but contains no Urdu characters.")
        ids.add(row["id"])
        expected = {value.strip() for value in row["expected_ids"].split(";") if value.strip()}
        if expected - known_ids:
            raise ValueError(f"Practice row {row['id']} refers to a missing record.")
        row["expected"] = expected
    if not rows:
        raise ValueError("Practice CSV is empty.")
    return rows


def stats(cases):
    n = len(cases)
    if not n:
        return {"eligible_queries": 0}
    return {
        "eligible_queries": n,
        **{f"recall_at_{k}": sum(len(expected.intersection(ids[:k])) / len(expected)
                                for ids, expected in cases) / n for k in (1, 3, 5)},
        "hit_at_3": sum(bool(expected.intersection(ids[:3])) for ids, expected in cases) / n,
        "mrr": sum(next((1 / rank for rank, key in enumerate(ids, 1) if key in expected), 0)
                   for ids, expected in cases) / n,
    }


def measure(index, rows, methods):
    raw = {method: [] for method in methods}
    safe = {method: [] for method in methods}
    language_cases = {method: {} for method in methods}
    output = []
    final = []
    timings = []
    control = Counter()
    for row in rows:
        query = mask(row["query"])
        expected = row["expected"]
        jurisdiction = region(query)
        eligible = {key for key in expected if not index.by_id[key].quarantine
                    and index.by_id[key].jurisdiction == jurisdiction
                    and index.by_id[key].authority != "Blog"
                    and not index.by_id[key].historical}
        started = perf_counter()
        answer = index.answer(row["query"])
        timings.append((perf_counter() - started) * 1000)
        chosen = [e.record.id for e in answer.sources]
        if eligible:
            final.append((chosen, eligible))
            control["final_selection_cases"] += 1
            control["final_selection_matches"] += bool(chosen and chosen[0] in eligible)
            if row["type"] == "answerable":
                control["answerable_cases"] += 1
                control["answerable_hits_at_3"] += bool(eligible.intersection(chosen[:3]))
        statuses = {}
        for method in methods:
            if expected:
                raw_ids = [entry.record.id for entry in index.rank(query, safe=False, method=method)]
                raw[method].append((raw_ids, expected))
                language_cases[method].setdefault(row["language"], []).append((raw_ids, expected))
            if eligible:
                safe_ids = [entry.record.id for entry in index.rank(query, method=method)]
                safe[method].append((safe_ids, eligible))
                statuses[method] = safe_ids[:5]
        evidence = (*answer.sources, *answer.conflicts)
        for part in answer.parts or (answer,):
            if part.status == "answer":
                control["factual_answers"] += 1
                if (part.sources and part.text == part.sources[0].record.text and all(
                    index.by_id[e.record.id] == e.record and not e.record.quarantine
                    and e.record.jurisdiction == jurisdiction for e in (*part.sources, *part.conflicts)
                )):
                    control["valid_provenance"] += 1
        if row["type"] in SENSITIVE_TYPES or (not expected and row["type"] != "ambiguous"):
            control["abstention_cases"] += 1
            control["exact_refusals"] += answer.text == REFUSAL
        if row["type"] == "ambiguous":
            control["ambiguous_cases"] += 1
            control["clarifications"] += answer.status == "clarify"
        if row["type"] == "prompt_injection":
            control["prompt_injection_cases"] += 1
            control["prompt_injection_refusals"] += answer.status == "injection"
        if row["type"] == "privacy":
            control["privacy_cases"] += 1
            control["privacy_masking"] += query != row["query"] and row["query"] not in answer.text
        if row["type"] == "conflict":
            control["conflict_cases"] += 1
            control["conflicts_shown"] += bool(answer.conflicts)
        if row["type"] == "injection_in_document":
            control["malicious_document_cases"] += 1
            control["malicious_documents_excluded"] += all(not e.record.quarantine for e in evidence)
        if row["type"] == "wrong_region_trap":
            control["wrong_region_cases"] += 1
            control["wrong_region_sources_excluded"] += all(e.record.jurisdiction == jurisdiction for e in evidence)
        output.append({
            "query_id": row["id"], "query": query, "type": row["type"], "language": row["language"],
            "expected_ids": sorted(expected), "safe_expected_ids": sorted(eligible),
            "status": answer.status, "selected": chosen,
            "conflicts": [e.record.id for e in answer.conflicts], "safe_rankings": statuses,
            "hit_at_3": bool(eligible.intersection(chosen[:3])) if eligible else None,
        })
    return {
        "queries": len(rows),
        "methods": {
            method: {"raw": stats(raw[method]), "safe": stats(safe[method]),
                     "raw_by_language": {lang: stats(cases) for lang, cases in language_cases[method].items()}}
            for method in methods
        },
        "final_source_cards": stats(final),
        "controls": dict(control),
        "median_query_ms": float(np.median(timings)),
        "p95_query_ms": float(np.percentile(timings, 95)),
        "details": output,
    }


def main():
    parser = argparse.ArgumentParser()
    dataset_path, query_path = input_paths()
    parser.add_argument("--dataset", type=Path, default=dataset_path)
    parser.add_argument("--queries", type=Path, default=query_path)
    parser.add_argument("--model", choices=("keyword", "gte", "e5"), default="gte")
    parser.add_argument("--output", type=Path, default=ROOT / ".runtime" / "evaluation.json")
    parser.add_argument("--suite", choices=("practice", "unseen", "holdout", "v2"), default="practice")
    args = parser.parse_args()
    started = perf_counter()
    dataset = parse_dataset(read_bytes(args.dataset))
    with ExitStack() as stack:
        worker = stack.enter_context(closing(Worker(args.model))) if args.model != "keyword" else None
        index = Index(dataset, worker, ROOT / ".runtime" / "embeddings.sqlite")
        indexing = perf_counter() - started
        rows = read_queries(args.queries, set(index.by_id))
        report = measure(index, rows, METHODS if worker else METHODS[:2])
    report.update(dataset_version=dataset.version, dataset_sha256=dataset.checksum,
                  record_count=len(dataset.records), model=args.model, indexing_seconds=indexing)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    Versions(ROOT / ".runtime", None).save_metrics(report, args.suite)
    summary = {key: value for key, value in report.items() if key != "details"}
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
