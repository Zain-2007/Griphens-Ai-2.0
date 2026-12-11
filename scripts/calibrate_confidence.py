"""Measure the evidence cutoff on a small separate development set."""
from contextlib import closing

from license_sahulat.dataset import ROOT, input_paths, parse_dataset, read_bytes
from license_sahulat.embeddings import Worker
from license_sahulat.retrieval import Index
from scripts.evaluate import read_queries


def main():
    kb_path, _ = input_paths()
    dataset = parse_dataset(read_bytes(kb_path))
    thresholds = (0.18, 0.23, 0.28, 0.33, 0.38, 0.43, 0.48)
    measures = {limit: [0, 0, 0, 0] for limit in thresholds}
    with closing(Worker("gte")) as worker:
        index = Index(dataset, worker, ROOT / ".runtime" / "embeddings.sqlite")
        rows = read_queries(ROOT / "tests" / "calibration.csv", set(index.by_id))
        for row in rows:
            for limit in thresholds:
                index.min_relevance = limit
                response = index.answer(row["query"])
                observed = response.status in {"answer", "partial"}
                expected = bool(row["expected"])
                if expected:
                    measures[limit][0] += int(observed)
                    measures[limit][1] += 1
                else:
                    measures[limit][2] += int(not observed)
                    measures[limit][3] += 1
    for limit, (responses, positives, abstentions, negatives) in measures.items():
        print(f"{limit:.2f}: answer coverage {responses}/{positives}, "
              f"negative-case abstention {abstentions}/{negatives}")


if __name__ == "__main__":
    main()
