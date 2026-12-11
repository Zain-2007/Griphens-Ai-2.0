import argparse
from contextlib import closing
from time import perf_counter

import numpy as np

from license_sahulat.embeddings import EmbeddingError, Worker
from license_sahulat.model_config import MODELS


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=MODELS)
    args = parser.parse_args()
    with closing(Worker(args.model)) as worker:
        start = perf_counter()
        try:
            vectors = worker.encode(["Driving licence", "ڈرائیونگ لائسنس", "licence kaise banwayein"], "passage")
            query_start = perf_counter()
            query = worker.query("How do I get a driving licence?")
        except EmbeddingError as exc:
            parser.exit(1, f"{args.model}: {exc}\n")
    if not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4):
        parser.exit(1, "Embeddings must have unit norm.\n")
    print(f"{args.model}: {vectors.shape}, startup plus encoding {query_start-start:.2f}s, "
          f"query {perf_counter()-query_start:.2f}s, cosine {np.round(vectors @ query, 3)}")


if __name__ == "__main__":
    main()
