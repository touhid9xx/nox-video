"""Uvicorn entry point:  uvicorn backend.main:app --reload --port 8000"""

from __future__ import annotations

from fastapi import FastAPI

from backend.composition.app_factory import create_app
from backend.core.config import Settings


def create_application() -> FastAPI:
    return create_app(Settings())


app = create_application()
