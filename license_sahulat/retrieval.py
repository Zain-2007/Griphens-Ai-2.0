import re
from dataclasses import dataclass

import numpy as np
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer

from .conflicts import Conflicts
from .conversation import clarify, context_for, enrich, social
from .dataset import Record, region
from .embeddings import EmbeddingError, passage_matrix
from .intent import ORIGINS, VEHICLES, facets, intent, years
from .language import guess_language, normalize
from .security import REFUSAL, mask, prepare_query

CLARIFY = "Which licence type and vehicle category do you mean?"
SAFETY = "Avoid unverified payment links and offers from agents. Confirm through DLIMS or a licence centre."
METHODS = ("tfidf", "bm25", "semantic", "hybrid")
# Scores combine lexical evidence and, when present, semantic retrieval. They are ranking scores.
MIN_RELEVANCE = 0.33
LEXICAL_RRF_WEIGHT = 0.75
LICENCE_DOMAIN = {"licence", "learner", "driving", "permit", "dlims", "renewal", "regular",
                  "duplicate", "elicence", "verification", "tracking", "endorsement", "test",
                  "van", "points", "mcq", "fine", "certificate", "code"}
OTHER_SUBJECT = re.compile(r"\b(?:registration|insurance|fishing|passport|visa|loans?|tyres?|tires?)\b", re.I)
OTHER_TARGET = re.compile(r"\b(?:buy|buying|replace|replacement|fee for|insurance premium)\b", re.I)
TOPIC_TERMS = {
    "procedure": {"steps", "procedure", "apply", "path"},
    "verification": {"verification", "check", "authentic"},
    "payment": {"online", "pay", "payment", "website", "apply"},
    "wait": {"wait", "day", "week"},
    "tracking": {"tracking", "status"},
    "deadline": {"deadline", "within", "hour"},
}


@dataclass(frozen=True)
class Evidence:
    record: Record
    score: float | None


@dataclass(frozen=True)
class Answer:
    text: str
    status: str
    sources: tuple[Evidence, ...] = ()
    conflicts: tuple[Evidence, ...] = ()
    warning: str = ""
    version: str = ""
    topic: str = ""
    parts: tuple["Answer", ...] = ()
    suggestions: tuple[str, ...] = ()


def _order(scores):
    order = np.argsort(-scores, kind="stable")
    ranks = np.empty(len(scores), dtype=float)
    ranks[order] = np.arange(1, len(scores) + 1)
    return ranks


