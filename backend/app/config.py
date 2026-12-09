"""Every rule, rate and threshold the engine uses, with where it comes from.

Statutory figures are computed from these constants and the rates the user sets.
The UI presents them as "computed under these rules", never as legal advice.
"""
from __future__ import annotations

APP_NAME = "Forty-Five"
MAX_FILE_BYTES = 4 * 1024 * 1024      # Vercel rejects request bodies over 4.5 MB before they reach the app
MAX_LEDGER_ROWS = 20000

# ---------------------------------------------------------------- MSMED Act 2006
# s.15: the buyer pays by the agreed date; the agreed period cannot exceed 45 days from the
# day of acceptance or deemed acceptance. With no written agreement the limit is 15 days.
MSMED_MAX_DAYS = 45
MSMED_DEFAULT_DAYS = 15
# s.16: compound interest with monthly rests at three times the RBI bank rate, from the
# appointed day (the day after the limit expires). s.23: not deductible for the buyer.
MSMED_INTEREST_MULTIPLIER = 3
# RBI bank rate (equals the MSF rate). SOURCE: rbi.org.in "Current Rates", snapshot Sept 2026.
# Verify before relying on a figure; the UI lets the user override it.
RBI_BANK_RATE_PCT = 5.50
RBI_BANK_RATE_AS_OF = "2026-09"
# s.16 says "monthly rests" but not how a part month is treated. Convention used here:
# whole calendar months from the appointed day compound; the remaining days earn simple
# interest (actual/365) on the compounded balance.
COMPOUNDING_CONVENTION = "calendar months compounded, stub days simple actual/365"
# Udyam-registered micro and small enterprises are covered. Medium enterprises are not.
# Traders are registered on Udyam for priority-sector lending only (MSME OM of 2 Jul 2021)
# and do not get the delayed-payment protection.
COVERED_CATEGORIES = ("micro", "small")

# ---------------------------------------------------------------- Income-tax Act s.43B(h)
# From AY 2024-25: a buyer may deduct an expense owed to a micro/small enterprise in the
# year incurred only if it is paid within the s.15 limit; otherwise in the year of payment.
FY_START_MONTH = 4
IT_43BH_FIRST_FY = 2023                         # FY 2023-24
# Illustrative only: s.115BAA rate 22% + 10% surcharge + 4% cess. The buyer's real regime differs.
ILLUSTRATIVE_CORPORATE_TAX_RATE = 0.25168

# ---------------------------------------------------------------- financing defaults (user-editable)
DEFAULT_BORROWING_RATE_PCT = 20.0               # unsecured SME working-capital credit, 18-24% typical
DEFAULT_TREDS_RATE_PCT = 9.0                    # TReDS discounting, roughly 7-11% p.a.
TREDS_SETTLEMENT_DAYS = 2
DEFAULT_PAYABLES_DAYS = 30                      # when the supplier must pay its own suppliers
DEFAULT_COST_RATIO = 0.70                       # share of an invoice that is the supplier's own input cost
DISCOUNT_SHARE_OFFERED = 0.8                    # offer 80% of the break-even discount, keep a margin

# ---------------------------------------------------------------- analytics
DSO_BUCKETS = [(0, 15), (16, 30), (31, 45), (46, 60), (61, 90), (91, 120), (121, None)]
TREND_WINDOW_MONTHS = 6
TREND_THRESHOLD_DAYS = 7
PERSONA_THRESHOLDS = {
    "small_volume_max_share": 0.05,
    "prompt_max_delay": 5,
    "chronic_min_delay": 15,
    "partial_min_share": 0.25,
}

# ---------------------------------------------------------------- table import
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "buyer": ("buyer", "customer", "customername", "party", "partyname", "billto", "client", "debtor", "buyername"),
    "invoice_no": ("invoiceno", "invno", "invoicenumber", "invoice", "billno", "voucherno", "documentno", "invoiceid"),
    "invoice_date": ("invoicedate", "date", "billdate", "voucherdate", "invdate"),
    "delivery_date": ("deliverydate", "acceptancedate", "grndate", "servicedate", "deliveredon", "accepted"),
    "due_date": ("duedate", "dueon", "due"),
    "terms_days": ("terms", "creditdays", "paymentterms", "creditperiod", "netdays", "termsdays"),
    "amount": ("amount", "total", "invoiceamount", "grandtotal", "grossamount", "billamount", "invoicevalue", "totalamount"),
    "taxable_value": ("taxablevalue", "taxable", "basicamount", "netamount", "taxableamount"),
    "paid_date": ("paiddate", "paymentdate", "receiptdate", "settleddate", "realisationdate", "paidon", "receivedon"),
    "paid_amount": ("paidamount", "received", "receipt", "amountreceived", "collection", "paid", "receivedamount"),
    "po_no": ("pono", "ponumber", "purchaseorder", "po"),
    "buyer_gstin": ("gstin", "buyergstin", "gstno", "customergstin"),
}
REQUIRED_COLUMNS = ("buyer", "invoice_no", "invoice_date", "amount")

# ---------------------------------------------------------------- invoice document parsing
TOTAL_LABELS = ("grand total", "total amount", "amount payable", "net payable", "invoice total", "total payable", "amount due", "total")
BUYER_LABELS = ("bill to", "billed to", "buyer", "customer", "consignee", "recipient", "ship to")
INVOICE_DATE_LABELS = ("invoice date", "date of invoice", "dated", "bill date", "date")
DUE_LABELS = ("due date", "payable by", "pay by")

# ---------------------------------------------------------------- citations used in the UI and the negotiation pack
CITATIONS = {
    "msmed_s15": {
        "title": "MSMED Act 2006, s.15",
        "text": "A buyer must pay a micro or small supplier by the agreed date, and the agreed period cannot exceed 45 days from the day of acceptance or deemed acceptance. With no written agreement, payment is due within 15 days.",
        "source": "https://www.indiacode.nic.in/handle/123456789/2013",
    },
    "msmed_s16": {
        "title": "MSMED Act 2006, s.16",
        "text": "Where a buyer fails to pay within that period, it is liable to pay compound interest with monthly rests at three times the bank rate notified by the Reserve Bank of India.",
        "source": "https://www.indiacode.nic.in/handle/123456789/2013",
    },
    "msmed_s23": {
        "title": "MSMED Act 2006, s.23",
        "text": "Interest payable under s.16 is not allowed as a deduction in computing the buyer's taxable income.",
        "source": "https://www.indiacode.nic.in/handle/123456789/2013",
    },
    "it_43bh": {
        "title": "Income-tax Act 1961, s.43B(h)",
        "text": "From FY 2023-24, a sum payable to a micro or small enterprise is deductible only in the year it is actually paid, unless it is paid within the time limit in s.15 of the MSMED Act.",
        "source": "https://incometaxindia.gov.in/pages/acts/income-tax-act.aspx",
    },
    "samadhaan": {
        "title": "MSME Samadhaan",
        "text": "Micro and small enterprises can file a delayed-payment reference online with the state Micro and Small Enterprises Facilitation Council.",
        "source": "https://samadhaan.msme.gov.in/",
    },
    "treds": {
        "title": "TReDS",
        "text": "Trade Receivables Discounting System platforms (RXIL, M1xchange, Invoicemart) let MSME suppliers discount accepted invoices; companies above the notified turnover threshold must onboard.",
        "source": "https://www.rbi.org.in/",
    },
}
DISCLAIMER = (
    "Figures are computed from your ledger using the rules in this tool and the rates you set. "
    "They are not legal advice and not a demand. Confirm them with a professional before relying on them."
)
