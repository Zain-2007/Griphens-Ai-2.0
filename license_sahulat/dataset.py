import csv
import hashlib
import io
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .security import authority, quarantine, url_host

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("id", "title", "text", "source_url", "last_updated", "language")
UPLOAD_LIMIT = 2 * 1024 * 1024
ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}")
REGIONS = {
    "foreign": r"\b(?:punjab[ ,]+india|indian punjab|india|dubai|uae|saudi(?: arabia)?|united kingdom|canada)\b|دبئی|بھارت",
    "islamabad": r"\b(?:islamabad|islamabadtrafficpolice|ict police)\b|اسلام آباد",
    "sindh": r"\b(?:sindh|karachi)\b|سندھ|کراچی",
    "ring road": r"\b(?:lahore )?ring road\b|رنگ روڈ",
    "murree": r"\bmurree\b|مری",
}


def region(value):
    for name, pattern in REGIONS.items():
        if re.search(pattern, value, re.I):
            return name
    return "punjab"


class DatasetError(ValueError):
    pass


@dataclass(frozen=True)
class Record:
    id: str
    title: str
    text: str
    source_url: str
    last_updated: str
    language: str

    @property
    def content_hash(self):
        return hashlib.sha256(
            json.dumps([getattr(self, f) for f in FIELDS], ensure_ascii=False).encode()
        ).hexdigest()

    @property
    def authority(self):
        return authority(self.source_url)

    @property
    def quarantine(self):
        return quarantine(self.title, self.text, self.source_url)

    @property
    def jurisdiction(self):
        place = region(f"{self.title} {url_host(self.source_url)}")
        return region(self.text) if place == "punjab" else place

    @property
    def historical(self):
        return bool(re.search(r"\b(?:old (?:notice|news|fee)|historical|previous fee|before the new)\b",
                              f"{self.title} {self.text}", re.I))


@dataclass(frozen=True)
class Dataset:
    records: tuple[Record, ...]
    checksum: str
    encoding: str
    warnings: tuple[str, ...]

    @property
    def version(self):
        return self.checksum[:12]


def read_bytes(path):
    with Path(path).open("rb") as handle:
        return handle.read(UPLOAD_LIMIT + 1)


def input_paths():
    original = ROOT / "license_kb.csv"
    original_practice = ROOT / "test_queries.csv"
    recovered = ROOT / ".runtime" / "recovered"
    return (
        original if original.is_file() else recovered / original.name,
        original_practice if original_practice.is_file() else recovered / original_practice.name,
    )


def parse_dataset(raw):
    if not raw or len(raw) > UPLOAD_LIMIT:
        raise DatasetError("CSV must be between 1 byte and 2 MiB.")
    try:
        decoded = raw.decode("utf-8-sig")
    except UnicodeDecodeError as err:
        raise DatasetError("CSV must use valid UTF-8.") from err
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffd]", decoded):
        raise DatasetError("CSV contains invalid control or replacement characters.")
    reader = csv.DictReader(io.StringIO(decoded, newline=""), strict=True)
    records = []
    ids = set()
    try:
        if len(reader.fieldnames or ()) != len(FIELDS) or set(reader.fieldnames or ()) != set(FIELDS):
            raise DatasetError("CSV header must contain the six required fields exactly once.")
        for number, row in enumerate(reader, 2):
            if None in row or any(not row[f] or not row[f].strip() for f in FIELDS):
                raise DatasetError(f"Row {number} has missing or extra fields.")
            if not ID.fullmatch(row["id"]) or row["id"].casefold() in ids:
                raise DatasetError(f"Row {number} has an invalid or duplicate ID.")
            try:
                if date.fromisoformat(row["last_updated"]).isoformat() != row["last_updated"]:
                    raise ValueError()
            except ValueError as err:
                raise DatasetError(f"Row {number} has an invalid ISO date.") from err
            if row["language"] not in {"en", "ur", "roman_ur"}:
                raise DatasetError(f"Row {number} has an unsupported language code.")
            if len(row["title"]) > 300 or len(row["text"]) > 12_000 or len(row["source_url"]) > 2000:
                raise DatasetError(f"Row {number} exceeds field length limits.")
            record = Record(**row)
            records.append(record)
            ids.add(record.id.casefold())
    except csv.Error as err:
        raise DatasetError(f"Malformed CSV near line {reader.line_num}.") from err
    if not records:
        raise DatasetError("CSV must contain at least one passage.")
    warnings = []
    duplicate_texts = sum(v - 1 for v in Counter(r.text for r in records).values())
    invalid_links = sum(not url_host(r.source_url) for r in records)
    if duplicate_texts:
        warnings.append(f"{duplicate_texts} duplicate passage texts.")
    if invalid_links:
        warnings.append(f"{invalid_links} invalid source URLs. Affected rows are quarantined.")
    if any(r.language == "ur" and not re.search(r"[\u0600-\u06ff\ufb50-\ufdff\ufe70-\ufeff]", r.text) for r in records):
        warnings.append("At least one Urdu-tagged passage contains no Urdu characters.")
    encoding = "UTF-8 with BOM" if raw.startswith(b"\xef\xbb\xbf") else "UTF-8"
    return Dataset(tuple(records), hashlib.sha256(raw).hexdigest(), encoding, tuple(warnings))


def csv_bytes(records):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(FIELDS)
    writer.writerows([getattr(record, name) for name in FIELDS] for record in records)
    return buffer.getvalue().encode("utf-8")
