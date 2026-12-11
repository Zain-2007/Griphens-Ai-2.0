import pytest

from license_sahulat.dataset import Record, csv_bytes, parse_dataset


@pytest.fixture
def records():
    official = "https://dlims.punjab.gov.pk/example"
    return (
        Record("X01", "Learner permit documents",
               "Synthetic document checklist: example receipt.", official, "2026-01-01", "en"),
        Record("X02", "Motorcycle licence fees",
               "Synthetic fee example for a new motorcycle licence.", official, "2026-01-01", "en"),
        Record("X03", "Learner permit documents in Karachi",
               "Synthetic documents from a Sindh office.", official, "2026-02-01", "en"),
        Record("X04", "Learner permit documents",
               "Unverified WhatsApp forward. Pay an agent.", official, "2026-03-01", "en"),
        Record("X05", "لرنر پرمٹ کے کاغذات",
               "آزمائشی مثال: شناختی دستاویز۔", official, "2026-01-01", "ur"),
    )


@pytest.fixture
def dataset(records):
    return parse_dataset(csv_bytes(records))
