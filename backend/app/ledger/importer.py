"""Turn a CSV or XLSX export (Tally, Zoho, Excel) into invoices, with per-row warnings instead of failures."""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date

import openpyxl

from .. import config
from ..dates import infer_day_first, parse_date
from ..errors import AppError
from ..money import parse_amount
from .model import Invoice, Payment, make_id, normalise

_NET_RE = re.compile(r"(?:net|n)\s*(\d{1,3})\b|(\d{1,3})\s*days?", re.I)


@dataclass
class ImportResult:
    invoices: list[Invoice]
    warnings: list[str]
    columns_detected: dict[str, str]      # canonical field -> header as found
    rows_read: int
    rows_skipped: int
    source: str
    settings: dict = field(default_factory=dict)


def _norm_header(h: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(h or "").lower())


def map_columns(headers: list[object]) -> dict[str, int]:
    """Canonical field -> column index. Exact alias first, then alias-contained-in-header."""
    normed = [_norm_header(h) for h in headers]
    mapping: dict[str, int] = {}
    used: set[int] = set()
    for fld, aliases in config.COLUMN_ALIASES.items():
        for alias in aliases:
            for idx, h in enumerate(normed):
                if idx not in used and h == alias:
                    mapping[fld] = idx
                    used.add(idx)
                    break
            if fld in mapping:
                break
    for fld, aliases in config.COLUMN_ALIASES.items():
        if fld in mapping:
            continue
        for alias in aliases:
            if len(alias) < 4:
                continue
            for idx, h in enumerate(normed):
                if idx not in used and alias in h:
                    mapping[fld] = idx
                    used.add(idx)
                    break
            if fld in mapping:
                break
    return mapping


def parse_terms(value: object) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value) if value >= 0 else None
    text = str(value).strip()
    if text.isdigit():
        return int(text)
    m = _NET_RE.search(text)
    if m:
        return int(m.group(1) or m.group(2))
    if re.search(r"immediate|advance|cod|cash", text, re.I):
        return 0
    return None


def _read_csv(data: bytes) -> list[list[object]]:
    text = data.decode("utf-8-sig", errors="replace")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    return [row for row in csv.reader(io.StringIO(text), dialect) if any(str(c).strip() for c in row)]


def _read_xlsx(data: bytes) -> list[list[object]]:
    try:
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:
        raise AppError("CORRUPT_FILE", "This workbook could not be opened. Save it again as .xlsx and retry.") from exc
    try:
        ws = wb.worksheets[0]
        rows = [list(r) for r in ws.iter_rows(values_only=True) if r and any(c not in (None, "") for c in r)]
    finally:
        wb.close()
    return rows


def _find_header(rows: list[list[object]]) -> int:
    """Index of the first row that maps every required column (exports often carry title rows first)."""
    for idx, row in enumerate(rows[:20]):
        m = map_columns(row)
        if all(f in m for f in config.REQUIRED_COLUMNS):
            return idx
    raise AppError(
        "MISSING_COLUMNS",
        "Could not find the required columns. The sheet needs a buyer/customer name, invoice number, invoice date and amount.",
    )


def import_table(filename: str, data: bytes, kind: str) -> ImportResult:
    rows = _read_csv(data) if kind == "csv" else _read_xlsx(data)
    if not rows:
        raise AppError("EMPTY_FILE", "The file has no rows.")
    h = _find_header(rows)
    headers = rows[h]
    mapping = map_columns(headers)
    body = rows[h + 1:]
    if len(body) > config.MAX_LEDGER_ROWS:
        raise AppError("TOO_MANY_ROWS", f"The file has more than {config.MAX_LEDGER_ROWS:,} rows. Split it by year or by buyer.")

    def cell(row: list[object], fld: str) -> object:
        idx = mapping.get(fld)
        return row[idx] if idx is not None and idx < len(row) else None

    day_first = infer_day_first([str(cell(r, "invoice_date")) for r in body[:200]])
    warnings: list[str] = []
    skipped = 0
    merged: dict[str, Invoice] = {}
    for n, row in enumerate(body, start=h + 2):
        buyer = str(cell(row, "buyer") or "").strip()
        inv_no = str(cell(row, "invoice_no") or "").strip()
        if isinstance(cell(row, "invoice_no"), float) and inv_no.endswith(".0"):
            inv_no = inv_no[:-2]
        inv_date = parse_date(cell(row, "invoice_date"), day_first=day_first)
        amount = parse_amount(cell(row, "amount"))
        if re.fullmatch(r"(grand\s*)?total.*", buyer, re.I) and not inv_no:
            continue  # totals row at the bottom of an export
        problems = []
        if not buyer:
            problems.append("no buyer")
        if not inv_no:
            problems.append("no invoice number")
        if inv_date is None:
            problems.append(f"unreadable invoice date '{cell(row, 'invoice_date')}'")
        if amount is None:
            problems.append(f"unreadable amount '{cell(row, 'amount')}'")
        elif amount <= 0:
            problems.append("non-positive amount")
        if problems:
            skipped += 1
            warnings.append(f"Row {n}: skipped ({'; '.join(problems)}).")
            continue
        assert inv_date is not None and amount is not None
        key = make_id(buyer, inv_no, inv_date)
        inv = merged.get(key)
        if inv is None:
            inv = Invoice(
                id=key, buyer=buyer, invoice_no=inv_no, invoice_date=inv_date, amount=amount,
                buyer_gstin=(str(cell(row, "buyer_gstin")).strip().upper() or None) if cell(row, "buyer_gstin") else None,
                delivery_date=parse_date(cell(row, "delivery_date"), day_first=day_first),
                terms_days=parse_terms(cell(row, "terms_days")),
                due_date=parse_date(cell(row, "due_date"), day_first=day_first),
                taxable_value=parse_amount(cell(row, "taxable_value")),
                po_no=(str(cell(row, "po_no")).strip() or None) if cell(row, "po_no") else None,
                source=kind,
            )
            merged[key] = inv
        elif abs(inv.amount - amount) > 0.5:
            warnings.append(f"Row {n}: invoice {inv_no} of {buyer} repeats with a different amount; kept the first.")
        paid_date = parse_date(cell(row, "paid_date"), day_first=day_first)
        paid_amount = parse_amount(cell(row, "paid_amount"))
        if paid_date and paid_amount is None:
            paid_amount = inv.amount - inv.paid_amount  # a paid date with no amount means paid in full
        if paid_amount and paid_amount > 0:
            if paid_date is None:
                warnings.append(f"Row {n}: payment of {paid_amount:,.2f} has no date; ignored.")
            elif paid_date < inv.invoice_date:
                warnings.append(f"Row {n}: payment dated before the invoice; ignored.")
            else:
                inv.payments.append(Payment(paid_date, paid_amount))

    invoices: list[Invoice] = []
    for inv in merged.values():
        if inv.paid_amount > inv.amount + 0.5:
            warnings.append(f"Invoice {inv.invoice_no} of {inv.buyer}: payments exceed the invoice; capped.")
            excess = inv.paid_amount - inv.amount
            inv.payments[-1].amount = max(0.0, inv.payments[-1].amount - excess)
        try:
            invoices.append(normalise(inv))
        except AppError as exc:
            skipped += 1
            warnings.append(exc.message)
    if not invoices:
        raise AppError("EMPTY_LEDGER", "No usable invoice rows were found. " + (warnings[0] if warnings else ""))
    return ImportResult(
        invoices=invoices, warnings=warnings[:200],
        columns_detected={f: str(headers[i]) for f, i in mapping.items()},
        rows_read=len(body), rows_skipped=skipped, source=kind,
    )
