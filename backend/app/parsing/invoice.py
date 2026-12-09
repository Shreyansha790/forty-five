"""Heuristic field extraction from a single invoice document. Every field carries a confidence and the
text it was read from, so the user can check and correct it before it joins the ledger."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .. import config
from ..dates import parse_date
from ..money import parse_amount
from .extract import Extracted, extract

GSTIN_RE = re.compile(r"\b(\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d])\b")
_INV_NO_RE = re.compile(r"(?:invoice|inv|bill)[ 	]*(?:no|number|num|#)\.?[ 	]*[:.#-]?[ 	]*([A-Z0-9][A-Z0-9/\-_.]{1,30})", re.I)
_INV_NO_LOOSE_RE = re.compile(r"(?:invoice|inv|bill)[ 	]*[:#][ 	]*([A-Z0-9][A-Z0-9/\-_.]{1,30})", re.I)
_PO_RE = re.compile(r"\b(?:p\.?o\.?|purchase order)\s*(?:no|number|#)?\s*[.:#-]?\s*([A-Z0-9][A-Z0-9/\-_.]{1,30})", re.I)
_TERMS_RE = re.compile(r"(?:net\s*(\d{1,3})\b|(\d{1,3})\s*days?\s*(?:credit|from|of|net)?|(?:credit|payment)\s*terms?\s*[:\-]?\s*(\d{1,3}))", re.I)
_DATE_RE = re.compile(r"\b(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9},?\s+\d{4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})\b")
_AMOUNT_RE = re.compile(r"(?:₹|rs\.?|inr)?\s*(\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d{4,}(?:\.\d{1,2})?)", re.I)
_ALNUM36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


@dataclass
class Field:
    value: object
    confidence: float
    evidence: str


@dataclass
class ParsedInvoice:
    fields: dict[str, Field] = field(default_factory=dict)
    supplier_gstin: str | None = None
    needs_review: bool = True
    raw_text: str = ""
    kind: str = ""


def gstin_valid(g: str) -> bool:
    if not GSTIN_RE.fullmatch(g):
        return False
    total = 0
    for i, ch in enumerate(g[:14]):
        v = _ALNUM36.index(ch) * (1 if i % 2 == 0 else 2)
        total += v // 36 + v % 36
    return _ALNUM36[(36 - total % 36) % 36] == g[14]


def _label_value(lines: list[str], labels: tuple[str, ...], pattern: re.Pattern, *, window: int = 1) -> tuple[str, str] | None:
    """Find a value matching `pattern` on the same line as a label or within `window` lines after it."""
    for i, line in enumerate(lines):
        low = line.lower()
        for lab in labels:
            pos = low.find(lab)
            if pos == -1:
                continue
            after = line[pos + len(lab):]
            m = pattern.search(after)
            if m:
                return m.group(0), line
            for j in range(1, window + 1):
                if i + j < len(lines):
                    m = pattern.search(lines[i + j])
                    if m:
                        return m.group(0), lines[i + j]
    return None


def _buyer_block(lines: list[str], supplier_gstin: str | None) -> tuple[str | None, str | None, float, str]:
    """Buyer name and GSTIN from the block after a 'Bill to'-type label."""
    for i, line in enumerate(lines):
        low = line.lower().strip(" :")
        for lab in config.BUYER_LABELS:
            if low.startswith(lab) or f" {lab}" in f" {low}"[:20]:
                rest = line[low.find(lab) + len(lab):].strip(" :-")
                block = [rest] if rest else []
                block += [l.strip() for l in lines[i + 1:i + 6] if l.strip()]
                name = None
                gstin = None
                for cand in block:
                    g = GSTIN_RE.search(cand)
                    if g and g.group(1) != supplier_gstin:
                        gstin = g.group(1)
                    elif name is None and not re.search(r"gstin|pan|phone|email|@|\bstate\b|pin\s*code", cand, re.I) and len(cand) > 2:
                        name = re.sub(r"\s*[,:]$", "", cand)
                if name:
                    return name, gstin, 0.85 if gstin else 0.75, " / ".join(block[:3])
    return None, None, 0.0, ""


def _total(lines: list[str], tables: list[list[list[str]]]) -> Field | None:
    best: tuple[float, float, str] | None = None  # (confidence, amount, evidence)
    for tbl in tables:
        for row in tbl:
            joined = " ".join(row).lower()
            if any(lab in joined for lab in config.TOTAL_LABELS):
                nums = [parse_amount(c) for c in row if parse_amount(c) is not None]
                if nums:
                    amt = max(nums)  # type: ignore[type-var]
                    conf = 0.9 if "grand" in joined or "payable" in joined else 0.85
                    if best is None or conf > best[0] or (conf == best[0] and amt > best[1]):
                        best = (conf, amt, " | ".join(c for c in row if c))
    for line in lines:
        low = line.lower()
        for lab in config.TOTAL_LABELS:
            if lab in low:
                after = line[low.find(lab) + len(lab):]
                m = _AMOUNT_RE.search(after) or _AMOUNT_RE.search(line)
                if m:
                    amt = parse_amount(m.group(1))
                    if amt:
                        conf = 0.9 if ("grand" in lab or "payable" in lab or "due" in lab) else 0.8
                        if best is None or conf > best[0] or (conf == best[0] and amt > best[1]):
                            best = (conf, amt, line.strip())
                break
    if best is None:
        amounts = []
        for line in lines:
            for m in _AMOUNT_RE.finditer(line):
                raw = m.group(1)
                looks_like_money = "," in raw or "." in raw or re.match(r"(₹|rs|inr)", m.group(0).strip(), re.I)
                a = parse_amount(raw)
                if a and a >= 100 and looks_like_money:
                    amounts.append((a, line.strip()))
        if amounts:
            a, ev = max(amounts, key=lambda t: t[0])
            return Field(a, 0.5, ev)
        return None
    return Field(best[1], best[0], best[2])


def parse_invoice(filename: str, data: bytes, supplier_gstin: str | None = None) -> ParsedInvoice:
    ex: Extracted = extract(filename, data)
    lines = [l for l in ex.text.splitlines() if l.strip()]
    text = ex.text
    out = ParsedInvoice(raw_text=text, kind=ex.kind)

    gstins = [g for g in dict.fromkeys(GSTIN_RE.findall(text))]
    valid = [g for g in gstins if gstin_valid(g)]
    if supplier_gstin is None and gstins:
        supplier_gstin = gstins[0]  # the first GSTIN on an invoice is almost always the issuer's
    out.supplier_gstin = supplier_gstin

    name, gstin, conf, ev = _buyer_block(lines, supplier_gstin)
    if name:
        out.fields["buyer"] = Field(name, conf, ev)
    if gstin is None:
        others = [g for g in gstins if g != supplier_gstin]
        if others:
            gstin = others[0]
    if gstin:
        out.fields["buyer_gstin"] = Field(gstin, 0.95 if gstin in valid else 0.7, gstin)

    m = _INV_NO_RE.search(text) or _INV_NO_LOOSE_RE.search(text)
    if m and not m.group(1).lower().startswith("date"):
        out.fields["invoice_no"] = Field(m.group(1).rstrip(".:"), 0.85, m.group(0))
    m = _PO_RE.search(text)
    if m:
        out.fields["po_no"] = Field(m.group(1).rstrip(".:"), 0.8, m.group(0))

    hit = _label_value(lines, config.INVOICE_DATE_LABELS, _DATE_RE)
    if hit:
        d = parse_date(hit[0])
        if d:
            out.fields["invoice_date"] = Field(d, 0.85, hit[1])
    elif (m := _DATE_RE.search(text)) and (d := parse_date(m.group(0))):
        out.fields["invoice_date"] = Field(d, 0.5, m.group(0))

    hit = _label_value(lines, config.DUE_LABELS, _DATE_RE)
    if hit and (d := parse_date(hit[0])):
        out.fields["due_date"] = Field(d, 0.85, hit[1])
    m = _TERMS_RE.search(text)
    if m:
        n = next(g for g in m.groups() if g)
        out.fields["terms_days"] = Field(int(n), 0.8, m.group(0))

    total = _total(lines, ex.tables)
    if total:
        out.fields["amount"] = Field(total.value, total.confidence, total.evidence)
    hit = _label_value(lines, ("taxable value", "taxable amount", "sub total", "subtotal"), _AMOUNT_RE)
    if hit and (a := parse_amount(hit[0])):
        out.fields["taxable_value"] = Field(a, 0.75, hit[1])

    core = ("buyer", "invoice_no", "invoice_date", "amount")
    out.needs_review = any(f not in out.fields or out.fields[f].confidence < 0.8 for f in core)
    return out


def to_invoice_dict(p: ParsedInvoice, source: str) -> dict | None:
    """A draft invoice dict for the review form, or None when a core field is missing."""
    f = p.fields
    if not all(k in f for k in ("buyer", "invoice_no", "invoice_date", "amount")):
        return None
    d: date = f["invoice_date"].value  # type: ignore[assignment]
    return {
        "id": "", "buyer": f["buyer"].value, "invoice_no": f["invoice_no"].value, "invoice_date": d.isoformat(),
        "amount": f["amount"].value, "buyer_gstin": f.get("buyer_gstin", Field(None, 0, "")).value,
        "terms_days": f.get("terms_days", Field(None, 0, "")).value,
        "due_date": f["due_date"].value.isoformat() if "due_date" in f else None,  # type: ignore[union-attr]
        "taxable_value": f.get("taxable_value", Field(None, 0, "")).value,
        "po_no": f.get("po_no", Field(None, 0, "")).value, "payments": [], "source": source,
    }
