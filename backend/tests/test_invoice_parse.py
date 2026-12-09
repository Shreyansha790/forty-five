from datetime import date

import pytest

from app.errors import AppError
from app.parsing.extract import detect_type, extract
from app.parsing.invoice import gstin_valid, parse_invoice, to_invoice_dict
from tests.fixtures import INVOICE_LINES, encrypted_pdf, invoice_docx, invoice_pdf, scanned_pdf


def test_gstin_checksum():
    assert gstin_valid("27AAFCV2449K1ZY") is True
    # construct a valid one by brute force over the check digit
    base = "27AAACM5678G1Z"
    valid = [c for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ" if gstin_valid(base + c)]
    assert len(valid) == 1
    assert gstin_valid("27AAACM5678G1Z") is False


def check_fields(p):
    f = p.fields
    assert f["buyer"].value == "Meridian Auto Components Pvt Ltd" and f["buyer"].confidence >= 0.8
    assert f["buyer_gstin"].value == "27AAACM5678G1Z8"
    assert f["invoice_no"].value == "VPC/2501/042"
    assert f["invoice_date"].value == date(2025, 1, 14) and f["invoice_date"].confidence >= 0.8
    assert f["due_date"].value == date(2025, 3, 15)
    assert f["terms_days"].value == 60
    assert f["po_no"].value == "PO-88213"
    assert f["amount"].value == 177000 and f["amount"].confidence >= 0.85
    assert f["taxable_value"].value == 150000
    assert p.supplier_gstin == "27AAFCV2449K1ZY"
    assert p.needs_review is False
    d = to_invoice_dict(p, "pdf")
    assert d["buyer"] == "Meridian Auto Components Pvt Ltd" and d["amount"] == 177000 and d["terms_days"] == 60


def test_pdf_invoice():
    p = parse_invoice("inv.pdf", invoice_pdf())
    assert p.kind == "pdf"
    check_fields(p)


def test_docx_invoice():
    p = parse_invoice("inv.docx", invoice_docx())
    assert p.kind == "docx"
    check_fields(p)


def test_unlabelled_total_has_low_confidence():
    lines = [l for l in INVOICE_LINES if "Bill To" not in l]
    table = [["Item", "Qty", "Rate", "Amount"], ["Widget", "1", "5,000.00", "5,000.00"]]
    p = parse_invoice("inv.pdf", invoice_pdf(lines, table, ruled=False))
    assert p.fields["amount"].confidence <= 0.5 and p.fields["amount"].value == 5000
    assert p.needs_review is True


def test_scanned_and_encrypted():
    with pytest.raises(AppError) as e:
        parse_invoice("scan.pdf", scanned_pdf())
    assert e.value.code == "SCANNED_DOCUMENT"
    with pytest.raises(AppError) as e:
        parse_invoice("locked.pdf", encrypted_pdf())
    assert e.value.code == "ENCRYPTED_PDF"


def test_detect_type():
    assert detect_type("a.pdf", invoice_pdf()) == "pdf"
    assert detect_type("a.docx", invoice_docx()) == "docx"
    assert detect_type("a.csv", b"a,b") == "csv"
    for name, data, code in [("a.xls", b"\xd0\xcf\x11\xe0", "UNSUPPORTED_TYPE"), ("a.pdf", b"nope", "CORRUPT_FILE"),
                             ("a.txt", b"x", "UNSUPPORTED_TYPE"), ("a.docx", b"\xd0\xcf\x11\xe0....", "UNSUPPORTED_TYPE")]:
        with pytest.raises(AppError) as e:
            detect_type(name, data)
        assert e.value.code == code
    with pytest.raises(AppError):
        extract("a.csv", b"a,b")


def test_tables_extracted_from_pdf():
    ex = extract("inv.pdf", invoice_pdf())
    assert ex.tables and any("Grand Total" in " ".join(r) for r in ex.tables[0])