class Index:
    def __init__(self, dataset, worker=None, cache_path=None):
        self.dataset = dataset
        self.min_relevance = MIN_RELEVANCE
        self.records = dataset.records
        self.by_id = {r.id: r for r in self.records}
        self.titles = [normalize(r.title) for r in self.records]
        self.bodies = [normalize(r.text) for r in self.records]
        corpus = [f"{title} {title} {body}" for title, body in zip(self.titles, self.bodies)]
        self.facets = [facets(r.title, r.text) for r in self.records]
        self.durations = [years(r.title) or years(re.split(r"[.;]", r.text, maxsplit=1)[0])
                          for r in self.records]
        self.eligibility = [(r.quarantine, r.jurisdiction) for r in self.records]
        self.conflicts = Conflicts(self.records)
        word_boundary = r"(?u)\b\w+\b"
        self.word_vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, token_pattern=word_boundary)
        self.char_vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)
        corpus = [doc.strip() or "untitled" for doc in corpus]
        self.word_matrix = self.word_vectorizer.fit_transform(corpus)
        self.char_matrix = self.char_vectorizer.fit_transform(corpus)
        self.bm25 = BM25Okapi([doc.split() for doc in corpus])
        self.worker = worker
        self.semantic_matrix = None
        if worker is not None:
            passages = [mask(f"{record.title}\n{record.text}") for record in self.records]
            self.semantic_matrix = passage_matrix(worker, passages, cache_path)

    def method_scores(self, query, method):
        cleaned = normalize(query)
        word = (self.word_matrix @ self.word_vectorizer.transform([cleaned]).T).toarray().ravel()
        char = (self.char_matrix @ self.char_vectorizer.transform([cleaned]).T).toarray().ravel()
        lexical = 0.68 * word + 0.32 * char
        if method == "tfidf":
            return lexical, lexical, None
        bm25 = np.maximum(self.bm25.get_scores(cleaned.split()), 0)
        if method == "bm25":
            return bm25 / max(1, bm25.max()), lexical, None
        if method not in {"semantic", "hybrid"}:
            raise ValueError("Unsupported retrieval method.")
        if self.worker is None or self.semantic_matrix is None:
            raise EmbeddingError("Semantic search is not configured.")
        semantic = np.clip(self.semantic_matrix @ self.worker.query(mask(query)), -1, 1)
        if method == "semantic":
            return semantic, lexical, semantic
        # Reciprocal rank fusion combines rank positions on incomparable score scales.
        lexical_rank = _order(bm25 + char * 1.5)
        semantic_rank = _order(semantic)
        fusion = 21 * (LEXICAL_RRF_WEIGHT / (20 + lexical_rank)
                       + (1 - LEXICAL_RRF_WEIGHT) / (20 + semantic_rank))
        return fusion, lexical, semantic

    def _context(self, query, i):
        title, all_tokens, heading_vehicles, heading_operations = self.facets[i]
        mechanisms = {"renewal", "duplicate", "international"}
        if query.vehicles and heading_vehicles and query.vehicles.isdisjoint(heading_vehicles):
            return None
        if len(query.vehicles) == 1 and len(heading_vehicles) > 1 and query.focus in {"fee", "fine"}:
            return None
        if query.vehicles and query.focus == "fee" and query.vehicles.isdisjoint(all_tokens) and "learner" not in query.operation:
            return None
        if query.operation and heading_operations and query.operation.isdisjoint(heading_operations):
            return None
        if query.focus == "fee" and not query.operation and heading_operations & mechanisms:
            return None
        if query.focus == "fee" and "renewal" in query.operation and "renewal" not in all_tokens:
            return None
        if query.focus and mechanisms & query.operation and not mechanisms & query.operation <= all_tokens:
            if not (query.focus == "document" and "renewal" in query.operation and "renewal" in self.bodies[i]):
                return None

        focus = query.focus
        needed = TOPIC_TERMS.get(focus, {focus})
        topic_title = bool(title & needed)
        topic_body = bool(all_tokens & needed)
        bonus = min(0.11, 0.032 * len(query.tokens & title))
        if query.vehicles and query.vehicles <= heading_vehicles:
            bonus += 0.09
        if not query.vehicles and focus == "age" and heading_vehicles:
            bonus -= 0.14
        if query.combined and "combined" in all_tokens:
            bonus += 0.19
        if query.operation and query.operation <= heading_operations:
            bonus += 0.05

        strict = {"fee", "age", "retest", "document", "elicence", "verification",
                  "points", "van", "tracking", "mcq", "endorsement"}
        if focus in strict and not topic_body:
            if not (focus == "fee" and query.combined and "combined" in all_tokens):
                return None
        if focus == "validity" and "elicence" in query.tokens and "elicence" not in all_tokens:
            return None
        if focus == "document" and "renewal" in query.operation:
            if "document" not in title and not {"bring", "form", "photographs"} & all_tokens:
                return None
        if focus == "fee" and query.duration and not query.duration & self.durations[i]:
            return None
        if focus == "fee" and not query.duration and self.durations[i] and 1 not in self.durations[i]:
            bonus -= 0.14
        if focus == "wait" and ("test" not in all_tokens or not {"day", "week", "wait"} & all_tokens
                                or "retest" in all_tokens):
            if not ({"learner", "day"} <= all_tokens and {"regular"} <= all_tokens):
                return None
        if focus == "deadline":
            if "psid" in query.tokens and "psid" not in all_tokens:
                return None
            if not ({"deadline", "within", "hour", "stage", "window"} & all_tokens):
                return None
            if {"esign", "road"} <= query.tokens and not {"esign", "road"} <= all_tokens:
                return None
        if focus == "test_required":
            if not {"pass", "required", "must"} & all_tokens or "test" not in all_tokens:
                return None
            if not {"practical", "theory", "road", "sign"} & all_tokens:
                return None
            bonus += 0.06 * len({"practical", "theory", "road", "sign"} & all_tokens)
        if focus == "online" and not ({"online", "apply", "home", "portal"} & all_tokens):
            return None
        if focus == "procedure" and not topic_body and not {"steps", "pass", "apply"} & all_tokens:
            return None
        if focus == "procedure" and not query.operation and heading_operations & mechanisms:
            return None
        if focus == "payment" and not {"pay", "payment", "fee"} & all_tokens:
            if "dlims" not in all_tokens or not {"apply", "elicence"} & all_tokens:
                return None
        if focus == "payment" and not {"website", "apply", "online", "portal", "dlims"} & all_tokens:
            return None
        if focus == "fine" and "without" in query.tokens and "without" not in all_tokens:
            return None
        if focus == "fine" and "بغیر" in query.tokens and not {"without", "بغیر"} & all_tokens:
            return None
        if focus == "validity" and "validity" not in all_tokens and not {"year", "month", "day"} & all_tokens:
            return None
        if focus == "fee" and "validity" in title and not query.duration:
            bonus -= 0.06
        if focus == "procedure" and "procedure" in all_tokens and {"learner", "test"} <= all_tokens:
            bonus += 0.38
        if focus == "wait" and {"learner", "test"} <= all_tokens and {"day", "week"} & all_tokens:
            bonus += 0.20
        if focus == "verification" and "verification" in title:
            bonus += 0.09
            if "online" in title:
                bonus += 0.11
        if focus == "payment" and "dlims" in all_tokens:
            bonus += 0.16
        if query.combined and focus == "fee" and "combined" in title:
            bonus += 0.23
        if "tractor" in query.vehicles and query.tokens & {"agricultural", "commercial"}:
            selected = query.tokens & {"agricultural", "commercial"}
            if not selected & all_tokens or (title & {"agricultural", "commercial"} and not selected & title):
                return None
        return bonus + (0.10 if topic_title else 0.035 if topic_body else 0)

    def rank(self, query, *, safe=True, limit=None, method=None, include_historical=False):
        method = method or ("hybrid" if self.worker else "tfidf")
        scores, lexical, semantic = self.method_scores(query, method)
        if not safe:
            ranking = sorted(range(len(self.records)), key=lambda i: (-scores[i], self.records[i].id))
            return tuple(Evidence(self.records[i], float(scores[i])) for i in ranking[:limit])

        request = intent(query)
        language = guess_language(query)
        place = region(query)
        results = []
        for i, record in enumerate(self.records):
            quarantine, jurisdiction = self.eligibility[i]
            if quarantine or jurisdiction != place or record.authority == "Blog":
                continue
            if record.historical and not include_historical:
                continue
            context = self._context(request, i)
            if context is None:
                continue
            if semantic is None:
                strength = lexical[i] if method == "tfidf" else 0.55 * lexical[i] + 0.45 * scores[i]
            else:
                cosine = max(0.0, float(semantic[i]))
                factor = max(0.0, min(1, (cosine - 0.33) / 0.38))
                strength = factor * 0.74 if method == "semantic" else (0.55 * lexical[i] + 0.45 * factor) * 0.78 + 0.22 * scores[i]
            if lexical[i] < 0.065 and (semantic is None or semantic[i] < 0.53) and context < 0.20:
                continue
            score = float(strength + context)
            if record.language == language:
                score += 0.045
            if lexical[i] >= 0.1 and record.authority == "Official":
                score += 0.018
            if record.historical:
                score *= 0.81
            results.append(Evidence(record, min(1, score)))
        results.sort(key=lambda entry: (-entry.score, entry.record.id))
        return tuple(results[:limit])

    def answer(self, value, topic="", *, single=False):
        version = self.dataset.version
        clean, reason = prepare_query(value)
        if reason:
            return Answer(REFUSAL, reason, version=version)
        if reply := social(clean):
            return Answer(reply[1], reply[0], version=version)
        place = region(clean)
        if place in {"foreign", "sindh", "islamabad"}:
            return Answer(REFUSAL, "region", version=version)
        if not single:
            pieces = [part.strip() for part in re.split(
                r"[?؟;]\s*|\s+(?:and|aur)\s+(?=(?:how|when|what|where|can|will)\b)", clean, flags=re.I
            ) if part.strip()]
            if 1 < len(pieces) <= 3 and all(len(intent(part).tokens) >= 2 and intent(part).focus for part in pieces):
                replies = []
                for part in pieces:
                    response = self.answer(part, topic, single=True)
                    replies.append(response)
                    topic = response.topic or topic
                known = [reply for reply in replies if reply.sources]
                if not known:
                    return Answer(REFUSAL, "confidence", version=version)
                primary = [reply.sources[0] for reply in known]
                remaining = [evidence for reply in known for evidence in reply.sources[1:]]
                sources = tuple({item.record.id: item for item in primary + remaining}.values())
                conflicts = tuple({item.record.id: item for reply in known for item in reply.conflicts}.values())
                return Answer("\n\n".join(reply.text for reply in replies),
                              "answer" if len(known) == len(replies) else "partial",
                              sources, conflicts, version=version, topic=topic, parts=tuple(replies))
        request = intent(clean)
        if OTHER_SUBJECT.search(clean) and (
            not request.tokens & {"driving", "learner", "international", "dlims", "renewal", "regular"}
            or OTHER_TARGET.search(clean)
        ):
            return Answer(REFUSAL, "confidence", version=version)
        if len(request.tokens) <= 8:
            enriched = enrich(clean, request, topic)
            if enriched != clean:
                request = intent(enriched)
        else:
            enriched = clean
        if response := clarify(clean, request):
            return Answer(response[0], "clarify", version=version, topic=context_for(request),
                          suggestions=response[1])
        if request.focus == "age" and "age" not in request.tokens:
            enriched = f"{enriched} minimum age"
        if request.focus == "fee" and "tractor" in request.vehicles and not request.tokens & {"agricultural", "commercial"}:
            return Answer("Do you mean an agricultural tractor or a commercial tractor?", "clarify", version=version)
        if not request.focus and (not request.tokens & LICENCE_DOMAIN
                                  or request.tokens <= {"licence", "punjab", "driving"}):
            return Answer(REFUSAL, "confidence", version=version)
        warnings = SAFETY if request.safety or request.focus == "payment" else ""
        historical_query = bool(request.tokens & {"old", "historical", "previous", "formerly"})
        try:
            candidates = self.rank(enriched, limit=8, include_historical=historical_query)
        except EmbeddingError:
            candidates = self.rank(enriched, method="tfidf", limit=8, include_historical=historical_query)
        if not candidates or candidates[0].score < self.min_relevance:
            return Answer(REFUSAL, "confidence", warning=warnings, version=version)
        top = candidates[0]
        preferred, alternatives, conflict_topic = self.conflicts.for_answer(top.record, request)
        score_lookup = {entry.record.id: entry.score for entry in candidates}
        conflicts = tuple(Evidence(record, score_lookup.get(record.id)) for record in alternatives)
        if conflict_topic:
            descriptor = f"Preferred source: {preferred.id} ({preferred.authority}, {preferred.last_updated})."
            warnings = " ".join(part for part in (
                warnings, "The supplied passages report different values for this claim.",
                descriptor, "Confirm with DLIMS or a licence centre if the discrepancy affects your application."
            ) if part)
        combined = [Evidence(preferred, score_lookup.get(preferred.id))]
        excluded = {preferred.id, *(record.id for record in alternatives)}
        card_floor = self.min_relevance if request.focus == "wait" else max(
            self.min_relevance, top.score * 0.57
        )
        combined.extend(entry for entry in candidates if entry.record.id not in excluded
                        and entry.score >= card_floor)
        sources = tuple(combined[:3])
        evidence = (*sources, *conflicts)
        if any(self.by_id.get(entry.record.id) != entry.record or entry.record.quarantine
               or entry.record.jurisdiction != place for entry in evidence):
            return Answer(REFUSAL, "citation", version=version)
        return Answer(preferred.text, "answer", sources, conflicts, warning=warnings, version=version,
                      topic=context_for(request))
