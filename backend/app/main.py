from __future__ import annotations

from dataclasses import asdict

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.formparsers import MultiPartParser

from . import config
from .analytics.simulate import Scenario, breakeven_table, simulate
from .engine import Analysis, rules_payload
from .errors import AppError
from .ledger.demo import AS_OF as DEMO_AS_OF, demo_ledger, demo_personas, demo_settings
from .ledger.importer import import_table
from .pack.negotiation import build_pack
from .parsing.extract import detect_type
from .parsing.invoice import parse_invoice, to_invoice_dict
from .schemas import (AnalyseResponse, DemoResponse, ImportResponse, LedgerRequest, PackRequest, PackResponse,
                      ParseResponse, SimulateRequest, SimulateResponse)

# Starlette spools uploads over 1 MB to a temp file by default. Keep accepted files in memory.
MultiPartParser.spool_max_size = config.MAX_FILE_BYTES + 64 * 1024
_MAX_BODY_BYTES = config.MAX_FILE_BYTES + 512 * 1024

app = FastAPI(title=config.APP_NAME, version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.middleware("http")
async def reject_oversized_bodies(request: Request, call_next):
    length = request.headers.get("content-length")
    if request.method == "POST" and length and length.isdigit() and int(length) > _MAX_BODY_BYTES:
        return JSONResponse(status_code=422, content={"code": "FILE_TOO_LARGE", "message": "The request is larger than 4 MB. Split the ledger by year or buyer."})
    return await call_next(request)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError):
    return JSONResponse(status_code=422, content={"code": exc.code, "message": exc.message})


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    loc = ".".join(str(p) for p in first.get("loc", []) if p not in ("body",))
    return JSONResponse(status_code=422, content={"code": "INVALID_REQUEST", "message": f"{loc}: {first.get('msg', 'invalid value')}".strip(": ")})


async def _read_upload(file: UploadFile) -> bytes:
    data = await file.read()
    if len(data) > config.MAX_FILE_BYTES:
        raise AppError("FILE_TOO_LARGE", "Files must be 4 MB or smaller.")
    if not data:
        raise AppError("EMPTY_FILE", "The uploaded file is empty.")
    return data


@app.get("/api/v1/health")
async def health():
    return {"status": "ok", "app": config.APP_NAME}


@app.get("/api/v1/rules")
async def rules():
    return rules_payload()


@app.get("/api/v1/demo-ledger", response_model=DemoResponse)
async def demo():
    invoices = await run_in_threadpool(demo_ledger)
    return {
        "invoices": [{**asdict(i), "payments": [asdict(p) for p in i.payments]} for i in invoices],
        "settings": demo_settings(), "personas": demo_personas(), "as_of": DEMO_AS_OF,
    }


@app.post("/api/v1/import-ledger", response_model=ImportResponse)
async def import_ledger(file: UploadFile = File(...)):
    data = await _read_upload(file)
    kind = detect_type(file.filename or "", data)
    if kind not in ("csv", "xlsx"):
        raise AppError("UNSUPPORTED_TYPE", "Ledger imports must be .csv or .xlsx. For a single invoice document use 'Parse invoice'.")
    res = await run_in_threadpool(import_table, file.filename or "", data, kind)
    return {
        "invoices": [{**asdict(i), "payments": [asdict(p) for p in i.payments]} for i in res.invoices],
        "warnings": res.warnings, "columns_detected": res.columns_detected,
        "rows_read": res.rows_read, "rows_skipped": res.rows_skipped, "source": res.source,
    }


@app.post("/api/v1/parse-invoice", response_model=ParseResponse)
async def parse_invoice_route(file: UploadFile = File(...), supplier_gstin: str | None = Form(default=None)):
    data = await _read_upload(file)
    kind = detect_type(file.filename or "", data)
    if kind not in ("pdf", "docx"):
        raise AppError("UNSUPPORTED_TYPE", "Invoice documents must be .pdf or .docx. For a spreadsheet use 'Import ledger'.")
    parsed = await run_in_threadpool(parse_invoice, file.filename or "", data, supplier_gstin or None)
    return {
        "invoice": to_invoice_dict(parsed, kind),
        "fields": {k: {"value": v.value, "confidence": v.confidence, "evidence": v.evidence} for k, v in parsed.fields.items()},
        "supplier_gstin": parsed.supplier_gstin, "needs_review": parsed.needs_review,
        "raw_text": parsed.raw_text[:20000], "kind": parsed.kind,
    }


def _analyse(req: LedgerRequest) -> dict:
    a = Analysis(req.invoices, req.settings)
    return {
        "overview": asdict(a.overview), "buyers": a.buyer_rows(), "invoices": a.invoice_rows(),
        "rules": a.rules(), "warnings": a.warnings,
        "meta": {"as_of": a.as_of.isoformat(), "invoices": len(a.invoices), "buyers": len(a.buyers)},
    }


@app.post("/api/v1/analyse", response_model=AnalyseResponse)
async def analyse(req: LedgerRequest):
    return await run_in_threadpool(_analyse, req)


def _simulate(req: SimulateRequest) -> dict:
    a = Analysis(req.invoices, req.settings)
    invoices = a.invoices
    if req.buyer:
        b = a.find_buyer(req.buyer)
        invoices = a.groups[b.buyer]
    typical = a.typical_days(req.buyer)
    scenarios = [Scenario(kind=s.kind, label=s.label, terms_days=s.terms_days, discount_pct=s.discount_pct,
                          early_days=s.early_days, uptake=s.uptake, rate_pct=s.rate_pct) for s in req.scenarios]
    for s in scenarios:
        if s.kind == "treds" and s.rate_pct is None:
            s.rate_pct = req.settings.treds_rate_pct
    results = simulate(invoices, scenarios, as_of=a.as_of, borrowing_rate=a.borrowing_rate,
                       payables_days=req.settings.payables_days, cost_ratio=req.settings.cost_ratio,
                       typical_days=typical, horizon_days=req.horizon_days)
    be = breakeven_table({b.buyer: b.dso_weighted for b in a.buyers if b.dso_weighted is not None}, a.borrowing_rate)
    return {
        "results": [asdict(r) for r in results], "breakeven": [asdict(b) for b in be], "typical_days": round(typical, 1),
        "formulas": {
            "gap": "daily gap = payables due so far (amount x cost ratio, due payables_days after invoice) - cash received so far",
            "financing_cost": "sum over days of max(gap, 0) x rate / 365",
            "discount_annualised": "(d / (1 - d)) x 365 / (net days - early days)",
            "breakeven_discount": "x / (1 + x) where x = borrowing rate x days accelerated / 365",
            "treds_charge": "invoice x TReDS rate x days held / 365",
        },
    }


@app.post("/api/v1/simulate", response_model=SimulateResponse)
async def simulate_route(req: SimulateRequest):
    return await run_in_threadpool(_simulate, req)


def _pack(req: PackRequest) -> dict:
    a = Analysis(req.invoices, req.settings)
    b = a.find_buyer(req.buyer)
    pack = build_pack(b, a.invoices, a.positions, a.tax, a.supplier, a.as_of, a.borrowing_rate,
                      terms_days=req.proposal.terms_days, early_pay_days=req.proposal.early_pay_days,
                      discount_pct=req.proposal.discount_pct, offer_treds=req.proposal.offer_treds)
    return asdict(pack)


@app.post("/api/v1/negotiation-pack", response_model=PackResponse)
async def negotiation_pack(req: PackRequest):
    return await run_in_threadpool(_pack, req)
