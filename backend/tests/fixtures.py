"""Files generated in code so the tests carry no binary fixtures."""
from __future__ import annotations

import csv
import io

import docx
import openpyxl
import pymupdf as fitz

LEDGER_ROWS = [
    ["Party Name", "Invoice No", "Invoice Date", "Credit Days", "Invoice Amount", "Taxable Value", "Receipt Date", "Amount Received", "PO No", "GSTIN"],
    ["Meridian Auto Components", "INV-101", "01/12/2024", "Net 60", "₹1,18,000.00", "1,00,000", "15/04/2025", "1,18,000", "PO-1", "27AAACM5678G1Z8"],
    ["Ashoka Steelworks", "INV-102", "05/12/2024", "30", "59,000", "50,000", "02/01/2025", "", "", ""],
    ["Nilgiri Retail", "INV-103", "10.12.2024", "30", "Rs. 1,000", "", "20/01/2025", "600", "", ""],
    ["Nilgiri Retail", "INV-103", "10.12.2024", "30", "Rs. 1,000", "", "15/03/2025", "400", "", ""],
    ["Sharma Traders", "INV-104", "12 Dec 2024", "", "20,000", "", "", "", "", ""],
    ["Broken Co", "", "13/12/2024", "", "100", "", "", "", "", ""],
    ["Bad Date Co", "INV-106", "not a date", "", "100", "", "", "", "", ""],
    ["Grand Total", "", "", "", "1,98,100", "", "", "", "", ""],
]


def ledger_csv(rows=None, delimiter=",", bom=False) -> bytes:
    buf = io.StringIO()
    csv.writer(buf, delimiter=delimiter).writerows(rows or LEDGER_ROWS)
    data = buf.getvalue().encode("utf-8")
    return (b"\xef\xbb\xbf" + data) if bom else data


def ledger_xlsx(rows=None, title_rows: int = 0) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    for _ in range(title_rows):
        ws.append(["Vardhan Precision Components - Sales Register", None])
    for r in (rows or LEDGER_ROWS):
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


INVOICE_LINES = [
    "TAX INVOICE",
    "Vardhan Precision Components",
    "GSTIN: 27AAFCV2449K1ZY",
    "Invoice No: VPC/2501/042        Invoice Date: 14/01/2025",
    "PO No: PO-88213                 Payment Terms: Net 60",
    "Bill To:",
    "Meridian Auto Components Pvt Ltd",
    "Plot 14, MIDC Chakan, Pune 410501",
    "GSTIN: 27AAACM5678G1Z8",
    "Due Date: 15/03/2025",
]
INVOICE_TABLE = [
    ["Description", "Qty", "Rate", "Amount"],
    ["Precision shaft 40mm", "200", "750.00", "1,50,000.00"],
    ["Taxable Value", "", "", "1,50,000.00"],
    ["IGST 18%", "", "", "27,000.00"],
    ["Grand Total", "", "", "1,77,000.00"],
]


def invoice_pdf(lines=None, table=None, ruled: bool = True) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for text in (lines or INVOICE_LINES):
        page.insert_text((50, y), text, fontsize=11, fontname="helv")
        y += 18
    y += 20
    tbl = table if table is not None else INVOICE_TABLE
    if tbl:
        cols = [50, 260, 330, 420, 545]
        row_h = 20
        for r, row in enumerate(tbl):
            yy = y + r * row_h
            for c, cell in enumerate(row):
                page.insert_text((cols[c] + 4, yy + 14), cell, fontsize=10, fontname="helv")
            if ruled:
                page.draw_rect(fitz.Rect(cols[0], yy, cols[-1], yy + row_h), color=(0, 0, 0), width=0.7)
                for x in cols[1:-1]:
                    page.draw_line((x, yy), (x, yy + row_h), color=(0, 0, 0), width=0.7)
    data = doc.tobytes()
    doc.close()
    return data


def scanned_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.draw_rect(fitz.Rect(50, 50, 500, 700), color=(0, 0, 0), fill=(0.9, 0.9, 0.9))
    data = doc.tobytes()
    doc.close()
    return data


def encrypted_pdf() -> bytes:
    doc = fitz.open()
    doc.new_page().insert_text((50, 60), "secret invoice text " * 5)
    data = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="pw", owner_pw="pw")
    doc.close()
    return data


def invoice_docx(lines=None, table=None) -> bytes:
    d = docx.Document()
    for text in (lines or INVOICE_LINES):
        d.add_paragraph(text)
    tbl = table if table is not None else INVOICE_TABLE
    if tbl:
        t = d.add_table(rows=len(tbl), cols=len(tbl[0]))
        for r, row in enumerate(tbl):
            for c, cell in enumerate(row):
                t.cell(r, c).text = cell
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()
