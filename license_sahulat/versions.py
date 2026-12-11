"""Atomic version changes for an immutable in-memory retrieval snapshot."""
import hashlib
import os
import re
import sqlite3
import tempfile
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .dataset import DatasetError, parse_dataset, read_bytes


@dataclass(frozen=True)
class Version:
    checksum: str
    origin: str
    recorded_at: str
    records: int


def compare(parent, candidate):
    previous = {record.id: record.content_hash for record in parent.records}
    new = {record.id: record.content_hash for record in candidate.records}
    return {
        "added": sorted(new.keys() - previous.keys()),
        "modified": sorted(key for key in new.keys() & previous.keys() if new[key] != previous[key]),
        "removed": sorted(previous.keys() - new.keys()),
    }


class Versions:
    def __init__(self, directory, build):
        self.path = Path(directory)
        self.path.mkdir(parents=True, exist_ok=True)
        self.directory = self.path / "datasets"
        self.directory.mkdir(exist_ok=True)
        self.database = self.path / "project.sqlite"
        self.build = build
        self.writer = threading.Lock()
        self._index = None
        with self._connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS versions (
                    checksum TEXT PRIMARY KEY, origin TEXT NOT NULL, records INTEGER NOT NULL,
                    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE IF NOT EXISTS active (slot INTEGER PRIMARY KEY CHECK(slot=1), checksum TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS audit (
                    sequence INTEGER PRIMARY KEY, occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    action TEXT NOT NULL, version TEXT, added INTEGER, modified INTEGER, removed INTEGER);
                CREATE TABLE IF NOT EXISTS events (
                    category TEXT PRIMARY KEY, count INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS metrics (
                    checksum TEXT NOT NULL, suite TEXT NOT NULL, model TEXT NOT NULL,
                    method TEXT NOT NULL, scope TEXT NOT NULL, recall3 REAL, recall5 REAL, mrr REAL,
                    PRIMARY KEY(checksum,suite,model,method,scope));
                """
            )

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.database, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    def _file(self, checksum):
        if not re.fullmatch(r"[0-9a-f]{64}", checksum):
            raise DatasetError("Unknown dataset version.")
        return self.directory / f"{checksum}.csv"

    def _read(self, checksum):
        raw = read_bytes(self._file(checksum))
        if hashlib.sha256(raw).hexdigest() != checksum:
            raise DatasetError("The saved dataset checksum does not match.")
        return raw

    def _save(self, raw, checksum):
        target = self._file(checksum)
        if target.is_file() and hashlib.sha256(read_bytes(target)).hexdigest() == checksum:
            return
        with tempfile.NamedTemporaryFile(mode="wb", dir=self.directory, prefix="staging-", delete=False) as staged:
            staged.write(raw)
            staged.flush()
            os.fsync(staged.fileno())
            temporary = Path(staged.name)
        try:
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)

    def current(self, initial_path):
        if self._index is not None:
            return self._index
        with self.writer:
            if self._index is not None:
                return self._index
            with self._connect() as db:
                active = db.execute("SELECT checksum FROM active WHERE slot = 1").fetchone()
            if active:
                self._index = self.build(self._read(active[0]), fallback=True)
            else:
                raw = read_bytes(initial_path)
                index = self.build(raw, fallback=True)
                self._activate(raw, index, "Organizer original", "initialize")
            return self._index

    def _activate(self, raw, index, origin, action):
        checksum = index.dataset.checksum
        changes = compare(self._index.dataset, index.dataset) if self._index else {
            "added": [r.id for r in index.records], "modified": [], "removed": [],
        }
        self._save(raw, checksum)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            active = db.execute("SELECT checksum FROM active WHERE slot=1").fetchone()
            if active and (self._index is None or active[0] != self._index.dataset.checksum):
                raise DatasetError("The active version changed in another process. Reload and retry.")
            db.execute("INSERT OR IGNORE INTO versions(checksum,origin,records) VALUES (?,?,?)",
                       (checksum, origin, len(index.records)))
            db.execute("INSERT OR REPLACE INTO active VALUES (1,?)", (checksum,))
            db.execute("INSERT INTO audit(action,version,added,modified,removed) VALUES (?,?,?,?,?)",
                       (action, checksum, len(changes["added"]), len(changes["modified"]), len(changes["removed"])))
        # Readers hold immutable snapshots. Existing requests finish on the previous version.
        self._index = index
        return changes

    def preview(self, raw):
        candidate = parse_dataset(raw)
        return candidate, compare(self._index.dataset, candidate)

    def replace(self, raw, expected, *, origin="Organizer CSV", action="replace"):
        with self.writer:
            self._require_expected(expected)
            candidate = parse_dataset(raw)
            if not any(not record.quarantine and record.jurisdiction == "punjab"
                       for record in candidate.records):
                raise DatasetError("Dataset must contain usable Punjab evidence.")
            index = self.build(raw, fallback=False)
            return self._activate(raw, index, origin, action)

    def rollback(self, checksum, expected):
        with self.writer:
            self._require_expected(expected)
            self._file(checksum)
            with self._connect() as db:
                if not db.execute("SELECT 1 FROM versions WHERE checksum = ?", (checksum,)).fetchone():
                    raise DatasetError("Unknown dataset version.")
            raw = self._read(checksum)
            index = self.build(raw, fallback=False)
            return self._activate(raw, index, "Previous version", "rollback")

    def reindex(self, expected):
        with self.writer:
            self._require_expected(expected)
            raw = self._read(expected)
            index = self.build(raw, fallback=False)
            self._activate(raw, index, "Active snapshot", "reindex")

    def _require_expected(self, expected):
        if self._index is None or self._index.dataset.checksum != expected:
            raise DatasetError("The dataset changed. Review the current version and retry.")

    def history(self):
        with self._connect() as db:
            rows = db.execute("SELECT checksum,origin,recorded_at,records FROM versions ORDER BY rowid DESC")
            return [Version(*row) for row in rows]

    def audit(self):
        with self._connect() as db:
            return db.execute(
                "SELECT occurred_at,action,substr(version,1,12),added,modified,removed "
                "FROM audit ORDER BY sequence DESC LIMIT 30"
            ).fetchall()

    def event(self, category):
        if category not in {"login_denied", "login_limited", "chat_limited", "input_declined",
                            "login_success", "logout", "update_failed"}:
            raise ValueError("Unknown event category.")
        with self._connect() as db:
            db.execute("INSERT INTO events(category,count) VALUES (?,1) "
                       "ON CONFLICT(category) DO UPDATE SET count=count+1", (category,))

    def events(self):
        with self._connect() as db:
            return dict(db.execute("SELECT category,count FROM events ORDER BY category"))

    def save_metrics(self, report, suite):
        with self._connect() as db:
            for method, methods in report["methods"].items():
                for scope in ("raw", "safe"):
                    scores = methods[scope]
                    db.execute("INSERT OR REPLACE INTO metrics VALUES (?,?,?,?,?,?,?,?)", (
                        report["dataset_sha256"], suite, report["model"], method, scope,
                        scores.get("recall_at_3"), scores.get("recall_at_5"), scores.get("mrr"),
                    ))

    def metrics(self, checksum):
        fields = ("Suite", "Model", "Method", "Scope", "Recall@3", "Recall@5", "MRR")
        with self._connect() as db:
            rows = db.execute("SELECT suite,model,method,scope,recall3,recall5,mrr "
                              "FROM metrics WHERE checksum = ? ORDER BY suite,method,scope", (checksum,))
            return [dict(zip(fields, row)) for row in rows]
