import json
from decimal import Decimal
from pathlib import Path

import pytest

from invoice_pipeline import Pipeline
from invoice_pipeline.extractor import MockExtractor
from invoice_pipeline.validation import validate

SAMPLES = Path(__file__).resolve().parents[1] / "samples"

CLEAN = """VENDOR: Acme Foods
INVOICE: A-1
DATE: 2026-12-01
ITEM: Flour 50lb | qty 4 | unit 25.00 | amount 100.00
SUBTOTAL: 100.00
TAX: 8.00
TOTAL: 108.00
"""


def test_extractor_parses_fields_and_items():
    inv = MockExtractor().extract(CLEAN, source="test")
    assert inv.vendor == "Acme Foods"
    assert inv.invoice_number == "A-1"
    assert inv.total == Decimal("108.00")
    assert len(inv.line_items) == 1
    assert inv.confidence == 1.0


def test_clean_invoice_validates_and_auto_approves():
    pipeline = Pipeline()
    entry = pipeline.process_text(CLEAN, source="clean.txt")
    assert entry.result.ok
    assert entry.status == "auto_approved"


def test_total_mismatch_is_flagged_and_held():
    bad = CLEAN.replace("TOTAL: 108.00", "TOTAL: 118.00")
    entry = Pipeline().process_text(bad)
    codes = [i.code for i in entry.result.issues]
    assert "TOTAL_MISMATCH" in codes
    assert entry.status == "pending"


def test_line_math_error_is_flagged():
    bad = CLEAN.replace("amount 100.00", "amount 110.00").replace(
        "SUBTOTAL: 100.00", "SUBTOTAL: 110.00").replace(
        "TOTAL: 108.00", "TOTAL: 118.00")
    entry = Pipeline().process_text(bad)
    assert "LINE_MATH_MISMATCH" in [i.code for i in entry.result.issues]


def test_duplicate_invoice_is_flagged():
    pipeline = Pipeline()
    pipeline.process_text(CLEAN, source="first.txt")
    second = pipeline.process_text(CLEAN, source="second.txt")
    assert "DUPLICATE_INVOICE" in [i.code for i in second.result.issues]
    assert second.status == "pending"


def test_missing_fields_lower_confidence_and_flag():
    inv = MockExtractor().extract("VENDOR: Mystery Co\nTOTAL: 50.00\n")
    result = validate(inv)
    codes = [i.code for i in result.issues]
    assert "MISSING_FIELD" in codes
    assert "LOW_CONFIDENCE" in codes
    assert not result.ok


def test_human_approve_and_reject():
    pipeline = Pipeline(auto_approve_clean=False)
    pipeline.process_text(CLEAN)
    pipeline.process_text(CLEAN.replace("A-1", "A-2"))
    assert len(pipeline.queue.pending()) == 2
    pipeline.queue.approve("A-1", note="checked")
    pipeline.queue.reject("A-2", note="wrong vendor")
    assert [e.result.invoice.invoice_number
            for e in pipeline.queue.approved()] == ["A-1"]
    with pytest.raises(KeyError):
        pipeline.queue.approve("A-1")  # no longer pending


def test_export_only_approved():
    pipeline = Pipeline()
    pipeline.process_text(CLEAN, source="clean.txt")
    pipeline.process_text(CLEAN.replace("A-1", "A-9").replace(
        "TOTAL: 108.00", "TOTAL: 999.00"), source="bad.txt")
    csv_out = pipeline.export_csv()
    assert "A-1" in csv_out and "A-9" not in csv_out
    payload = json.loads(pipeline.export_json())
    assert len(payload) == 1 and payload[0]["total"] == "108.00"


def test_sample_directory_end_to_end():
    pipeline = Pipeline()
    entries = pipeline.process_directory(SAMPLES)
    assert len(entries) == 5
    by_number = {e.result.invoice.invoice_number: e for e in entries
                 if e.result.invoice.source.startswith(("01", "02", "04", "05"))}
    assert by_number["FF-1042"].status == "auto_approved"
    assert by_number["SR-0927"].status == "auto_approved"
    assert by_number["HS-7781"].status == "pending"   # total mismatch
    assert by_number["MD-3310"].status == "pending"   # line math error
    # the duplicate FF-1042 is held, so exactly 2 auto-approved
    assert len(pipeline.queue.approved()) == 2
    assert len(pipeline.queue.pending()) == 3
