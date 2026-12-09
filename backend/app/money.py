"""Rupee amounts as they appear in Indian exports: ₹1,23,456.00, Rs. 1200, (500) or 500 Cr for negatives."""
from __future__ import annotations

import re

_CURRENCY_RE = re.compile(r"(₹|rs\.?|inr|rupees?)\s*", re.I)
_NUMBER_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?|-?\.\d+")


def parse_amount(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).replace("\u00a0", " ").strip()
    if not text:
        return None
    text = _CURRENCY_RE.sub("", text)
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative, text = True, text[1:-1]
    m = re.fullmatch(r"\s*(.*?)\s*(dr|cr)\s*", text, re.I)
    if m:
        text = m.group(1)
        negative = negative or m.group(2).lower() == "cr"
    text = text.strip()
    if not re.fullmatch(r"-?[\d,]*\.?\d*", text) or not any(c.isdigit() for c in text):
        return None
    try:
        amount = float(text.replace(",", ""))
    except ValueError:
        return None
    return -amount if negative else amount


def round2(x: float) -> float:
    return round(x + 0.0, 2)


def inr(x: float) -> str:
    """Indian digit grouping: 1234567.5 -> '12,34,567.50'."""
    sign = "-" if x < 0 else ""
    whole, frac = f"{abs(x):.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return f"{sign}{whole}.{frac}"
