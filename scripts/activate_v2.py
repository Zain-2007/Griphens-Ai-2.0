"""Activate the organizer's local v2 CSV with the existing embedding cache."""
from license_sahulat.dataset import ROOT, parse_dataset, read_bytes
from license_sahulat.service import SearchService


def main():
    service = SearchService()
    try:
        raw = read_bytes(ROOT / "license_kb_v2.csv")
        candidate = parse_dataset(raw)
        active = service.versions.current(ROOT / "license_kb.csv")
        if active.dataset.checksum == candidate.checksum:
            print(f"Dataset {candidate.version} is already active.")
            return
        changes = service.versions.replace(raw, active.dataset.checksum, origin="Organizer v2 CSV")
        print(f"Activated {candidate.version} with {len(candidate.records)} passages.")
        print({key: len(ids) for key, ids in changes.items()})
    finally:
        if service.worker is not None:
            service.worker.close()


if __name__ == "__main__":
    main()
