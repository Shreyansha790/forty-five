"""Vercel entry point: exposes the FastAPI app that lives in backend/app.

vercel.json rewrites every /api/* request here; FastAPI then routes on the
original path (/api/v1/audit, /api/v1/health).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app  # noqa: E402

__all__ = ["app"]
