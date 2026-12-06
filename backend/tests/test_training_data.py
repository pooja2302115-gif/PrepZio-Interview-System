from backend.training.prepare_pdf_corpora import EXCLUDED_PDF_NAMES
from backend.training.prepare_training_data import split_pdf_corpus


def test_pdf_chunks_and_duplicate_sources_stay_in_one_split():
    records = [
        {"id": "a1", "source_files": ["source-a.pdf"]},
        {"id": "a2", "source_files": ["source-a.pdf"]},
        {"id": "duplicate", "source_files": ["source-a.pdf", "source-b.pdf"]},
        {"id": "b1", "source_files": ["source-b.pdf"]},
        {"id": "c1", "source_files": ["source-c.pdf"]},
        {"id": "d1", "source_files": ["source-d.pdf"]},
    ]

    splits = split_pdf_corpus(records)
    split_for_id = {
        record["id"]: split
        for split, split_records in splits.items()
        for record in split_records
    }

    assert split_for_id["a1"] == split_for_id["a2"] == split_for_id["duplicate"]
    assert split_for_id["duplicate"] == split_for_id["b1"]
    assert set(split_for_id) == {record["id"] for record in records}
    assert all(splits[name] for name in ("train", "validation", "test"))


def test_known_fullstack_books_are_excluded_with_recorded_status():
    assert EXCLUDED_PDF_NAMES["the-full-stack-developer.pdf"][0] == "PROHIBITED"
    assert EXCLUDED_PDF_NAMES["fullstack.pdf"][0] == "LICENSE_UNVERIFIED"
