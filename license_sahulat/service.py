import os
import sqlite3
from dotenv import load_dotenv

from .admin import Admin
from .dataset import ROOT, parse_dataset
from .embeddings import EmbeddingError, Worker
from .rate import RateLimiter
from .retrieval import Index
from .versions import Versions


class SearchService:
    def __init__(self, runtime=None):
        self.runtime = runtime or ROOT / ".runtime"
        load_dotenv(ROOT / ".env", interpolate=False)
        model = os.environ.get("GRIPHENS_MODEL", "gte")
        self.worker = Worker(model) if model in {"gte", "e5"} else None
        self.chat_limit = RateLimiter(per_session=12, total=48)
        self.versions = Versions(self.runtime, self.build)
        self.admin = Admin(self.versions)

    def build(self, raw, *, fallback=True):
        dataset = parse_dataset(raw)
        if self.worker is None:
            return Index(dataset)
        try:
            return Index(dataset, self.worker, self.runtime / "embeddings.sqlite")
        except (EmbeddingError, OSError, sqlite3.Error):
            if not fallback:
                raise
            return Index(dataset)
