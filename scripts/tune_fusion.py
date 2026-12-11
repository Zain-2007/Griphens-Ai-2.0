"""Practice-set sweep of the lexical/semantic reciprocal-rank weight."""
from contextlib import closing

import numpy as np

from license_sahulat.dataset import ROOT, input_paths, parse_dataset, read_bytes
from license_sahulat.embeddings import Worker
from license_sahulat.language import normalize
from license_sahulat.retrieval import Index, _order
from license_sahulat.security import mask
from scripts.evaluate import read_queries, stats


def main():
    kb_path, practice_path = input_paths()
    dataset = parse_dataset(read_bytes(kb_path))
    weights = (0.40, 0.55, 0.65, 0.75, 0.85)
    cases = {weight: [] for weight in weights}
    with closing(Worker("gte")) as worker:
        index = Index(dataset, worker, ROOT / ".runtime" / "embeddings.sqlite")
        for row in read_queries(practice_path, set(index.by_id)):
            if not row["expected"]:
                continue
            query = mask(row["query"])
            normalized = normalize(query)
            bm25 = np.maximum(index.bm25.get_scores(normalized.split()), 0)
            char = (index.char_matrix @ index.char_vectorizer.transform([normalized]).T).toarray().ravel()
            lexical_rank = _order(bm25 + 1.5 * char)
            semantic_rank = _order(index.semantic_matrix @ worker.query(query))
            for weight in weights:
                scores = weight / (20 + lexical_rank) + (1 - weight) / (20 + semantic_rank)
                ordered = [index.records[i].id for i in np.argsort(-scores, kind="stable")]
                cases[weight].append((ordered, row["expected"]))
    for weight, results in cases.items():
        measures = stats(results)
        print(f"{weight:.2f}: R@3 {measures['recall_at_3']:.3f}, "
              f"R@5 {measures['recall_at_5']:.3f}, MRR {measures['mrr']:.3f}")


if __name__ == "__main__":
    main()
