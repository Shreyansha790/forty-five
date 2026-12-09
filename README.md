# Forty-Five

A receivables cockpit for Indian micro and small suppliers. Drop in your sales ledger and it works out how each buyer really pays, what the delay costs you, what the MSMED Act and s.43B(h) of the Income-tax Act say about every late invoice, and writes the terms proposal you send to the buyer.

Built for the top-scoring problem on Razorpay's [Fix My Itch](https://razorpay.com/m/fix-my-itch/) board:

> **Why can't SMEs negotiate favorable payment terms with large buyers?** Small suppliers face 60–90 day terms while paying their own suppliers in 30 days, borrow at 18–24% to bridge the gap, and have no mechanism to standardise or enforce fair terms.

The mechanism exists in law. Most suppliers never compute it, and never put it in front of the buyer. Forty-Five does the arithmetic from the supplier's own invoices and turns it into a one-page proposal that cites the Act rather than pleading.

Everything runs locally. The ledger lives in the browser (`localStorage`); the Python service is stateless and holds nothing between requests. Nothing is uploaded anywhere.

## What it does

| Page | What you get |
| --- | --- |
| **Overview** | Cash tied up, overdue, overdue past 45 days, s.16 interest accruing (with the per-day figure), s.43B(h) deferred and at-risk amounts, cost of delay at your borrowing rate, aging, concentration, buyers ranked by what their delay costs you. |
| **Buyers** | Each buyer on a 0–120 day ruler: actual days to pay against agreed terms and the 45-day line. Detail page: monthly trend with direction, days-to-pay distribution, persona, 43B(h) by financial year. |
| **Invoices** | Every invoice with status, late days, s.16 interest and 43B(h) status. Expand a row for the computation trail: how the deadline was set, each interest segment, the formula. Filters and CSV export. |
| **Simulator** | What the funding gap costs today and under alternatives: terms honoured at N days, early-payment discount with uptake, TReDS discounting, a working-capital loan. Break-even discount per buyer. Formulas shown. |
| **Pack** | A one-page A4 proposal for one buyer: relationship facts, how payments have run, the position under the Act, what you propose, a cover note. Download as Markdown or print. |
| **Data** | Import CSV/XLSX ledgers (Tally, Zoho, Excel exports), parse single PDF/DOCX invoices with a confidence-highlighted review form, or load a demo ledger. |

## The rules it computes under

All constants live in [`backend/app/config.py`](backend/app/config.py) with source notes and are returned by `GET /api/v1/rules`, so the UI never hard-codes them. Verified against secondary sources on 2026-12-09. **This is arithmetic under stated rules, not legal advice.**

- **MSMED Act 2006, s.15.** The buyer pays by the agreed date; the agreed period cannot exceed **45 days from the day of acceptance or deemed acceptance**. With no written agreement the limit is **15 days**. The *appointed day* is the day after the deadline.
- **Acceptance day** is taken as the explicit acceptance date, else the delivery date, else the invoice date. The 15-day objection window is modelled only through the explicit override.
- **s.16.** Compound interest with **monthly rests at three times the RBI bank rate** from the appointed day. s.16 is silent on part months, so whole calendar months compound and the stub earns simple interest (actual/365). Default bank rate 5.50% (RBI, Sept 2026 snapshot) gives 16.5% a year; change it in Settings.
- **s.23.** That interest is not deductible for the buyer.
- **Income-tax Act, s.43B(h)** (from FY 2023-24). A buyer's expense owed to a Udyam-registered **micro or small** enterprise is deductible in the year incurred only if paid within the s.15 limit; otherwise in the year of actual payment. Medium enterprises and traders are outside it. Each payment tranche is classified: within limit, late but same FY, deferred to the FY of payment, at risk (open, FY still running), or lost for the FY (open after 31 March).
- **Recourse.** MSME Samadhaan to the state MSEFC. **TReDS** (RXIL, M1xchange, Invoicemart) discounts accepted invoices at roughly 7–11% a year against 18–24% for unsecured credit.
- **Cash-discount maths.** Annualised cost of discount `d` for being paid at day `t` instead of `T`: `(d/(1−d)) × 365/(T−t)`. 2/10 net 60 costs **14.90%** a year. Break-even discount for `D` days accelerated at borrowing rate `r`: `x = r·D/365`, `d* = x/(1+x)`; 50 days at 20% gives **2.67%**. The pack offers 80% of break-even so the supplier keeps a margin.
- **Funding gap.** Each invoice creates a payable of `cost_ratio × amount` due `payables_days` after the invoice date. The unpaid share of that is financed from then until the buyer pays. Each invoice is financed on its own: margin earned on other invoices is not treated as free float.

