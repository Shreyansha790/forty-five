"""Regenerate samples/ from the demo ledger and the test fixtures. Run from backend/: python make_samples.py"""
from __future__ import annotations

import csv
import io
import pathlib
import sys

import openpyxl

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from app.ledger.demo import demo_ledger  # noqa: E402
from tests.fixtures import INVOICE_LINES, INVOICE_TABLE, invoice_docx, invoice_pdf  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent.parent / "samples"
HEAD = ["Party Name", "GSTIN", "Invoice No", "Invoice Date", "Delivery Date", "Credit Days", "Invoice Amount",
        "Taxable Value", "PO No", "Receipt Date", "Amount Received"]


def rows():
    for inv in demo_ledger():
        base = [inv.buyer, inv.buyer_gstin, inv.invoice_no, inv.invoice_date.strftime("%d/%m/%Y"),
                inv.delivery_date.strftime("%d/%m/%Y") if inv.delivery_date else "", inv.terms_days if inv.terms_days is not None else "",
                f"{inv.amount:.2f}", f"{inv.taxable_value:.2f}" if inv.taxable_value else "", inv.po_no or ""]
        if inv.payments:
            for p in inv.payments:
                yield base + [p.date.strftime("%d/%m/%Y"), f"{p.amount:.2f}"]
        else:
            yield base + ["", ""]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    data = list(rows())
    with open(OUT / "sample_ledger.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEAD)
        w.writerows(data)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sales Register"
    ws.append(["Vardhan Precision Components - Sales Register FY 2024-26"])
    ws.append([])
    ws.append(HEAD)
    for r in data:
        ws.append(r)
    wb.save(OUT / "sample_ledger.xlsx")

    (OUT / "invoice_meridian.pdf").write_bytes(invoice_pdf())
    (OUT / "invoice_meridian.docx").write_bytes(invoice_docx())
    kaveri = ["TAX INVOICE", "Vardhan Precision Components", "GSTIN: 27AAFCV2449K1ZY",
              "Invoice No: VPC/2506/118", "Date: 03/06/2025", "Payment Terms: 45 days",
              "Buyer: Kaveri Infra Projects Ltd", "GSTIN: 29AAACK3456J1ZB", "Hosur Road, Bengaluru 560100"]
    tbl = [["Description", "Qty", "Rate", "Amount"], ["Anchor plates, galvanised", "1200", "640.00", "7,68,000.00"],
           ["Taxable Value", "", "", "7,68,000.00"], ["IGST 18%", "", "", "1,38,240.00"], ["Grand Total", "", "", "9,06,240.00"]]
    (OUT / "invoice_kaveri.pdf").write_bytes(invoice_pdf(kaveri, tbl))
    sharma = ["Vardhan Precision Components", "GSTIN 27AAFCV2449K1ZY", "Bill No: VPC/2507/133   Dated: 21st July 2025",
              "Customer: Sharma Traders", "GSTIN 07AAAPS1122M1ZT", "Items supplied as per challan 118",
              "Total Rs. 38,940.00"]
    (OUT / "invoice_sharma_unruled.pdf").write_bytes(invoice_pdf(sharma, [], ruled=False))
    print(f"wrote {len(data)} ledger rows and 4 invoice documents to {OUT}")


if __name__ == "__main__":
    main()
