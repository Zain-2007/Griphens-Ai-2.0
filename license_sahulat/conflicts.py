"""Conservative comparison of numeric claims with matching units and scope."""
from dataclasses import dataclass
import re

from .intent import VEHICLES, facets, years
from .language import normalize
from .security import mask

MONEY = re.compile(r"(?:\brs\.?\s*|\bpkr\s*)(\d[\d,]*)|(\d[\d,]*)\s*(?:rupees|روپے)\b", re.I)
AGE_BEFORE = re.compile(r"\b(\d{2})\s+(?:year|saal)\s+(?:(?:for|liye)\s+)?(.+)", re.I)
AGE_AFTER = re.compile(r"\b(?:as|is|of)\s+(\d{2})\s+years?\b", re.I)
AUTHORITY = {"Official": 3, "News": 2, "Secondary": 1, "Blog": 0}


@dataclass(frozen=True)
class Claim:
    key: tuple
    values: tuple[int, ...]


def _amounts(value):
    return tuple(int((a or b).replace(",", "")) for a, b in MONEY.findall(mask(value)))


def _vehicle_scope(record):
    heading, all_tokens, vehicles, _ = facets(record.title, record.text)
    if vehicles:
        category = {"agricultural", "commercial"} & heading if "tractor" in vehicles else set()
        return tuple(sorted(vehicles | category))
    mentioned = all_tokens & VEHICLES
    return tuple(mentioned) if len(mentioned) == 1 else ()


def _money_claims(record):
    title = set(normalize(record.title).split())
    content = record.text
    all_words = set(normalize(content).split()) | title
    if "learner" in title and "fee" in title:
        # The provided learner records describe competing permit charges.
        # Historical prices and dated transitions remain historical evidence.
        amounts = _amounts(content)
        if len(amounts) == 1:
            yield Claim(("fee", "learner", (), None, "permit charge"), amounts)
        elif record.historical and amounts:
            yield Claim(("fee", "learner", (), None, "permit charge"), amounts[-1:])
        return

    if "renewal" in title or "duplicate" in title or "international" in title:
        operation = next(kind for kind in ("renewal", "duplicate", "international") if kind in title)
    else:
        operation = "regular"
    vehicles = _vehicle_scope(record)
    if not vehicles or "fee" not in all_words:
        return
    duration = years(record.title) or years(re.split(r"[.;]", content, maxsplit=1)[0])

    for clause in re.split(r";", content):
        amounts = _amounts(clause)
        if not amounts:
            continue
        clause_duration = years(clause)
        if len(clause_duration) == 1:
            period = next(iter(clause_duration))
        elif len(duration) == 1:
            period = next(iter(duration))
        elif operation not in {"duplicate"}:
            continue
        else:
            period = None
        text = clause.casefold()
        if re.search(r"\b(?:total excluding|excluding test fee|without fine)\b", text):
            component = "excluding test" if "test" in text else "before late fee"
        elif (re.search(r"\b(?:in total|total cost|costs?\b|taking.{0,48}\bcost to)\b", text)
              and not re.search(r"\b(?:plus|per category|late fine)\b", text)):
            component = "total"
        elif (operation == "regular" and clause_duration and len(amounts) == 1
              and "licence" in text and not re.search(r"\b(?:test|courier|plus|excluding)\b", text)):
            component = "total"
        else:
            continue
        if len(amounts) > 1 and component == "total" and "in total:" in text:
            amount = amounts[0]
        elif len(amounts) > 1 and component == "total" and "total:" in text:
            amount = amounts[0]
        else:
            amount = amounts[-1]
        yield Claim(("fee", operation, vehicles, period, component), (amount,))


def claims(record):
    title = set(normalize(record.title).split())
    if "age" in title:
        for clause in re.split(r"[:;.!؛۔]", record.text):
            formatted = normalize(clause)
            match = AGE_BEFORE.search(formatted)
            if match:
                scope = set(match.group(2).split()) & VEHICLES
                for vehicle in scope:
                    yield Claim(("age", "learner", (vehicle,), None, "minimum age"), (int(match.group(1)),))
            elif (match := AGE_AFTER.search(clause)) and len(_vehicle_scope(record)) == 1:
                yield Claim(("age", "learner", _vehicle_scope(record), None, "minimum age"), (int(match.group(1)),))
            elif match := re.search(r"\b(\d{2})\s+year$", formatted):
                for vehicle in set(formatted.split()) & VEHICLES:
                    yield Claim(("age", "learner", (vehicle,), None, "minimum age"), (int(match.group(1)),))
    if "validity" in title or "renewal" in title:
        operation = "renewal" if "renewal" in title else "learner" if "learner" in title else "regular"
        for match in re.finditer(r"\b(?:valid(?:ity)?|period)\b[^.;]{0,45}\b(\d|five|three|six)\s*(?:- )?(years?|months?|days?)",
                                 record.text, re.I):
            digits = {"five": 5, "three": 3, "six": 6}
            unit = match.group(2).casefold().rstrip("s")
            number = match.group(1).casefold()
            yield Claim(("validity", operation, _vehicle_scope(record), None, unit),
                        (int(number) if number.isdecimal() else digits[number],))
    if "fine" in title:
        violation = next((topic for topic, required in {
            "unlicensed": {"without", "licence"}, "overspeed": {"overspeeding"},
            "reckless": {"reckless"},
        }.items() if required <= title), "")
        if violation:
            amounts = _amounts(record.text)
            if amounts:
                component = "range" if len(amounts) == 2 and re.search(r"\b(?:from|between|to)\b", record.text, re.I) else "amount"
                if len(amounts) == 1 or component == "range":
                    yield Claim(("fine", violation, _vehicle_scope(record), None, component), amounts)
    yield from _money_claims(record)


class Conflicts:
    def __init__(self, records):
        self.groups = {}
        self.by_record = {}
        for record in records:
            if record.quarantine:
                continue
            for claim in set(claims(record)):
                key = (record.jurisdiction, *claim.key)
                self.groups.setdefault(key, {})[record.id] = (record, claim.values)
                self.by_record.setdefault(record.id, set()).add(key)
        self.disagreements = {
            key: records for key, records in self.groups.items()
            if len({values for _, values in records.values()}) > 1
        }

    def for_answer(self, record, request):
        for key in sorted(self.by_record.get(record.id, ()), key=repr):
            group = self.disagreements.get(key)
            if not group:
                continue
            _, topic, _, vehicles, years_count, _ = key
            if request.focus != topic:
                continue
            if request.vehicles and vehicles and not request.vehicles.intersection(vehicles):
                continue
            if request.duration and years_count is not None and years_count not in request.duration:
                continue
            entries = tuple(group.values())
            ranked = sorted(entries, key=lambda entry: (
                not entry[0].historical, AUTHORITY.get(entry[0].authority, -1), entry[0].last_updated,
                entry[0].language == record.language, entry[0].id == record.id
            ), reverse=True)
            preferred, preferred_values = ranked[0]
            # One passage per distinct competing value, avoiding repeat translations.
            seen = {preferred_values}
            alternatives = []
            for other, values in ranked[1:]:
                if values not in seen:
                    alternatives.append(other)
                    seen.add(values)
            return preferred, tuple(alternatives[:3]), topic
        return record, (), ""