Hand-checked values in the tests: ₹1,00,000 unpaid for exactly three months at a 6.5% bank rate (19.5% a year) accrues **₹4,954.65**; ₹5,00,000 for three months comes to about ₹24,773, the figure in published worked examples.

## Run it

Backend (Python 3.12):

```powershell
cd backend; python -m venv .venv; .venv\Scripts\pip install -r requirements.txt; .venv\Scripts\python -m uvicorn app.main:app --port 8000 --reload
```

Frontend (Node 20+):

```powershell
npm --prefix frontend install; npm --prefix frontend run dev
```

Open http://localhost:5173 and click **Load the demo ledger**, or import `samples/sample_ledger.csv`.

Tests:

```powershell
cd backend; .venv\Scripts\python -m pytest -q
```

## Deploying to Vercel

The repo is laid out as one Vercel project: the Vite build is served statically and `api/index.py` exposes the FastAPI app as a single Python function. Root `requirements.txt` holds only the runtime dependencies (FastAPI, Pydantic, PyMuPDF, python-docx, openpyxl), about 85 MB installed against the 500 MB limit (PyMuPDF is pinned below 2.0, because 2.x pulls in onnxruntime and numpy). Uploads are capped at 4 MB because the platform rejects larger bodies before they reach the app. No model files, no disk writes, no startup work.

Nothing in this repository has been deployed; `vercel.json` is the configuration, not evidence of a deployment.

## Data formats

**Ledger (CSV or XLSX).** One row per invoice, or one row per receipt against an invoice (rows sharing buyer and invoice number merge into one invoice with several payments). Required columns: buyer/customer/party name, invoice number, invoice date, amount. Read when present: delivery or acceptance date, due date, credit days (`Net 60`, `45`, `30 days`), taxable value, payment date, payment amount (a payment date without an amount means paid in full), PO number, GSTIN. Dates are read day-first unless the file makes month-first unambiguous; Excel serials work. Title rows above the header are skipped. Legacy `.xls` is refused; save as `.xlsx`.

**Invoice documents (PDF or DOCX).** The parser reads buyer block, GSTINs (with checksum), invoice number, dates, `Net N` terms, PO, totals (from a ruled table or a labelled line) and taxable value. Every field carries a confidence and the text it was read from; the review form always appears before anything joins the ledger. Scanned PDFs are refused with a clear message.

## Layout

```
api/index.py              Vercel entry: imports backend/app
backend/app/
  config.py               rules, rates, aliases, citations, disclaimer
  dates.py  money.py      Indian dates and rupee amounts
  ledger/                 model, CSV/XLSX importer, demo ledger
  statutory/              msmed.py (s.15 deadline, s.16 interest), tax_43bh.py
  analytics/              buyers.py, portfolio.py, simulate.py
  parsing/                extract.py (PDF/DOCX text and tables), invoice.py
  pack/                   writer.py (Writer protocol, template writer), negotiation.py
  engine.py  schemas.py  main.py
backend/tests/            117 tests, fixtures generated in code
frontend/src/             React 19 + Vite + Tailwind v4; hash router, localStorage store, hand-rolled SVG charts
samples/                  sample_ledger.csv / .xlsx, four invoice documents
```

## Limitations

- The statutory position depends on facts the ledger may not carry: the true acceptance date, whether an objection was raised within 15 days, whether the supplier's Udyam registration covers the goods or services supplied. The tool states its assumption in each computation trail.
- The buyer's tax effect under s.43B(h) is shown at an illustrative 25.168% rate; the buyer's actual regime differs.
- The negotiation pack is written by a deterministic template. A `Writer` protocol in `backend/app/pack/writer.py` is the seam for an LLM-backed writer later (select with `FORTYFIVE_WRITER`); none is wired in.
- PDF table detection without numpy uses the drawn rules; complex multi-page tables parse better with PyMuPDF's own finder, which is used automatically if numpy is installed.
- Nothing here is legal or tax advice. Confirm figures with a professional before relying on them.
