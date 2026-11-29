import json
import sys
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from export import to_excel  # noqa: E402
from extractor import extract  # noqa: E402

GOOD = {"vendor": "Acme Supplies", "invoice_number": "INV-1001", "invoice_date": "2026-11-02",
        "due_date": "2026-12-02", "currency": "USD",
        "line_items": [{"description": "Paper A4", "quantity": 10, "unit_price": 4.5, "amount": 45.0},
                       {"description": "Toner", "quantity": 2, "unit_price": 60, "amount": 120.0}],
        "subtotal": 165.0, "tax": 33.0, "total": 198.0}


def reader_for(payload):
    return lambda data, media, prompt: "```json\n" + json.dumps(payload) + "\n```"


def pdf(tmp_path, name="a.pdf"):
    p = tmp_path / name
    p.write_bytes(b"%PDF-1.4 fake")
    return p


def test_clean_invoice_passes(tmp_path):
    r = extract(pdf(tmp_path), reader_for(GOOD))
    assert r.invoice.total == 198 and r.issues == []


def test_bad_total_flagged(tmp_path):
    r = extract(pdf(tmp_path), reader_for({**GOOD, "total": 210.0}))
    assert any("≠ total" in i for i in r.issues)


def test_bad_line_flagged(tmp_path):
    bad = json.loads(json.dumps(GOOD))
    bad["line_items"][0]["amount"] = 50.0
    r = extract(pdf(tmp_path), reader_for(bad))
    assert any(i.startswith("line 1") for i in r.issues)
    assert any("sum to" in i for i in r.issues)


def test_duplicate_detected(tmp_path):
    seen = set()
    extract(pdf(tmp_path, "a.pdf"), reader_for(GOOD), seen)
    r2 = extract(pdf(tmp_path, "b.pdf"), reader_for({**GOOD, "vendor": " acme supplies "}), seen)
    assert any("duplicate" in i for i in r2.issues)


def test_unreadable_and_unsupported(tmp_path):
    r = extract(pdf(tmp_path), lambda d, m, p: "sorry, can't read")
    assert r.invoice is None and r.needs_review
    txt = tmp_path / "notes.txt"
    txt.write_text("x")
    assert "unsupported" in extract(txt, reader_for(GOOD)).issues[0]


def test_excel_export(tmp_path):
    ok = extract(pdf(tmp_path, "a.pdf"), reader_for(GOOD))
    bad = extract(pdf(tmp_path, "b.pdf"), reader_for({**GOOD, "invoice_number": "INV-2", "total": 1.0}))
    out = to_excel([ok, bad], tmp_path / "out.xlsx")
    wb = load_workbook(out)
    rows = list(wb["Invoices"].iter_rows(values_only=True))
    assert rows[1][9] == "OK" and rows[2][9] == "Needs review"
    assert wb["Invoices"]["A3"].fill.fgColor.rgb.endswith("FFF2CC")
    assert len(list(wb["Line items"].iter_rows())) == 1 + 4
