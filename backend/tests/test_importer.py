from datetime import date

import pytest

from app.errors import AppError
from app.ledger.importer import import_table, map_columns, parse_terms
from tests.fixtures import LEDGER_ROWS, ledger_csv, ledger_xlsx


def test_column_aliases():
    m = map_columns(["Customer", "Bill No.", "Date", "Grand Total", "Payment Date", "Received", "GST No"])
    assert {k: v for k, v in m.items()} == {"buyer": 0, "invoice_no": 1, "invoice_date": 2, "amount": 3,
                                           "paid_date": 4, "paid_amount": 5, "buyer_gstin": 6}


@pytest.mark.parametrize("text, days", [("Net 60", 60), ("45", 45), ("30 days", 30), ("Immediate", 0), ("", None), ("n/a", None), (45.0, 45)])
def test_parse_terms(text, days):
    assert parse_terms(text) == days


def check_import(res):
    by_no = {i.invoice_no: i for i in res.invoices}
    assert set(by_no) == {"INV-101", "INV-102", "INV-103", "INV-104"}
    m = by_no["INV-101"]
    assert m.amount == 118000 and m.taxable_value == 100000 and m.terms_days == 60 and m.buyer_gstin == "27AAACM5678G1Z8"
    assert m.payments[0].date == date(2025, 4, 15) and m.payments[0].amount == 118000
    a = by_no["INV-102"]
    assert a.payments[0].amount == 59000           # paid date with no amount = paid in full
    n = by_no["INV-103"]
    assert n.invoice_date == date(2024, 12, 10) and [p.amount for p in n.payments] == [600, 400]   # merged rows
    s = by_no["INV-104"]
    assert s.terms_days is None and s.payments == [] and s.invoice_date == date(2024, 12, 12)
    assert res.rows_skipped == 2 and len(res.warnings) == 2
    assert "no invoice number" in res.warnings[0] and "unreadable invoice date" in res.warnings[1]
    assert res.columns_detected["buyer"] == "Party Name"


def test_csv_import():
    check_import(import_table("ledger.csv", ledger_csv(), "csv"))


def test_csv_bom_and_semicolon():
    check_import(import_table("ledger.csv", ledger_csv(delimiter=";", bom=True), "csv"))


def test_xlsx_import_with_title_rows():
    res = import_table("ledger.xlsx", ledger_xlsx(title_rows=2), "xlsx")
    check_import(res)
    assert res.source == "xlsx"


def test_missing_columns():
    rows = [["Name", "Something", "Value"], ["A", "B", "1"]]
    with pytest.raises(AppError) as e:
        import_table("x.csv", ledger_csv(rows), "csv")
    assert e.value.code == "MISSING_COLUMNS"


def test_all_rows_bad():
    rows = [LEDGER_ROWS[0], ["", "", "", "", "", "", "", "", "", ""], ["X", "1", "bad", "", "abc", "", "", "", "", ""]]
    with pytest.raises(AppError) as e:
        import_table("x.csv", ledger_csv(rows), "csv")
    assert e.value.code == "EMPTY_LEDGER"


def test_month_first_dates_detected():
    rows = [["Buyer", "Invoice No", "Invoice Date", "Amount"], ["A", "1", "03/14/2025", "100"], ["A", "2", "01/02/2025", "100"]]
    res = import_table("x.csv", ledger_csv(rows), "csv")
    assert {i.invoice_date for i in res.invoices} == {date(2025, 3, 14), date(2025, 1, 2)}


def test_overpayment_capped_and_excel_serials():
    rows = [["Buyer", "Invoice No", "Invoice Date", "Amount", "Paid Date", "Paid Amount"],
            ["A", 7, 45658, 1000, 45700, 1200]]
    res = import_table("x.xlsx", ledger_xlsx(rows), "xlsx")
    i = res.invoices[0]
    assert i.invoice_no == "7" and i.invoice_date == date(2025, 1, 1) and i.paid_amount == 1000
    assert any("exceed" in w for w in res.warnings)
