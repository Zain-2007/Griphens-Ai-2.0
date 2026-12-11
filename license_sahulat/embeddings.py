import atexit
import hashlib
import json
import os
import queue
import sqlite3
# The worker runs a fixed executable with allowlisted arguments and no shell.
import subprocess  # nosec B404
import threading
from collections import OrderedDict

import numpy as np

from .dataset import ROOT
from .model_config import MAX_BATCH, MAX_ITEM, MODELS


class EmbeddingError(RuntimeError):
    pass


class Worker:
    def __init__(self, name):
        if name not in MODELS:
            raise ValueError("Unsupported embedding model.")
        self.name = name
        self.dimension = MODELS[name][2]
        self.process = None
        self.lock = threading.Lock()
        self.cache_lock = threading.Lock()
        self.query_cache = OrderedDict()
        atexit.register(self.close)

    def close(self):
        process = self.process
        self.process = None
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=5)
            process.stdin.close()
            process.stdout.close()

    def _receive(self, timeout):
        try:
            reply = self.mailbox.get(timeout=timeout)
            if not reply or "error" in reply:
                raise EmbeddingError("The local embedding worker could not encode the request.")
            return reply
        except queue.Empty as exc:
            raise EmbeddingError("The local embedding worker timed out.") from exc

    def _start(self):
        executable = ROOT / ".venv-gte" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not executable.is_file():
            raise EmbeddingError("The embedding virtual environment is unavailable.")
        # These arguments are fixed application paths and an allowlisted model key.
        self.process = subprocess.Popen(  # nosec B603
            [str(executable), "-m", "license_sahulat.embedding_worker", self.name],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", cwd=ROOT,
        )
        mailbox = queue.Queue(maxsize=2)
        self.mailbox = mailbox
        output = self.process.stdout

        def drain():
            try:
                for line in output:
                    try:
                        mailbox.put_nowait(json.loads(line))
                    except (ValueError, queue.Full):
                        break
            finally:
                try:
                    mailbox.put_nowait(None)
                except queue.Full:
                    pass

        threading.Thread(target=drain, name="embedding-replies", daemon=True).start()
        if not self._receive(150).get("ready"):
            raise EmbeddingError("The embedding worker failed to start.")

    def encode(self, texts, purpose):
        if not 1 <= len(texts) <= MAX_BATCH or any(not 0 < len(text) <= MAX_ITEM for text in texts):
            raise EmbeddingError("Invalid embedding batch.")
        if not self.lock.acquire(timeout=8):
            raise EmbeddingError("The embedding worker is busy.")
        try:
            if self.process is None or self.process.poll() is not None:
                self.close()
                self._start()
            self.process.stdin.write(json.dumps({"texts": texts, "purpose": purpose}) + "\n")
            self.process.stdin.flush()
            reply = self._receive(30)
            vectors = np.asarray(reply["vectors"], dtype=np.float32)
            if vectors.shape != (len(texts), self.dimension) or not np.isfinite(vectors).all():
                raise EmbeddingError("The embedding response was invalid.")
            return vectors
        except (OSError, EmbeddingError, KeyError, TypeError, ValueError) as exc:
            self.close()
            raise EmbeddingError("Local semantic search is temporarily unavailable.") from exc
        finally:
            self.lock.release()

    def query(self, text):
        # Only a digest and the numeric representation are kept in this bounded RAM cache.
        key = hashlib.sha256(text.encode()).digest()
        with self.cache_lock:
            found = self.query_cache.get(key)
            if found is not None:
                self.query_cache.move_to_end(key)
                return found
        vector = self.encode([text], "query")[0]
        with self.cache_lock:
            self.query_cache[key] = vector
            if len(self.query_cache) > 128:
                self.query_cache.popitem(last=False)
        return vector


def passage_matrix(worker, passages, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    cache_ns = f"{worker.name}:{MODELS[worker.name][1]}:original-title-text-v1"
    keys = [hashlib.sha256(f"{cache_ns}\n{text}".encode()).hexdigest() for text in passages]
    vectors = {}
    with sqlite3.connect(path, timeout=10) as db:
        db.execute("CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, value BLOB NOT NULL)")
        for key in set(keys):
            row = db.execute("SELECT value FROM vectors WHERE key = ?", (key,)).fetchone()
            if row and len(row[0]) == worker.dimension * 4:
                vector = np.frombuffer(row[0], dtype="<f4")
                if np.isfinite(vector).all():
                    vectors[key] = vector
    missing = list(dict.fromkeys(key for key in keys if key not in vectors))
    text_by_key = dict(zip(keys, passages))
    for i in range(0, len(missing), MAX_BATCH):
        batch = missing[i:i + MAX_BATCH]
        computed = worker.encode([text_by_key[key] for key in batch], "passage")
        vectors.update(zip(batch, computed))
        with sqlite3.connect(path, timeout=10) as db:
            db.executemany("INSERT OR REPLACE INTO vectors VALUES (?, ?)",
                           [(key, vector.astype("<f4").tobytes()) for key, vector in zip(batch, computed)])
    return np.stack([vectors[key] for key in keys])
