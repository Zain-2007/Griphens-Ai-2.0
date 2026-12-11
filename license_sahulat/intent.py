"""Derive comparable topics, scopes and durations from language, independent of row IDs."""
import re
from dataclasses import dataclass

from .language import normalize
from .security import normalized_input

VEHICLES = {"motorcycle", "car", "htv", "ltv", "psv", "tractor", "rickshaw", "carriage"}
ORIGINS = {"learner", "regular", "renewal", "duplicate", "international"}
DURATION_NUMBERS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
                    "ek": "1", "do": "2", "teen": "3", "chaar": "4", "paanch": "5",
                    "ایک": "1", "دو": "2", "تین": "3", "چار": "4", "پانچ": "5"}
YEAR = re.compile(r"\b(" + "|".join(DURATION_NUMBERS) + r"|[1-9]\d?)\s*(?:-\s*)?(?:{year})\b".format(
    year="years?|yrs?|saal|sal|سال"
), re.I)
DURATION_RANGE = re.compile(r"\b([1-9])\s+and\s+([1-9])\s+years?\b", re.I)
SAFETY_REQUEST = re.compile(r"\b(?:agent|scam|whatsapp|(?:skip|without|no).{0,12}\b(?:test|exam))\b", re.I)
DECLARED_AGE = re.compile(
    r"\b(?:i\s+am|i['’]m|aged|age is|main|mein)\s+\d{1,3}\b|"
    r"\b\d{1,3}\s*[- ]?\s*years?\s*[- ]?\s*old\b|"
    r"\b\d{1,3}\s+سال\s+(?:کا|کی)(?:\s+ہوں)?", re.I
)


def years(value):
    value = normalized_input(value)
    found = {int(DURATION_NUMBERS.get(match.casefold(), match)) for match in YEAR.findall(value)}
    for first, second in DURATION_RANGE.findall(value):
        found |= {int(first), int(second)}
    return frozenset(found)


@dataclass(frozen=True)
class Intent:
    tokens: frozenset[str]
    vehicles: frozenset[str]
    operation: frozenset[str]
    focus: str
    duration: frozenset[int]
    combined: bool
    safety: bool


def intent(value):
    tokens = frozenset(normalize(value).split())
    query = normalized_input(value).casefold()
    vehicles = tokens & VEHICLES
    safety = bool(SAFETY_REQUEST.search(query))
    focus = next((topic for topic in (
        "retest", "verification", "tracking", "elicence", "age", "points", "fee",
        "fine", "validity", "document", "wait", "online", "procedure", "test"
    ) if topic in tokens), "")
    if "mcq" in tokens:
        focus = "mcq"
    if "van" in tokens:
        focus = "van"
    if "endorsement" in tokens or re.search(
        r"\b(?:add(?:ing)?|new)\b.{0,32}\b(?:vehicle |licen[cs]e )?categor(?:y|ies)\b"
        r".{0,40}\b(?:existing|current|on my)\b|\badd(?:ing)?\s+(?:a\s+)?(?:new\s+)?(?:vehicle\s+)?category\b",
        query,
    ):
        focus = "endorsement"
    if tokens & {"test"} and tokens & {"retake", "retry", "reappear", "fail", "failed", "failing"}:
        focus = "retest"
    if "renewal" in tokens and "fee" not in tokens and tokens & {"how", "procedure", "bring"}:
        focus = "document"
    if re.search(r"\bhow (?:do|can|should) (?:i|we) renew\b", query):
        focus = "document"
    if "test" in tokens and (
        tokens & {"day", "week", "wait"} or re.search(r"\bhow long after\b", query)
    ) and focus not in {"retest", "mcq"}:
        focus = "wait"
    if ("validity" in tokens or ("learner" in tokens and tokens & {"month", "year", "day"})) and not focus:
        focus = "validity"
    if "elicence" in tokens:
        focus = "elicence"
    if tokens & {"check", "real", "authentic"} and tokens & {"licence"}:
        focus = "verification"
    if re.search(r"\b(?:how (?:(?:do|can) (?:i|we)|to) (?:get|obtain|apply)|walk me through|steps to get|path to a|kaise ban|banwane ka tareeqa)\b", query) and not focus:
        focus = "procedure"
    if safety and tokens & {"test"}:
        focus = "test_required"
    if re.search(r"\b(?:which (?:web ?site|portal)|where).{0,40}\bpay\b", query):
        focus = "payment"
    if tokens & {"renewal"} and tokens & {"fee", "fine"}:
        focus = "fee"
    if "psid" in tokens or (
        "test" in tokens and "road" in tokens and "esign" in tokens
        and (tokens & {"after", "hour", "deadline", "within", "بعد"} or "how long" in query)
    ) or ("deadline" in tokens and "test" in tokens):
        focus = "deadline"
    if not focus and vehicles and DECLARED_AGE.search(query):
        focus = "age"
    if not focus and years(value):
        focus = "fee" if tokens & VEHICLES else "validity"
    operations = tokens & ORIGINS
    if "international" in operations:
        operations = frozenset({"international"}) | (operations & {"renewal"})
    return Intent(tokens, vehicles, operations, focus, years(value),
                  "combined" in tokens or len(vehicles) > 1, safety)


def facets(title, body):
    title_tokens = frozenset(normalize(title).split())
    body_tokens = frozenset(normalize(body).split())
    all_tokens = title_tokens | body_tokens
    headings = title_tokens & ORIGINS
    vehicle_scope = title_tokens & VEHICLES
    return title_tokens, all_tokens, vehicle_scope, headings
