import re
from dataclasses import dataclass

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from .dataset import Record, region
from .language import guess_language, normalize
from .security import REFUSAL, prepare_query

VEHICLES = {"motorcycle", "car", "htv", "ltv", "psv", "tractor", "rickshaw"}
ORIGINS = {"learner", "regular", "renewal", "duplicate", "international"}
CLARIFY = "Which licence type and vehicle category do you mean?"
SAFETY = "Avoid unverified payment links and offers from agents. Confirm through DLIMS or a licence centre."


@dataclass(frozen=True)
class Evidence:
    record: Record
    score: float


@dataclass(frozen=True)
class Answer:
    text: str
    status: str
    sources: tuple[Evidence, ...] = ()
    conflicts: tuple[Evidence, ...] = ()
    warning: str = ""
    version: str = ""
    topic: str = ""


class Index:
    def __init__(self, dataset):
        self.dataset = dataset
        self.records = dataset.records
        self.by_id = {r.id: r for r in self.records}
        self.titles = [normalize(r.title) for r in self.records]
        self.bodies = [normalize(r.text) for r in self.records]
        corpus = [f"{title} {title} {body}" for title, body in zip(self.titles, self.bodies)]
        self.words = [set(doc.split()) for doc in corpus]
        self.word_vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"(?u)\b\w+\b")
        self.char_vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)
        corpus = [doc or "?" for doc in corpus]
        word_corpus = [doc if doc != "?" else "untitled" for doc in corpus]
        self.word_matrix = self.word_vectorizer.fit_transform(word_corpus)
        self.char_matrix = self.char_vectorizer.fit_transform(corpus)
        self.eligibility = [(r.quarantine, r.jurisdiction) for r in self.records]

    def scores(self, query):
        cleaned = normalize(query)
        word = (self.word_matrix @ self.word_vectorizer.transform([cleaned]).T).toarray().ravel()
        char = (self.char_matrix @ self.char_vectorizer.transform([cleaned]).T).toarray().ravel()
        return 0.68 * word + 0.32 * char

    def rank(self, query, *, safe=True, limit=None):
        scores = self.scores(query)
        tokens = set(normalize(query).split())
        language = guess_language(query)
        place = region(query)
        query_vehicles = tokens & VEHICLES
        query_operations = tokens & ORIGINS
        results = []
        for i, (record, score) in enumerate(zip(self.records, scores)):
            if safe:
                quarantine, jurisdiction = self.eligibility[i]
                if quarantine or jurisdiction != place:
                    continue
                title = set(self.titles[i].split())
                title_vehicles = title & VEHICLES
                competing_ops = (title & ORIGINS) - query_operations
                if query_vehicles and title_vehicles and query_vehicles.isdisjoint(title_vehicles):
                    continue
                if query_operations and competing_ops and not title.intersection(query_operations):
                    continue
                if "retest" in tokens and "retest" not in self.words[i]:
                    continue
                if "fee" in tokens and "fee" not in self.words[i]:
                    continue
                overlap = tokens & title
                score += min(0.09, 0.03 * len(overlap))
                if score > 0.1 and record.language == language:
                    score += 0.025
                if record.historical and not tokens.intersection({"old", "previous", "historical"}):
                    score *= 0.8
            results.append(Evidence(record, float(min(1, score))))
        results.sort(key=lambda entry: (-entry.score, entry.record.id))
        return tuple(results[:limit])

    def answer(self, value, topic=""):
        version = self.dataset.version
        clean, reason = prepare_query(value)
        if reason:
            return Answer(REFUSAL, reason, version=version)
        place = region(clean)
        if place in {"foreign", "sindh", "islamabad"}:
            return Answer(REFUSAL, "region", version=version)
        tokens = set(normalize(clean).split())
        if len(tokens) <= 5 and not tokens & (VEHICLES | ORIGINS) and topic and re.search(
            r"\b(?:and|what about|aur|its|also)\b|اور", clean, re.I
        ):
            clean = f"{clean} {topic}"
            tokens = set(normalize(clean).split())
        if "fee" in tokens and not tokens & (VEHICLES | {"learner"}):
            return Answer(CLARIFY, "clarify", version=version)
        if not tokens or tokens <= {"licence", "punjab"}:
            return Answer(REFUSAL, "confidence", version=version)
        is_scam = bool(re.search(r"\b(?:agent|scam|whatsapp|skip.{0,12}test|no test)\b", clean, re.I))
        candidates = self.rank(clean, limit=8)
        if not candidates or candidates[0].score < 0.18:
            return Answer(REFUSAL, "confidence", warning=SAFETY if is_scam else "", version=version)
        top = candidates[0]
        # The active immutable snapshot owns the exact text and citation.
        preferred = self.by_id.get(top.record.id)
        if preferred != top.record or preferred.quarantine or preferred.jurisdiction != place:
            return Answer(REFUSAL, "citation", version=version)
        sources = tuple(entry for entry in candidates[:3] if entry.score >= max(0.14, top.score * 0.57))
        return Answer(preferred.text, "answer", sources, warning=SAFETY if is_scam else "",
                      version=version, topic=" ".join(sorted(tokens & (VEHICLES | ORIGINS))))
