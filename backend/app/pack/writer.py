"""Prose for the negotiation pack. The template writer is deterministic; an LLM-backed writer can be
dropped in later behind the same Protocol by setting FORTYFIVE_WRITER."""
from __future__ import annotations

import os
from typing import Protocol

from ..money import inr


class Writer(Protocol):
    name: str

    def cover_note(self, facts: dict) -> str: ...
    def opening(self, facts: dict) -> str: ...
    def closing(self, facts: dict) -> str: ...


def _lakh(x: float) -> str:
    if x >= 1e7:
        return f"₹{x / 1e7:.2f} Cr"
    if x >= 1e5:
        return f"₹{x / 1e5:.2f} L"
    return f"₹{inr(x)}"


class TemplateWriter:
    name = "template"

    def cover_note(self, f: dict) -> str:
        return (
            f"Dear {f['buyer']} accounts team,\n\n"
            f"{f['supplier']} has supplied {f['buyer']} for {f['months']} months, {f['invoices']} invoices in all. "
            f"We value the relationship and want to put our payment terms on a footing that works for both sides.\n\n"
            f"Over this period, payments have reached us on average {f['dso']:.0f} days after invoice, against agreed terms of "
            f"{f['terms_text']}. Carrying that gap costs us about {_lakh(f['cost_of_delay'])} a year in working-capital finance, "
            f"which we would rather keep out of our prices.\n\n"
            f"We propose settling invoices within {f['proposed_terms']} days of acceptance from the next order onward"
            + (f", with a {f['discount_pct']:.2f}% discount on any invoice paid within {f['early_days']} days" if f.get("discount_pct") else "")
            + (". If your treasury prefers, we are also registered on TReDS, where accepted invoices can be settled without touching your payment cycle." if f.get("offer_treds") else ".")
            + "\n\nThe attached summary sets out the figures and the position under the MSMED Act so that we are both working from the same facts. "
            "We would welcome a short call to agree the details.\n\n"
            f"With regards,\n{f['supplier']}"
        )

    def opening(self, f: dict) -> str:
        return (
            f"{f['supplier']} is a Udyam-registered {f['category']} enterprise. This summary covers {f['invoices']} invoices "
            f"to {f['buyer']} between {f['first_invoice']} and {f['last_invoice']}, totalling {_lakh(f['billed'])}."
        )

    def closing(self, f: dict) -> str:
        return (
            "This proposal is made in the interest of a stable supply relationship. The statutory figures are included so that "
            "both sides see the same position; they are not a demand and no reference has been filed."
        )


def get_writer() -> Writer:
    kind = os.environ.get("FORTYFIVE_WRITER", "template").lower()
    # future: if kind == "llm": return LlmWriter()
    return TemplateWriter()
