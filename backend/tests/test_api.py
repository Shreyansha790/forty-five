import io

import pytest

from app import config
from tests.fixtures import invoice_pdf, ledger_csv, ledger_xlsx, scanned_pdf


@pytest.fixture(scope="module")
def demo(client):
    r = client.get("/api/v1/demo-ledger")
    assert r.status_code == 200
    return r.json()


def test_health_and_rules(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    rules = client.get("/api/v1/rules").json()
    assert rules["msmed_max_days"] == 45 and "msmed_s16" in rules["citations"] and rules["interest_rate_pa_pct"] == 16.5


def test_demo_shape(demo):
    assert len(demo["invoices"]) > 100 and len(demo["personas"]) == 6
    assert demo["settings"]["supplier"]["udyam_category"] == "micro" and demo["as_of"] == "2025-09-30"


def test_analyse_demo(client, demo):
    r = client.post("/api/v1/analyse", json={"invoices": demo["invoices"], "settings": demo["settings"]})
    assert r.status_code == 200, r.text
    body = r.json()
    ov = body["overview"]
    assert ov["invoices"] == len(demo["invoices"]) and ov["buyers"] == 6
    assert ov["outstanding"] > 0 and ov["interest_accrued"] > 0 and ov["statutory_applicable"] is True
    kaveri = next(b for b in body["buyers"] if b["slug"].startswith("kaveri"))
    assert kaveri["trend_direction"] == "deteriorating" and kaveri["tax_by_fy"]
    statuses = {i["status"] for i in body["invoices"]}
    assert "breach" in statuses and "settled" in statuses
    breach = next(i for i in body["invoices"] if i["status"] == "breach")
    assert breach["statutory"]["segments"] and abs(sum(s["interest"] for s in breach["statutory"]["segments"]) - breach["statutory"]["interest_accrued"]) < 0.05
    assert body["rules"]["bank_rate_pct"] == 5.5


def test_analyse_medium_supplier_turns_statutory_off(client, demo):
    settings = {**demo["settings"], "supplier": {**demo["settings"]["supplier"], "udyam_category": "medium"}}
    body = client.post("/api/v1/analyse", json={"invoices": demo["invoices"], "settings": settings}).json()
    assert body["overview"]["statutory_applicable"] is False and body["overview"]["interest_accrued"] == 0
    assert body["overview"]["outstanding"] > 0   # analytics still computed
    assert all(i["tax"]["status"] == "not_applicable" for i in body["invoices"])


def test_analyse_errors(client):
    r = client.post("/api/v1/analyse", json={"invoices": []})
    assert r.status_code == 422 and r.json()["code"] == "EMPTY_LEDGER"
    r = client.post("/api/v1/analyse", json={"invoices": [{"buyer": "A", "invoice_no": "1", "invoice_date": "2025-01-01", "amount": -5}]})
    assert r.status_code == 422 and r.json()["code"] == "INVALID_REQUEST"


def test_simulate(client, demo):
    req = {"invoices": demo["invoices"], "settings": demo["settings"], "horizon_days": 60,
           "scenarios": [{"kind": "terms", "label": "45 days", "terms_days": 45}, {"kind": "early_pay", "discount_pct": 2, "early_days": 10, "uptake": 0.8},
                         {"kind": "treds"}, {"kind": "loan", "rate_pct": 20}]}
    r = client.post("/api/v1/simulate", json=req)
    assert r.status_code == 200, r.text
    body = r.json()
    assert [x["kind"] for x in body["results"]] == ["baseline", "terms", "early_pay", "treds", "loan"]
    assert body["results"][1]["saving_vs_baseline"] >= 0 and body["breakeven"] and body["typical_days"] > 0
    assert all(p["gap"] >= 0 for p in body["results"][0]["series"])
    r = client.post("/api/v1/simulate", json={**req, "buyer": "Meridian Auto Components Pvt Ltd"})
    assert r.status_code == 200 and r.json()["typical_days"] > 60
    r = client.post("/api/v1/simulate", json={**req, "buyer": "Nobody"})
    assert r.status_code == 422 and r.json()["code"] == "UNKNOWN_BUYER"
    r = client.post("/api/v1/simulate", json={**req, "scenarios": [{"kind": "terms", "terms_days": 0}]})
    assert r.status_code == 422 and r.json()["code"] == "INVALID_SCENARIO"


def test_negotiation_pack(client, demo):
    req = {"invoices": demo["invoices"], "settings": demo["settings"], "buyer": "meridian-auto-components-pvt-ltd"}
    r = client.post("/api/v1/negotiation-pack", json=req)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["buyer"].startswith("Meridian") and body["writer"] == "template"
    text = body["markdown"] + body["cover_note"]
    assert "s.15" in text and "s.16" in text and "43B(h)" in text and "samadhaan" in text.lower()
    assert "you owe" not in text.lower() and "demand" in text.lower()   # "not a demand"
    assert config.DISCLAIMER in body["markdown"]
    headings = [s["heading"] for s in body["sections"]]
    assert "What we propose" in headings and "The position under the Act" in headings
    r = client.post("/api/v1/negotiation-pack", json={**req, "proposal": {"terms_days": 60}})
    assert r.status_code == 422
    r = client.post("/api/v1/negotiation-pack", json={**req, "proposal": {"discount_pct": 19}})
    assert r.status_code == 422 and r.json()["code"] == "INVALID_PROPOSAL"


def test_import_ledger_routes(client):
    r = client.post("/api/v1/import-ledger", files={"file": ("ledger.csv", ledger_csv(), "text/csv")})
    assert r.status_code == 200 and len(r.json()["invoices"]) == 4 and r.json()["rows_skipped"] == 2
    r = client.post("/api/v1/import-ledger", files={"file": ("ledger.xlsx", ledger_xlsx(), "application/octet-stream")})
    assert r.status_code == 200 and r.json()["source"] == "xlsx"
    r = client.post("/api/v1/import-ledger", files={"file": ("inv.pdf", invoice_pdf(), "application/pdf")})
    assert r.status_code == 422 and r.json()["code"] == "UNSUPPORTED_TYPE"
    r = client.post("/api/v1/import-ledger", files={"file": ("old.xls", b"\xd0\xcf\x11\xe0abc", "application/octet-stream")})
    assert r.status_code == 422 and r.json()["code"] == "UNSUPPORTED_TYPE"


def test_parse_invoice_routes(client):
    r = client.post("/api/v1/parse-invoice", files={"file": ("inv.pdf", invoice_pdf(), "application/pdf")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["invoice"]["buyer"].startswith("Meridian") and body["fields"]["amount"]["value"] == 177000 and body["needs_review"] is False
    r = client.post("/api/v1/parse-invoice", files={"file": ("scan.pdf", scanned_pdf(), "application/pdf")})
    assert r.status_code == 422 and r.json()["code"] == "SCANNED_DOCUMENT"
    r = client.post("/api/v1/parse-invoice", files={"file": ("l.csv", ledger_csv(), "text/csv")})
    assert r.status_code == 422 and r.json()["code"] == "UNSUPPORTED_TYPE"


def test_oversized_upload(client):
    big = b"x" * (config.MAX_FILE_BYTES + 1024 * 1024)
    r = client.post("/api/v1/import-ledger", files={"file": ("big.csv", big, "text/csv")})
    assert r.status_code == 422 and r.json()["code"] == "FILE_TOO_LARGE"
