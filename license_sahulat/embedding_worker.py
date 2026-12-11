"""Pinned embedding-only worker with a private stdin/stdout channel."""
import hashlib
import json
import os
import sys
from contextlib import redirect_stdout
from pathlib import Path

from .model_config import GTE_CODE, MAX_BATCH, MAX_ITEM, MODELS


def inspect_gte():
    default_home = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "huggingface"
    cache = Path(os.environ.get("HF_HOME", default_home))
    hub = Path(os.environ.get("HF_HUB_CACHE", cache / "hub"))
    name, revision, _ = MODELS["gte"]
    snapshot = hub / f"models--{name.replace('/', '--')}" / "snapshots" / revision
    for file, expected in GTE_CODE.items():
        if hashlib.sha256((snapshot / file).read_bytes()).hexdigest() != expected:
            raise ValueError("Cached GTE custom code differs from the reviewed version.")
    return snapshot


def load_model(which):
    # Load from the reviewed snapshot itself to bind custom code to the checked bytes.
    snapshot = inspect_gte() if which == "gte" else (
        Path(__file__).resolve().parents[1] / ".runtime" / "models" / "e5" / MODELS["e5"][1]
    )
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    name, revision, _ = MODELS[which]
    model = SentenceTransformer(str(snapshot) if snapshot.is_dir() else name, device="cpu",
                                trust_remote_code=which == "gte", revision=revision,
                                local_files_only=True, model_kwargs={"use_safetensors": True})
    if which == "gte":
        model[0].auto_model.config.use_cache = False
        if not model.prompts.get("query"):
            raise ValueError("Cached GTE query instruction is unavailable.")
    model.max_seq_length = 512
    return model


def worker(which):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    output = sys.stdout

    def send(value):
        print(json.dumps(value, separators=(",", ":")), file=output, flush=True)

    with redirect_stdout(sys.stderr):
        try:
            model = load_model(which)
            send({"ready": True})
        except (OSError, ValueError, ImportError, RuntimeError, AttributeError) as exc:
            send({"error": type(exc).__name__})
            return 1
        while line := sys.stdin.readline(400_000):
            try:
                data = json.loads(line)
                texts, purpose = data["texts"], data["purpose"]
                if (purpose not in {"query", "passage"} or not isinstance(texts, list)
                        or not 1 <= len(texts) <= MAX_BATCH or any(
                            not isinstance(text, str) or not 0 < len(text) <= MAX_ITEM for text in texts
                        )):
                    raise ValueError()
                options = {}
                if which == "e5":
                    texts = [f"{purpose}: {text}" for text in texts]
                elif purpose == "query":
                    options["prompt_name"] = "query"
                matrix = model.encode(texts, batch_size=MAX_BATCH, normalize_embeddings=True,
                                      show_progress_bar=False, **options)
                send({"vectors": matrix.tolist()})
            except (KeyError, TypeError, ValueError, RuntimeError):
                send({"error": "Encoding failed"})
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in MODELS:
        raise SystemExit(2)
    raise SystemExit(worker(sys.argv[1]))
